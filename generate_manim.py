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
WATERMARK = os.environ.get("WATERMARK_TEXT") or ""
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")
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
    if not os.environ.get("GEMINI_API_KEY"):
        return fallback
    try:
        from google import genai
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
            "- payoff: 4-9 words shown near the end that explains the trick in plain words.\n"
            "- caption: 1-2 fun sentences explaining the science + exactly 4 hashtags."
        )
        prompt = (
            f"SCENE: {meta['id']}\nWHAT THE VIDEO SHOWS: {info.get('summary', '')}\n"
            f"FACTS:\n- " + "\n- ".join(meta.get("facts", [])) +
            f"\nEXAMPLE TITLE: {meta['default_title']}\nEXAMPLE HOOK: {meta['default_hook']}\n"
            f"Do not reuse these recent titles: {recent}"
        )
        client = genai.Client()
        ok_nums = allowed_numbers(meta, info)
        feedback = ""
        for attempt in range(3):
            res = client.interactions.create(
                model=GEMINI_MODEL,
                system_instruction=system,
                input=prompt + feedback,
                response_format={"type": "text", "mime_type": "application/json",
                                 "schema": Text.model_json_schema()},
            )
            t = Text.model_validate_json(res.output_text)
            problems = []
            if not 3 <= len(t.title.split()) <= 8:
                problems.append("title must be 4-7 words")
            if not 2 <= len(t.hook.split()) <= 7:
                problems.append("hook must be 3-6 words")
            if len(t.payoff.split()) > 10:
                problems.append("payoff must be at most 9 words")
            bad = (numbers_in(t.title + " " + t.hook + " " + t.payoff + " " + t.caption) - ok_nums)
            if bad:
                problems.append(f"these numbers are not in the FACTS: {sorted(bad)}")
            if t.caption.count("#") < 3:
                problems.append("caption needs 4 hashtags")
            if not problems:
                return {"title": t.title.strip(), "hook": t.hook.strip().upper(), "payoff": t.payoff.strip(),
                        "caption": t.caption.strip(), "source": "gemini"}
            feedback = "\n\nYour last answer had problems: " + "; ".join(problems) + ". Fix them."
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
    from google import genai
    client = genai.Client()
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
    if not forced_scene and rate > 0 and random.random() < rate and os.environ.get("GEMINI_API_KEY"):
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
        f = int(bpy.context.scene.frame_end * 0.45)
        studio_rig.render_frames({str(OUT / 'preview')!r}, [f])
        print("INFO=" + json.dumps(info))
    """), encoding="utf-8")
    r = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=900)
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
            if not (FRAMES / f"{f:04d}.png").exists() or (FRAMES / f"{f:04d}.png").stat().st_size < 1000]


# ------------------------------------------------------------------ finishing
FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter", str(ROOT / "assets" / "fonts")]


def font(names, size):
    from PIL import ImageFont
    for d in FONT_DIRS:
        for n in names:
            p = Path(d) / n
            if p.exists():
                return ImageFont.truetype(str(p), size)
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _fit_lines(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def make_overlays(plan, tmp):
    """Transparent 1080x1920 PNG layers: top scrim + title/hook, equation card, payoff line, watermark."""
    from PIL import Image, ImageDraw, ImageFilter
    text = plan["text"]
    tmp.mkdir(parents=True, exist_ok=True)

    # 1) top scrim + title + hook (whole video)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scrim = Image.new("L", (1, 760))
    for y in range(760):
        scrim.putpixel((0, y), int(175 * (1 - y / 760) ** 1.6))
    im.paste(Image.new("RGBA", (W, 760), (2, 4, 10, 255)), (0, 0), scrim.resize((W, 760)))
    d = ImageDraw.Draw(im)
    tfont = font(["InterDisplay-Black.otf", "Inter-Black.otf"], 78)
    lines = _fit_lines(d, text["title"], tfont, W - 140)
    if len(lines) > 2:
        tfont = font(["InterDisplay-Black.otf", "Inter-Black.otf"], 64)
        lines = _fit_lines(d, text["title"], tfont, W - 120)
    y = TOP_SAFE + 30
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for ln in lines:
        tw = d.textlength(ln, font=tfont)
        sd.text(((W - tw) / 2, y + 6), ln, font=tfont, fill=(0, 0, 0, 200))
        d.text(((W - tw) / 2, y), ln, font=tfont, fill=(255, 255, 255, 250))
        y += int(tfont.size * 1.12)
    hfont = font(["InterDisplay-Bold.otf", "Inter-Bold.otf"], 36)
    hook = text["hook"].upper()
    tw = d.textlength(hook, font=hfont)
    y += 14
    d.rounded_rectangle(((W - tw) / 2 - 26, y - 10, (W + tw) / 2 + 26, y + 52), radius=30,
                        fill=(56, 189, 248, 38), outline=(56, 189, 248, 150), width=2)
    d.text(((W - tw) / 2, y), hook, font=hfont, fill=(186, 230, 253, 255))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    title_png = tmp / "title.png"
    Image.alpha_composite(shadow, im).save(title_png)

    # 2) equation card (rendered with matplotlib mathtext, no LaTeX needed)
    eq_png = None
    eq = (plan.get("meta") or {}).get("equation")
    if eq:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        matplotlib.rcParams["mathtext.fontset"] = "stix"
        fig = plt.figure(figsize=(8, 1.6), dpi=150)
        fig.patch.set_alpha(0)
        fig.text(0.5, 0.5, eq, fontsize=44, color="white", ha="center", va="center")
        raw = tmp / "eq_raw.png"
        fig.savefig(raw, transparent=True, bbox_inches="tight", pad_inches=0.08)
        plt.close(fig)
        eqim = Image.open(raw).convert("RGBA")
        scale = min(1.0, 760 / eqim.width, 150 / eqim.height)
        eqim = eqim.resize((int(eqim.width * scale), int(eqim.height * scale)), Image.LANCZOS)
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cw, ch = eqim.width + 90, eqim.height + 60
        cx, cy = (W - cw) // 2, H - BOTTOM_SAFE - 150 - ch
        cd.rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=28, fill=(6, 10, 22, 170),
                             outline=(255, 255, 255, 60), width=2)
        card.alpha_composite(eqim, (cx + 45, cy + 30))
        eq_png = tmp / "equation.png"
        card.save(eq_png)

    # 3) payoff line (last part of the video)
    pay_png = None
    if text.get("payoff"):
        pim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pim)
        pfont = font(["InterDisplay-Bold.otf", "Inter-Bold.otf"], 50)
        plines = _fit_lines(pd, text["payoff"], pfont, W - 160)[:2]
        yy = H - BOTTOM_SAFE - 150 - len(plines) * 62
        box_w = max(pd.textlength(l, font=pfont) for l in plines) + 70
        pd.rounded_rectangle(((W - box_w) / 2, yy - 24, (W + box_w) / 2, yy + len(plines) * 62 + 14),
                             radius=30, fill=(6, 10, 22, 180))
        for ln in plines:
            tw = pd.textlength(ln, font=pfont)
            pd.text(((W - tw) / 2, yy), ln, font=pfont, fill=(255, 255, 255, 255))
            yy += 62
        pay_png = tmp / "payoff.png"
        pim.save(pay_png)

    # 4) watermark
    wm_png = None
    if WATERMARK:
        wim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wim)
        wfont = font(["Inter-SemiBold.otf", "Inter-Bold.otf"], 30)
        tw = wd.textlength(WATERMARK, font=wfont)
        wd.text(((W - tw) / 2, H - BOTTOM_SAFE - 52), WATERMARK, font=wfont, fill=(255, 255, 255, 150))
        wm_png = tmp / "watermark.png"
        wim.save(wm_png)
    return title_png, eq_png, pay_png, wm_png


def step_finish():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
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
    tmp = OUT / "overlays"
    title_png, eq_png, pay_png, wm_png = make_overlays(plan, tmp)

    sys.path.insert(0, str(ROOT))
    from audio_engine import generate_soundtrack
    wav = OUT / "bgm.wav"
    generate_soundtrack(str(wav), duration_sec=dur, mood=(plan.get("meta") or {}).get("mood", "wonder_crystal"))

    loop = bool((plan.get("meta") or {}).get("loop"))
    inputs = ["-framerate", str(fps), "-i", str(FRAMES / "%04d.png")]
    layers = [(title_png, 0.0, dur, 0.5, None)]
    if eq_png:
        layers.append((eq_png, dur * 0.22, dur * 0.62, 0.5, 0.5))
    if pay_png:
        layers.append((pay_png, dur * 0.66, dur, 0.5, None if loop else 0.4))
    if wm_png:
        layers.append((wm_png, 0.0, dur, 0.0, None))
    fc, last = [f"[0:v]scale={W}:{H}:flags=lanczos,setsar=1[base]"], "[base]"
    for i, (png, start, end, fin, fout) in enumerate(layers, start=1):
        inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{dur:.3f}", "-i", str(png)]
        chain = f"[{i}:v]format=rgba"
        if fin:
            chain += f",fade=t=in:st={start:.2f}:d={fin}:alpha=1"
        if fout:
            chain += f",fade=t=out:st={end - fout:.2f}:d={fout}:alpha=1"
        chain += f"[l{i}]"
        fc.append(chain)
        fc.append(f"{last}[l{i}]overlay=0:0:enable='between(t,{start:.2f},{end:.2f})'[v{i}]")
        last = f"[v{i}]"
    fc.append(f"{last}format=yuv420p[vout]")
    a_idx = len(layers) + 1
    inputs += ["-i", str(wav)]
    final = OUT / "stem_episode.mp4"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", f"{a_idx}:a",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)]
    subprocess.run(cmd, check=True)
    text = plan["text"]
    (OUT / "caption.txt").write_text(f"{text['caption']}", encoding="utf-8")
    (OUT / "title.txt").write_text(text["title"], encoding="utf-8")
    save_history({"date": dt.date.today().isoformat(), "scene": plan["scene"], "params": plan.get("params"),
                  "title": text["title"]})
    log(f"[finish] {final} ({dur:.1f}s, {total} frames) — {text['title']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["plan", "render", "finish", "all"])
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
    else:
        step_plan(a.scene, a.seconds)
        step_render(0, 1)
        step_finish()


if __name__ == "__main__":
    main()
