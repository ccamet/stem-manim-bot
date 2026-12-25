"""How many dominoes until one is taller than Mount Everest? (~50 s, hook-first loop, the domino amplifier).

A falling domino can knock over one about 1.5 times its size (Lorne Whitehead, American Journal of Physics, 1983).
Here every domino is 1.5x the one before, starting from 5 mm (0.2 in): domino n is 5 mm x 1.5^(n-1) tall:
    #9   12.8 cm (5.0 in): taller than a soda can (12.2 cm)
    #16  2.19 m (7.2 ft): taller than a grown-up
    #19  7.39 m (24 ft): taller than a house
    #23  37.4 m (123 ft): a 12-storey building
    #31  959 m (3,146 ft): taller than the tallest building on Earth (Burj Khalifa, 828 m / 2,717 ft)
    #37  10.9 km (35,829 ft): taller than Mount Everest (8,849 m / 29,032 ft)
Each domino (thickness 0.16 h, gaps 0.55 h) is simulated as a rigid slab tipping about its front edge under gravity
(9.81 m/s^2); when its top edge reaches the next one it hands over a push and then leans on it. Small dominoes fall
in a blink and big ones slowly (fall time grows with the square root of size), so the video speeds time up as the
chain grows, with the real elapsed time and the speed-up on screen: the whole chain takes about 6 real minutes.
Frame 1 shows domino #37 falling next to Everest; the video ends on the same moment, so replays loop.
"""
import bisect
import math
import random

import bpy

from studio_rig import add_box, add_cylinder_between, add_sphere, assign, link, set_linear, setup_studio, smooth

G = 9.81
K = 1.5
N = 37
H0 = 0.005
TH = 0.16      # thickness / height
WID = 0.5      # width / height
GAPF = 0.55    # gap / height of the domino before
C_PUSH = 0.95
FT = 3.28084
MILESTONES = {  # domino index (1-based): kicker
    9: "TALLER THAN A SODA CAN",
    16: "TALLER THAN A GROWN-UP",
    19: "TALLER THAN A HOUSE",
    23: "AS TALL AS A 12-STORY BUILDING",
    31: "TALLER THAN THE TALLEST BUILDING ON EARTH",
    37: "TALLER THAN MOUNT EVEREST",
}

META = {
    "id": "domino_tower",
    "style": "deep_space",
    "mood": "counting_up",
    "equation": "",
    "default_title": "How Many Dominoes Until One Is Taller Than Everest?",
    "default_hook": "1.5X",
    "default_payoff": "37 dominoes, starting from one smaller than a grain of rice",
    "default_caption": ("A domino can knock over one about 1.5 times bigger. Start with one 0.2 inches tall and make "
                        "each one 1.5x the last: #9 beats a soda can, #16 is taller than you, #31 tops the tallest "
                        "building on Earth and #37 is taller than Mount Everest. #physics #dominoes #science "
                        "#satisfying"),
    "facts": [
        "A falling domino can knock over a domino about 1.5 times bigger (physicist Lorne Whitehead, 1983).",
        "The first domino is 5 mm (0.2 in) tall and each one is 1.5 times taller than the one before.",
        "Domino #9 is 5 inches tall, taller than a soda can.",
        "Domino #16 is 7.2 ft tall, taller than a grown-up.",
        "Domino #19 is 24 ft tall, taller than a house.",
        "Domino #23 is 123 ft tall, as tall as a 12-story building.",
        "Domino #31 is 3,146 ft tall, taller than the Burj Khalifa (2,717 ft), the tallest building on Earth.",
        "Domino #37 is 35,829 ft tall, taller than Mount Everest (29,032 ft).",
        "Small dominoes fall in a blink and big ones slowly, so the video speeds up time as the chain grows; the "
        "whole chain takes about 6 minutes.",
    ],
    "variants": {"ground": ["salt_flat"]},
    "loop": True,
}


def heights():
    return [H0 * K ** i for i in range(N)]


def layout():
    hs = heights()
    xs = [0.0]  # x of each domino's front-bottom edge (its pivot)
    for i in range(1, N):
        xs.append(xs[-1] + GAPF * hs[i - 1] + TH * hs[i])
    return hs, xs


