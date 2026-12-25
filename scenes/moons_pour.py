"""How many Moons make the Sun? (~45 s, hook-first loop, physics pour).

Balls really drop, bounce and settle in a glass bowl (scenes/physics_pack.py), then melt into one world of the same
volume, and that world becomes the next ball:
    49 Moons -> Earth, 58 Earths -> Neptune, 23 Neptunes -> Jupiter (Saturn at 13), 986 Jupiters -> the Sun.
Volumes (NASA planetary fact sheets, 10^10 km^3): Moon 2.1958, Earth 108.321, Neptune 6,254, Saturn 82,713,
Jupiter 143,128, Sun 141,200,000. In Moons: Earth 49.3, Neptune 2,848, Saturn 37,669, Jupiter 65,183,
Sun 64.3 million. Counts are by volume (squished together, no gaps); the screen says so.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import physics_pack as pp  # noqa: E402
from studio_rig import (FRAME_HOOKS, assign, link, make_glass_material, make_planet_material,  # noqa: E402
                        make_star_material, setup_studio, smooth)

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
DUR = 45.0
V = {"moon": 2.1958, "earth": 108.321, "neptune": 6254.0, "saturn": 82713.0, "jupiter": 143128.0,
     "sun": 141200000.0}
MOONS = {k: v / V["moon"] for k, v in V.items()}

META = {
    "id": "moons_pour",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "How Many Moons Does It Take to Make the Sun?",
    "default_hook": "POUR THEM IN",
    "default_payoff": "64 million Moons make one Sun",
    "default_caption": ("How many Moons does it take to make the Sun? Pour 49 Moons together and you get Earth. 58 "
                        "Earths make Neptune, 23 Neptunes make Jupiter, and 986 Jupiters make the Sun: about 64 "
                        "million Moons, counted by volume. #space #science #physics #sun #moon"),
    "facts": [
        "By volume, about 49 Moons would make one Earth.",
        "About 58 Earths make Neptune (2,848 Moons).",
        "About 13 Neptunes make Saturn (37,669 Moons).",
        "About 23 Neptunes make Jupiter (65,183 Moons).",
        "About 986 Jupiters make the Sun: about 64.3 million Moons.",
        "Counts are by volume, as if the balls were squished together with no gaps; real balls leave about 40% "
        "empty space between them.",
        "Volumes from NASA's planetary fact sheets. Moon and Earth images from NASA.",
    ],
    "variants": {"side": ["left", "right"]},
    "loop": True,
}

# (ball, makes, balls, drop start, drop end, melt start, stage end)
STAGES = [
    ("moon", "earth", 49, 2.2, 6.4, 7.4, 9.8),
    ("earth", "neptune", 58, 9.8, 14.2, 15.0, 17.4),
    ("neptune", "jupiter", 23, 17.4, 21.4, 22.4, 25.0),
    ("jupiter", "sun", 986, 25.0, 34.0, 36.2, DUR),
]
MELT = 1.3
SPACING = 400.0
NAMES = {"moon": "MOON", "earth": "EARTH", "neptune": "NEPTUNE", "jupiter": "JUPITER", "sun": "THE SUN"}


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def textured(name, tex, rim_rgb, rim, rough=0.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, L = mat.node_tree.nodes, mat.node_tree.links
    b = n.get("Principled BSDF")
    img = n.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(tex))
    L.new(img.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    pw = n.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 3.0
    ms = n.new("ShaderNodeMath")
    ms.operation = "MULTIPLY"
    ms.inputs[1].default_value = rim
    L.new(lw.outputs["Facing"], pw.inputs[0])
    L.new(pw.outputs[0], ms.inputs[0])
    b.inputs["Emission Color"].default_value = (*rim_rgb, 1.0)
    L.new(ms.outputs[0], b.inputs["Emission Strength"])
    return mat


def world_material(kind):
    if kind == "moon":
        return textured("Moon", ASSETS / "moon_nasa.jpg", (0.75, 0.8, 0.9), 0.6, 0.95)
    if kind == "earth":
        return textured("Earth", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), 1.4, 0.6)
    if kind == "sun":
        return make_star_material("Sun", (1.0, 0.55, 0.18), 3.5)
    m = make_planet_material(kind.capitalize(), kind, 1.2)
    if kind == "jupiter":  # stronger cream / rust bands
        for nd in m.node_tree.nodes:
            if nd.type == "VALTORGB":
                nd.color_ramp.elements[0].color = (0.50, 0.24, 0.10, 1)
                nd.color_ramp.elements[1].color = (0.96, 0.90, 0.78, 1)
    return m


def bowl_radius(n):
    return (n / 0.30) ** (1.0 / 3.0) + 0.6


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    side = 1.0 if p.get("side", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.6, exposure=0.2)
    frames = scene.frame_end

    key = bpy.data.lights.new("Key", "SUN")
    key.energy = 4.0
    key.angle = math.radians(3)
    ko = link(bpy.data.objects.new("Key", key))
    ko.rotation_euler = (math.radians(50), 0, math.radians(-35))
    glass = make_glass_material("BowlGlass", (0.85, 0.95, 1.0), 0.04)
    rim_m = bpy.data.materials.new("Rim")
    rim_m.use_nodes = True
    rb = rim_m.node_tree.nodes.get("Principled BSDF")
    rb.inputs["Emission Color"].default_value = (0.45, 0.8, 1.0, 1)
    rb.inputs["Emission Strength"].default_value = 3.0

    stages = []
    for si, (ball, makes, n, d0, d1, m0, s1) in enumerate(STAGES):
        cx = si * SPACING
        rc = bowl_radius(n)
        root = link(bpy.data.objects.new(f"Stage{si}", None))
        root.location = (cx, 0, 0)
        # the bowl: a thin glass half-shell with a glowing rim
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rc + 0.08, segments=96, ring_count=48)
        bowl = bpy.context.active_object
        bowl.name = f"Bowl{si}"
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(bowl.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.001], context="VERTS")
        bm.to_mesh(bowl.data)
        bm.free()
        sol = bowl.modifiers.new("Thick", "SOLIDIFY")
        sol.thickness = 0.12
        smooth(bowl)
        assign(bowl, glass)
        bowl.parent = root
        bpy.ops.mesh.primitive_torus_add(major_radius=rc + 0.08, minor_radius=0.07, major_segments=128,
                                         minor_segments=10)
        rim = bpy.context.active_object
        assign(rim, rim_m)
        rim.parent = root
        # the balls (one shared mesh) and the world they melt into
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=48 if n < 100 else 24,
                                             ring_count=24 if n < 100 else 12)
        proto = smooth(bpy.context.active_object)
        bmat = world_material(ball)
        assign(proto, bmat)
        balls = [proto] + [link(bpy.data.objects.new(f"B{si}_{i}", proto.data)) for i in range(1, n)]
        for i, b in enumerate(balls):
            b.parent = root
            b.rotation_euler = (np.random.default_rng(i).uniform(0, 6.28, 3)).tolist()
        R = n ** (1.0 / 3.0)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=96, ring_count=48)
        world = smooth(bpy.context.active_object)
        assign(world, world_material(makes))
        world.parent = root
        world.location = (0, 0, -rc + R + 0.15)
        sim = pp.pour(n, rc, 0.0, d1 - d0, m0 - d0 + 0.05, fps=fps, seed=si + 3)
        landed = [int(((fr[:, 2] < 0.6) & (fr[:, 2] > -rc - 2)).sum()) for fr in sim]
        stages.append({"ball": ball, "makes": makes, "n": n, "d0": d0, "d1": d1, "m0": m0, "s1": s1, "rc": rc,
                       "R": R, "root": root, "balls": balls, "world": world, "sim": sim, "landed": landed,
                       "cx": cx})
    # Saturn shows up beside the Neptune bowl at the 13th Neptune
    st3 = stages[2]
    sat_r = (MOONS["saturn"] / MOONS["neptune"]) ** (1.0 / 3.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=sat_r, segments=96, ring_count=48)
    saturn = smooth(bpy.context.active_object)
    assign(saturn, world_material("saturn"))
    bpy.ops.mesh.primitive_torus_add(major_radius=sat_r * 1.9, minor_radius=sat_r * 0.4, major_segments=128,
                                     minor_segments=6)
    ring = bpy.context.active_object
    ring.scale = (1, 1, 0.04)
    rm = make_planet_material("SaturnRing", "saturn", 0.6)
    assign(ring, rm)
    ring.parent = saturn
    saturn.parent = st3["root"]
    saturn.rotation_euler = (math.radians(20), math.radians(-12), 0)
    sat_t = st3["d0"] + (st3["d1"] - st3["d0"]) * 12.5 / 22.0

    def stage_at(t):
        if t < STAGES[0][3]:
            return stages[3], True
        for st in stages:
            if t < st["s1"]:
                return st, False
        return stages[3], True

    def state(st, t, final):
        """'pour' (balls), 'melt' (both) or 'made' (the world)."""
        if final:
            return "made", 1.0
        if t < st["m0"]:
            return "pour", 0.0
        if t < st["m0"] + MELT:
            return "melt", smoother((t - st["m0"]) / MELT)
        return "made", 1.0

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.05
    cam_data.clip_end = 3000
    cam = link(bpy.data.objects.new("Cam", cam_data))
    scene.camera = cam

    def look(loc, tgt):
        from mathutils import Vector
        d = Vector(tgt) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    def sph(az, el, dist, tgt):
        az, el = math.radians(az), math.radians(el)
        return (tgt[0] + dist * math.cos(el) * math.cos(az), tgt[1] + dist * math.cos(el) * math.sin(az),
                tgt[2] + dist * math.sin(el))

    def camera(st, t, final, mode):
        rc, cx = st["rc"], st["cx"]
        if final:  # the Sun in its bowl: hook and ending (same framing so it loops)
            u = (t % DUR) / DUR
            az = -90 + side * (14 + 6 * math.sin(2 * math.pi * u))
            return sph(az, 20, rc * 5.2, (cx, 0, -rc * 0.25)), (cx, 0, -rc * 0.25), 35
        u = t - st["d0"]
        span = st["d1"] - st["d0"]
        if mode == "pour":
            k = int(u / max(1.2, span / 3.0))  # three hard cuts while it pours
            if k % 3 == 0:
                return sph(-90 + 12 * side, 18, rc * 4.6, (cx, 0, -rc * 0.2)), (cx, 0, -rc * 0.2), 35
            if k % 3 == 1:
                tg = (cx, 0, rc * 0.25)
                return sph(-90 - 25 * side + 6 * u, 6, rc * 2.3, tg), tg, 30
            tg = (cx, 0, -rc * 0.4)
            return sph(-90 + 5 * u, 68, rc * 3.7, tg), tg, 35
        w = smoother((t - st["m0"]) / (st["s1"] - st["m0"]))
        tg = (cx, 0, -rc + st["R"])
        return sph(-90 + side * (20 - 40 * w), 20 - 6 * w, rc * (4.6 - 0.8 * w), tg), tg, 35

    def pose(f):
        t = (f - 1) / fps / k_t
        cur, final = stage_at(t)
        for st in stages:
            on = st is cur
            st["root"].scale = (1, 1, 1) if on else (1e-5, 1e-5, 1e-5)
            if not on:
                continue
            mode, w = state(st, t, final)
            fi = min(len(st["sim"]) - 1, max(0, int(round((t - st["d0"]) * fps))))
            P = st["sim"][fi]
            wc = st["world"].location
            for b, q in zip(st["balls"], P):
                if mode == "made" or q[2] < -1000:
                    b.scale = (1e-5, 1e-5, 1e-5)
                    b.location = (0, 0, -50)
                    continue
                s = 1.0 - w
                b.location = (q[0] + (wc[0] - q[0]) * w, q[1] + (wc[1] - q[1]) * w, q[2] + (wc[2] - q[2]) * w)
                b.scale = (max(1e-5, s),) * 3
            ws = st["R"] * (w if mode != "pour" else 0.0)
            st["world"].scale = (max(1e-5, ws),) * 3
            st["world"].rotation_euler = (0.4, 0, 0.25 * t)
        sat_on = cur is st3 and not final and sat_t <= t
        sw = smoother((t - sat_t) / 0.6) if sat_on else 0.0
        saturn.location = (st3["rc"] * 1.9 * side, st3["rc"] * 0.8, -st3["rc"] * 0.05)
        saturn.scale = (max(1e-5, sw),) * 3
        mode = state(cur, t, final)[0] if not final else "made"
        loc, tgt, lens = camera(cur, t, final, mode if mode == "pour" else "melt")
        if cur is st3 and sat_on and mode == "pour":  # pull back so Saturn is in the shot
            tgt = (tgt[0] + st3["rc"] * 0.6 * side, tgt[1], tgt[2])
        cam.location = loc
        look(loc, tgt)
        cam_data.lens = lens
        if cur["makes"] == "sun":
            st4 = stages[3]
            st4["world"].active_material.node_tree.nodes  # keep the material alive

    FRAME_HOOKS.append(pose)
    pose(1)

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    big, small, note = [], [], []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        st, final = stage_at(t)
        mode = state(st, t, final)[0]
        if final or mode != "pour":
            big.append(NAMES[st["makes"]])
            m = MOONS[st["makes"]]
            small.append(f"= {m / 1e6:.1f} MILLION MOONS" if m > 1e6 else f"= {m:,.0f} MOONS")
            note.append("BY VOLUME: SQUISHED TOGETHER, NO GAPS")
        else:
            fi = min(len(st["landed"]) - 1, max(0, int(round((t - st["d0"]) * fps))))
            k = st["landed"][fi]
            unit = MOONS[st["ball"]]
            nm = NAMES[st["ball"]] + ("S" if k != 1 else "")
            big.append(f"{k:,} {nm}")
            mn = k * unit
            small.append("" if st["ball"] == "moon" else f"= {round(mn, -3 if mn > 1e5 else 0):,.0f} MOONS")
            note.append("")
    beats = [
        {"t0": T(2.4), "t1": T(4.6), "style": "kicker", "text": "POUR IN MOONS", "y": 1500},
        {"t0": T(7.6), "t1": T(9.7), "style": "kicker", "text": "49 MOONS = EARTH", "y": 1500, "color": "#93C5FD"},
        {"t0": T(10.0), "t1": T(12.0), "style": "kicker", "text": "NOW POUR EARTHS", "y": 1500},
        {"t0": T(15.2), "t1": T(17.3), "style": "kicker", "text": "58 EARTHS = NEPTUNE", "y": 1500,
         "color": "#93C5FD"},
        {"t0": T(sat_t + 0.2), "t1": T(sat_t + 2.0), "style": "kicker", "text": "13 NEPTUNES = SATURN", "y": 1500,
         "color": "#FDE68A"},
        {"t0": T(22.6), "t1": T(24.9), "style": "kicker", "text": "23 NEPTUNES = JUPITER", "y": 1500,
         "color": "#FDBA74"},
        {"t0": T(25.2), "t1": T(28.0), "style": "kicker", "text": "NOW POUR JUPITERS", "y": 1500},
        {"t0": T(31.0), "t1": T(34.0), "style": "kicker", "text": "IT TAKES 986 OF THEM", "y": 1500},
        {"t0": T(36.6), "t1": T(41.5), "style": "badge", "text": "THE SUN", "sub": "About 64 million Moons",
         "y": 1460, "color": "#FCD34D"},
    ]
    readouts = [
        {"t0": T(2.3), "t1": T(43.0), "values": big, "fmt": "{}", "y": 330, "size": 100, "color": "#FFFFFF"},
        {"t0": T(2.3), "t1": T(43.0), "values": small, "fmt": "{}", "y": 450, "size": 44, "color": "#67E8F9"},
        {"t0": T(2.3), "t1": T(43.0), "values": note, "fmt": "{}", "y": 520, "size": 26, "color": "#CBD5E1"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [49, 58, 13, 23, 986, 2848, 37669, 65183, 64, 64.3],
        "summary": ("Moons poured into a glass bowl melt into Earth (49), Earths into Neptune (58), Neptunes into "
                    "Jupiter (23, Saturn at 13) and Jupiters into the Sun (986): about 64 million Moons by volume."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.2),
        "intro": "question",
        "minimal": True,
    }
