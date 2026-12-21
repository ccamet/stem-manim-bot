"""Pendulum wave lesson (~64 s). 15 pendulums; in 60 s the longest swings 30 times and each next one swings once
more (30..44). Real lengths for those swing times on Earth: 99 cm down to 46 cm. Because the swing counts are whole
numbers, they fall into 4 groups at 1/4 of the cycle, 3 at 1/3, 2 rows at 1/2, ... and line up again at 60 s."""
import math

from studio_rig import (add_camera, add_cylinder_between, add_sphere, empty, hex_color, make_glossy_material,
                        make_metal_material, seconds, set_linear, set_shots, setup_studio)

G = 9.81

META = {
    "id": "pendulum_wave",
    "style": "studio",
    "mood": "hypnotic_pendulum",
    "equation": r"$T = 2\pi\sqrt{L/g}$",
    "default_title": "Why These Pendulums Make Patterns",
    "default_hook": "WAIT FOR 60 SECONDS",
    "default_payoff": "Each one swings once more than its neighbor",
    "default_caption": ("15 pendulums, each a little shorter than the last. In 60 seconds the longest swings 30 times "
                        "and each next one swings once more, so they split into groups, snakes and chaos, then all "
                        "line up again. #physics #science #satisfying #pendulum"),
    "facts": [
        "A pendulum's swing time depends only on its length: T = 2*pi*sqrt(L/g). Shorter swings faster.",
        "There are 15 pendulums. In 60 seconds the longest swings 30 times, the next 31, up to 44 for the shortest.",
        "On Earth that means lengths from 99 cm down to 46 cm.",
        "At 1/4 of the 60 seconds they move in 4 groups, at 1/3 in 3 groups, at 1/2 in 2 opposite rows.",
        "At 60 seconds every pendulum has finished a whole number of swings, so they all line up again.",
        "Heavier balls don't swing faster; only the length matters.",
    ],
    "variants": {"palette": ["rainbow", "ice", "sunset", "chrome"]},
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


def _cam_path(cam, tgt, f0, f1, cam_a, cam_b, tgt_a, tgt_b, lens_a, lens_b):
    for f, c, t, ln in ((f0, cam_a, tgt_a, lens_a), (f1, cam_b, tgt_b, lens_b)):
        cam.location = c
        cam.keyframe_insert("location", frame=f)
        tgt.location = t
        tgt.keyframe_insert("location", frame=f)
        cam.data.lens = ln
        cam.data.keyframe_insert("lens", frame=f)


def build(params=None):
    p = dict(params or {})
    n = int(p.get("count", 15))
    palette = PALETTES.get(p.get("palette", "rainbow"), PALETTES["rainbow"])
    fps = int(p.get("fps", 24))
    cycle = 60.0
    total = float(p.get("duration", 64.0))
    k0 = int(p.get("base_swings", 30))
    amp = math.radians(float(p.get("amplitude_deg", 18.0)))

    scene = setup_studio("studio", fps=fps, duration_sec=total, motion_blur=True, bloom=0.35)
    frames = scene.frame_end

    top, spacing = 4.6, 0.42
    span = (n - 1) * spacing
    longest = 3.9
    lengths = [longest * (k0 / (k0 + i)) ** 2 for i in range(n)]
    real_cm = [100 * G * (cycle / (2 * math.pi * (k0 + i))) ** 2 for i in range(n)]

    steel = make_metal_material("BrushedSteel", (0.75, 0.76, 0.78), roughness=0.28, anisotropic=0.6)
    wire = make_metal_material("Wire", (0.85, 0.85, 0.88), roughness=0.2)
    y0 = -span / 2
    d = spacing * 0.5
    ends = (y0 - 0.5, y0 + span + 0.5)
    for y in ends:
        add_cylinder_between(f"Post{y:.1f}", (0, y, 0.0), (0, y, top + 0.06), 0.055, steel)
        add_cylinder_between(f"Foot{y:.1f}", (-0.7, y, 0.03), (0.7, y, 0.03), 0.05, steel)
    add_cylinder_between("TopBar", (0, ends[0] - 0.12, top), (0, ends[1] + 0.12, top), 0.05, steel)

    two_pi = 2 * math.pi
    balls = []
    for i in range(n):
        y = y0 + i * spacing
        L = lengths[i]
        col = _lerp_hex(palette, i / max(1, n - 1))
        pivot = empty(f"Pivot{i}", (0, y, top))
        ball = add_sphere(f"Ball{i}", (0, y, top - L), 0.16,
                          make_glossy_material(f"Ball{i}", col, roughness=0.1, coat=1.0), segments=40, rings=20)
        ball.parent = pivot
        ball.location = (0, 0, -L)
        balls.append(ball.name)
        for side in (-1, 1):
            s = add_cylinder_between(f"String{i}{side}", (0, side * d, 0), (0, 0, -L + 0.12), 0.0055, wire, 6)
            s.parent = pivot
        swings = k0 + i
        pivot.rotation_mode = "XYZ"
        for f in range(1, frames + 2):
            tau = (f - 1) / fps  # physical time = video time
            pivot.rotation_euler = (0.0, amp * math.cos(two_pi * swings * tau / cycle), 0.0)
            pivot.keyframe_insert("rotation_euler", index=1, frame=f)
        set_linear(pivot)

    # ---- shots (seconds of video time)
    def T(sec):
        return seconds(sec)

    mid = top - longest * 0.55
    wide_c, wide_t = (3.4, -10.4, 7.2), (0.0, 0.3, 2.2)
    cams = []
    c1, t1 = add_camera(wide_t, wide_c, lens=32)          # 0-5 s: wide hero
    _cam_path(c1, t1, T(0), T(5.2), (3.9, -11.2, 7.6), wide_c, wide_t, wide_t, 30, 32)
    c2, t2 = add_camera((0, 0.0, 2.5), (11.6, -3.8, 2.8), lens=26)  # 5-13.5 s: side, lengths staircase
    _cam_path(c2, t2, T(5.2), T(13.5), (12.2, -4.2, 2.6), (11.2, -3.2, 3.0), (0, -0.6, 2.4), (0, -0.4, 2.6), 26, 27)
    c3, t3 = add_camera((0, 0.5, 1.7), (0.35, -3.4, 12.6), lens=24)  # 13.5-31.5 s: top-down (groups)
    _cam_path(c3, t3, T(13.5), T(31.5), (0.35, -3.2, 12.9), (0.2, -2.6, 12.2), (0, 0.5, 1.7), (0, 0.45, 1.7), 24,
              25)
    c4, t4 = add_camera((0, 0, 2.0), (-5.6, -7.8, 8.6), lens=30)  # 31.5-38 s: high 3/4 (chaos)
    _cam_path(c4, t4, T(31.5), T(38.2), (-6.2, -8.2, 8.8), (-4.8, -7.4, 8.0), (0, 0, 2.0), (0, 0.2, 2.1), 30, 31)
    c5, t5 = add_camera((0, 0.5, 1.7), (0.3, -3.0, 12.6), lens=24)  # 38-58 s: top-down
    _cam_path(c5, t5, T(38.2), T(58.0), (-0.3, -3.0, 12.4), (0.3, -2.8, 12.8), (0, 0.45, 1.7), (0, 0.5, 1.7), 24,
              24)
    c6, t6 = add_camera(wide_t, wide_c, lens=32)          # 58-64 s: wide finish
    _cam_path(c6, t6, T(58.0), T(64.0), wide_c, (3.9, -11.2, 7.6), wide_t, wide_t, 32, 30)
    set_shots([(T(0), c1), (T(5.2), c2), (T(13.5), c3), (T(31.5), c4), (T(38.2), c5), (T(58.0), c6)])

    # ---- the lesson (video seconds)
    beats = [
        {"t0": 0.4, "t1": 5.0, "style": "caption", "text": f"{n} pendulums, released at the exact same moment."},
        {"t0": 5.3, "t1": 9.4, "style": "caption", "text": "Each one is a little shorter than the one before it."},
        {"t0": 9.6, "t1": 13.3, "style": "caption", "text": "And shorter pendulums swing faster."},
        {"t0": 9.6, "t1": 13.3, "style": "equation"},
        {"t0": 14.5, "t1": 17.2, "style": "badge", "text": "4 GROUPS", "sub": "1/4 of the way: they move in 4 groups"},
        {"t0": 17.4, "t1": 19.5, "style": "caption",
         "text": f"In 60 s the longest swings {k0} times. Each next one swings 1 more."},
        {"t0": 19.6, "t1": 22.3, "style": "badge", "text": "3 GROUPS", "sub": "1/3 of the way"},
        {"t0": 22.5, "t1": 29.4, "style": "caption",
         "text": "Each one gains a little on its neighbor, so they slide out of step into waves and snakes."},
        {"t0": 29.6, "t1": 32.6, "style": "badge", "text": "2 ROWS", "sub": "Halfway: every other ball is opposite"},
        {"t0": 32.8, "t1": 39.4, "style": "caption",
         "text": "Looks random now. It isn't: every swing is still perfectly timed."},
        {"t0": 39.6, "t1": 42.3, "style": "badge", "text": "3 GROUPS", "sub": "2/3 of the way"},
        {"t0": 42.5, "t1": 44.6, "style": "caption", "text": "The patterns come back in reverse..."},
        {"t0": 44.6, "t1": 47.3, "style": "badge", "text": "4 GROUPS", "sub": "3/4 of the way"},
        {"t0": 47.5, "t1": 57.8, "style": "caption",
         "text": f"At 60 s each pendulum has finished a whole number of swings: {k0}, {k0 + 1}, {k0 + 2} ... "
                 f"{k0 + n - 1}."},
        {"t0": 59.4, "t1": 62.4, "style": "badge", "text": "ALL LINED UP", "sub": "...and the dance starts again",
         "color": "#86EFAC"},
        {"t0": 62.0, "t1": 64.0, "style": "caption", "text": "One extra swing each. That's the whole trick."},
    ]
    labels = []
    # lengths, side view
    for i in (0, n // 2, n - 1):
        labels.append({"obj": balls[i], "t0": 5.6, "t1": 13.3, "kind": "text", "text": f"{real_cm[i]:.0f} cm",
                       "dy": 56, "color": "#FDE047"})
    # live swing counters, top-down view
    for i in range(n):
        labels.append({"obj": balls[i], "t0": 17.4, "t1": 29.4, "kind": "counter", "rate": (k0 + i) / cycle,
                       "dx": 0, "dy": -40})
    for i in range(n):
        labels.append({"obj": balls[i], "t0": 47.5, "t1": 61.0, "kind": "counter", "rate": (k0 + i) / cycle,
                       "dx": 0, "dy": -40, "color": "#86EFAC"})
    timeline = {"t0": 13.6, "t1": 61.5, "length": cycle,
                "ticks": [[15, "1/4"], [20, "1/3"], [30, "1/2"], [40, "2/3"], [45, "3/4"], [60, "60 s"]]}
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [n, k0, k0 + 1, k0 + n - 1, 60, 99, 46, 4, 3, 2, 1],
        "summary": f"{n} pendulums whose swing counts per 60 s run from {k0} to {k0 + n - 1}; they form 4, 3 and 2 "
                   f"groups at 1/4, 1/3 and 1/2 of the cycle and line up again at 60 s.",
        "beats": beats,
        "labels": labels,
        "timeline": timeline,
        "track": balls,
        "intro_end": 3.6,
    }
