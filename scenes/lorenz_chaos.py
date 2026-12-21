"""Lorenz attractor lesson (~64 s): two dots start 0.001 apart under the same three rules, travel together, then
split onto different wings. A live graph shows both x-values and the growing gap. Lorenz (1963) parameters."""
import math

from studio_rig import (add_camera, add_sphere, make_emissive_material, make_glowing_curve, seconds, set_linear,
                        set_shots, setup_studio)

META = {
    "id": "lorenz_chaos",
    "style": "deep_space",
    "mood": "epic_tension",
    "equation": r"$\dot{x}=10(y-x)\quad \dot{y}=x(28-z)-y\quad \dot{z}=xy-\frac{8}{3}z$",
    "default_title": "The Butterfly Effect, Visualized",
    "default_hook": "WATCH THE TWO DOTS SPLIT",
    "default_payoff": "A tiny difference grows into a totally different path",
    "default_caption": ("Both dots follow the exact same three rules and start just 0.001 apart. For a while they "
                        "move together, then chaos takes over and they end up on different wings. That's the "
                        "butterfly effect. #chaostheory #math #science #physics"),
    "facts": [
        "These are the Lorenz equations, a simple model of air convection that Edward Lorenz studied in 1963.",
        "The two dots start just 0.001 apart and follow identical rules.",
        "Chaos means tiny differences in the start grow until the paths become completely different.",
        "The shape the paths trace looks like a butterfly's wings; the idea is called the butterfly effect.",
        "The rules use the numbers 10, 28 and 8/3.",
        "Lorenz found this while modeling weather, which is part of why long-range weather forecasts are hard.",
    ],
    "variants": {"palette": ["cyan_magenta", "gold_blue", "lime_violet"], "orbit": ["left", "right"]},
    "loop": False,
}

PALETTES = {
    "cyan_magenta": ((0.05, 0.85, 1.0), (1.0, 0.18, 0.75), "#22D3EE", "#F472B6"),
    "gold_blue": ((1.0, 0.70, 0.12), (0.20, 0.45, 1.0), "#FBBF24", "#60A5FA"),
    "lime_violet": ((0.45, 1.0, 0.25), (0.62, 0.30, 1.0), "#A3E635", "#A78BFA"),
}


