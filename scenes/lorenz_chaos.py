"""Lorenz attractor: two glowing particles start almost exactly together, ride the same 'butterfly' for a while,
then split onto completely different paths. Classic chaos / butterfly effect (Lorenz 1963 parameters)."""
import math

from studio_rig import (add_camera, add_sphere, make_emissive_material, make_glowing_curve, set_linear,
                        setup_studio)

META = {
    "id": "lorenz_chaos",
    "style": "deep_space",
    "mood": "epic_tension",
    "equation": r"$\dot{x}=10(y-x)\quad \dot{y}=x(28-z)-y\quad \dot{z}=xy-\frac{8}{3}z$",
    "default_title": "The Butterfly Effect, Visualized",
    "default_hook": "WATCH THE TWO DOTS SPLIT",
    "default_payoff": "A tiny difference grows into a totally different path",
    "default_caption": ("Both dots follow the exact same three rules and start a hair apart. For a while they move "
                        "together, then chaos takes over and they end up in different places. That's the butterfly "
                        "effect. #chaostheory #math #science #physics"),
    "facts": [
        "These are the Lorenz equations, a simple model of air convection found by Edward Lorenz in 1963.",
        "The two dots start just 1 thousandth of a unit apart and follow identical rules.",
        "Chaos means tiny differences in the start grow until the paths become completely different.",
        "The shape the paths trace looks like a butterfly's wings, which is where the name 'butterfly effect' comes from.",
        "The rules use the numbers 10, 28 and 8/3.",
    ],
    "variants": {
        "palette": ["cyan_magenta", "gold_blue", "lime_violet"],
        "orbit": ["left", "right"],
    },
    "loop": False,
}

PALETTES = {
    "cyan_magenta": ((0.05, 0.85, 1.0), (1.0, 0.18, 0.75)),
    "gold_blue": ((1.0, 0.70, 0.12), (0.20, 0.45, 1.0)),
    "lime_violet": ((0.45, 1.0, 0.25), (0.62, 0.30, 1.0)),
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
    dur = float(p.get("duration", 12.0))
    ca, cb = PALETTES.get(p.get("palette", "cyan_magenta"), PALETTES["cyan_magenta"])
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.8)
    frames = scene.frame_end

    S = 0.11  # world units per Lorenz unit; z is centred on 25

    def w(pt):
        return (pt[0] * S, pt[1] * S, (pt[2] - 25.0) * S)

    # warm-up so both start on the attractor, then split by 0.001
    seed = lorenz((1.0, 1.0, 1.0), 2000)[-1]
    steps = int(p.get("steps", 5200))  # 26 time units over the video: together, then split
    a = lorenz(seed, steps)
    b = lorenz((seed[0] + 0.001, seed[1], seed[2]), steps)

    # faint ghost of the whole butterfly so the shape reads from frame 1
    ghost = lorenz(seed, 9000)[::3]
    make_glowing_curve("Ghost", [w(q) for q in ghost], (0.35, 0.45, 0.9), radius=0.0035, strength=0.35)

    for name, path, col in (("PathA", a, ca), ("PathB", b, cb)):
        pts = [w(q) for q in path[::2]]
        curve = make_glowing_curve(name, pts, col, radius=0.024, strength=3.2)
        cd = curve.data
        cd.bevel_factor_mapping_start = "SPLINE"
        cd.bevel_factor_mapping_end = "SPLINE"
        head = add_sphere(f"{name}Head", w(path[0]), 0.09, make_emissive_material(f"{name}HeadMat", col, 25.0,
                                                                                  core_white=0.6), 24, 12)
        tail = 0.16  # visible comet tail as a share of the whole run
        for f in range(1, frames + 1):
            u = (f - 1) / (frames - 1)
            end = 0.02 + 0.98 * u
            cd.bevel_factor_end = end
            cd.bevel_factor_start = max(0.0, end - tail)
            cd.keyframe_insert("bevel_factor_end", frame=f)
            cd.keyframe_insert("bevel_factor_start", frame=f)
            idx = min(len(path) - 1, int(end * (len(path) - 1)))
            head.location = w(path[idx])
            head.keyframe_insert("location", frame=f)
        set_linear(cd)
        set_linear(head)

    # slow orbit around the attractor
    side = 1 if p.get("orbit", "left") == "left" else -1
    cam, tgt = add_camera((0, 0, 0.0), (0, -12, 1.0), lens=40)
    for s_ in range(25):
        u = s_ / 24
        ang = math.radians(-77 + side * (-17 + 34 * u))
        r = 12.8 - 1.4 * u
        cam.location = (r * math.cos(ang), r * math.sin(ang), 0.8 + 1.4 * math.sin(u * math.pi))
        cam.keyframe_insert("location", frame=1 + u * (frames - 1))
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [10, 28, 8, 3, 1, 1963],
        "summary": "Two glowing dots start 1 thousandth apart on the Lorenz attractor, travel together, then split "
                   "onto completely different wings of the butterfly.",
    }
