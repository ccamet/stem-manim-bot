"""Spinning circles drawing pi (~45 s, hook-first, loops seamlessly).

A Fourier series: circles stacked end to end, each spinning at a whole-number speed, the last one holding a pen.
With 1 circle the pen draws a plain loop; with 3 a lumpy blob; with 10 a wobbly pi; with 100 a crisp pi. Then the
camera dives into the tiniest circles at the pen tip, and the chain lifts into a 3D tower.

Hook-first format (for YouTube Shorts): frame 1 is already the finished 100-circle pi with the question on screen,
the video is ~45 s, and the last frame matches the first so the replay is seamless.

Per-frame motion is set by a FRAME_HOOKS function (no keyframes for 200 objects x 1,000+ frames).
"""
import cmath
import math

import bpy
import numpy as np

from studio_rig import (FRAME_HOOKS, assign, link, make_emissive_material, set_linear, setup_studio, smooth)

META = {
    "id": "fourier_circles",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "Can Spinning Circles Draw Anything?",
    "default_hook": "WATCH THE PEN",
    "default_payoff": "Enough spinning circles can trace any closed shape",
    "default_caption": ("Can circles draw pi? Stack spinning circles end to end and the last one traces a shape: "
                        "1 circle makes a loop, 10 make a wobbly pi, 100 make a sharp one. That's a Fourier series. "
                        "#math #fourier #satisfying #science"),
    "facts": [
        "Each circle spins at a whole-number speed and rides on the end of the one before it.",
        "The pen on the last circle traces the shape.",
        "With 1 circle the pen draws a loop; with 3 circles a lumpy blob; with 10 a rough pi; with 100 a sharp pi.",
        "Bigger circles draw the overall shape; tiny fast circles add the sharp corners.",
        "This idea is called a Fourier series, after Joseph Fourier, who published it in 1822.",
        "Any closed drawing can be traced this way with enough circles.",
        "The same idea helps computers compress sound and images.",
    ],
    "variants": {"palette": ["cyan_gold", "violet_mint", "rose_sky"], "orbit": ["left", "right"]},
    "loop": True,
}

PALETTES = {
    # ring colour, arm colour, pen/trace colour (linear), readout hex
    "cyan_gold": ((0.10, 0.65, 1.0), (0.85, 0.90, 1.0), (1.0, 0.70, 0.12), "#FCD34D"),
    "violet_mint": ((0.55, 0.30, 1.0), (0.90, 0.88, 1.0), (0.20, 1.0, 0.60), "#6EE7B7"),
    "rose_sky": ((1.0, 0.25, 0.55), (1.0, 0.90, 0.95), (0.25, 0.75, 1.0), "#7DD3FC"),
}

N_MAX = 100
M = 1024          # samples along the outline
SIZE = 3.4        # height of the drawn pi in scene units
STAGES = [        # (circles, start s, end s) - one full turn of the slowest circle per stage
    (100, 0.0, 2.2),   # hook: the payoff, already drawn
    (1, 2.2, 7.6),
    (3, 7.6, 13.0),
    (10, 13.0, 19.0),
    (100, 19.0, 33.5),  # the real one, with slow motion while the camera dives into the pen tip
    (100, 33.5, 45.0),  # second lap: tower reveal, then back to the opening shot (loops to frame 1)
]
DUR = 45.0


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def keyed(t, keys, curve=smoother):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * curve((t - t0) / max(1e-9, t1 - t0))
    return keys[-1][1]