def lorenz(p0, n, dt=0.005, s=10.0, r=28.0, b=8.0 / 3.0):
    x, y, z = p0
    out = [(x, y, z)]

    def f(x, y, z):
        return s * (y - x), x * (r - z) - y, x * y - b * z

    for _ in range(n):
        k1 = f(x, y, z)
        k2 = f(x + dt / 2 * k1[0], y + dt / 2 * k1[1], z + dt / 2 * k1[2])
        k3 = f(x + dt / 2 * k2[0], y + dt / 2 * k2[1], z + dt / 2 * k2[2])
        k4 = f(x + dt * k3[0], y + dt * k3[1], z + dt * k3[2])
        x += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        y += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        z += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
        out.append((x, y, z))
    return out


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", 64.0))
    ca, cb, ha, hb = PALETTES.get(p.get("palette", "cyan_magenta"), PALETTES["cyan_magenta"])
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.8)
    frames = scene.frame_end

    S = 0.11

    def w(pt):
        return (pt[0] * S, pt[1] * S, (pt[2] - 25.0) * S)

    seed = lorenz((1.0, 1.0, 1.0), 2000)[-1]
    steps = int(p.get("steps", 2800))  # 14 Lorenz time units: the split lands ~39 s into the video
    a = lorenz(seed, steps)
    b = lorenz((seed[0] + 0.001, seed[1], seed[2]), steps)

    ghost = lorenz(seed, 9000)[::3]
    make_glowing_curve("Ghost", [w(q) for q in ghost], (0.35, 0.45, 0.9), radius=0.0035, strength=0.35)

    def idx_at(f):
        u = (f - 1) / (frames - 1)
        return min(steps, int(u * steps))

    heads = []
    for name, path, col in (("PathA", a, ca), ("PathB", b, cb)):
        pts = [w(q) for q in path[::2]]
        curve = make_glowing_curve(name, pts, col, radius=0.024, strength=3.2)
        cd = curve.data
        cd.bevel_factor_mapping_start = "SPLINE"
        cd.bevel_factor_mapping_end = "SPLINE"
        head = add_sphere(f"{name}Head", w(path[0]), 0.09,
                          make_emissive_material(f"{name}HeadMat", col, 12.0, core_white=0.45), 24, 12)
        heads.append(head)
        tail = 0.12
        for f in range(1, frames + 1):
            end = max(0.001, idx_at(f) / steps)
            cd.bevel_factor_end = end
            cd.bevel_factor_start = max(0.0, end - tail)
            cd.keyframe_insert("bevel_factor_end", frame=f)
            cd.keyframe_insert("bevel_factor_start", frame=f)
            head.location = w(path[idx_at(f)])
            head.keyframe_insert("location", frame=f)
        set_linear(cd)
        set_linear(head)

    # gap between the dots, per video frame (Lorenz units), and when it gets big
    gaps, xa, xb = [], [], []
    for f in range(1, frames + 1):
        i = idx_at(f)
        gaps.append(math.dist(a[i], b[i]))
        xa.append(round(a[i][0], 3))
        xb.append(round(b[i][0], 3))

    def t_of(f):
        return (f - 1) / fps

    t_small = next((t_of(f) for f, g in enumerate(gaps, 1) if g > 0.3), dur * 0.5)  # gap starts to show
    t_split = next((t_of(f) for f, g in enumerate(gaps, 1) if g > 5.0), dur * 0.6)
    t_split = min(max(t_split, 30.0), 54.0)
    t_small = min(max(t_small, 24.0), t_split - 4.0)

    # ---- shots
    side = 1 if p.get("orbit", "left") == "left" else -1
    c1, _ = add_camera((0, 0, 0), (0, -12.5, 1.0), lens=40)  # 0-5 s: whole butterfly
    for k, (ang, r, z) in enumerate([(-77 - 12 * side, 12.8, 0.8), (-77 - 6 * side, 12.0, 1.4)]):
        c1.location = (r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang)), z)
        c1.keyframe_insert("location", frame=1 if k == 0 else seconds(5.2))
    c2, t2 = add_camera((0, 0, 0), (0, -8, 1), lens=40)  # 5-18.5 s: closer shot chasing the two heads
    for f in range(seconds(5.2), seconds(18.5) + 1, 6):
        i = idx_at(f)
        mw = w([(a[i][k] + b[i][k]) / 2 for k in range(3)])
        t2.location = mw
        t2.keyframe_insert("location", frame=f)
        c2.location = (mw[0] * 0.45, mw[1] * 0.45 - 7.6, mw[2] * 0.45 + 1.4)
        c2.keyframe_insert("location", frame=f)
    c3, _ = add_camera((0, 0, 0.0), (0, -12.8, 1.0), lens=40)  # 18.5-64 s: slow orbit, graph below
    f0 = seconds(18.5)
    for k in range(25):
        u = k / 24
        ang = math.radians(-77 + side * (-17 + 34 * u))
        r = 13.4 - 1.4 * u
        c3.location = (r * math.cos(ang), r * math.sin(ang), 0.6 + 1.4 * math.sin(u * math.pi))
        c3.keyframe_insert("location", frame=f0 + u * (frames - f0))
    set_shots([(1, c1), (seconds(5.2), c2), (f0, c3)])

    beats = [
        {"t0": 0.4, "t1": 5.0, "style": "caption", "text": "Two glowing dots. The exact same three rules."},
        {"t0": 5.3, "t1": 11.6, "style": "caption", "text": "They start just 0.001 apart. Too close to tell apart."},
        {"t0": 11.8, "t1": 18.2, "style": "caption",
         "text": "These rules decide where each dot moves next. Edward Lorenz studied them in 1963."},
        {"t0": 11.8, "t1": 18.2, "style": "equation"},
        {"t0": 18.6, "t1": t_small - 0.2, "style": "caption",
         "text": "The graph tracks where each dot is. For now, the two lines are one."},
        {"t0": t_small, "t1": t_split - 0.3, "style": "caption",
         "text": "But the tiny gap keeps growing, and growing..."},
        {"t0": t_split, "t1": t_split + 3.0, "style": "badge", "text": "THEY SPLIT",
         "sub": "Same rules, totally different paths", "y": 700},
        {"t0": t_split + 3.2, "t1": 56.0, "style": "caption",
         "text": "A difference too small to see became a completely different path. That's chaos."},
        {"t0": 56.2, "t1": 60.8, "style": "caption",
         "text": "Lorenz found this while modeling weather. It's why long-range forecasts are so hard."},
        {"t0": 60.6, "t1": 64.0, "style": "end", "text": "THE BUTTERFLY EFFECT", "y": 700, "color": "#F0ABFC"},
    ]
    labels = [
        {"obj": heads[0].name, "t0": 5.4, "t1": 18.2, "kind": "text", "text": "A", "dx": -34, "dy": -30, "color": ha},
        {"obj": heads[1].name, "t0": 5.4, "t1": 18.2, "kind": "text", "text": "B", "dx": 34, "dy": -30, "color": hb},
    ]
    graph = {"t0": 18.6, "t1": 60.6, "title": "Left-right position over time", "rect": [90, 1020, 900, 340],
             "series": [{"color": ha, "values": xa}, {"color": hb, "values": xb}],
             "readout": {"values": [round(g, 4) for g in gaps], "fmt": "gap: {:.3g}", "color": "#FDE047"}}
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [10, 28, 8, 3, 1963, 0.001],
        "summary": "Two glowing dots start 0.001 apart on the Lorenz attractor, travel together, then split onto "
                   "completely different wings while a graph shows the gap growing.",
        "beats": beats,
        "labels": labels,
        "graph": graph,
        "track": [heads[0].name, heads[1].name],
        "intro_end": 3.6,
    }