def simulate():
    """Rigid-slab chain: returns (hs, xs, t_hit, samples) with samples[i] = list of (t, theta) while falling."""
    hs, xs = layout()
    th = [0.0] * N
    om = [0.0] * N
    state = ["up"] * N
    t_hit = [None] * N
    free_hist = [[] for _ in range(N)]
    om[0] = 1.2 * math.sqrt(G / hs[0])
    state[0] = "free"
    t_hit[0] = 0.0
    t = 0.0
    nxt_log = [0.0] * N
    while True:
        act = [i for i in range(N) if state[i] == "free"]
        if not act or t > 3000:
            break
        dt = 0.002 * math.sqrt(hs[min(act)] / G)
        for i in act:
            h = hs[i]
            d = TH * h
            ln = math.hypot(h, d)
            a = math.atan2(d, h)
            om[i] += (3 * G / (2 * ln)) * math.sin(th[i] - a) * dt
            th[i] += om[i] * dt
            if t >= nxt_log[i]:
                free_hist[i].append((t, th[i]))
                nxt_log[i] = t + 0.02 * math.sqrt(h / G)
            if i + 1 < N and state[i + 1] == "up":
                gap = xs[i + 1] - TH * hs[i + 1] - xs[i]
                if h * math.sin(th[i]) >= gap:
                    h2 = hs[i + 1]
                    om[i + 1] = C_PUSH * om[i] * (h * math.cos(th[i])) / h2 * math.sqrt(h / h2)
                    state[i + 1] = "free"
                    t_hit[i + 1] = t
                    state[i] = "lean"
                    free_hist[i].append((t, th[i]))
            if th[i] >= math.pi / 2 - 0.03:
                th[i] = math.pi / 2 - 0.03
                state[i] = "down"
                free_hist[i].append((t, th[i]))
        t += dt
    return hs, xs, t_hit, free_hist, t


_TCACHE = {}


def interp(hist, t):
    if not hist:
        return 0.0
    if t <= hist[0][0]:
        return 0.0 if t < hist[0][0] else hist[0][1]
    if t >= hist[-1][0]:
        return hist[-1][1]
    key = id(hist)
    if key not in _TCACHE:
        _TCACHE[key] = [h[0] for h in hist]
    j = bisect.bisect_right(_TCACHE[key], t) - 1
    (t0, a0), (t1, a1) = hist[j], hist[j + 1]
    return a0 + (a1 - a0) * (t - t0) / max(1e-12, t1 - t0)


def lean_angle(i, th_next, hs, xs, th_min):
    """Angle of domino i resting its top-front edge on the back face of domino i+1 (tilted th_next)."""
    h = hs[i]
    h2 = hs[i + 1]
    d2 = TH * h2
    s, c = math.sin(th_next), math.cos(th_next)
    bx, bz = xs[i + 1] - d2 * c, d2 * s  # back-bottom corner of i+1, after tilting about its pivot
    dx, dz = s, c                         # up along its back face

    def side(a):
        cx, cz = xs[i] + h * math.sin(a), h * math.cos(a)
        return dx * (cz - bz) - dz * (cx - bx)  # > 0: behind the face

    lo, hi = th_min, math.pi / 2 - 0.03
    if side(hi) > 0:
        return hi
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if side(mid) > 0:
            lo = mid
        else:
            hi = mid
    return lo


def fmt_height(m):
    inch = m * 39.3701
    if inch < 12:
        return f"{inch:.1f} in"
    ft = m * FT
    if ft < 100:
        return f"{ft:.1f} ft"
    return f"{ft:,.0f} ft"


def mat(name, color, rough=0.5, metal=0.0, coat=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    try:
        b.inputs["Coat Weight"].default_value = coat
    except KeyError:
        pass
    return m


PIPS = {0: [], 1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
        4: [(-1, -1), (1, 1), (-1, 1), (1, -1)], 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)],
        6: [(-1, -1), (1, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]}


