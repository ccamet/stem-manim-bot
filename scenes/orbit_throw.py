"""How fast do you have to throw a ball to orbit Earth? (~45 s, hook-first loop, Newton's cannonball).

Newton's thought experiment (Principia, 1687): throw a ball sideways from a mountain above the air. Every path is
integrated here with Newton's gravity (GM = 398,600 km^3/s^2, Earth radius 6,371 km), launched sideways from
100 km up, no air, no spin:
    3 km/s lands 470 km away, 6 km/s 1,340 km, 7.5 km/s 3,700 km, 7.8 km/s 11,700 km,
    7.85 km/s (sqrt(GM / r)) never lands: a circular orbit, one lap every 86 minutes,
    9 km/s: an ellipse with Earth at one focus (it slows down far away, up to 6,050 km high),
    11.1 km/s (sqrt(2 GM / r)): escape speed, it never comes back.
The video ends on the circular orbit that frame 1 shows, so replays loop.
Drawing: heights close to the ground are drawn taller (x3.1 at 100 km, fading to true scale by a few thousand km)
so the low paths and the orbit separate from the Earth's edge; every number on screen is the true one.
"""
import math
from pathlib import Path

import bpy

from studio_rig import assign, link, make_emissive_material, set_linear, setup_studio, smooth

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
MU = 398600.4418        # km^3/s^2
R_KM = 6371.0
H_KM = 100.0            # launch height: above the air
R0 = R_KM + H_KM
R = 3.0                 # Earth's radius in scene units
U = R / R_KM            # units per km
DUR = 45.0
V_CIRC = math.sqrt(MU / R0)       # 7.85 km/s
V_ESC = math.sqrt(2 * MU / R0)    # 11.1 km/s

META = {
    "id": "orbit_throw",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "How Fast Do You Have to Throw a Ball to Orbit Earth?",
    "default_hook": "THROW IT",
    "default_payoff": "7.85 km/s and it never lands",
    "default_caption": ("How fast would you have to throw a ball so it never comes down? At 7.8 km/s it still lands "
                        "11,700 km away, but at 7.85 km/s the ground curves away as fast as it falls, so it orbits "
                        "forever. #space #physics #science #orbit"),
    "facts": [
        "This is Isaac Newton's cannonball thought experiment from 1687: a ball thrown sideways from a mountain "
        "above the air.",
        "Thrown sideways from 100 km up with no air: 3 km/s lands 470 km away, 6 km/s lands 1,340 km away, "
        "7.5 km/s lands 3,700 km away and 7.8 km/s lands 11,700 km away.",
        "At 7.85 km/s (about 28,300 km/h) it never lands: it falls around the Earth in a circle, one lap every "
        "86 minutes.",
        "An orbit is falling while always missing the ground: the ground curves away as fast as the ball falls.",
        "At 9 km/s the path is an ellipse with Earth at one focus; the ball slows down far from Earth and climbs "
        "about 6,050 km high.",
        "At 11.1 km/s (about 40,000 km/h), escape speed, it leaves and never comes back.",
        "The Space Station is in this kind of free fall, at about 7.7 km/s, one lap about every 93 minutes.",
        "Earth image from NASA.",
    ],
    "variants": {"glow": ["cyan"], "side": ["right"]},
    "loop": True,
}

