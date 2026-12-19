import json
import os
import random
import subprocess
import textwrap
from pathlib import Path
from PIL import Image, ImageStat
from google import genai
from pydantic import BaseModel
from audio_engine import generate_soundtrack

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
    return subprocess.run(
        ['blender', '--background', '--python-exit-code', '1', '--python', str(scene_file)],
        capture_output=True,
        text=True,
        env=env,
    )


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

        print(f'[Attempt {attempt}/3] Fast sanity-check render: {spec.title}')
        check = run_blender(scene_file, mode='TEST')
        if check.returncode != 0 or not test_png.exists():
            last_error = (check.stderr or check.stdout)[-1800:]
            print(f'[WARN] Attempt {attempt} crashed during test frame, auto-healing...')
            continue

        mean_luma = ImageStat.Stat(Image.open(test_png).convert('L')).mean[0]
        print(f'[INFO] Test frame mean brightness: {mean_luma:.1f}')
        if mean_luma < 4.5:
            last_error = (
                f'Test frame rendered nearly pitch black (mean brightness {mean_luma:.1f}/255). '
                'Make sure the hero 3D object is centered at the camera target, properly scaled (2-5 units wide), '
                'brightly lit or emissive, and clearly visible inside the vertical frame.'
            )
            print('[WARN] Test frame too dark/empty, auto-healing...')
            continue

        print(f'[OK] Sanity check passed! Starting full Cycles 3D render: {spec.title}')
        for old in OUT_DIR.glob('raw_3d*.mp4'):
            old.unlink()
        full = run_blender(scene_file, mode='FULL')
        if full.returncode == 0 and list(OUT_DIR.glob('raw_3d*.mp4')):
            return spec

        last_error = (full.stderr or full.stdout)[-1800:]
        print(f'[WARN] Full render failed on attempt {attempt}, auto-healing...')

    raise RuntimeError(f'Blender render failed after 3 attempts:\n{last_error}')


def main():
    history = json.loads(HISTORY_FILE.read_text(encoding='utf-8')) if HISTORY_FILE.exists() else []
    recent = '\n'.join(f'- {h}' for h in history[-40:]) or 'None yet'
    category = random.choice(CATEGORIES)

    system_prompt = (
        'You are a senior 3D CGI technical artist writing Blender 4.0 Python scripts for viral vertical 9:16 STEM reels.\n'
        'You MUST import and use our pre-built studio_rig helper module (already in PYTHONPATH) so lighting, bloom, materials, and rendering look photorealistic:\n'
        '  import bpy, math\n'
        '  from studio_rig import (\n'
        '      setup_studio, animate_orbit_camera, make_glass_material, make_metal_material,\n'
        '      make_emissive_material, make_planet_material, make_glowing_curve, make_3d_surface, render_output\n'
        '  )\n\n'
        'STRICT RULES:\n'
        '1. Start by calling setup_studio(fps=24, duration_sec=14, style="grid_floor" or "deep_space", floor_z=0.0, samples=28).\n'
        '   Use style="deep_space" ONLY for space/orbital scenes; use style="grid_floor" for math, physics, and 3D objects.\n'
        '2. Build visually rich, high-detail hero geometry (smooth shaded meshes, nested metallic/glass rings, glowing 3D curves with animate_draw=True, animated particle/sphere waves, or deformed gravity grids). NEVER make a single boring primitive.\n'
        '3. Keep the hero sculpture centered around (0, 0, 1.8) for grid_floor (or (0, 0, 0) for deep_space), ~3 to 5 units wide, so it fills the center of the vertical 9:16 frame with generous breathing room above (for top title) and below (for bottom watermark).\n'
        '4. Animate smooth continuous motion across frames 1..336 (e.g. keyframed orbits, curve drawing, wave phases, rotations, or morphing).\n'
        '5. Call animate_orbit_camera(target=..., radius=..., height=..., start_deg=-40, end_deg=55, lens=44, fstop=2.8) so the camera glides cinematically.\n'
        '6. Do NOT add 3D text objects inside Blender (FFmpeg burns a crisp title cleanly on top).\n'
        '7. End the script by calling render_output("output/raw_3d.mp4").\n'
        '8. For Blender 4.0 safety: never touch deprecated Principled BSDF sockets directly (use the studio_rig material builders), and never use mesh.use_auto_smooth.\n'
        '9. Pick sound_mood matching the visual: "deep_space" for space/gravity/orbits, "math_crystal" for geometry/fractals/calculus, or "physics_pulse" for waves/pendulums/magnetism.\n'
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

    print(f'[AUDIO] Synthesizing ambient soundtrack ({spec.sound_mood})...')
    generate_soundtrack(str(bgm_wav), duration_sec=14.0, mood=spec.sound_mood)

    wrapped_title = '\n'.join(textwrap.wrap(spec.title, width=22))
    title_file = OUT_DIR / 'title.txt'
    title_file.write_text(wrapped_title, encoding='utf-8')

    font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    font_opt = f":fontfile='{font_path}'" if Path(font_path).exists() else ''

    vf = (
        'scale=1080:1920:flags=lanczos,'
        'unsharp=5:5:0.45:5:5:0.0,'
        'fade=t=in:st=0:d=0.4,fade=t=out:st=13.5:d=0.5,'
        f"drawtext=textfile='{title_file.as_posix()}'{font_opt}:fontcolor=white@0.95:fontsize=52:"
        'line_spacing=12:x=(w-text_w)/2:y=165:shadowcolor=black@0.85:shadowx=0:shadowy=4,'
        f"drawtext=text='{WATERMARK}'{font_opt}:fontcolor=white@0.58:fontsize=30:"
        'x=(w-text_w)/2:y=h-295:shadowcolor=black@0.85:shadowx=0:shadowy=3'
    )
    af = 'lowpass=f=2800,aecho=0.8:0.85:90|180:0.35|0.25,afade=t=in:st=0:d=0.8,afade=t=out:st=12.6:d=1.4,volume=0.85'

    subprocess.run(
        [
            'ffmpeg', '-y',
            '-i', str(raw_mp4),
            '-i', str(bgm_wav),
            '-vf', vf,
            '-af', af,
            '-map', '0:v:0', '-map', '1:a:0',
            '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-ar', '44100',
            '-shortest', '-movflags', '+faststart',
            str(final_mp4),
        ],
        check=True,
    )

    (OUT_DIR / 'caption.txt').write_text(f'**{spec.title}**\n{spec.caption_post}', encoding='utf-8')
    history.append(spec.title)
    HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding='utf-8')
    print(f'[OK] Rendered 3D video + ambient audio: {final_mp4} ({spec.title})')


if __name__ == '__main__':
    main()