def outline():
    """Closed outline of a bold pi (font bundled with matplotlib), resampled evenly, centred, SIZE tall."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    tp = TextPath((0, 0), "\u03c0", prop=FontProperties(family="DejaVu Sans", weight="bold"), size=10)
    P = max(tp.to_polygons(), key=len)
    loop = np.vstack([P, P[:1]])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(loop, axis=0).T))]
    s = np.linspace(0, d[-1], M, endpoint=False)
    x, y = np.interp(s, d, loop[:, 0]), np.interp(s, d, loop[:, 1])
    z = (x - x.mean()) + 1j * (y - y.mean())
    return z * (SIZE / (y.max() - y.min()))


def coefficients():
    z = outline()
    C = np.fft.fft(z) / M
    k = np.fft.fftfreq(M, 1 / M).astype(int)
    order = [i for i in np.argsort(-np.abs(C)) if k[i] != 0][:N_MAX]
    return [(int(k[i]), complex(C[i])) for i in order], complex(C[0])


def phase_at(t):
    """(stage index, phase 0..1 of the current drawing). Stage 4 slows down mid-way for the dive."""
    for si, (n, t0, t1) in enumerate(STAGES):
        if t < t1 or si == len(STAGES) - 1:
            u = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
            if si == 0:
                return si, 0.80 + 0.20 * u            # hook: the last fifth of the lap (matches the end)
            if si == 4:                               # slow motion around the middle of the lap (the dive)
                return si, u + 0.7 * math.sin(2 * math.pi * u) / (2 * math.pi)
            if si == 5:                               # second lap stops at 0.80, where the hook starts
                return si, 0.80 * u
            return si, u
    return len(STAGES) - 1, 1.0


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    pal = PALETTES.get(p.get("palette", "cyan_gold"), PALETTES["cyan_gold"])
    side = 1.0 if p.get("orbit", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.8)
    frames = scene.frame_end
    terms, dc = coefficients()

    ring_m = make_emissive_material("RingMat", pal[0], 2.2)
    arm_m = make_emissive_material("ArmMat", pal[1], 1.6)
    pen_m = make_emissive_material("PenMat", pal[2], 14.0, core_white=0.5)
    trace_m = make_emissive_material("TraceMat", pal[2], 6.0)
    ghost_m = make_emissive_material("GhostMat", pal[0], 0.5)

    # one shared unit ring and unit arm mesh; each circle scales them
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.0, depth=1.0, location=(0.5, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    arm_src = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    rings, arms = [], []
    for i in range(N_MAX):
        rad = abs(terms[i][1])
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=max(0.0025, min(0.012, rad * 0.1)),
                                         major_segments=96 if rad > 0.1 else 48, minor_segments=6)
        r = bpy.context.active_object
        r.name = f"Ring{i:03d}"
        a = link(bpy.data.objects.new(f"Arm{i:03d}", arm_src.data))
        assign(r, ring_m)
        assign(a, arm_m)
        rings.append(r)
        arms.append(a)
    bpy.data.objects.remove(arm_src)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, segments=24, ring_count=12)
    pen = smooth(bpy.context.active_object)
    pen.name = "Pen"
    assign(pen, pen_m)

    # traces: one curve per circle count, drawn by bevel_factor_end
    def tip(n, ph):
        w = dc
        for kk, c in terms[:n]:
            w += c * cmath.exp(2j * math.pi * kk * ph)
        return w

    traces = {}
    for n in sorted({s[0] for s in STAGES}):
        pts = [tip(n, j / 900) for j in range(901)]
        cd = bpy.data.curves.new(f"Trace{n}", "CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.011
        cd.bevel_resolution = 2
        cd.bevel_factor_mapping_end = "SPLINE"
        sp = cd.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for j, w in enumerate(pts):
            sp.points[j].co = (w.real, w.imag, 0.0, 1.0)
        o = link(bpy.data.objects.new(f"Trace{n}", cd))
        assign(o, trace_m)
        traces[n] = o
    # faint target outline (what we're trying to draw)
    z = outline()
    cd = bpy.data.curves.new("Target", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.006
    sp = cd.splines.new("POLY")
    sp.points.add(len(z))
    for j in range(len(z) + 1):
        w = z[j % len(z)]
        sp.points[j].co = (w.real, w.imag, -0.01, 1.0)
    target = link(bpy.data.objects.new("Target", cd))
    assign(target, ghost_m)

    # ---- camera
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.005
    cam = link(bpy.data.objects.new("Cam", cam_data))
    aim = link(bpy.data.objects.new("Aim", None))
    tc = cam.constraints.new("TRACK_TO")
    tc.target = aim
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"
    scene.camera = cam

    def sph(az, el, dist, tgt):
        az, el = math.radians(az), math.radians(el)
        return (tgt[0] + dist * math.cos(el) * math.cos(az), tgt[1] + dist * math.cos(el) * math.sin(az),
                tgt[2] + dist * math.sin(el))

    def lerp3(a, b, w):
        return tuple(x + (y - x) * w for x, y in zip(a, b))

    HOOK_POSE = (-90 + 8 * side, 60, 12.8)  # az, el, dist: slightly tilted so the chain has depth

    def dz_at(t):  # vertical spacing between circles (the 3D tower)
        return keyed(t, [(0.0, 0.010), (2.2, 0.0), (35.0, 0.0), (37.5, 0.034), (41.0, 0.034), (44.2, 0.010)])

    def camera(t, pen_pos):
        if t < 2.2:
            az, el, dist = HOOK_POSE
            return sph(az + 3 * side * t / 2.2, el, dist, (0, 0, 0)), (0, 0, 0)
        if t < 19.0:  # near top-down, framing the whole drawing; small drift
            u = (t - 2.2) / 16.8
            loc = sph(-90 + side * (2 + 4 * u), 86, 14.0, (0, 0, 0))
            if t < 3.2:  # ease from the hook pose
                w = smoother((t - 2.2) / 1.0)
                az, el, dist = HOOK_POSE
                loc = lerp3(sph(az + 3 * side, el, dist, (0, 0, 0)), loc, w)
            return loc, (0, 0, 0)
        base_loc = sph(-90 + side * 6, 86, 14.0, (0, 0, 0))
        if t < 33.5:  # dive into the pen tip and back out
            w = keyed(t, [(21.0, 0.0), (24.5, 1.0), (28.5, 1.0), (32.0, 0.0)])
            near = (pen_pos[0], pen_pos[1], pen_pos[2])
            loc = lerp3(base_loc, sph(-90 + side * 10, 80, 4.6, near), w)
            return loc, lerp3((0, 0, 0), near, w)
        tower = (0, 0, N_MAX * 0.034 * 0.45)
        w = keyed(t, [(33.5, 0.0), (37.0, 1.0), (40.5, 1.0), (44.2, 0.0)])
        az = -90 + side * (6 + 60 * smoothstep((t - 33.5) / 7.0)) if t < 40.5 else None
        if az is None:
            az = -90 + side * 66
        side_loc = sph(az, 18, 12.5, tower)
        az0, el0, d0 = HOOK_POSE
        end_w = smoother((t - 40.5) / 3.7)
        hook_loc = sph(az0, el0, d0, (0, 0, 0))
        loc = lerp3(lerp3(base_loc, side_loc, w), hook_loc, end_w) if t >= 40.5 else lerp3(base_loc, side_loc, w)
        tgt = lerp3((0, 0, 0), tower, w)
        return loc, tgt

    state = {}

    def pose(f):
        t = (f - 1) / fps / k_t
        si, ph = phase_at(t)
        n = STAGES[si][0]
        dz = dz_at(t)
        c = complex(dc)
        for i in range(N_MAX):
            r, a = rings[i], arms[i]
            if i < n:
                kk, coef = terms[i]
                rad = abs(coef)
                ang = math.atan2(coef.imag, coef.real) + 2 * math.pi * kk * ph
                zc = i * dz
                r.location = (c.real, c.imag, zc)
                r.scale = (1.0, 1.0, 1.0)
                a.location = (c.real, c.imag, zc)
                a.rotation_euler = (0, 0, ang)
                th = max(0.0018, 0.010 * min(1.0, rad * 4))
                a.scale = (rad, th, th)
                c += coef * cmath.exp(2j * math.pi * kk * ph)
            else:
                r.scale = a.scale = (1e-5, 1e-5, 1e-5)
        top = n * dz
        pen.location = (c.real, c.imag, top)
        ps = 1.0 - 0.75 * keyed(t, [(21.0, 0.0), (24.5, 1.0), (28.5, 1.0), (32.0, 0.0)])
        pen.scale = (ps, ps, ps)
        for nn, o in traces.items():
            o.location = (0, 0, top)
            o.data.bevel_factor_end = max(0.0005, ph) if nn == n else 0.0
            if si in (0, 5) and nn == n:
                o.data.bevel_factor_end = 1.0
            o.hide_render = nn != n
            o.data.bevel_depth = 0.011 - 0.006 * keyed(t, [(21.0, 0.0), (24.5, 1.0), (28.5, 1.0), (32.0, 0.0)])
        target.location = (0, 0, top - 0.01)
        loc, tgt = camera(t, tuple(pen.location))
        cam.location = loc
        aim.location = tgt
        cam_data.lens = 30 if not (21.0 <= t <= 32.0) else 30 + 10 * keyed(t, [(21.0, 0), (24.5, 1), (28.5, 1),
                                                                                (32.0, 0)])
        state["t"] = t

    FRAME_HOOKS.append(pose)
    pose(1)

    # ---- overlay
    def T(x):
        return x * k_t

    counts = []
    for f in range(1, frames + 1):
        counts.append(STAGES[phase_at((f - 1) / fps / k_t)[0]][0])
    beats = [
        {"t0": T(2.5), "t1": T(6.8), "style": "kicker", "text": "1 SPINNING CIRCLE", "y": 1500},
        {"t0": T(7.9), "t1": T(12.4), "style": "kicker", "text": "ADD A CIRCLE ON ITS TIP", "y": 1500},
        {"t0": T(13.3), "t1": T(18.4), "style": "kicker", "text": "10 CIRCLES: ALMOST", "y": 1500},
        {"t0": T(22.0), "t1": T(28.0), "style": "kicker", "text": "TINY ONES = SHARP CORNERS", "y": 1500},
        {"t0": T(35.0), "t1": T(40.0), "style": "badge", "text": "A FOURIER SERIES", "sub": "Fourier, 1822",
         "y": 1460, "color": pal[3]},
        {"t0": T(40.6), "t1": T(44.4), "style": "kicker", "text": "ANY SHAPE. JUST CIRCLES.", "y": 1500},
    ]
    readouts = [{"t0": T(2.3), "t1": T(44.6), "values": counts, "fmt": "{:d}", "y": 330, "size": 120,
                 "color": pal[3], "label": "CIRCLES"}]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [1, 3, 10, 100, 1822],
        "summary": ("A chain of spinning circles, each riding on the last, traces pi with its pen: 1 circle draws "
                    "a loop, 3 a blob, 10 a rough pi, 100 a sharp pi. The camera dives into the tiny circles at "
                    "the tip, then the chain rises into a 3D tower."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.2),
        "intro": "question",
        "minimal": True,
    }
