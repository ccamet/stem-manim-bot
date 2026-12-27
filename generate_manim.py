"""STEM 3D video pipeline (Blender 4.5 LTS, Cycles, 1080x1920).

Steps (each can run on its own GitHub job):
  python generate_manim.py plan                 pick a scene, Gemini writes the text, test-render a preview frame
  python generate_manim.py render --part K --parts N   render every Nth frame (part K) as PNGs
  python generate_manim.py finish               render any missing frames, add titles/equation/audio, encode MP4
  python generate_manim.py all                  all three in one process (local runs)

Scenes come from scenes/ (hand-built and tested). With CUSTOM_SCENE_RATE > 0, Gemini sometimes writes a brand-new
scene instead; it is compiled, built and test-rendered in a separate process, the error is fed back to Gemini up to
3 times, and the pipeline falls back to a library scene if it still fails.
"""
import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
FRAMES = OUT / "frames"
PLAN = OUT / "plan.json"
HISTORY = ROOT / "history.json"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL") or "gemini-4-hydrogen"   # the workflow passes "" when unset
W, H = 1080, 1920
TOP_SAFE, BOTTOM_SAFE = 275, 265  # Dynamic Island / TikTok UI clearance (px)


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ history
def load_history():
    if not HISTORY.exists():
        return []
    try:
        data = json.loads(HISTORY.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [h if isinstance(h, dict) else {"title": str(h), "scene": None} for h in data]


def save_history(entry):
    hist = load_history()
    hist.append(entry)
    HISTORY.write_text(json.dumps(hist[-300:], indent=2), encoding="utf-8")


# ------------------------------------------------------------------ scene choice
def library():
    sys.path.insert(0, str(ROOT))
    from scenes import all_scenes
    return all_scenes()


def pick_scene(lib, history, forced=None):
    if forced:
        if forced not in lib:
            raise SystemExit(f"Unknown scene '{forced}'. Options: {', '.join(sorted(lib))}")
        return forced
    last_used = {}
    for i, h in enumerate(history):
        if h.get("scene"):
            last_used[h["scene"]] = i
    # least recently used first, ties broken randomly
    order = sorted(lib, key=lambda s: (last_used.get(s, -1), random.random()))
    return order[0]


def pick_variant(meta, history):
    """Choose variant options, avoiding the exact combo used last time for this scene."""
    variants = meta.get("variants", {})
    used = [h.get("params") for h in history if h.get("scene") == meta["id"]]
    for _ in range(20):
        params = {k: random.choice(v) for k, v in variants.items()}
        if params not in used:
            return params
    return {k: random.choice(v) for k, v in variants.items()}


# ------------------------------------------------------------------ Gemini text
def numbers_in(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text or ""))


def allowed_numbers(meta, info):
    nums = set()
    for f in meta.get("facts", []):
        nums |= numbers_in(f)
    nums |= numbers_in(info.get("summary", ""))
    for n in info.get("numbers", []):
        nums.add(str(n))
    nums |= numbers_in(meta.get("default_title", "")) | numbers_in(meta.get("default_hook", ""))
    return nums


