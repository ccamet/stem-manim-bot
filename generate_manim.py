import json
import os
import random
import shutil
import subprocess
import textwrap
import time
from pathlib import Path
from PIL import Image, ImageStat
from google import genai
from pydantic import BaseModel

try:
    from audio_engine import generate_soundtrack
except Exception:
    generate_soundtrack = None

OUT_DIR = Path('output')
OUT_DIR.mkdir(exist_ok=True)
HISTORY_FILE = Path('history.json')
WATERMARK = os.environ.get('WATERMARK_TEXT') or '@orbitgrid'

# Accessible, all-ages curiosity pillars (fascinating to kids, teens, AND adults - zero dry textbook jargon)
CATEGORIES = [
    'Mind-blowing space & gravity visuals anyone can grasp instantly (how planets bend spacetime like a glowing trampoline, why Saturn rings are paper-thin, hidden dance patterns between Earth and Venus, twin stars pulling each other)',
    'Counterintuitive everyday physics paradoxes (why the fastest slide between two points is a curve not a straight line, how one tiny domino knocks down a skyscraper, why spinning tops refuse to fall over, waves passing right through each other)',
    'Nature & geometry secrets hidden in plain sight (why bees always build hexagons, the golden spiral hidden in sunflowers & galaxies, the twisted loop that only has ONE side, how a row of simple swinging balls creates crazy snake waves)',
    'Mesmerizing 3D optical & dimension illusions (the 3D shadow cast by a spinning 4D cube, how white light splits into a glowing 3D rainbow inside a glass prism, why gears with odd teeth lock up, how sound vibrations arrange glowing particles into geometric art)',
]