def make_domino(i, h, rng):
    """An ivory domino, 1 x 0.5 x 0.16 of its height, with black pips on the back face (seen from -y and from behind
    the chain), its front-bottom edge at the root, falling towards +x."""
    ivory = mat("Ivory", (0.92, 0.89, 0.8), 0.25, coat=0.7)
    black = mat("Pip", (0.02, 0.02, 0.02), 0.3)
    root = link(bpy.data.objects.new(f"Domino{i + 1}", None))
    d, w = TH, WID
    body = add_box(f"DomBody{i + 1}", (-d / 2, 0, 0.5), (d, w, 1.0), ivory, 0.025)
    parts = [body]
    # a centre line and pips on both big faces (front +x and back -x)
    for fx in (0.002, -d - 0.002):
        parts.append(add_box("Line", (fx, 0, 0.5), (0.006, w * 0.8, 0.014), black))
    top, bot = rng.randint(1, 6), rng.randint(0, 6)
    for half, n in ((0.75, top), (0.25, bot)):
        for (a, b) in PIPS[n]:
            y = a * 0.13
            z = half + b * 0.13
            p = add_cylinder_between("Pip", (-d - 0.004, y, z), (-d + 0.006, y, z), 0.04, black, 12)
            parts.append(p)
            p2 = add_cylinder_between("PipF", (0.004, y, z), (-0.006, y, z), 0.04, black, 12)
            parts.append(p2)
    for o in parts:
        o.parent = root
    root.scale = (h, h, h)
    return root


def salt_material(name, scale):
    """Pale salt-flat crust with dark cracks (Voronoi edges)."""
    gm = bpy.data.materials.new(name)
    gm.use_nodes = True
    n, lk = gm.node_tree.nodes, gm.node_tree.links
    b = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = scale
    lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.36, 0.32, 0.27, 1)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].color = (0.74, 0.69, 0.6, 1)
    ramp.color_ramp.elements[1].position = 0.06
    lk.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.002
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.35
    lk.new(ramp.outputs["Color"], mix.inputs[6])
    lk.new(nz.outputs["Color"], mix.inputs[7])
    lk.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    return gm