def gemini_text(meta, info, history):
    """Title, hook, payoff line and caption. Falls back to the scene's own text if Gemini fails."""
    fallback = {
        "title": meta["default_title"],
        "hook": meta["default_hook"],
        "payoff": meta.get("default_payoff", ""),
        "caption": meta.get("default_caption", meta["default_title"] + " #science #physics #satisfying #stem"),
        "source": "template",
    }
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        return fallback
    try:
        from claude_llm import make_client, provider
        from pydantic import BaseModel

        class Text(BaseModel):
            title: str
            hook: str
            payoff: str
            caption: str

        recent = [h.get("title", "") for h in history[-30:]]
        system = (
            "You write on-screen text for a voiceless, high-end 3D science short (TikTok/YouTube Shorts) for all "
            "ages: curious 11-year-olds, teens and adults. No narration exists, so the text must make the "
            "visual click. Plain English, zero jargon, no emoji. Use ONLY facts given to you; every number you "
            "write must appear in the FACTS.\n"
            "- title: 4-7 words, a curiosity hook in Title Case (e.g. 'Why Pendulums Turn Into a Snake').\n"
            "- hook: 3-6 words, ALL CAPS, tells the viewer what to watch for (e.g. 'WAIT FOR THEM TO LINE UP').\n"
            "- payoff: 4-9 words that sum up the lesson in plain words.\n"
            "- caption: 1-2 fun sentences explaining the science + exactly 4 hashtags."
        )
        question = info.get("intro") == "question"
        if question:
            system += ("\n- This video opens on its most striking moment with the title on screen, so the title "
                       "must be a short QUESTION (4-7 words, ends with '?') that the video answers, e.g. "
                       "'Can Spinning Circles Draw Anything?'. The caption's first sentence should also be a "
                       "question.")
        prompt = (
            f"SCENE: {meta['id']}\nWHAT THE VIDEO SHOWS: {info.get('summary', '')}\n"
            f"FACTS:\n- " + "\n- ".join(meta.get("facts", [])) +
            f"\nEXAMPLE TITLE: {meta['default_title']}\nEXAMPLE HOOK: {meta['default_hook']}\n"
            f"Do not reuse these recent titles: {recent}"
        )
        client = make_client()
        ok_nums = allowed_numbers(meta, info)
        feedback = ""
        for attempt in range(3):
            try:
                res = client.interactions.create(
                    model=GEMINI_MODEL,
                    system_instruction=system,
                    input=prompt + feedback,
                    response_format={"type": "text", "mime_type": "application/json",
                                     "schema": Text.model_json_schema()},
                    timeout=120,
                )
                t = Text.model_validate_json(res.output_text)
            except Exception as e:  # one bad answer shouldn't drop straight to the stock text
                log(f"[text] attempt {attempt + 1} failed ({type(e).__name__}: {str(e)[:200]})")
                time.sleep(3 * (attempt + 1))
                continue
            problems = []
            if not 3 <= len(t.title.split()) <= 8:
                problems.append("title must be 4-7 words")
            if question and not t.title.strip().endswith("?"):
                problems.append("title must be a question ending with '?'")
            if not 2 <= len(t.hook.split()) <= 7:
                problems.append("hook must be 3-6 words")
            if len(t.payoff.split()) > 10:
                problems.append("payoff must be at most 9 words")
            bad = (numbers_in(t.title + " " + t.hook + " " + t.payoff + " " + t.caption) - ok_nums)
            if bad:
                problems.append(f"these numbers are not in the FACTS: {sorted(bad)}")
            if len(re.findall(r"#\w+", t.caption)) != 4:
                problems.append("caption needs exactly 4 hashtags")
            if not problems:
                return {"title": t.title.strip(), "hook": t.hook.strip().upper(), "payoff": t.payoff.strip(),
                        "caption": t.caption.strip(), "source": provider()}
            feedback = (f"\n\nYour last answer:\n{t.model_dump_json()}\n\nIt had problems: " + "; ".join(problems)
                        + ". Fix them and keep the rest.")
            log(f"[text] attempt {attempt + 1} rejected: {problems}")
    except Exception as e:  # network, quota, schema
        log(f"[text] Gemini failed ({type(e).__name__}: {e}); using the scene's own text")
    return fallback


# ------------------------------------------------------------------ custom scenes (self-healing)
CUSTOM_RULES = """Write a Python module for Blender 4.5 (bpy) that defines build(params) and returns
{"frames": int, "fps": int, "numbers": [ints used in facts], "summary": "one sentence of what is shown"}.
Use ONLY these helpers: from studio_rig import setup_studio, add_camera, animate_orbit_camera, add_sphere,
add_cylinder_between, add_box, add_torus, make_glowing_curve, make_3d_surface, make_glass_material,
make_metal_material, make_glossy_material, make_emissive_material, make_emissive_glass, make_planet_material,
make_star_material, keyframe_path, fade_in, set_linear, empty, hex_color, FRAME_HOOKS.
Rules: call setup_studio(style, fps=24, duration_sec=12) first (style studio | grid_floor | deep_space); keep
under 150k vertices; no volumetrics; animate with keyframes; hero object centred near (0,0,1.8) (deep_space:
(0,0,0)), 3-5 units wide; add exactly one camera; do NOT render or add text. Return only the code."""