# 20 high-curiosity, all-ages seed concepts with built-in visual lure blueprints
ALL_AGES_SEEDS = [
    (
        'The Fastest Slide Isn\'t Straight',
        'WATCH WHICH GLOWING BALL WINS',
        'physics',
        'hypnotic_pendulum',
        'Three sleek metallic tracks side-by-side (straight ramp, deep dip curve, smooth brachistochrone curve) over the reflective grid floor. Three glowing neon spheres release at frame 1 and race down; the curved track wins decisively before the straight ramp!',
    ),
    (
        'How Gravity Actually Bends Space',
        'WATCH THE GRID SINK UNDER MASS',
        'deep_space',
        'deep_space',
        'A luminous cyan 3D coordinate grid sheet suspended in deep space, deeply warped into a funnel under a glowing textured planet while a metallic moon orbits smoothly along the curved funnel leaving a glowing trail.',
    ),
    (
        'The Hidden Dance of Earth & Venus',
        'WAIT FOR THE 5-PETAL FLOWER',
        'deep_space',
        'deep_space',
        'Two glowing planets (blue Earth, golden Venus) orbiting a blazing Sun in deep space; neon energy chords connect their positions across frames, revealing a breathtaking 5-petal rose mandala hovering in space.',
    ),
    (
        'Why Pendulums Turn Into a Snake',
        'DON\'T BLINK AT SECOND 4',
        'grid_floor',
        'hypnotic_pendulum',
        'A sleek brushed-gold overhead arch over the obsidian grid floor with 14 glowing glass/neon spheres hanging on slightly increasing cable lengths, swinging in unison at frame 1 before morphing into mesmerizing traveling waves and double-helix crossovers.',
    ),
    (
        'One Domino Can Topple a Skyscraper',
        'EACH PIECE IS 1.5X BIGGER',
        'grid_floor',
        'epic_tension',
        'A curved row of sleek obsidian-and-cyan glowing domino slabs starting tiny and growing exponentially larger into a massive monolith; animated tipping chain reaction from frame 1 building to the giant final slab crashing down.',
    ),
    (
        'The 3D Shadow of a 4D Cube',
        'YOUR BRAIN CAN\'T UNSEE THIS',
        'grid_floor',
        'satisfying_zen',
        'A glowing crystal-and-chrome tesseract (nested inner and outer cubes linked at all 8 corners by neon cyan struts) continuously turning inside-out in 4D rotation above the reflective grid floor.',
    ),
    (
        'How Light Splits Into a Rainbow',
        'WATCH WHITE LIGHT BREAK APART',
        'grid_floor',
        'wonder_crystal',
        'A sharp crystal triangular glass prism hovering over the dark reflective floor; a blazing white laser beam hits one face on frame 1 and refracts out the other side into 7 vibrant glowing rainbow beams fanning across the glossy floor.',
    ),
    (
        'The Shape With Only One Side',
        'FOLLOW THE GLOWING SPHERE',
        'grid_floor',
        'satisfying_zen',
        'A wide brushed-gold Mobius strip sculpture floating over the reflective floor while a bright cyan glowing orb glides continuously along its surface, proving it covers both sides without ever crossing an edge.',
    ),
    (
        'Why Spinning Tops Defy Gravity',
        'IT REFUSES TO FALL OVER',
        'grid_floor',
        'hypnotic_pendulum',
        'A precision chrome-and-gold gyroscope/top tilted at a dramatic 35-degree angle spinning rapidly on a pinpoint over the glossy floor, precessing smoothly in a circle with glowing cyan rotational rings visualizing angular momentum.',
    ),
    (
        'Why Bees Only Build Hexagons',
        'THE STRONGEST SHAPE IN NATURE',
        'grid_floor',
        'wonder_crystal',
        'A floating 3D honeycomb cluster of glowing amber-gold hexagonal crystal cells rising and locking seamlessly together with zero wasted gaps over the dark reflective floor as light ripples across the cells.',
    ),
    (
        'When Two Waves Collide',
        'WATCH THEM PASS RIGHT THROUGH',
        'grid_floor',
        'hypnotic_pendulum',
        'A shimmering translucent cyan glass wave surface over the obsidian grid where two circular ripples expand from glowing twin orbs, colliding into sharp bright interference peaks in the center.',
    ),
    (
        'The Secret Spiral Inside Sunflowers',
        'NATURE\'S 137.5 DEGREE CHEAT CODE',
        'grid_floor',
        'wonder_crystal',
        'A blooming 3D golden-angle crystal spiral made of 90 glowing emerald and gold spheres arranged tightly from the center outward, gently pulsing and rotating so the twin interlocking spirals jump right out.',
    ),
    (
        'What Happens When Two Stars Collide',
        'WATCH THE ORBIT SPIRAL IN',
        'deep_space',
        'epic_tension',
        'Two brilliant stars (electric blue and fiery orange) locked in a tight binary spiral in deep space, pulling glowing plasma ribbons off each other and orbiting faster as they spiral closer together.',
    ),
    (
        'Why This Curve Never Repeats',
        'CHAOS LOCKED INTO A BUTTERFLY',
        'grid_floor',
        'wonder_crystal',
        'A luminous butterfly-shaped 3D chaos loop already 30% formed at frame 1 with two bright neon orbs (cyan and magenta) racing along twin glowing ribbon paths that weave around each other without ever overlapping.',
    ),
    (
        'The Invisible Shield Around Earth',
        'HOW MAGNETS BLOCK SOLAR STORMS',
        'deep_space',
        'deep_space',
        'A glowing blue Earth spinning in deep space surrounded by symmetrical arching neon-cyan magnetic field rings deflecting a stream of bright golden solar-wind particles flowing past.',
    ),
    (
        'Why Saturn\'s Rings Are Paper Thin',
        'MILLIONS OF ICY ROCKS IN ONE PLANE',
        'deep_space',
        'deep_space',
        'A photorealistic golden ringed planet in deep space as the camera glides from a wide tilted view down to an ultra-thin edge-on angle, showing glowing icy ring bands shimmering as they orbit.',
    ),
    (
        'Why Some Gears Can Never Turn',
        'SPOT THE LOCKED WHEEL',
        'grid_floor',
        'hypnotic_pendulum',
        'Three sleek metallic-gold and neon-rimmed interlocking 3D gears arranged in a glowing triangle over the dark floor: two spin smoothly before a third drops in to form an impossible 3-gear lock, then lifts to release motion.',
    ),
    (
        'How Sound Draws Geometry',
        'WATCH VIBRATIONS SHAPE PATTERNS',
        'grid_floor',
        'wonder_crystal',
        'A dark obsidian square vibration plate glowing with crisp neon geometric nodal rings as dozens of tiny golden spheres glide across the surface and lock into a symmetrical star pattern.',
    ),
    (
        'The Spinning Ring Optical Illusion',
        'WHICH WAY IS IT TURNING?',
        'grid_floor',
        'satisfying_zen',
        'Three nested gleaming chrome-and-cyan rings rotating smoothly at offset angles inside one another over the glossy grid floor, creating a hypnotic depth-reversing kinetic sculpture.',
    ),
    (
        'Why Planets Orbit in Ovals',
        'WATCH IT SPEED UP NEAR THE SUN',
        'deep_space',
        'deep_space',
        'A blazing golden star positioned off-center inside a glowing cyan elliptical orbit track; a sleek blue planet whips rapidly past the close side (brightening its trail) and slows gracefully on the far arc.',
    ),
]