THROWS = [  # (km/s, story launch time, story seconds of flight shown, colour)
    (3.0, 3.2, 1.8, (1.0, 0.45, 0.12)),
    (6.0, 6.6, 2.2, (1.0, 0.62, 0.15)),
    (7.5, 10.0, 2.8, (1.0, 0.80, 0.20)),
    (7.8, 13.8, 3.8, (0.95, 0.95, 0.35)),
    (V_CIRC, 18.8, 4.8, (0.25, 0.85, 1.0)),
    (9.0, 25.0, 5.6, (0.65, 0.55, 1.0)),
    (V_ESC, 31.4, 3.8, (1.0, 0.40, 0.75)),
]
CIRC = 4  # index of the orbit throw
HOOK_RATE = 0.06  # laps per story second on the circular orbit in the hook and the ending
HOOK_PHASE = 0.32


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def fly(v, n=600):
    """Integrate a sideways throw (RK4). Returns (samples [(t s, x km, z km)], kind, end time)."""
    def f(s):
        x, z, vx, vz = s
        r3 = math.hypot(x, z) ** 3
        return (vx, vz, -MU * x / r3, -MU * z / r3)
    s, t, dt = (0.0, R0, v, 0.0), 0.0, 0.25
    path, kind = [(0.0, 0.0, R0)], "orbit"
    a = 1.0 / (2.0 / R0 - v * v / MU) if v < V_ESC * 0.999 else None
    period = 2 * math.pi * math.sqrt(a ** 3 / MU) if a else None
    while True:
        k1 = f(s)
        k2 = f(tuple(p + dt / 2 * q for p, q in zip(s, k1)))
        k3 = f(tuple(p + dt / 2 * q for p, q in zip(s, k2)))
        k4 = f(tuple(p + dt * q for p, q in zip(s, k3)))
        s = tuple(p + dt / 6 * (q1 + 2 * q2 + 2 * q3 + q4) for p, q1, q2, q3, q4 in zip(s, k1, k2, k3, k4))
        t += dt
        r = math.hypot(s[0], s[1])
        path.append((t, s[0], s[1]))
        if r < R_KM:
            kind = "land"
            break
        if period and t >= period:
            path[-1] = (period, 0.0, R0)
            break
        if r > 42000:
            kind = "escape"
            break
    end = path[-1][0]
    out, j = [], 0
    for i in range(n + 1):  # resample evenly in flight time (the curve draws at the real pace)
        tt = end * i / n
        while j < len(path) - 2 and path[j + 1][0] < tt:
            j += 1
        (t0, x0, z0), (t1, x1, z1) = path[j], path[j + 1]
        u = (tt - t0) / max(1e-9, t1 - t0)
        out.append((tt, x0 + (x1 - x0) * u, z0 + (z1 - z0) * u))
    return out, kind, end


def vis(x, z):
    """km position -> scene units, with low heights stretched so they read on screen (monotonic)."""
    r = math.hypot(x, z)
    alt = max(0.0, r - R_KM)
    rv = R + alt * (1 + 2.5 * math.exp(-alt / 600.0)) * U
    return x / r * rv, z / r * rv


def at(samples, u):
    u = min(1.0, max(0.0, u))
    k = u * (len(samples) - 1)
    i = min(len(samples) - 2, int(k))
    a, b = samples[i], samples[i + 1]
    w = k - i
    return tuple(a[j] + (b[j] - a[j]) * w for j in range(3))