def validate_scene_code(code, workdir):
    """Compile, build and test-render a candidate scene in a separate process. Returns (ok, error_text)."""
    workdir.mkdir(parents=True, exist_ok=True)
    mod = workdir / "custom_scene.py"
    mod.write_text(code, encoding="utf-8")
    try:
        compile(code, str(mod), "exec")
    except SyntaxError as e:
        return False, f"SyntaxError: {e}"
    probe = workdir / "probe.py"
    probe.write_text(textwrap.dedent(f"""
        import sys, os, json
        sys.path[:0] = [{str(ROOT)!r}, {str(workdir)!r}]
        os.environ["RENDER_QUALITY"] = "preview"
        import bpy, studio_rig, custom_scene
        info = custom_scene.build({{}})
        st = studio_rig.scene_stats()
        assert bpy.context.scene.camera is not None, "no camera"
        assert st["vertices"] < 400000, f"too heavy: {{st['vertices']}} vertices"
        f = bpy.context.scene.frame_end // 2
        studio_rig.render_frames({str(workdir / 'frames')!r}, [f])
        print("PROBE_OK", json.dumps({{"info": info, "stats": st, "frame": f}}))
    """), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return False, "Test build/render took over 10 minutes: make the scene much lighter."
    if "PROBE_OK" not in r.stdout:
        tail = (r.stderr or r.stdout)[-1500:]
        return False, tail
    from PIL import Image, ImageStat
    png = sorted((workdir / "frames").glob("*.png"))[-1]
    luma = ImageStat.Stat(Image.open(png).convert("L")).mean[0]
    if luma < 6:
        return False, f"Test frame is almost black (brightness {luma:.1f}/255): light the hero object."
    return True, ""


def gemini_custom_scene(history):
    from claude_llm import make_client
    client = make_client()
    recent = [h.get("title", "") for h in history[-30:]]
    ask = ("Invent one striking, physically accurate STEM visual (space, math, physics, nature geometry) that is "
           f"not one of: {recent}. " + CUSTOM_RULES)
    feedback = ""
    for attempt in range(1, 4):
        res = client.interactions.create(model=GEMINI_MODEL, input=ask + feedback,
                                         generation_config={"thinking_level": "high"})
        code = res.output_text.strip()
        code = re.sub(r"^```(?:python)?\s*|\s*```$", "", code)
        ok, err = validate_scene_code(code, OUT / "custom_check")
        if ok:
            log(f"[custom] scene passed on attempt {attempt}")
            return code
        log(f"[custom] attempt {attempt} failed: {err.splitlines()[-1] if err else ''}")
        feedback = f"\n\nYour previous code failed with:\n{err}\nFix it and return the full module."
    return None


# ------------------------------------------------------------------ build helpers
def build_from_plan(plan):
    os.environ.setdefault("RENDER_QUALITY", plan.get("quality", "final"))
    sys.path.insert(0, str(ROOT))
    if plan.get("custom_code"):
        p = OUT / "custom_scene.py"
        p.write_text(plan["custom_code"], encoding="utf-8")
        sys.path.insert(0, str(OUT))
        import custom_scene as mod
    else:
        mod = library()[plan["scene"]]
    info = mod.build(plan.get("params", {}))
    tweak = plan.get("render", {})
    if tweak:
        import bpy
        cy = bpy.context.scene.cycles
        for k, v in tweak.items():
            setattr(cy, k, v)
    return info


def render_settings():
    """Tuned for 2-core GitHub runners: 20 samples + OpenImageDenoise looks the same as 40 at ~3/4 the time."""
    return {"samples": int(os.environ.get("SAMPLES", "20")), "adaptive_min_samples": 4,
            "adaptive_threshold": 0.06, "use_light_tree": False}


# ------------------------------------------------------------------ steps
def step_plan(forced_scene=None, seconds=None):
    OUT.mkdir(exist_ok=True)
    history = load_history()
    lib = library()
    plan = {"created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "quality": "final",
            "render": render_settings()}

    rate = float(os.environ.get("CUSTOM_SCENE_RATE", "0") or 0)
    code = None
    if not forced_scene and rate > 0 and random.random() < rate and (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        try:
            code = gemini_custom_scene(history)
        except Exception as e:
            log(f"[custom] Gemini scene failed: {e}")
    if code:
        plan.update({"scene": "custom", "params": {}, "custom_code": code,
                     "meta": {"id": "custom", "mood": "wonder_crystal", "equation": "", "facts": [],
                              "default_title": "Watch This Pattern Appear", "default_hook": "WAIT FOR IT"}})
    else:
        sid = pick_scene(lib, history, forced_scene)
        meta = lib[sid].META
        plan.update({"scene": sid, "params": pick_variant(meta, history),
                     "meta": {k: meta[k] for k in meta if k != "variants"}})
        if seconds:
            plan["params"]["duration"] = float(seconds)

    # build in a child process (bpy can only build one scene per process cleanly) and grab a preview frame
    probe = OUT / "plan_probe.py"
    PLAN.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    probe.write_text(textwrap.dedent(f"""
        import sys, json, os
        sys.path.insert(0, {str(ROOT)!r})
        os.environ["RENDER_QUALITY"] = "preview"
        import generate_manim as g, studio_rig, bpy
        plan = json.loads(open({str(PLAN)!r}).read())
        plan["quality"] = "preview"
        info = g.build_from_plan(plan)
        info["stats"] = studio_rig.scene_stats()
        names = info.get("track") or []
        if names:
            frames = list(range(1, info["frames"] + 1))
            tracks = studio_rig.track_positions(names, frames)
            open({str(OUT / 'tracks.json')!r}, "w").write(json.dumps(tracks))
        f = int(bpy.context.scene.frame_end * 0.45)
        studio_rig.render_frames({str(OUT / 'preview')!r}, [f])
        print("INFO=" + json.dumps(info))
    """), encoding="utf-8")
    r = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=1800)
    line = [ln for ln in r.stdout.splitlines() if ln.startswith("INFO=")]
    if r.returncode != 0 or not line:
        log((r.stderr or r.stdout)[-3000:])
        raise SystemExit("Scene failed to build/render a preview frame")
    info = json.loads(line[-1][5:])
    plan["info"] = info
    plan["text"] = gemini_text(plan["meta"], info, history)
    PLAN.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    log(f"[plan] {plan['scene']} {plan['params']} | {info['frames']} frames @ {info['fps']} fps | "
        f"{info['stats']['vertices']} verts")
    log(f"[plan] title: {plan['text']['title']} | hook: {plan['text']['hook']} ({plan['text']['source']})")
    return plan


def frames_for_part(total, part, parts):
    return [f for f in range(1, total + 1) if (f - 1) % parts == part]


def step_render(part, parts):
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    info = build_from_plan(plan)
    import studio_rig
    frames = frames_for_part(info["frames"], part, parts)
    log(f"[render] part {part + 1}/{parts}: {len(frames)} frames of {info['frames']}")
    t0 = time.monotonic()
    studio_rig.render_frames(str(FRAMES), frames, log=log)
    log(f"[render] part {part + 1} done in {(time.monotonic() - t0) / 60:.1f} min")


def missing_frames(total):
    return [f for f in range(1, total + 1)
            if not (FRAMES / f"{f:04d}.jpg").exists() or (FRAMES / f"{f:04d}.jpg").stat().st_size < 1000]


# ------------------------------------------------------------------ finishing
def step_finish():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    override = os.environ.get("TITLE_OVERRIDE", "").strip()
    if override:  # a re-made copy can take a fixed title (on screen, file name, caption title) without re-rendering
        plan["text"]["title"] = override
        PLAN.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    info = plan["info"]
    total, fps = info["frames"], info["fps"]
    miss = missing_frames(total)
    if miss:
        log(f"[finish] {len(miss)} frames missing; rendering them here")
        if len(miss) > total * 0.5:
            raise SystemExit("More than half the frames are missing; the render jobs failed.")
        build_from_plan(plan)
        import studio_rig
        studio_rig.render_frames(str(FRAMES), miss, log=log)
    dur = total / fps

    sys.path.insert(0, str(ROOT))
    from audio_engine import generate_soundtrack
    wav = OUT / "bgm.wav"
    accents = sorted({round(b["t0"], 2) for b in info.get("beats", [])})
    generate_soundtrack(str(wav), duration_sec=dur, mood=(plan.get("meta") or {}).get("mood", "wonder_crystal"),
                        accents=accents, cues=info.get("sound"))

    import multiprocessing as mp
    os.environ["STEM_HANDLE_OFF"] = "1"  # compose once without the handle; each copy gets its own below
    import explainer
    copies = watermark_copies()
    final = OUT / copies[0][0]
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(wav)]
    for _, handle in copies:
        png = OUT / f"handle_{abs(hash(handle))}.png"
        explainer.handle_layer(handle, str(png))
        cmd += ["-i", str(png)]
    n = len(copies)
    graph = f"[0:v]split={n}" + "".join(f"[s{i}]" for i in range(n)) + ";" + ";".join(
        f"[s{i}][{i + 2}:v]overlay=format=auto[v{i}]" for i in range(n))
    cmd += ["-filter_complex", graph]
    for i, (fname, _) in enumerate(copies):
        cmd += ["-map", f"[v{i}]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(OUT / fname)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    jobs = [(str(FRAMES / f"{f:04d}.jpg"), f - 1) for f in range(1, total + 1)]
    t0 = time.monotonic()
    with mp.Pool(max(1, os.cpu_count() or 1), initializer=explainer._init,
                 initargs=(str(PLAN), str(OUT / "tracks.json"))) as pool:
        for i, buf in enumerate(pool.imap(explainer._work, jobs, chunksize=4)):
            ff.stdin.write(buf)
            if (i + 1) % 240 == 0:
                log(f"[finish] composed {i + 1}/{total} frames ({time.monotonic() - t0:.0f}s)")
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed")
    text = plan["text"]
    cap = text["caption"]
    if os.environ.get("SERIES_NO", "").strip():  # numbered series (Caleb, Dec 22 2026)
        cap = f"Universe Question #{os.environ['SERIES_NO'].strip()}: {cap}"
    (OUT / "caption.txt").write_text(cap, encoding="utf-8")
    (OUT / "title.txt").write_text(text["title"], encoding="utf-8")
    (OUT / "copies.json").write_text(json.dumps([{"file": f, "handle": h} for f, h in copies]), encoding="utf-8")
    if os.environ.get("STEM_NO_HISTORY") != "1":
        save_history({"date": dt.date.today().isoformat(), "scene": plan["scene"], "params": plan.get("params"),
                      "title": text["title"]})
    log(f"[finish] {', '.join(f for f, _ in copies)} ({dur:.1f}s, {total} frames) - {text['title']}")


def watermark_copies():
    """(file, handle) per channel. The first is stem_episode.mp4 (TikTok), which the Discord preview uses.
    Repo variable WATERMARK_TEXT still overrides the TikTok handle; WATERMARK_YT the YouTube one."""
    tiktok = (os.environ.get("WATERMARK_TEXT") or "@visual..universe").strip()
    youtube = (os.environ.get("WATERMARK_YT") or "@visual..universe3").strip()
    return [("stem_episode.mp4", tiktok), ("stem_youtube.mp4", youtube)]


def preview_stills(times):
    """Compose the lesson overlay onto already-rendered frames at the given seconds (for checking layouts)."""
    import explainer
    explainer._init(str(PLAN), str(OUT / "tracks.json"))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    fps = plan["info"]["fps"]
    out = []
    for t in times:
        f = 1 + int(round(t * fps))
        from PIL import Image
        base = Image.open(FRAMES / f"{f:04d}.jpg").convert("RGB").resize((W, H))
        im = explainer._C.frame(base, f - 1)
        p = OUT / f"still_{t:05.1f}.jpg"
        im.save(p, quality=90)
        out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["plan", "render", "finish", "all", "stills"])
    ap.add_argument("--times", default="", help="stills: comma-separated seconds")
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--parts", type=int, default=1)
    ap.add_argument("--scene", default=os.environ.get("SCENE", "").strip() or None)
    ap.add_argument("--seconds", type=float, default=None, help="shorter test videos")
    a = ap.parse_args()
    if a.step == "plan":
        step_plan(a.scene, a.seconds)
    elif a.step == "render":
        step_render(a.part, a.parts)
    elif a.step == "finish":
        step_finish()
    elif a.step == "stills":
        ts = [float(x) for x in a.times.split(",") if x]
        info = json.loads(PLAN.read_text(encoding="utf-8"))["info"]
        build_from_plan(json.loads(PLAN.read_text(encoding="utf-8")))
        import studio_rig
        studio_rig.render_frames(str(FRAMES), [1 + int(round(t * info["fps"])) for t in ts], log=log)
        for p in preview_stills(ts):
            log(f"[stills] {p}")
    else:
        step_plan(a.scene, a.seconds)
        step_render(0, 1)
        step_finish()


if __name__ == "__main__":
    main()