class BlenderSpec(BaseModel):
    title: str          # Plain-English, all-ages curiosity hook (4-7 words, NO dry textbook jargon!)
    hook_subtext: str   # Short 3-6 word ALL-CAPS visual lure cue (e.g. "WATCH WHICH BALL WINS")
    caption_post: str   # 1-2 fun, plain-English sentences explaining the cool why + 4 hashtags
    sound_mood: str     # deep_space, hypnotic_pendulum, wonder_crystal, epic_tension, or satisfying_zen
    code: str


def pick_topic_prompt(history: list[str]) -> str:
    hist_blob = ' || '.join(h.lower() for h in history)
    unused = [s for s in ALL_AGES_SEEDS if s[0].lower()[:22] not in hist_blob]

    if unused and random.random() < 0.60:
        title, lure, env_hint, mood, visual = random.choice(unused)
        style_str = 'deep_space' if env_hint == 'deep_space' else 'grid_floor'
        return (
            f'BUILD THIS EXACT ALL-AGES CONCEPT:\n'
            f'- Title: "{title}"\n'
            f'- Hook Subtext: "{lure}"\n'
            f'- Studio style: "{style_str}"\n'
            f'- Sound mood: "{mood}"\n'
            f'- Visual Blueprint (make it stunning and recognizable from Frame 1!): {visual}'
        )

    cat = random.choice(CATEGORIES)
    samples = '\n'.join(f'- "{s[0]}" ({s[1]})' for s in random.sample(ALL_AGES_SEEDS, k=3))
    return (
        f'Category: {cat}\n\n'
        f'Invent a BRAND-NEW concept with the exact same all-ages curiosity appeal (exciting for middle schoolers, high schoolers, and adults alike—zero boring textbook jargon):\n'
        f'{samples}'
    )


def run_blender(scene_file: Path, mode: str, engine: str = 'EEVEE') -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env['RENDER_MODE'] = mode
    env['RENDER_ENGINE'] = engine
    env['PYTHONPATH'] = str(Path.cwd())

    cmd = ['blender', '--background', '--python-exit-code', '1', '--python', str(scene_file)]
    if engine == 'EEVEE' and shutil.which('xvfb-run'):
        env['LIBGL_ALWAYS_SOFTWARE'] = '1'
        env['GALLIUM_DRIVER'] = 'llvmpipe'
        env['MESA_GL_VERSION_OVERRIDE'] = '4.5'
        cmd = ['xvfb-run', '-a', '-s', '-screen 0 1280x1024x24'] + cmd

    if mode != 'FULL':
        return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)

    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    tail = []
    last_fra = -1
    for line in proc.stdout:
        tail.append(line)
        if len(tail) > 80:
            tail.pop(0)
        if 'Fra:' in line:
            try:
                fra_num = int(line.split('Fra:')[1].split()[0])
            except Exception:
                fra_num = -1
            if fra_num > last_fra and (fra_num == 1 or fra_num % 10 == 0):
                last_fra = fra_num
                elapsed = int(time.monotonic() - t0)
                print(f'  [{engine}] Fra:{fra_num} ({elapsed // 60}m {elapsed % 60:02d}s)', flush=True)
    proc.wait()
    out = ''.join(tail)
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout=out, stderr=out)


