import json
import os
import random
import subprocess
from pathlib import Path
from google import genai
from pydantic import BaseModel

OUT_DIR = Path("output")
OUT_DIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("history.json")
WATERMARK = os.environ.get("WATERMARK_TEXT") or "@altboxscore"

CATEGORIES = [
    "Hypnotic 2D polar/parametric curve morphing (rose curves, Lissajous figures, epicycles, spirographs) on a black background with a subtle grey coordinate grid",
    "3D mathematical surface or curve (torus knot, Lorenz attractor, hyperbolic paraboloid, 3D helix wave) rotating smoothly over a dark grey 3D grid floor",
    "Visual geometry proof or optical math demonstration (Pythagorean area shift, circle-to-rectangle pi area, Fibonacci golden spiral, Fourier circle drawing) on a black grid background",
    "Space and orbital mechanics visualization (planetary resonance spirograph like Earth-Venus pentagram, gravitational slingshot, elliptical Kepler orbits) on a pure black background",
]


class ManimSpec(BaseModel):
    title: str
    caption_post: str
    scene_class: str
    code: str


def build_video(client: genai.Client, system_prompt: str, user_prompt: str) -> ManimSpec:
    last_error = ""
    for attempt in range(1, 4):
        prompt = user_prompt
        if last_error:
            prompt += (
                f"\n\nYour previous script failed to render with this error:\n{last_error}\n"
                "Fix the code cleanly and return the full working script."
            )

        res = client.interactions.create(
            model="gemini-4-hydrogen",
            system_instruction=system_prompt,
            input=prompt,
            generation_config={"thinking_level": "low"},
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": ManimSpec.model_json_schema(),
            },
        )
        spec = ManimSpec.model_validate_json(res.output_text)
        scene_file = Path("scene_gen.py")
        scene_file.write_text(spec.code, encoding="utf-8")

        print(f"[Attempt {attempt}/3] Rendering {spec.scene_class}: {spec.title}")
        proc = subprocess.run(
            ["manim", "-r", "1080,1920", "--fps", "30", "--disable_caching", str(scene_file), spec.scene_class],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return spec

        last_error = (proc.stderr or proc.stdout)[-1800:]
        print(f"[WARN] Attempt {attempt} failed, auto-healing...")

    raise RuntimeError(f"Manim failed after 3 attempts:\n{last_error}")


def main():
    history = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.exists() else []
    recent = "\n".join(f"- {h}" for h in history[-40:]) or "None yet"
    category = random.choice(CATEGORIES)

    system_prompt = (
        "You write self-contained, visually stunning Manim Community Edition (from manim import *) Python scripts for vertical 9:16 TikTok/Shorts.\n"
        "STRICT TECHNICAL RULES (MUST FOLLOW SO RENDER NEVER CRASHES):\n"
        "- Start the script with:\n"
        "  from manim import *\n"
        "  import numpy as np\n"
        "  config.frame_width = 9\n"
        "  config.frame_height = 16\n"
        "  config.background_color = '#000000'\n"
        "- NEVER use Tex(), MathTex(), or Title() because LaTeX is not installed. Use ONLY Text(..., font_size=..., color=...) with clean Unicode math symbols (π, θ, ², ³, ∞, →).\n"
        "- For 2D graphs/geometry: use Scene, a dark grey NumberPlane (background_line_style={'stroke_color': '#2A2A2A', 'stroke_width': 2}), vibrant glowing colors (#00F5D4, #F72585, #FEE440, #4CC9F0), and keep all elements safely inside x=[-3.8, 3.8], y=[-5.5, 5.5] so nothing clips off the vertical screen.\n"
        "- For 3D visuals: use ThreeDScene with set_camera_orientation(phi=65*DEGREES, theta=-45*DEGREES), a dark grey ThreeDAxes or grid floor, begin_ambient_camera_rotation(rate=0.35), and use self.add_fixed_in_frame_mobjects(...) for any top Text title.\n"
        "- Put a short, crisp white top Text title near y=6.2 (font_size=36) and keep the bottom area (y < -4.5) clear for watermark.\n"
        "- Make animations smooth, hypnotic, and ~20 to 28 seconds long."
    )

    client = genai.Client()
    spec = build_video(
        client,
        system_prompt,
        f"Category: {category}\n\nDo NOT repeat these previous titles:\n{recent}",
    )

    mp4s = sorted(Path("media/videos").rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    raw_mp4 = mp4s[0]
    final_mp4 = OUT_DIR / "stem_episode.mp4"

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font_opt = f":fontfile='{font_path}'" if Path(font_path).exists() else ""
    vf = (
        f"drawtext=text='{WATERMARK}'{font_opt}:fontcolor=white@0.58:fontsize=30:"
        "x=(w-text_w)/2:y=h-295:shadowcolor=black@0.85:shadowx=0:shadowy=3"
    )
    subprocess.run(["ffmpeg", "-y", "-i", str(raw_mp4), "-vf", vf, "-c:a", "copy", str(final_mp4)], check=True)

    (OUT_DIR / "caption.txt").write_text(f"**{spec.title}**\n{spec.caption_post}", encoding="utf-8")
    history.append(spec.title)
    HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"[OK] Rendered {final_mp4} ({spec.title})")


if __name__ == "__main__":
    main()