def build_world(hs, xs, rng):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("slide_rig", Path(__file__).with_name("slide_race.py"))
    sr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sr)
    # bright day sky
    w = bpy.context.scene.world
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(28)
        sky.sun_rotation = math.radians(240)
        sky.altitude = 100.0
    except (AttributeError, TypeError):
        pass
    bg.inputs["Strength"].default_value = 0.28
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(1.0)
    sun.color = (1.0, 0.96, 0.9)
    so = link(bpy.data.objects.new("Sun", sun))
    so.rotation_euler = (math.radians(62), 0, math.radians(-25))

    gm = salt_material("SaltFlat", 3.0)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=80000, location=(xs[-1] * 0.5, 0, 0))
    bpy.context.active_object.data.materials.append(gm)
    # a finer crack layer near the start so the tiny dominoes stand on real texture
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(1.0, 0, 0.0002))
    bpy.context.active_object.data.materials.append(salt_material("SaltFine", 60.0))

    props = []
    # 1: a coin and a steel ball next to the first domino
    coin = add_cylinder_between("Coin", (-0.01, 0.02, 0.0), (-0.01, 0.02, 0.0018), 0.012,
                                mat("Copper", (0.75, 0.45, 0.25), 0.3, metal=1.0), 48)
    props.append(coin)
    # 9: a soda can (12.2 cm), behind the chain
    x9 = xs[8]
    can = add_cylinder_between("Can", (x9 + 0.01, 0.09, 0), (x9 + 0.01, 0.09, 0.122), 0.033,
                               mat("CanRed", (0.75, 0.04, 0.05), 0.25, metal=0.7), 32)
    add_cylinder_between("CanTop", (x9 + 0.01, 0.09, 0.122), (x9 + 0.01, 0.09, 0.1235), 0.028,
                         mat("Alu", (0.8, 0.8, 0.82), 0.2, metal=1.0), 32)
    # 16: a grown-up (1.8 m)
    x16 = xs[15]
    sr.make_person("Adult", (x16 + 0.5, 1.6, 0), (0.15, 0.4, 0.8), rng, face=math.pi * 1.05)
    sr.make_person("Kid", (x16 - 1.2, 1.9, 0), (0.95, 0.5, 0.1), rng, face=math.pi * 0.9).scale = (0.7, 0.7, 0.7)
    # 19: a house (about 7 m to the ridge)
    x19 = xs[18]
    wall = mat("Wall", (0.85, 0.82, 0.75), 0.8)
    roofm = mat("Roof", (0.35, 0.12, 0.08), 0.7)
    add_box("House", (x19 + 2, 9, 2.4), (8, 7, 4.8), wall, 0.05)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=6.4, depth=2.6, location=(x19 + 2, 9, 6.1),
                                    rotation=(0, 0, math.pi / 4))
    rf = bpy.context.active_object
    rf.scale = (1.0, 0.85, 1.0)
    assign(rf, roofm)
    for k in range(3):
        add_box("Window", (x19 - 0.5 + 2.5 * k, 5.45, 2.6), (1.2, 0.1, 1.3), mat("Glass", (0.2, 0.3, 0.4), 0.05))
    add_box("Door", (x19 + 2, 5.45, 1.1), (1.1, 0.1, 2.2), mat("DoorWood", (0.3, 0.16, 0.08), 0.6))
    for k in range(3):
        sr.make_tree(f"YardTree{k}", (x19 - 6 + 5 * k, 15 + 2 * k, 0), 6 + 2 * k, rng)
    # 23: a 12-storey apartment block (about 37 m)
    x23 = xs[22]
    blk = mat("Concrete", (0.72, 0.7, 0.66), 0.8)
    glass = mat("BlueGlass", (0.15, 0.25, 0.35), 0.08, metal=0.3)
    add_box("Block", (x23 + 8, 40, 18.3), (24, 18, 36.6), blk, 0.1)
    for fl in range(12):
        add_box("Band", (x23 + 8, 30.95, 2.0 + fl * 3.05), (23.0, 0.2, 1.6), glass)
    # 31: the tallest building on Earth (828 m): a stepped needle tower, no logos
    x31 = xs[30]
    tower_m = mat("TowerGlass", (0.55, 0.62, 0.7), 0.12, metal=0.6)
    z = 0.0
    TX, TY = x31 + 250, 1100
    for k, (r, hh) in enumerate([(60, 150), (48, 140), (38, 130), (30, 120), (22, 100), (14, 80), (8, 60)]):
        add_cylinder_between(f"Tier{k}", (TX, TY, z), (TX, TY, z + hh), r, tower_m, 24)
        z += hh
    add_cylinder_between("Spire", (TX, TY, z), (TX, TY, 828), 3.0, tower_m, 12)
    # a small city around it
    for k in range(40):
        bx = TX + rng.uniform(-1200, 900)
        by = TY + rng.uniform(300, 1800)
        hgt = rng.uniform(40, 260)
        add_box("CityBlock", (bx, by, hgt / 2), (rng.uniform(40, 90), rng.uniform(40, 90), hgt),
                [blk, glass, tower_m][k % 3])
    # 37: Mount Everest (8,849 m) beside the last domino
    x37 = xs[36]
    peak_m = sr.rock_snow_material()

    def everest(x, y):
        from mathutils import Vector, noise
        r = math.hypot(x, y)
        base = 8849.0 * math.exp(-(r / 6500.0) ** 1.3) * max(0.0, 1.0 - (r / 14000.0) ** 4)
        ridge = noise.ridged_multi_fractal(Vector((x / 4000.0, y / 4000.0, 0.3)), 1.0, 2.0, 6, 1.0, 2.0)
        bumps = 300 * noise.noise(Vector((x / 900, y / 900, 2))) * min(1.0, base / 1500.0)
        return max(-30.0, base * (0.85 + 0.15 * ridge) + bumps) if r < 14000 else -30.0

    ex, ey = x37 - 2500, 16000
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=280, y_subdivisions=280, size=40000, location=(ex, ey, 0))
    ev = bpy.context.active_object
    ev.name = "Everest"
    for v in ev.data.vertices:
        v.co.z = everest(v.co.x, v.co.y)
    ev.data.update()
    smooth(ev)
    ev.data.materials.append(peak_m)
    # far ranges so the horizon isn't empty
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=200, y_subdivisions=200, size=160000, location=(x37, 30000, 0))
    far = bpy.context.active_object
    for v in far.data.vertices:
        from mathutils import Vector, noise
        rr = abs(v.co.y)
        gy = v.co.y + 30000
        v.co.z = -20.0 + max(0.0, (gy - 22000) / 30000) * 5000 * (0.4 + 0.6 * noise.ridged_multi_fractal(
            Vector((v.co.x / 9000, gy / 9000, 1.0)), 1.0, 2.0, 5, 1.0, 2.0))
    far.data.update()
    smooth(far)
    far.data.materials.append(peak_m)
    return (ex, ey, everest(0, 0))


