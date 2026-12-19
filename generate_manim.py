import json
import os
import random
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

CATEGORIES = [
    'Space & astrophysics CGI (general relativity spacetime gravity well grid curving under a glowing planet + orbiting moon, binary star accretion disk, Earth-Venus orbital resonance spirograph in deep space, gravitational slingshot trajectory)',
    'Photorealistic 3D mathematical sculptures over a reflective dark grid floor (glowing Lorenz strange attractor tracing in 3D space, brushed gold Mobius strip or trefoil knot with orbiting glass spheres, rotating hypercube / tesseract glass prism)',
    '3D physics & wave phenomena over a reflective dark grid floor (double-slit wave interference surface in glowing cyan glass, coupled harmonic pendulum wave of metallic & emissive spheres, magnetic dipole field lines glowing around a brushed metallic core)',
    'Visual geometry & calculus in realistic 3D CGI over a reflective dark grid floor (Riemann sum glass columns converging to a glowing 3D paraboloid, Fibonacci golden-angle phyllotaxis crystal spiral blooming outward, Fourier epicycle arm drawing a neon 3D helix)',
]


class BlenderSpec(BaseModel):
    title: str
    caption_post: str
    sound_mood: str  # deep_space, math_crystal, or physics_pulse
    code: str


def run_blender(scene_file: Path, mode: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env['RENDER_MODE'] = mode
    env['PYTHONPATH'] = str(Path.cwd())
    cmd = ['blender', '--background', '--python-exit-code', '1', '--python', str(scene_file)]
    if mode != 'FULL':
        return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
    tail = []
    last_fra = ''
    for line in proc.stdout:
        tail.append(line)
        if len(tail) > 80:
            tail.pop(0)
        if 'Fra:' in line and ('Rendering' in line or 'Finished' in line or 'Compositing' in line or 'Append frame' in line):
            tag = line.split('|')[0].strip()
            if tag != last_fra:
                last_fra = tag
                print(f'  [BLENDER] {tag}', flush=True)
    proc.wait()
    out = ''.join(tail)
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout=out, stderr=out)


def build_and_render(client: genai.Client, system_prompt: str, user_prompt: str) -> BlenderSpec:
    last_error = ''
    scene_file = Path('scene_gen.py')
    test_png = OUT_DIR / 'test_frame.png'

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

        print(f'[Attempt {attempt}/3] 1-frame sanity + speed test: {spec.title}', flush=True)
        t0 = time.monotonic()
        try:
            check = run_blender(scene_file, mode='TEST')
        except subprocess.TimeoutExpired:
            last_error = 'Single test frame timed out (>120s). Simplify geometry (under 50k vertices, no heavy volumetrics/subsurf > 2).'
            print(f'[WARN] Attempt {attempt} test frame timed out, simplifying...', flush=True)
            continue
        elapsed = time.monotonic() - t0

        if check.returncode != 0 or not test_png.exists():
            last_error = (check.stderr or check.stdout)[-1800:]
            print(f'[WARN] Attempt {attempt} crashed during test frame, auto-healing...', flush=True)
            continue

        mean_luma = ImageStat.Stat(Image.open(test_png).convert('L')).mean[0]
        print(f'[INFO] Test frame rendered in {elapsed:.1f}s (brightness {mean_luma:.1f}/255)', flush=True)
        if mean_luma < 4.5:
            last_error = (
                f'Test frame rendered nearly pitch black (mean brightness {mean_luma:.1f}/255). '
                'Center the hero 3D object at the camera target, scale 2-5 units wide, and light/emissive it clearly.'
            )
            print('[WARN] Test frame too dark/empty, auto-healing...', flush=True)
            continue
        if elapsed > 25.0:
            last_error = (
                f'Single frame took {elapsed:.1f}s (too heavy for CPU). Keep mesh counts lean (<35k verts), '
                'avoid subdivision modifiers > 2, avoid volumetric shaders, and keep curve point counts under 400.'
            )
            print(f'[WARN] Scene too heavy ({elapsed:.1f}s/frame), simplifying...', flush=True)
            continue

        print(f'[OK] Sanity & speed check passed! Starting full 160-frame Cycles 3D render: {spec.title}', flush=True)
        for old in OUT_DIR.glob('raw_3d*.mp4'):
            old.unlink()
        full = run_blender(scene_file, mode='FULL')
        if full.returncode == 0 and list(OUT_DIR.glob('raw_3d*.mp4')):
            return spec

        last_error = (full.stderr or full.stdout)[-1800:]
        print(f'[WARN] Full render failed on attempt {attempt}, auto-healing...', flush=True)

    raise RuntimeError(f'Blender render failed after 3 attempts:\n{last_error}')


