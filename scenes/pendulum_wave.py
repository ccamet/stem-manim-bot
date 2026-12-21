"""Pendulum wave: each pendulum swings one more time per cycle than its neighbour,
so they drift into snakes, waves and chaos, then line up again. The video is exactly
one cycle long, so it loops perfectly."""
import math

from studio_rig import (add_camera, add_cylinder_between, add_sphere, empty,
                        hex_color, make_glossy_material, make_metal_material, set_linear, setup_studio)

META = {
    "id": "pendulum_wave",
    "style": "studio",
    "mood": "hypnotic_pendulum",
    "equation": r"$T = 2\pi\sqrt{L/g}$",
    "default_title": "Why Pendulums Turn Into a Snake",
    "default_hook": "WAIT FOR THEM TO LINE UP",
    "default_payoff": "Each one swings once more than its neighbor",
    "default_caption": ("Every pendulum here is a little shorter than the last, so it swings exactly one extra time "
                        "per cycle. They drift into waves and chaos, then line up perfectly again. "
                        "#physics #science #satisfying #pendulum"),
    "facts": [
        "A pendulum's swing time depends only on its length: T = 2*pi*sqrt(L/g).",
        "Each pendulum here is slightly shorter than the one before it, so it swings exactly one more time per cycle.",
        "Because of that, they drift apart into waves, snakes and chaos, then all line up again at the end of the cycle.",
        "Heavier balls don't swing faster; only the length matters.",
    ],
    "variants": {
        "count": [12, 15, 18],
        "palette": ["rainbow", "ice", "sunset", "chrome"],
    },
    "loop": True,
}

PALETTES = {
    "rainbow": ["#22D3EE", "#3B82F6", "#8B5CF6", "#EC4899", "#F97316", "#FACC15", "#4ADE80"],
    "ice": ["#E0F2FE", "#7DD3FC", "#38BDF8", "#0EA5E9", "#6366F1"],
    "sunset": ["#FDE047", "#FB923C", "#F43F5E", "#C026D3", "#7C3AED"],
    "chrome": ["#E5E7EB", "#CBD5E1", "#94A3B8", "#CBD5E1", "#E5E7EB"],
}


def _lerp_hex(stops, t):
    cols = [hex_color(h) for h in stops]
    x = t * (len(cols) - 1)
    i = min(int(x), len(cols) - 2)
    f = x - i
    return tuple(cols[i][k] * (1 - f) + cols[i + 1][k] * f for k in range(3)) + (1.0,)


def build(params=None):
    p = dict(params or {})
    n = int(p.get("count", 15))
    palette = PALETTES.get(p.get("palette", "rainbow"), PALETTES["rainbow"])
    fps = int(p.get("fps", 24))
    cycle = float(p.get("duration", 12.0))
    k0 = int(p.get("base_swings", 11))
    amp = math.radians(float(p.get("amplitude_deg", 20.0)))

    scene = setup_studio("studio", fps=fps, duration_sec=cycle, motion_blur=True, bloom=0.35)
    frames = scene.frame_end  # one full cycle; frame_end+1 == frame 1 again

    top = 4.6
    spacing = 0.42
    span = (n - 1) * spacing
    longest = 3.9
    # periods T_i = cycle / (k0 + i); lengths scale with T^2
    lengths = [longest * (k0 / (k0 + i)) ** 2 for i in range(n)]

    steel = make_metal_material("BrushedSteel", (0.75, 0.76, 0.78), roughness=0.28, anisotropic=0.6)
    wire = make_metal_material("Wire", (0.85, 0.85, 0.88), roughness=0.2)

    y0 = -span / 2
    d = spacing * 0.5  # each ball hangs from a V of two strings, so it can only swing sideways
    ends = (y0 - 0.5, y0 + span + 0.5)
    for y in ends:
        add_cylinder_between(f"Post{y:.1f}", (0, y, 0.0), (0, y, top + 0.06), 0.055, steel)
        add_cylinder_between(f"Foot{y:.1f}", (-0.7, y, 0.03), (0.7, y, 0.03), 0.05, steel)
    add_cylinder_between("TopBar", (0, ends[0] - 0.12, top), (0, ends[1] + 0.12, top), 0.05, steel)

    two_pi = 2 * math.pi
    for i in range(n):
        y = y0 + i * spacing
        L = lengths[i]
        col = _lerp_hex(palette, i / max(1, n - 1))
        ball_mat = make_glossy_material(f"Ball{i}", col, roughness=0.1, coat=1.0)
        pivot = empty(f"Pivot{i}", (0, y, top))
        ball = add_sphere(f"Ball{i}", (0, y, top - L), 0.16, ball_mat, segments=40, rings=20)
        ball.parent = pivot
        ball.location = (0, 0, -L)
        for side in (-1, 1):
            s = add_cylinder_between(f"String{i}{side}", (0, side * d, 0), (0, 0, -L + 0.12), 0.0055, wire, 6)
            s.parent = pivot
        swings = k0 + i
        pivot.rotation_mode = "XYZ"
        for f in range(1, frames + 2):
            t = (f - 1) / fps
            pivot.rotation_euler = (0.0, amp * math.cos(two_pi * swings * t / cycle), 0.0)
            pivot.keyframe_insert("rotation_euler", index=1, frame=f)
        set_linear(pivot)

    # camera: elevated three-quarter view that rises to look straight down while the
    # pattern is at its wildest, then returns, so the loop is seamless
    tgt_a, tgt_b = (0.0, 0.3, 2.1), (0.0, 0.5, 1.7)
    cam_a, cam_b = (3.6, -10.2, 7.4), (0.35, -3.6, 12.6)
    cam, tgt = add_camera(tgt_a, cam_a, lens=32)
    steps = 32
    for s in range(steps + 1):
        u = s / steps
        w = (1 - math.cos(two_pi * u)) / 2  # 0 -> 1 -> 0
        w = w * w * (3 - 2 * w)
        fr = 1 + u * frames
        cam.location = tuple(cam_a[k] + (cam_b[k] - cam_a[k]) * w for k in range(3))
        cam.keyframe_insert("location", frame=fr)
        tgt.location = tuple(tgt_a[k] + (tgt_b[k] - tgt_a[k]) * w for k in range(3))
        tgt.keyframe_insert("location", frame=fr)
        cam.data.lens = 32 - 8 * w
        cam.data.keyframe_insert("lens", frame=fr)
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [n, k0, k0 + n - 1, int(cycle)],
        "summary": f"{n} pendulums; the longest swings {k0} times per cycle, the shortest {k0 + n - 1} times; "
                   f"they realign every {cycle:g} seconds of the video.",
    }