def build(params=None):
    p = params or {}
    fps = int(p.get("fps", 24))
    rng = random.Random(11)
    hs, xs, t_hit, hist, t_end = simulate()
    # when each domino finishes falling (lies down), in sim time
    t_down = [h[-1][0] if h else t_end for h in hist]

    # ---------------- video time <-> sim time ----------------
    INTRO = 2.5          # hook (the giant falling next to Everest)
    PRE = 2.0            # close on domino #1 before the push
    knots = [(INTRO + PRE, 0.0)]   # (video, sim)
    v = INTRO + PRE
    for i in range(1, N):
        step = 2.4 if (i + 1) in MILESTONES else (0.75 if i < 30 else 0.9)
        v += step
        knots.append((v, t_hit[i]))
    v += 7.0
    knots.append((v, t_down[36] - 4.0))
    dur = v + 0.6
    vk = [k[0] for k in knots]
    sk = [k[1] for k in knots]

    def sim_t(vt):
        if vt <= vk[0]:
            return 0.0
        if vt >= vk[-1]:
            return sk[-1]
        j = bisect.bisect_right(vk, vt) - 1
        return sk[j] + (sk[j + 1] - sk[j]) * (vt - vk[j]) / (vk[j + 1] - vk[j])

    def rate(vt):
        j = max(0, min(len(vk) - 2, bisect.bisect_right(vk, vt) - 1))
        return (sk[j + 1] - sk[j]) / (vk[j + 1] - vk[j])

    HOOK_SIM = sk[-1] - 9.0   # the frame-1 moment: #37 mid-fall

    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.3, exposure=-0.55)
    frames = scene.frame_end
    ev = build_world(hs, xs, rng)
    doms = [make_domino(i, hs[i], rng) for i in range(N)]
    for i, d in enumerate(doms):
        d.location = (xs[i], 0, 0)
    ball = add_sphere("Ball", (-0.03, 0, 0.0045), 0.0045, mat("SteelBall", (0.85, 0.86, 0.9), 0.08, metal=1.0), 24, 12)

    # dust puffs where each big domino lands
    dust_m = mat("Dust", (0.88, 0.84, 0.76), 1.0)
    puffs = []
    for i in range(12, N):
        grp = []
        for k in range(6):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
            s = bpy.context.active_object
            s.name = f"Puff{i}_{k}"
            assign(s, dust_m)
            grp.append(s)
        puffs.append((i, grp))

    def angles(st):
        th = [0.0] * N
        for i in range(N):
            if t_hit[i] is None or st < t_hit[i]:
                th[i] = 0.0
            else:
                th[i] = interp(hist[i], st)
        # leaning ones rest on the next
        for i in range(N - 2, -1, -1):
            if t_hit[i + 1] is not None and st >= t_hit[i + 1]:
                th[i] = lean_angle(i, th[i + 1], hs, xs, th[i])
        return th

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.001
    cam_data.clip_end = 300000
    cam = link(bpy.data.objects.new("Cam", cam_data))
    scene.camera = cam
    aim = link(bpy.data.objects.new("Aim", None))
    tc = cam.constraints.new("TRACK_TO")
    tc.target = aim
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"

    def front(st):
        """Index (float) of the wave front at sim time st."""
        j = 0
        for i in range(N):
            if t_hit[i] is not None and st >= t_hit[i]:
                j = i
        if j + 1 < N and t_hit[j + 1] is not None:
            k = (st - t_hit[j]) / max(1e-9, t_hit[j + 1] - t_hit[j])
        else:
            k = min(1.0, (st - t_hit[j]) / max(1e-9, t_down[j] - t_hit[j]))
        return j + max(0.0, min(1.0, k))

    def cam_for(fi, swing=0.0):
        fi = min(fi, N - 1.0001)
        i0 = int(math.floor(fi))
        k = fi - i0
        i1 = min(N - 1, i0 + 1)
        hh = hs[i0] * (hs[i1] / hs[i0]) ** k
        xc = xs[i0] + (xs[i1] - xs[i0]) * k
        ang = math.radians(-38 + 16 * math.sin(swing))
        dist = 3.2 * hh
        loc = (xc + dist * math.cos(ang) * 0.6, dist * math.sin(ang), hh * 0.55)
        tgt = (xc + 0.4 * hh, 0, hh * 0.45)
        return loc, tgt

    smooth_f = None
    for f in range(1, frames + 1):
        vt = (f - 1) / fps
        hook = vt < INTRO or vt >= dur - 2.0
        if hook:
            st = HOOK_SIM + (vt if vt < INTRO else (vt - (dur - 2.0))) * 3.0
        else:
            st = sim_t(vt)
        th = angles(st)
        for i, d in enumerate(doms):
            d.rotation_euler = (0, th[i], 0)
            d.keyframe_insert("rotation_euler", frame=f)
        # the steel ball rolls into domino #1
        if vt < INTRO + PRE and not hook:
            u = max(0.0, (vt - INTRO - 0.8) / (PRE - 0.8))
            ball.location = (-0.03 + 0.0265 * u, 0, 0.0045)
        elif not hook:
            ball.location = (-0.0035 - 0.004 * min(1.0, (vt - INTRO - PRE) * 2), 0, 0.0045)
        ball.keyframe_insert("location", frame=f)
        for i, grp in puffs:
            ld = t_down[i]
            age = (st - ld) / (0.6 * math.sqrt(hs[i] / G) + 1e-9)
            for k, s in enumerate(grp):
                rr = random.Random(i * 13 + k)
                if 0 <= age < 1.4:
                    sc = hs[i] * (0.06 + 0.12 * age) * (0.7 + 0.6 * rr.random())
                    s.location = (xs[i] + hs[i] * (0.6 + 0.4 * rr.random()), hs[i] * (rr.random() - 0.5) * 0.7,
                                  sc * 0.4)
                    s.scale = (sc, sc, sc * 0.6)
                else:
                    s.scale = (0, 0, 0)
                s.keyframe_insert("location", frame=f)
                s.keyframe_insert("scale", frame=f)
        # camera
        if hook:
            loc = (xs[36] + 9000, -15000, 2600)
            tgt = (xs[36] - 1500, 3000, 4800)
            lens = 20
        elif vt < INTRO + PRE + 0.4:
            k = (vt - INTRO) / (PRE + 0.4)
            loc = (0.018 - 0.004 * k, -0.035, 0.012)
            tgt = (0.002, 0.0, 0.004)
            lens = 30
        else:
            fi = front(st)
            target_fi = fi + 0.35
            smooth_f = target_fi if smooth_f is None else smooth_f + (target_fi - smooth_f) * 0.25
            loc, tgt = cam_for(smooth_f, swing=vt * 0.35)
            lens = 24
            for n_ in MILESTONES:
                if n_ < 37 and vk[n_ - 1] - 0.3 <= vt < vk[n_ - 1] + 2.3:
                    k = min(1.0, (vt - vk[n_ - 1] + 0.3) / 0.6)
                    hh = hs[n_ - 1]
                    xc = xs[n_ - 1]
                    wide_loc = (xc + 2.2 * hh, -4.2 * hh, 0.9 * hh)
                    wide_tgt = (xc, 0.6 * hh * (3 if n_ == 31 else 1), 0.45 * hh)
                    loc = tuple(loc[a] + (wide_loc[a] - loc[a]) * k for a in range(3))
                    tgt = tuple(tgt[a] + (wide_tgt[a] - tgt[a]) * k for a in range(3))
            if smooth_f > 35.0:  # the last ones: pull far out to show Everest beside them
                k = min(1.0, (smooth_f - 35.0) / 1.2)
                far_loc = (xs[36] + 9000, -15000, 2600)
                far_tgt = (xs[36] - 1500, 3000, 4800)
                loc = tuple(loc[a] + (far_loc[a] - loc[a]) * k for a in range(3))
                tgt = tuple(tgt[a] + (far_tgt[a] - tgt[a]) * k for a in range(3))
                lens = 24 - 4 * k
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, kk in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(kk, frame=f)
        cam_data.clip_start = max(0.001, 0.02 * min(math.dist(loc, tgt), 4000) / 10)
        cam_data.keyframe_insert("clip_start", frame=f)

    for ob in doms + [cam, aim, cam_data, ball] + [s for _, g in puffs for s in g]:
        set_linear(ob)

    # ---------------- overlay ----------------
    top, sub, note = [""] * frames, [""] * frames, [""] * frames
    hits, levels, steps = [], [[0.0, 1]], []
    for f in range(1, frames + 1):
        vt = (f - 1) / fps
        hook = vt < INTRO or vt >= dur - 2.0
        st = HOOK_SIM if hook else sim_t(vt)
        j = 0
        for i in range(N):
            if t_hit[i] is not None and st >= t_hit[i]:
                j = i
        if hook:
            j = 36
        top[f - 1] = f"DOMINO #{j + 1}"
        sub[f - 1] = fmt_height(hs[j]) + " TALL"
        if not hook and vt >= INTRO + PRE:
            r = rate(vt)
            el = st
            mm, ss = int(el // 60), el - 60 * int(el // 60)
            note[f - 1] = f"REAL TIME {mm}:{ss:04.1f}  ·  TIME SPED UP {max(1, round(r)):,}x" if r > 1.5 else \
                f"REAL TIME {mm}:{ss:04.1f}  ·  REAL SPEED"
    beats = []
    for n_, text in MILESTONES.items():
        vt0 = vk[n_ - 1]
        beats.append({"t0": vt0 + 0.05, "t1": vt0 + 2.3, "style": "kicker", "text": text, "y": 1500,
                      "color": "#FDE68A"})
        hits.append([vt0, 1.0 + 0.1 * n_ / 4])
        steps.append(vt0)
    beats.insert(0, {"t0": INTRO + 0.1, "t1": INTRO + PRE + 1.4, "style": "badge", "text": "EACH ONE 1.5X BIGGER",
                     "sub": "A domino can knock over one about 1.5x its size", "y": 1460})
    lv = 1
    for i in range(N):
        if i in (6, 14, 20, 28):
            lv += 1
            levels.append([vk[i], lv])
    readouts = [
        {"t0": INTRO, "t1": dur - 2.0, "values": top, "fmt": "{}", "y": 330, "size": 100, "color": "#FFFFFF"},
        {"t0": INTRO, "t1": dur - 2.0, "values": sub, "fmt": "{}", "y": 450, "size": 52, "color": "#FDE68A"},
        {"t0": INTRO + PRE, "t1": dur - 2.0, "values": note, "fmt": "{}", "y": 530, "size": 28, "color": "#E2E8F0"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [1.5, 0.2, 5, 9, 16, 7.2, 19, 24, 23, 123, 12, 31, 3146, 2717, 37, 35829, 29032, 1983, 6],
        "summary": ("A chain of 37 dominoes, each 1.5 times taller than the last, from 0.2 inches: #9 beats a soda can, "
                    "#16 is taller than a grown-up, #19 a house, #23 a 12-story building, #31 the tallest building on "
                    "Earth and #37 (35,829 ft) is taller than Mount Everest."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": INTRO - 0.2,
        "intro": "question",
        "minimal": True,
        "sound": {"hits": hits, "levels": levels, "steps": steps},
    }