def clock(sec):
    sec = int(round(sec))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def earth_material():
    mat = bpy.data.materials.new("EarthSurf")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    img = n.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(ASSETS / "earth_nasa.jpg"))
    L.new(img.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    pw = n.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 3.0
    ms = n.new("ShaderNodeMath")
    ms.operation = "MULTIPLY"
    ms.inputs[1].default_value = 2.2
    L.new(lw.outputs["Facing"], pw.inputs[0])
    L.new(pw.outputs[0], ms.inputs[0])
    b.inputs["Emission Color"].default_value = (0.35, 0.65, 1.0, 1.0)
    L.new(ms.outputs[0], b.inputs["Emission Strength"])
    return mat


def trail_curve(name, samples, color, radius=0.016):
    cd = bpy.data.curves.new(name=name, type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 2
    sp = cd.splines.new("POLY")
    sp.points.add(len(samples) - 1)
    for i, (_, x, z) in enumerate(samples):
        vx, vz = vis(x, z)
        sp.points[i].co = (vx, 0.0, vz, 1.0)
    o = link(bpy.data.objects.new(name, cd))
    mat = make_emissive_material(f"{name}_Mat", color, 5.0)
    assign(o, mat)
    em = None
    for nd in mat.node_tree.nodes:
        for key in ("Emission Strength", "Strength"):
            if key in nd.inputs and not nd.inputs[key].is_linked:
                em = nd.inputs[key]
                break
        if em is not None:
            break
    return o, cd, em


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.7, exposure=0.3)
    frames = scene.frame_end
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.0
    key = bpy.data.objects.get("KeySun")
    if key is not None:
        from mathutils import Vector
        az, el = math.radians(-60), math.radians(30)
        d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        key.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        key.data.energy = 4.5

    bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=192, ring_count=96)
    earth = smooth(bpy.context.active_object)
    earth.name = "Earth"
    earth.data.materials.append(earth_material())
    earth.rotation_euler = (0.0, 0.0, math.radians(200))
    # a thin glowing shell = the air; the launch point sits just above it
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 1.012, segments=128, ring_count=64)
    air = smooth(bpy.context.active_object)
    amat = bpy.data.materials.new("Air")
    amat.use_nodes = True
    an = amat.node_tree.nodes
    for nd in list(an):
        an.remove(nd)
    out = an.new("ShaderNodeOutputMaterial")
    lw = an.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.15
    emi = an.new("ShaderNodeEmission")
    emi.inputs["Color"].default_value = (0.35, 0.65, 1.0, 1.0)
    mul = an.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 1.6
    tr = an.new("ShaderNodeBsdfTransparent")
    mix = an.new("ShaderNodeMixShader")
    amat.node_tree.links.new(lw.outputs["Fresnel"], mul.inputs[0])
    amat.node_tree.links.new(mul.outputs[0], mix.inputs["Fac"])
    amat.node_tree.links.new(tr.outputs[0], mix.inputs[1])
    amat.node_tree.links.new(emi.outputs[0], mix.inputs[2])
    amat.node_tree.links.new(mix.outputs[0], out.inputs["Surface"])
    air.data.materials.append(amat)
    # Newton's mountain (taller than true scale so it reads on screen)
    top = vis(0.0, R0)[1]
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.16, radius2=0.004, depth=top - R + 0.08,
                                    location=(0, 0, (top + R - 0.08) / 2))
    mount = smooth(bpy.context.active_object)
    mmat = bpy.data.materials.new("Rock")
    mmat.use_nodes = True
    mb = mmat.node_tree.nodes.get("Principled BSDF")
    mb.inputs["Base Color"].default_value = (0.42, 0.36, 0.32, 1.0)
    mb.inputs["Roughness"].default_value = 0.9
    mount.data.materials.append(mmat)

    # every throw: its path (drawn at the real pace) and where the ball is
    data = []
    for i, (v, t_launch, t_show, col) in enumerate(THROWS):
        samples, kind, end = fly(v)
        ob, cd, em = trail_curve(f"Path{i}", samples, col)
        data.append({"v": v, "t0": t_launch, "show": t_show, "col": col, "samples": samples, "kind": kind,
                     "end": end, "ob": ob, "cd": cd, "em": em})
    circ = data[CIRC]

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, segments=32, ring_count=16)
    ball = smooth(bpy.context.active_object)
    ball.name = "Ball"
    assign(ball, make_emissive_material("BallMat", (1.0, 0.95, 0.85), 9.0))
    pl = bpy.data.lights.new("BallLight", "POINT")
    pl.energy = 6.0
    pl.shadow_soft_size = 0.05
    ball_light = link(bpy.data.objects.new("BallLight", pl))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 400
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

    def shot(az0, az1, el0, el1, d0, d1, tg0, tg1=None, lens=35):
        tg1 = tg1 or tg0

        def fn(t, u):
            e = smoothstep(u)
            tg = tuple(a + (b - a) * e for a, b in zip(tg0, tg1))
            return sph(-90 + az0 + (az1 - az0) * e, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e, tg), tg, lens
        return fn

    WIDE = shot(-4, 4, 6, 8, 17.5, 16.8, (0.0, 0.0, -0.1))
    SHOTS = [  # hard cuts; the paths lie in the y = 0 plane, the camera looks at it face-on from -y
        (0.0, 2.4, WIDE),                                                           # hook: in orbit
        (2.4, 4.4, shot(-8, -2, 4, 2, 0.95, 0.8, (0.12, 0, top - 0.04))),          # on top of the mountain
        (4.4, 6.4, shot(4, 0, 5, 4, 2.6, 2.4, (0.35, 0, 3.0))),                     # 470 km
        (6.4, 9.8, shot(-4, 2, 5, 4, 3.8, 3.5, (0.65, 0, 2.95))),                   # 1,340 km
        (9.8, 13.6, shot(5, 0, 6, 5, 6.0, 5.6, (1.2, 0, 2.6))),                     # 3,700 km
        (13.6, 15.4, shot(-10, -6, 3, 2, 1.5, 1.35, (0.15, 0, top))),               # launch, close
        (15.4, 18.6, shot(-4, 2, 5, 4, 12.5, 12.0, (0.9, 0, 0.5))),                 # 11,700 km
        (18.6, 20.4, shot(8, 4, 3, 2, 1.7, 1.5, (0.25, 0, top - 0.02))),            # 7.85 km/s launch, close
        (20.4, 25.0, shot(4, -4, 8, 6, 17.0, 16.5, (0.0, 0, -0.1))),                # the circle
        (25.0, 27.6, shot(8, 3, 8, 6, 12.0, 14.0, (0.8, 0, 0.8))),                  # faster: it climbs
        (27.6, 31.2, shot(-3, 3, 6, 5, 23.0, 22.0, (0.0, 0, -1.5))),                # the ellipse, Earth off-centre
        (31.2, 33.2, shot(-12, -8, 4, 3, 2.8, 2.5, (0.5, 0, top - 0.1))),           # escape launch
        (33.2, 36.0, shot(-5, 0, 8, 6, 28.0, 36.0, (2.0, 0, 0.0), (5.0, 0, -1.0))),  # gone
        (36.0, 39.6, shot(5, -2, 8, 6, 23.5, 22.5, (0.0, 0, -1.3))),               # all the paths
        (39.6, 42.0, shot(-6, 0, 6, 5, 7.5, 7.0, (1.4, 0, 2.2))),                   # the orbit, closer
        (42.0, 45.0, WIDE),                                                         # back to frame 1
    ]

    def ball_state(t):
        """(position, current throw index or None, flight seconds)."""
        if t < 2.4 or t >= 39.6:
            ph = HOOK_PHASE + HOOK_RATE * (t if t < 2.4 else t - DUR)
            ph %= 1.0
            x, z = vis(*at(circ["samples"], ph)[1:])
            return (x, 0, z), CIRC, ph * circ["end"]
        cur = None
        for i, d in enumerate(data):
            if t >= d["t0"] - 0.6:
                cur = i
        if cur is None:
            return (0.0, 0.0, top), 0, 0.0
        d = data[cur]
        u = (t - d["t0"]) / d["show"]
        if d["kind"] == "orbit" and u > 1:
            u = u % 1.0
        s = at(d["samples"], max(0.0, u))
        x, z = vis(s[1], s[2])
        return (x, 0, z), cur, s[0]

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, k in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(k, frame=f)

        pos, cur, _ = ball_state(t)
        ball.location = pos
        ball_light.location = pos
        dcam = math.dist(loc, pos)
        sc = min(1.8, max(0.12, dcam / 9.0))
        ball.scale = (sc, sc, sc)
        ball.keyframe_insert("scale", frame=f)
        ball.keyframe_insert("location", frame=f)
        ball_light.keyframe_insert("location", frame=f)
        ending = t < 2.4 or t >= 39.6
        for i, d in enumerate(data):
            if ending:
                fac, shown, bright = (1.0, i == CIRC, 5.0)
            else:
                u = (t - d["t0"]) / d["show"]
                fac = min(1.0, max(0.0, u))
                shown = u > 0
                bright = 5.0 if i == cur else 1.6
            d["cd"].bevel_factor_end = max(0.0005, fac)
            d["cd"].keyframe_insert("bevel_factor_end", frame=f)
            d["ob"].hide_render = not shown
            d["ob"].keyframe_insert("hide_render", frame=f)
            if d["em"] is not None:
                d["em"].default_value = bright
                d["em"].keyframe_insert("default_value", frame=f)

    for ob in (cam, aim, cam_data, ball, ball_light):
        set_linear(ob)
    for d in data:
        set_linear(d["cd"])

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    def vtxt(v):
        return "7.85" if abs(v - V_CIRC) < 1e-6 else "11.1" if abs(v - V_ESC) < 1e-6 else f"{v:g}"

    def kmh(v):
        return int(round(v * 3600 / 100.0) * 100)

    top_vals, sub_vals = [], []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        _, cur, fl = ball_state(t)
        d = data[cur]
        top_vals.append(vtxt(d["v"]) + " KM/S")
        if t < 2.4 or t >= 39.6:
            sub_vals.append("ONE LAP EVERY 86 MIN")
            continue
        if t >= 36.0:
            sub_vals.append("7.85 KM/S = ORBIT  ·  11.1 KM/S = ESCAPE")
            continue
        u = (t - d["t0"]) / d["show"]
        if u <= 0:
            sub_vals.append(f"{kmh(d['v']):,} KM/H")
        elif d["kind"] == "land" and u >= 1:
            dist = math.atan2(d["samples"][-1][1], d["samples"][-1][2]) * R_KM
            step = 100.0 if dist > 10000 else 10.0
            sub_vals.append(f"LANDED {int(round(dist / step) * step):,} KM AWAY")
        elif d["kind"] == "escape":
            r = math.hypot(*at(d["samples"], u)[1:]) - R_KM
            sub_vals.append(f"{int(round(r / 100.0) * 100):,} KM UP  ·  FLYING {clock(fl)}")
        elif d["kind"] == "orbit" and cur != CIRC:
            r = math.hypot(*at(d["samples"], u % 1.0)[1:]) - R_KM
            sub_vals.append(f"{int(round(r / 10.0) * 10):,} KM UP  ·  FLYING {clock(fl)}")
        else:
            sub_vals.append(f"IN THE AIR {clock(fl)}")
    beats = [
        {"t0": T(2.6), "t1": T(4.4), "style": "kicker", "text": "THROW IT SIDEWAYS, ABOVE THE AIR", "y": 1500},
        {"t0": T(5.0), "t1": T(6.4), "style": "kicker", "text": "470 KM. FASTER!", "y": 1500, "color": "#FDBA74"},
        {"t0": T(8.9), "t1": T(9.9), "style": "kicker", "text": "1,340 KM", "y": 1500, "color": "#FDBA74"},
        {"t0": T(10.4), "t1": T(13.6), "style": "kicker", "text": "THE GROUND CURVES AWAY UNDER IT", "y": 1500},
        {"t0": T(17.7), "t1": T(18.7), "style": "kicker", "text": "11,700 KM. SO CLOSE", "y": 1500,
         "color": "#FDE68A"},
        {"t0": T(21.0), "t1": T(24.8), "style": "badge", "text": "IT NEVER LANDS",
         "sub": "An orbit: falling, but always missing the ground", "y": 1460, "color": "#67E8F9"},
        {"t0": T(25.6), "t1": T(27.6), "style": "kicker", "text": "FASTER: IT CLIMBS AND SLOWS", "y": 1500,
         "color": "#C4B5FD"},
        {"t0": T(28.0), "t1": T(31.2), "style": "kicker", "text": "AN ELLIPSE. EARTH SITS OFF-CENTRE", "y": 1500,
         "color": "#C4B5FD"},
        {"t0": T(33.4), "t1": T(36.0), "style": "badge", "text": "ESCAPE SPEED", "sub": "11.1 km/s: it never comes back",
         "y": 1460, "color": "#F9A8D4"},
        {"t0": T(36.3), "t1": T(39.5), "style": "kicker", "text": "ONE SPEED DECIDES IT ALL", "y": 1500},
        {"t0": T(39.8), "t1": T(42.8), "style": "kicker", "text": "THE SPACE STATION IS FALLING RIGHT NOW", "y": 1500,
         "color": "#67E8F9"},
    ]
    readouts = [
        {"t0": T(2.5), "t1": T(36.0), "values": top_vals, "fmt": "{}", "y": 330, "size": 108, "color": "#FFFFFF",
         "label": "THROW SPEED"},
        {"t0": T(2.5), "t1": T(42.5), "values": sub_vals, "fmt": "{}", "y": 530, "size": 44, "color": "#67E8F9"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [3, 6, 7.5, 7.8, 7.85, 9, 11.1, 470, 1340, 3700, 11700, 86, 28300, 40000, 6050, 100, 1687, 93,
                    7.7],
        "summary": ("Newton's cannonball: a ball thrown sideways above the air lands farther and farther away as it "
                    "goes faster (11,700 km at 7.8 km/s); at 7.85 km/s it falls around Earth forever (an orbit, 86 "
                    "minutes a lap); at 9 km/s the orbit is an ellipse with Earth off-centre; at 11.1 km/s it "
                    "escapes."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.3),
        "intro": "question",
        "minimal": True,
    }