def _probe_duration(mp4_path: Path, default_sec: float = 10.0) -> float:
    try:
        res = subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(mp4_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        val = float((res.stdout or '').strip())
        if 2.0 <= val <= 30.0:
            return val
    except Exception:
        pass
    return default_sec


def build_and_render(client: genai.Client, system_prompt: str, user_prompt: str) -> BlenderSpec:
    last_error = ''
    scene_file = Path('scene_gen.py')
    test_png = OUT_DIR / 'test_frame.png'
    active_engine = 'EEVEE'

    for attempt in range(1, 4):
        prompt = user_prompt
        if last_error:
            prompt += (
                f'\n\nYour previous Blender script failed validation with:\n{last_error}\n'
                'Fix the bug cleanly and return the full working Python script.'
            )

        res = client.interactions.create(
            model='gemini-4-hydrogen',
            system_instruction=system_prompt,
            input=prompt,
            generation_config={'thinking_level': 'high'},
            response_format={
                'type': 'text',
                'mime_type': 'application/json',
                'schema': BlenderSpec.model_json_schema(),
            },
        )
        spec = BlenderSpec.model_validate_json(res.output_text)
        scene_file.write_text(spec.code, encoding='utf-8')
        if test_png.exists():
            test_png.unlink()

        print(f'[Attempt {attempt}/3] 1-frame sanity + speed test ({active_engine}): {spec.title}', flush=True)
        t0 = time.monotonic()
        try:
            check = run_blender(scene_file, mode='TEST', engine=active_engine)
        except subprocess.TimeoutExpired:
            last_error = 'Single test frame timed out (>90s). Simplify geometry (<30k vertices, no volumetrics).'
            print(f'[WARN] Attempt {attempt} test frame timed out, simplifying...', flush=True)
            continue
        elapsed = time.monotonic() - t0

        # If headless EEVEE GL fails at OS level, immediately retry same script with fast Cycles fallback
        if (check.returncode != 0 or not test_png.exists()) and active_engine == 'EEVEE':
            err_blob = (check.stderr or check.stdout or '').lower()
            if any(k in err_blob for k in ('display', 'opengl', 'egl', 'glx', 'gpu', 'segmentation', 'core dumped', 'xvfb')):
                print('[WARN] Headless EEVEE OpenGL unavailable on runner; switching to ultra-fast Cycles fallback...', flush=True)
                active_engine = 'CYCLES'
                t0 = time.monotonic()
                check = run_blender(scene_file, mode='TEST', engine='CYCLES')
                elapsed = time.monotonic() - t0

        if check.returncode != 0 or not test_png.exists():
            last_error = (check.stderr or check.stdout)[-1800:]
            print(f'[WARN] Attempt {attempt} crashed during test frame, auto-healing...', flush=True)
            continue

        mean_luma = ImageStat.Stat(Image.open(test_png).convert('L')).mean[0]
        warm_sec = elapsed
        for ln in (check.stdout or '').splitlines():
            if 'WARM_FRAME_SEC=' in ln:
                try:
                    warm_sec = float(ln.split('WARM_FRAME_SEC=')[1].strip())
                except Exception:
                    pass
        print(f'[INFO] Test ({active_engine}): total {elapsed:.1f}s | warm frame {warm_sec:.2f}s | brightness {mean_luma:.1f}/255', flush=True)
        if mean_luma < 5.0:
            last_error = (
                f'Test frame rendered too dark (mean brightness {mean_luma:.1f}/255). '
                'Center the hero 3D object at the camera target, scale 3-5 units wide, and use bright emissive/metallic highlights.'
            )
            print('[WARN] Test frame too dark/empty, auto-healing...', flush=True)
            continue

        max_warm_sec = 6.5
        if warm_sec > max_warm_sec:
            last_error = (
                f'Warm frame took {warm_sec:.1f}s (budget <= {max_warm_sec:.1f}s). Keep total vertices under 20k, '
                'avoid subdivision modifiers > 1, avoid volumetric shaders, and keep curve point counts <= 250.'
            )
            print(f'[WARN] Scene too heavy ({warm_sec:.1f}s/warm frame), simplifying...', flush=True)
            continue

        print(f'[OK] Sanity & speed check passed! Starting full {active_engine} 3D render: {spec.title}', flush=True)
        for old in OUT_DIR.glob('raw_3d*.mp4'):
            old.unlink()
        full = run_blender(scene_file, mode='FULL', engine=active_engine)
        if full.returncode == 0 and list(OUT_DIR.glob('raw_3d*.mp4')):
            return spec

        last_error = (full.stderr or full.stdout)[-1800:]
        print(f'[WARN] Full render failed on attempt {attempt}, auto-healing...', flush=True)

    raise RuntimeError(f'Blender render failed after 3 attempts:\n{last_error}')


def main():
    history = json.loads(HISTORY_FILE.read_text(encoding='utf-8')) if HISTORY_FILE.exists() else []
    recent = '\n'.join(f'- {h}' for h in history[-40:]) or 'None yet'
    topic_prompt = pick_topic_prompt(history)

    system_prompt = (
        'You are a senior 3D CGI technical artist creating viral, ALL-AGES vertical 9:16 STEM reels in Blender 4.0.\n'
        'AUDIENCE & HOOK PHILOSOPHY (CRITICAL):\n'
        '- Appeals to EVERY age (curious 11-year-olds, high schoolers, AND adults)—never dry/intimidating college jargon, never childish basic arithmetic.\n'
        '- Title MUST be plain-English curiosity bait (4 to 7 words, e.g. "The Fastest Slide Isn\'t Straight", "Why Bees Only Build Hexagons").\n'
        '- hook_subtext MUST be a punchy 3 to 6 word ALL-CAPS viewer lure (e.g. "WATCH WHICH BALL WINS", "WAIT FOR THE PATTERN").\n'
        '- FRAME-1 LURE RULE: Frame 1 MUST already look dramatic, bright, and visually captivating—NEVER start on an empty dark floor! '
        'The hero 3D sculpture/rig must be fully visible and already glowing/moving at frame 1 (if using a drawn curve, start bevel_factor_end >= 0.25 or pair it with a bold glowing hero rig).\n\n'
        'TECHNICAL BLENDER RULES:\n'
        'Import and use our pre-built studio_rig helper module (already in PYTHONPATH):\n'
        '  import bpy, math\n'
        '  from studio_rig import (\n'
        '      setup_studio, animate_orbit_camera, make_glass_material, make_metal_material,\n'
        '      make_emissive_material, make_planet_material, make_glowing_curve, make_3d_surface, render_output\n'
        '  )\n'
        '1. Start with setup_studio(fps=20, duration_sec=8, style="grid_floor" or "deep_space", floor_z=0.0, samples=8).\n'
        '2. Keep geometry clean and CPU-fast (<35,000 total vertices, NO volumetric shaders, NO subsurf > 2, <= 350 points per curve) with striking color contrast (cyan, gold, magenta, glass, brushed metal).\n'
        '3. Center the hero sculpture around (0, 0, 1.8) for grid_floor (or (0, 0, 0) for deep_space), ~3 to 5 units wide, leaving clean space top & bottom.\n'
        '4. Animate smooth continuous motion across frames 1..160 so the visual payoff peaks around frames 95..145.\n'
        '5. Call animate_orbit_camera(target=..., radius=..., height=..., start_deg=-35, end_deg=48, lens=44, fstop=2.8).\n'
        '6. Do NOT add 3D text objects inside Blender (FFmpeg burns crisp titles on top).\n'
        '7. End the script by calling render_output("output/raw_3d.mp4").\n'
        '8. For Blender 4.0 safety: never touch deprecated Principled BSDF sockets directly and never use mesh.use_auto_smooth.\n'
        '9. Choose the best-fitting sound_mood from: "deep_space", "hypnotic_pendulum", "wonder_crystal", "epic_tension", or "satisfying_zen".\n'
        '10. Write a fun, accessible 1-2 sentence caption_post explaining the cool science in plain English + 4 hashtags (#science #physics #3d #satisfying).'
    )

    client = genai.Client()
    spec = build_and_render(
        client,
        system_prompt,
        f'{topic_prompt}\n\nDo NOT repeat these previous titles:\n{recent}',
    )

    raw_mp4 = sorted(OUT_DIR.glob('raw_3d*.mp4'), key=lambda p: p.stat().st_mtime, reverse=True)[0]
    actual_dur = _probe_duration(raw_mp4, default_sec=10.0)
    fade_v = max(1.0, round(actual_dur - 0.45, 2))
    fade_a = max(1.0, round(actual_dur - 1.10, 2))
    bgm_wav = OUT_DIR / 'bgm.wav'
    final_mp4 = OUT_DIR / 'stem_episode.mp4'

    title_lines = textwrap.wrap(spec.title.strip(), width=21)
    title_file = OUT_DIR / 'title.txt'
    title_file.write_text('\n'.join(title_lines), encoding='utf-8')

    lure_text = (spec.hook_subtext or 'WAIT FOR THE PATTERN').strip().upper()
    lure_file = OUT_DIR / 'lure.txt'
    lure_file.write_text(lure_text, encoding='utf-8')
    lure_y = 152 + len(title_lines) * 66 + 18

    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    font_opt = f":fontfile='{font_path}'" if Path(font_path).exists() else ''

    vf = (
        'scale=1080:1920:flags=lanczos,'
        'unsharp=5:5:0.5:5:5:0.0,'
        f'fade=t=in:st=0:d=0.25,fade=t=out:st={fade_v}:d=0.45,'
        f"drawtext=textfile='{title_file.as_posix()}'{font_opt}:fontcolor=white@0.97:fontsize=54:"
        'line_spacing=12:x=(w-text_w)/2:y=152:shadowcolor=black@0.90:shadowx=0:shadowy=5,'
        f"drawtext=textfile='{lure_file.as_posix()}'{font_opt}:fontcolor=0x38BDF8@0.96:fontsize=28:"
        f'x=(w-text_w)/2:y={lure_y}:shadowcolor=black@0.90:shadowx=0:shadowy=3,'
        f"drawtext=text='{WATERMARK}'{font_opt}:fontcolor=white@0.60:fontsize=30:"
        'x=(w-text_w)/2:y=h-295:shadowcolor=black@0.85:shadowx=0:shadowy=3'
    )

    if generate_soundtrack is not None:
        print(f'[AUDIO] Synthesizing fitted soundtrack ({spec.sound_mood})...', flush=True)
        generate_soundtrack(str(bgm_wav), duration_sec=actual_dur, mood=spec.sound_mood)
        af = f'lowpass=f=3200,aecho=0.8:0.85:85|170:0.32|0.22,afade=t=in:st=0:d=0.45,afade=t=out:st={fade_a}:d=1.1,volume=0.88'
        cmd = [
            'ffmpeg', '-y', '-i', str(raw_mp4), '-i', str(bgm_wav),
            '-vf', vf, '-af', af,
            '-map', '0:v:0', '-map', '1:a:0',
            '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-ar', '44100',
            '-shortest', '-movflags', '+faststart', str(final_mp4),
        ]
    else:
        cmd = [
            'ffmpeg', '-y', '-i', str(raw_mp4), '-vf', vf,
            '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-pix_fmt', 'yuv420p',
            '-movflags', '+faststart', str(final_mp4),
        ]

    subprocess.run(cmd, check=True)

    (OUT_DIR / 'caption.txt').write_text(f'**{spec.title}**\n{spec.caption_post}', encoding='utf-8')
    history.append(spec.title)
    HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding='utf-8')
    print(f'[OK] Rendered all-ages 3D STEM video: {final_mp4} ({spec.title} | {spec.sound_mood})', flush=True)


if __name__ == '__main__':
    main()
