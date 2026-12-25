"""Can spinning circles draw Christmas? (~45 s, hook-first loop, Christmas special).

The Fourier circles from the pi video draw four Christmas shapes, each with more circles: an ornament (20), a candy
cane (40), a star (60) and a tree (100). Each finished outline fills in (red bauble, striped cane, gold star, green
tree); the first three park at the top, then fly onto the tree, the lights twinkle and snow falls.
The final lit tree is frame 1 and the last frame, so replays loop.
"""
import cmath
import math
import random

import bpy
import numpy as np

from studio_rig import FRAME_HOOKS, assign, link, make_emissive_material, setup_studio, smooth

META = {
    "id": "christmas_circles",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "Can Spinning Circles Draw Christmas?",
    "default_hook": "WATCH THE PEN",
    "default_payoff": "Enough spinning circles can trace any closed shape",
    "default_caption": ("Can spinning circles draw Christmas? Stack circles end to end and the last one traces a "
                        "shape: 20 circles draw an ornament, 40 a candy cane, 60 a star and 100 a whole tree. It's a "
                        "Fourier series, an idea from 1822. Merry Christmas! #christmas #math #satisfying #science"),
    "facts": [
        "Each circle spins at a whole-number speed and rides on the end of the one before it; the pen on the last "
        "circle traces the shape.",
        "20 circles draw the ornament, 40 the candy cane, 60 the star and 100 the tree.",
        "Bigger circles draw the overall shape; tiny fast circles add the sharp corners.",
        "This idea is called a Fourier series, after Joseph Fourier, who published it in 1822.",
        "Any closed drawing can be traced this way with enough circles.",
    ],
    "variants": {"orbit": ["left", "right"]},
    "loop": True,
}

M = 1024
SIZE = 3.4
DUR = 45.0
GOLD = "#FCD34D"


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


# ------------------------------------------------------------------ shapes (closed outlines)
def _ornament():
    pts = [(0.28, 0.96), (0.28, 1.22), (-0.28, 1.22), (-0.28, 0.96)]
    a0, a1 = math.radians(106.3), math.radians(73.7) + 2 * math.pi
    for i in range(120):
        a = a0 + (a1 - a0) * i / 119
        pts.append((math.cos(a), math.sin(a)))
    return pts