def main():
    history = json.loads(HISTORY_FILE.read_text(encoding='utf-8')) if HISTORY_FILE.exists() else []
    recent = '\n'.join(f'- {h}' for h in history[-40:]) or 'None yet'
    category = random.choice(CATEGORIES)

    system_prompt = (
        'You are a senior 3D CGI technical artist writing fast, photorealistic Blender 4.0 Python scripts for vertical 9:16 STEM reels.\n'
        'You MUST import and use our pre-built studio_rig helper module (already in PYTHONPATH):\n'
        '  import bpy, math\n'
        '  from studio_rig import (\n'
        '      setup_studio, animate_orbit_camera, make_glass_material, make_metal_material,\n'
        '      make_emissive_material, make_planet_material, make_glowing_curve, make_3d_surface, render_output\n'
        '  )\n\n'
        'STRICT RULES:\n'
        '1. Start by calling setup_studio(fps=20, duration_sec=8, style="grid_floor" or "deep_space", floor_z=0.0, samples=16).\n'
        '   Use style="deep_space" ONLY for space/orbital scenes; use style="grid_floor" for math, physics, and 3D objects.\n'
        '2. Keep geometry clean and CPU-fast (under 35,000 total vertices, NO volumetric shaders, NO subsurf > 2, <= 350 points per curve) while still looking cinematic with glowing curves, metallic/glass accents, and smooth shading.\n'
        '3. Center the hero sculpture around (0, 0, 1.8) for grid_floor (or (0, 0, 0) for deep_space), ~3 to 5 units wide, leaving breathing room top & bottom.\n'
        '4. Animate smooth continuous motion across frames 1..160 (keyframed orbits, curve drawing, wave phases, rotations).\n'
        '5. Call animate_orbit_camera(target=..., radius=..., height=..., start_deg=-38, end_deg=52, lens=44, fstop=2.8).\n'
        '6. Do NOT add 3D text objects inside Blender (FFmpeg burns crisp titles on top).\n'
        '7. End the script by calling render_output("output/raw_3d.mp4").\n'
        '8. For Blender 4.0 safety: never touch deprecated Principled BSDF sockets directly and never use mesh.use_auto_smooth.\n'
        '9. Pick sound_mood: "deep_space", "math_crystal", or "physics_pulse".\n'
        '10. Keep title short & punchy (3 to 6 words) and write a crisp 1-2 sentence caption_post with 4 niche hashtags (#physics #math #3d #science).'
    )

    client = genai.Client()
    spec = build_and_render(
        client,
        system_prompt,
        f'Category: {category}\n\nDo NOT repeat these previous titles:\n{recent}',
    )

    raw_mp4 = sorted(OUT_DIR.glob('raw_3d*.mp4'), key=lambda p: p.stat().st_mtime, reverse=True)[0]
    bgm_wav = OUT_DIR / 'bgm.wav'
    final_mp4 = OUT_DIR / 'stem_episode.mp4'

    wrapped_title = '\n'.join(textwrap.wrap(spec.title, width=22))
    title_file = OUT_DIR / 'title.txt'
    title_file.write_text(wrapped_title, encoding='utf-8')

    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    font_opt = f":fontfile='{font_path}'" if Path(font_path).exists() else ''

    vf = (
        'scale=1080:1920:flags=lanczos,'
        'unsharp=5:5:0.5:5:5:0.0,'
        'fade=t=in:st=0:d=0.35,fade=t=out:st=7.5:d=0.5,'
        f"drawtext=textfile='{title_file.as_posix()}'{font_opt}:fontcolor=white@0.95:fontsize=52:"
        'line_spacing=12:x=(w-text_w)/2:y=165:shadowcolor=black@0.85:shadowx=0:shadowy=4,'
        f"drawtext=text='{WATERMARK}'{font_opt}:fontcolor=white@0.58:fontsize=30:"
        'x=(w-text_w)/2:y=h-295:shadowcolor=black@0.85:shadowx=0:shadowy=3'
    )

    if generate_soundtrack is not None:
        print(f'[AUDIO] Synthesizing ambient soundtrack ({spec.sound_mood})...', flush=True)
        generate_soundtrack(str(bgm_wav), duration_sec=8.0, mood=spec.sound_mood)
        af = 'lowpass=f=2800,aecho=0.8:0.85:90|180:0.35|0.25,afade=t=in:st=0:d=0.6,afade=t=out:st=6.8:d=1.2,volume=0.85'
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
    print(f'[OK] Rendered 3D video: {final_mp4} ({spec.title})', flush=True)


if __name__ == '__main__':
    main()