def _cane():
    c = [(0.45, -1.9), (0.45, 0.55)]
    for i in range(1, 40):
        a = math.pi * i / 39
        c.append((0.45 * math.cos(a), 0.55 + 0.45 * math.sin(a)))
    c.append((-0.45, 0.2))
    w = 0.17
    left, right = [], []
    for i, (x, y) in enumerate(c):
        a, b = c[max(0, i - 1)], c[min(len(c) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1
        nx, ny = -dy / n, dx / n
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def _star():
    pts = []
    for i in range(10):
        a = math.pi / 2 + math.pi * i / 5
        r = 1.0 if i % 2 == 0 else 0.42
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def _tree():
    return [(-0.18, -1.5), (0.18, -1.5), (0.18, -1.2), (0.95, -1.2), (0.38, -0.48), (0.74, -0.48), (0.27, 0.22),
            (0.53, 0.22), (0.0, 1.12), (-0.53, 0.22), (-0.27, 0.22), (-0.74, -0.48), (-0.38, -0.48), (-0.95, -1.2),
            (-0.18, -1.2)]


SHAPES = [  # (name, outline, circles, start, draw end, park time)
    ("ornament", _ornament, 20, 2.8, 7.0, 8.2),
    ("cane", _cane, 40, 8.5, 13.6, 14.7),
    ("star", _star, 60, 15.0, 20.0, 21.0),
    ("tree", _tree, 100, 21.3, 35.5, None),
]
POP = 0.8  # seconds over which a shape's circles appear one by one (the counter counts up with them)
HOOK_END, SHRINK_END = 2.2, 2.8  # the hook tree shrinks away between these, then the ornament starts
SCALE = {"ornament": 1.0, "cane": 1.0, "star": 1.0, "tree": 1.0}


def resample(poly, height):
    P = np.array(poly + poly[:1], dtype=float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s = np.linspace(0, d[-1], M, endpoint=False)
    x, y = np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])
    z = (x - x.mean()) + 1j * (y - y.mean())
    return z * (height / (y.max() - y.min()))


def coefficients(z, n):
    C = np.fft.fft(z) / M
    k = np.fft.fftfreq(M, 1 / M).astype(int)
    order = [i for i in np.argsort(-np.abs(C)) if k[i] != 0][:n]
    return [(int(k[i]), complex(C[i])) for i in order], complex(C[0])


def fill_material(kind):
    m = bpy.data.materials.new(f"Fill_{kind}")
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.25
    col = {"ornament": (0.75, 0.04, 0.05), "star": (1.0, 0.72, 0.15), "tree": (0.04, 0.38, 0.12)}.get(kind)
    if kind == "cane":  # red and white stripes
        tc = n.new("ShaderNodeTexCoord")
        wv = n.new("ShaderNodeTexWave")
        wv.inputs["Scale"].default_value = 1.6
        wv.inputs["Distortion"].default_value = 0.0
        wv.bands_direction = "DIAGONAL"
        L.new(tc.outputs["Object"], wv.inputs["Vector"])
        rp = n.new("ShaderNodeValToRGB")
        rp.color_ramp.interpolation = "CONSTANT"
        rp.color_ramp.elements[0].color = (0.85, 0.03, 0.04, 1)
        rp.color_ramp.elements[1].position = 0.5
        rp.color_ramp.elements[1].color = (0.95, 0.93, 0.9, 1)
        L.new(wv.outputs["Fac"], rp.inputs["Fac"])
        L.new(rp.outputs["Color"], b.inputs["Base Color"])
        L.new(rp.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.6
    else:
        b.inputs["Base Color"].default_value = (*col, 1)
        b.inputs["Emission Color"].default_value = (*col, 1)
        b.inputs["Emission Strength"].default_value = {"ornament": 0.8, "star": 3.0, "tree": 0.5}[kind]
        if kind == "ornament":
            b.inputs["Metallic"].default_value = 0.6
    return m


def fill_object(name, z, mat):
    cd = bpy.data.curves.new(name, "CURVE")
    cd.dimensions = "2D"
    cd.fill_mode = "BOTH"
    cd.extrude = 0.02
    sp = cd.splines.new("POLY")
    pts = z[::4]
    sp.points.add(len(pts) - 1)
    for j, w in enumerate(pts):
        sp.points[j].co = (w.real, w.imag, 0.0, 1.0)
    sp.use_cyclic_u = True
    o = link(bpy.data.objects.new(name, cd))
    assign(o, mat)
    return o


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    side = 1.0 if p.get("orbit", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.8)
    frames = scene.frame_end
    rnd = random.Random(7)

    ring_m = make_emissive_material("RingMat", (0.10, 0.65, 1.0), 2.2)
    arm_m = make_emissive_material("ArmMat", (0.85, 0.90, 1.0), 1.6)
    pen_m = make_emissive_material("PenMat", (1.0, 0.8, 0.3), 14.0, core_white=0.5)
    trace_m = make_emissive_material("TraceMat", (1.0, 0.75, 0.2), 6.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.0, depth=1.0, location=(0.5, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    arm_src = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    shapes = []
    for name, fn, n, t0, t1, tpark in SHAPES:
        height = SIZE * (1.15 if name == "tree" else 0.85)
        z = resample(fn(), height)
        terms, dc = coefficients(z, n)
        rings, arms = [], []
        for i in range(n):
            rad = abs(terms[i][1])
            bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=max(0.0025, min(0.012, rad * 0.1)),
                                             major_segments=96 if rad > 0.1 else 40, minor_segments=6)
            r = bpy.context.active_object
            a = link(bpy.data.objects.new(f"Arm_{name}{i}", arm_src.data))
            assign(r, ring_m)
            assign(a, arm_m)
            rings.append(r)
            arms.append(a)

        def tip(ph, terms=terms, dc=dc):
            w = dc
            for kk, c in terms:
                w += c * cmath.exp(2j * math.pi * kk * ph)
            return w
        pts = [tip(j / 900) for j in range(901)]
        cd = bpy.data.curves.new(f"Trace_{name}", "CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.014
        cd.bevel_resolution = 2
        cd.bevel_factor_mapping_end = "SPLINE"
        sp = cd.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for j, w in enumerate(pts):
            sp.points[j].co = (w.real, w.imag, 0.01, 1.0)
        trace = link(bpy.data.objects.new(f"Trace_{name}", cd))
        assign(trace, trace_m)
        group = link(bpy.data.objects.new(f"Group_{name}", None))
        trace.parent = group
        fill = fill_object(f"Fill_{name}", np.array(pts[:-1]), fill_material(name))
        fill.parent = group
        shapes.append({"name": name, "n": n, "t0": t0, "t1": t1, "park": tpark, "terms": terms, "dc": dc,
                       "rings": rings, "arms": arms, "trace": trace, "fill": fill, "group": group, "z": z})
    bpy.data.objects.remove(arm_src)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, segments=24, ring_count=12)
    pen = smooth(bpy.context.active_object)
    assign(pen, pen_m)

    tree = shapes[3]
    # where the first three end up: parked at the top while the tree is drawn, then on the tree
    PARK = {"ornament": ((-1.75, 1.75, 0.05), 0.26), "cane": ((-1.75, 0.35, 0.05), 0.24),
            "star": ((1.75, 1.75, 0.05), 0.26)}
    tz = tree["z"]
    top_y = float(tz.imag.max())
    ON_TREE = {"ornament": ((-0.42, -0.55, 0.06), 0.2), "cane": ((0.5, -1.2, 0.06), 0.2),
               "star": ((0.0, top_y + 0.22, 0.07), 0.3)}

    # lights on the tree: points inside the outline, four colours that twinkle
    from matplotlib.path import Path as MPath
    poly = MPath(np.c_[tz.real, tz.imag])
    light_mats = [make_emissive_material(f"Light{i}", c, 0.0) for i, c in
                  enumerate([(1.0, 0.15, 0.1), (1.0, 0.75, 0.2), (0.2, 0.5, 1.0), (0.3, 1.0, 0.4)])]
    lights = []
    while len(lights) < 46:
        x, y = rnd.uniform(-1.3, 1.3), rnd.uniform(-1.5, top_y - 0.25)
        if poly.contains_point((x, y)) and y > -1.45:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, segments=12, ring_count=6, location=(x, y, 0.05))
            o = smooth(bpy.context.active_object)
            mi = len(lights) % 4
            assign(o, light_mats[mi])
            o.parent = tree["group"]  # shrinks away with the hook tree
            lights.append(o)

    # falling snow (wraps exactly once per video so the loop is seamless)
    snow_m = make_emissive_material("Snow", (0.85, 0.92, 1.0), 1.2)
    flakes = []
    for i in range(220):
        x, y0 = rnd.uniform(-3.4, 3.4), rnd.uniform(-5.0, 5.0)
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rnd.uniform(0.012, 0.03), subdivisions=1,
                                              location=(x, y0, rnd.uniform(-1.5, -0.3)))
        o = bpy.context.active_object
        assign(o, snow_m)
        flakes.append((o, x, y0, rnd.uniform(0, 6.28)))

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

    HOOK = sph(-90 + 10 * side, 66, 14.5, (0, 0.5, 0))
    TOP = sph(-90 + 4 * side, 87, 15.5, (0, 0.5, 0))

    def phase(sh, t):
        if sh["name"] == "tree":
            if t < 2.2:
                return 0.8 + 0.2 * t / 2.2
            if t >= 37.0:
                return 0.8 * (t - 37.0) / 8.0
        u = (t - sh["t0"] - POP) / (sh["t1"] - sh["t0"] - POP)
        if sh["name"] == "tree":  # slow down in the middle for the close-up
            u = min(1.0, max(0.0, u))
            return u + 0.6 * math.sin(2 * math.pi * u) / (2 * math.pi)
        return min(1.0, max(0.0, u))

    def nvis(sh, t):
        """How many of a shape's circles are on screen (they pop in, biggest first)."""
        if sh["name"] == "tree" and (t < HOOK_END or t >= 37.0):
            return sh["n"]
        k = (t - sh["t0"]) / POP
        return sh["n"] if k >= 1 else max(1, int(math.ceil(sh["n"] * smoothstep(k))))

    def shrink(t):
        return 1.0 if t < HOOK_END else max(1e-5, 1.0 - smoother((t - HOOK_END) / (SHRINK_END - HOOK_END)))

    def active(t):
        if t < SHRINK_END or t >= 37.0:
            return tree
        for sh in shapes:
            if sh["t0"] <= t < (sh["park"] or 37.0) + 0.3:
                return sh
        return tree

    def pose(f):
        t = (f - 1) / fps / k_t
        act = active(t)
        ph = phase(act, t)
        sk = shrink(t)
        any_drawing = False
        for sh in shapes:
            is_act = sh is act
            drawing = is_act and (t < HOOK_END or t >= 37.0 or sh["t0"] <= t <= sh["t1"] + 0.6)
            any_drawing = any_drawing or drawing
            nv = nvis(sh, t)
            c = complex(sh["dc"])
            for i in range(sh["n"]):
                r, a = sh["rings"][i], sh["arms"][i]
                if drawing and i < nv:
                    kk, coef = sh["terms"][i]
                    ang = math.atan2(coef.imag, coef.real) + 2 * math.pi * kk * ph
                    r.location = a.location = (c.real, c.imag, 0.02)
                    r.scale = (1, 1, 1)
                    a.rotation_euler = (0, 0, ang)
                    th = max(0.0018, 0.010 * min(1.0, abs(coef) * 4))
                    a.scale = (abs(coef), th, th)
                    c += coef * cmath.exp(2j * math.pi * kk * ph)
                else:
                    r.scale = a.scale = (1e-5, 1e-5, 1e-5)
            if drawing:
                pen.location = (c.real, c.imag, 0.03)
            # trace / fill / where the group sits
            g = sh["group"]
            name = sh["name"]
            if name == "tree":
                early = t < SHRINK_END
                sh["trace"].data.bevel_factor_end = 1.0 if (early or t >= 37.0) else max(0.0005, ph)
                sh["trace"].hide_render = not (early or t >= sh["t0"])
                fa = 1.0 if (early or t >= 36.0) else 0.0
                sh["fill"].scale = (fa, fa, fa)
                g.location, gs = (0, 0, 0), (sk if early else 1.0)
            else:
                started = t >= sh["t0"] or t < SHRINK_END or t >= 37.0
                sh["trace"].hide_render = not started
                sh["trace"].data.bevel_factor_end = max(0.0005, ph) if t >= sh["t0"] else 1.0
                filled = t >= sh["t1"] + 0.2 or t < 2.2
                fa = smoothstep((t - sh["t1"] - 0.2) / 0.6) if t >= sh["t0"] else (1.0 if t < SHRINK_END else 0.0)
                sh["fill"].scale = (1, 1, 1) if fa > 0.02 else (1e-5, 1e-5, 1e-5)
                (pk, ps), (tk, ts) = PARK[name], ON_TREE[name]
                if t < SHRINK_END:  # on the hook tree, shrinking away with it
                    g.location, gs = tuple(x * sk for x in tk), ts * sk
                elif t >= 39.0:
                    g.location, gs = tk, ts
                elif t < sh["t0"]:
                    g.location, gs = (0, 0, -50), 1e-5
                elif t < sh["park"]:
                    g.location, gs = (0, 0, 0), 1.0
                elif t < 37.0:
                    w = smoother((t - sh["park"]) / 0.8)
                    g.location, gs = lerp3((0, 0, 0), pk, w), 1.0 + (ps - 1.0) * w
                else:
                    w = smoother((t - 37.0 - 0.4 * ["ornament", "cane", "star"].index(name)) / 1.2)
                    g.location, gs = lerp3(pk, tk, w), ps + (ts - ps) * w
            g.scale = (gs, gs, gs)
        pen.scale = (1, 1, 1) if any_drawing else (1e-5, 1e-5, 1e-5)
        # lights: off until the tree is decorated, then twinkle (seamless over 45 s)
        on = 1.0 if (t < SHRINK_END or t >= 39.5) else 0.0
        for i, m in enumerate(light_mats):
            node = m.node_tree.nodes.get("Principled BSDF")
            tw = 0.5 + 0.5 * math.sin(2 * math.pi * (t / 1.5 + i / 4))
            node.inputs["Emission Strength"].default_value = on * (2.0 + 7.0 * tw)
        for o in lights:
            o.scale = (on, on, on) if on else (1e-5, 1e-5, 1e-5)
        for o, x, y0, phs in flakes:
            y = ((y0 - 10.0 * t / DUR) + 5.0) % 10.0 - 5.0  # falls 10 units per video, wraps once
            o.location = (x + 0.12 * math.sin(phs + 2 * math.pi * 2 * t / DUR), y, o.location[2])
        # camera: tilted hook, top-down while drawing, a close-up on the pen mid-tree, back to the hook
        if t < 2.2:
            loc, tgt = HOOK, (0, 0.5, 0)
        elif t < 3.2:
            w = smoother(t - 2.2)
            loc, tgt = lerp3(HOOK, TOP, w), (0, 0.5 * (1 - w), 0)
        elif t < 37.0:
            w = keyed(t, [(26.0, 0.0), (28.5, 1.0), (31.5, 1.0), (34.0, 0.0)])
            near = tuple(pen.location)
            loc = lerp3(sph(-90 + 4 * side, 87, 13.5, (0, 0.2, 0)), sph(-90 + 12 * side, 76, 4.2, near), w)
            tgt = lerp3((0, 0.2, 0), near, w)
        else:
            w = smoother((t - 41.0) / 3.6)
            loc = lerp3(sph(-90 + 4 * side, 87, 15.0, (0, 0.5, 0)), HOOK, w)
            tgt = (0, 0.5 * (1 - w) + 0.5 * w, 0)
        cam.location, aim.location = loc, tgt
        cam_data.lens = 32

    FRAME_HOOKS.append(pose)
    pose(1)

    # ---- overlay
    def T(x):
        return x * k_t

    counts = []
    for f in range(1, frames + 1):
        tt = (f - 1) / fps / k_t
        counts.append(nvis(active(tt), tt))
    beats = [
        {"t0": T(3.0), "t1": T(7.8), "style": "kicker", "text": "20 CIRCLES: AN ORNAMENT", "y": 1500,
         "color": "#FCA5A5"},
        {"t0": T(8.8), "t1": T(14.4), "style": "kicker", "text": "40 CIRCLES: A CANDY CANE", "y": 1500},
        {"t0": T(15.3), "t1": T(20.8), "style": "kicker", "text": "60 CIRCLES: A STAR", "y": 1500, "color": GOLD},
        {"t0": T(21.6), "t1": T(25.8), "style": "kicker", "text": "100 CIRCLES: THE TREE", "y": 1500,
         "color": "#86EFAC"},
        {"t0": T(26.5), "t1": T(33.5), "style": "kicker", "text": "TINY CIRCLES = SHARP CORNERS", "y": 1430},
        {"t0": T(35.8), "t1": T(39.4), "style": "badge", "text": "A FOURIER SERIES", "sub": "Fourier, 1822",
         "y": 1460, "color": GOLD},
        {"t0": T(39.8), "t1": T(44.4), "style": "badge", "text": "MERRY CHRISTMAS", "y": 1460, "color": "#FCA5A5"},
    ]
    readouts = [{"t0": T(SHRINK_END), "t1": T(35.6), "values": counts, "fmt": "{:d}", "y": 330, "size": 120,
                 "color": GOLD, "label": "CIRCLES"},
                {"t0": T(SHRINK_END + 0.4), "t1": T(26.0), "values": ["MOST ARE TOO TINY TO SEE (YET)"] * frames,
                 "fmt": "{}", "y": 560, "size": 28, "color": "#CBD5E1"}]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [20, 40, 60, 100, 1822],
        "summary": ("Spinning circles stacked end to end draw an ornament (20 circles), a candy cane (40), a star "
                    "(60) and a Christmas tree (100); the ornaments fly onto the tree and it lights up."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.2),
        "intro": "question",
        "minimal": True,
    }
