"""Earth-Venus dance (~64 s): connect Earth and Venus with a line every 4 days for 8 years and a 5-fold rose appears.
Every ~584 days the two line up (inferior conjunction); the 5 meeting points, each ~144 degrees around from the
last, join into a pentagram. 8 Earth years is almost exactly 13 Venus years, so the pattern closes on itself.

Textures: NASA 3D Resources (public domain), see assets/CREDITS.md. Lines are one Geometry Nodes object.
Minimal overlay: two orbit counters, a few short words.
"""
import math
from pathlib import Path

import bpy

from studio_rig import (assign, link, make_emissive_material, make_star_material, set_linear, setup_studio, smooth)

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"

YEAR_E = 365.256
YEAR_V = 224.701
SYNODIC = 1.0 / (1.0 / YEAR_V - 1.0 / YEAR_E)  # ~583.9 days
TOTAL = 8 * YEAR_E                              # ~2922 days, ~13 Venus orbits
STEP = 4.0                                      # a line every 4 days
N_LINES = int(TOTAL / STEP) + 1
R_E, R_V = 4.0, 4.0 * 0.723                     # Venus orbits at 0.723 of Earth's distance

META = {
    "id": "venus_pentagram",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "The Hidden Star in Venus's Orbit",
    "default_hook": "WATCH THE LINES",
    "default_payoff": "Five meetings in eight years draw a perfect star",
    "default_caption": ("Draw a line between Earth and Venus every 4 days for 8 years and a 5-petal flower appears. "
                        "The 5 spots where they line up make a star, because 8 Earth years is almost exactly 13 "
                        "Venus years. #space #astronomy #venus #math"),
    "facts": [
        "Venus goes around the Sun in about 225 days; Earth takes about 365 days.",
        "A line is drawn between Earth and Venus every 4 days.",
        "Earth and Venus line up about every 584 days.",
        "Each meeting happens about 144 degrees around from the one before.",
        "In 8 Earth years Venus goes around about 13 times, so the pattern repeats.",
        "The 5 meeting points in those 8 years form a star (a pentagram).",
        "5, 8 and 13 are all Fibonacci numbers.",
        "Venus orbits at about 0.72 times Earth's distance from the Sun.",
        "Planet textures are from NASA.",
    ],
    "variants": {"palette": ["cyan_violet", "gold_rose", "aqua_lime"], "orbit": ["left", "right"]},
    "loop": False,
}

PALETTES = {
    # line start, line end (linear RGB), star colour hex, counter colours
    "cyan_violet": ((0.05, 0.75, 1.0), (0.65, 0.25, 1.0), "#FDE047", "#7DD3FC", "#F0ABFC"),
    "gold_rose": ((1.0, 0.62, 0.10), (1.0, 0.20, 0.45), "#FDE047", "#FCD34D", "#FDA4AF"),
    "aqua_lime": ((0.10, 1.0, 0.75), (0.55, 1.0, 0.15), "#FDE047", "#5EEAD4", "#BEF264"),
}


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


T_DRAW0, T_DRAW1 = 4.0, 46.0
A_SLOW = 0.86  # how much time slows at each meeting (1 = full stop)


def day_at(t):
    """Days since the first meeting. Time slows down around each of the 6 line-ups (start, 5 meetings)."""
    if t < T_DRAW0:
        return TOTAL
    u = min(1.0, (t - T_DRAW0) / (T_DRAW1 - T_DRAW0))
    return TOTAL * (u - A_SLOW * math.sin(10 * math.pi * u) / (10 * math.pi))


def meeting_time(k):
    return T_DRAW0 + (T_DRAW1 - T_DRAW0) * k / 5.0


def pos(d, r, period):
    a = 2 * math.pi * d / period
    return (r * math.cos(a), r * math.sin(a), 0.0)


# ------------------------------------------------------------------ materials
def planet_mat(name, tex, rim_rgb, rim=1.2, rough=0.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    img = n.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(tex))
    img.interpolation = "Cubic"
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


def line_mat(c0, c1):
    mat = bpy.data.materials.new("LineMat")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    for x in list(n):
        n.remove(x)
    out = n.new("ShaderNodeOutputMaterial")
    em = n.new("ShaderNodeEmission")
    attr = n.new("ShaderNodeAttribute")
    attr.attribute_type = "INSTANCER"
    attr.attribute_name = "u"
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c0, 1.0)
    ramp.color_ramp.elements[1].color = (*c1, 1.0)
    fresh = n.new("ShaderNodeAttribute")
    fresh.attribute_type = "INSTANCER"
    fresh.attribute_name = "fresh"
    st = n.new("ShaderNodeMath")
    st.operation = "MULTIPLY_ADD"
    st.inputs[1].default_value = 6.0
    st.inputs[2].default_value = 1.4
    L.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    L.new(fresh.outputs["Fac"], st.inputs[0])
    L.new(st.outputs[0], em.inputs["Strength"])
    L.new(em.outputs[0], out.inputs["Surface"])
    return mat


# ------------------------------------------------------------------ geometry nodes: the lines
def line_field(mat):
    ng = bpy.data.node_groups.new("EarthVenusLines", "GeometryNodeTree")
    itf = ng.interface
    itf.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    itf.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    sock = itf.new_socket(name="Day", in_out="INPUT", socket_type="NodeSocketFloat")
    wsock = itf.new_socket(name="Width", in_out="INPUT", socket_type="NodeSocketFloat")
    nodes, L = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")

    def m(op, a, b=None, c=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                node.inputs[i].default_value = float(x)
            else:
                L.new(x, node.inputs[i])
        return node.outputs[0]

    idx = nodes.new("GeometryNodeInputIndex").outputs[0]
    d = m("MULTIPLY", idx, STEP)
    ae = m("MULTIPLY", d, 2 * math.pi / YEAR_E)
    av = m("MULTIPLY", d, 2 * math.pi / YEAR_V)
    ex, ey = m("MULTIPLY", m("COSINE", ae), R_E), m("MULTIPLY", m("SINE", ae), R_E)
    vx, vy = m("MULTIPLY", m("COSINE", av), R_V), m("MULTIPLY", m("SINE", av), R_V)
    dx, dy = m("SUBTRACT", vx, ex), m("SUBTRACT", vy, ey)
    length = m("SQRT", m("ADD", m("MULTIPLY", dx, dx), m("MULTIPLY", dy, dy)))
    ang = m("ARCTAN2", dy, dx)

    p = nodes.new("ShaderNodeCombineXYZ")
    L.new(ex, p.inputs[0])
    L.new(ey, p.inputs[1])
    pts = nodes.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = N_LINES
    L.new(p.outputs[0], pts.inputs["Position"])

    cyl = nodes.new("GeometryNodeMeshCylinder")
    cyl.inputs["Vertices"].default_value = 6
    cyl.inputs["Radius"].default_value = 1.0
    cyl.inputs["Depth"].default_value = 1.0
    tr = nodes.new("GeometryNodeTransform")  # along +X from 0 to 1
    L.new(cyl.outputs["Mesh"], tr.inputs["Geometry"])
    tr.inputs["Rotation"].default_value = (0.0, math.pi / 2, 0.0)
    tr.inputs["Translation"].default_value = (0.5, 0.0, 0.0)

    age = m("SUBTRACT", gin.outputs["Day"], d)              # days since this line was drawn
    vis = m("MINIMUM", m("MAXIMUM", m("DIVIDE", age, 6.0), 0.0), 1.0)
    fresh = m("MAXIMUM", m("SUBTRACT", 1.0, m("DIVIDE", age, 40.0)), 0.0)
    fresh = m("MULTIPLY", fresh, vis)
    w = m("MULTIPLY", m("MULTIPLY", gin.outputs["Width"], m("ADD", 1.0, m("MULTIPLY", fresh, 1.0))), vis)
    sc = nodes.new("ShaderNodeCombineXYZ")
    L.new(m("MULTIPLY", length, vis), sc.inputs[0])
    L.new(w, sc.inputs[1])
    L.new(w, sc.inputs[2])
    rot = nodes.new("ShaderNodeCombineXYZ")
    L.new(ang, rot.inputs[2])
    iop = nodes.new("GeometryNodeInstanceOnPoints")
    L.new(pts.outputs[0], iop.inputs["Points"])
    L.new(tr.outputs[0], iop.inputs["Instance"])
    try:
        e2r = nodes.new("FunctionNodeEulerToRotation")
        L.new(rot.outputs[0], e2r.inputs[0])
        L.new(e2r.outputs[0], iop.inputs["Rotation"])
    except RuntimeError:
        L.new(rot.outputs[0], iop.inputs["Rotation"])
    L.new(sc.outputs[0], iop.inputs["Scale"])
    L.new(m("GREATER_THAN", age, 0.0), iop.inputs["Selection"])

    geo = iop.outputs[0]
    for name, s in (("u", m("DIVIDE", idx, float(N_LINES))), ("fresh", fresh)):
        stn = nodes.new("GeometryNodeStoreNamedAttribute")
        stn.data_type = "FLOAT"
        stn.domain = "INSTANCE"
        stn.inputs["Name"].default_value = name
        L.new(geo, stn.inputs["Geometry"])
        L.new(s, stn.inputs["Value"])
        geo = stn.outputs[0]
    sm = nodes.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    L.new(geo, sm.inputs["Geometry"])
    L.new(sm.outputs[0], gout.inputs[0])

    obj = link(bpy.data.objects.new("Lines", bpy.data.meshes.new("LinesMesh")))
    mod = obj.modifiers.new("Lines", "NODES")
    mod.node_group = ng
    return obj, mod, sock.identifier, wsock.identifier


def ring(name, r, mat, minor=0.006):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=minor, major_segments=256, minor_segments=8)
    o = bpy.context.active_object
    o.name = name
    assign(o, mat)
    return o


def rod(name, mat, radius=0.02):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=1.0, location=(0.5, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    assign(o, mat)
    return o


# ------------------------------------------------------------------ build
def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", 64.0))
    k_t = dur / 64.0
    pal = PALETTES.get(p.get("palette", "cyan_violet"), PALETTES["cyan_violet"])
    side = 1.0 if p.get("orbit", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.7)
    frames = scene.frame_end

    # the Sun lights the planets: swap the studio key light for a point light at the centre
    for nm in ("KeySun",):
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm])
    if "SpaceFill" in bpy.data.lights:
        bpy.data.lights["SpaceFill"].energy = 25.0
    sl = bpy.data.lights.new("SunLight", "POINT")
    sl.energy = 4200.0
    sl.shadow_soft_size = 0.5
    sl.color = (1.0, 0.93, 0.82)
    link(bpy.data.objects.new("SunLight", sl))

    from studio_rig import hex_color
    sun = bpy.ops.mesh.primitive_uv_sphere_add(radius=0.42, segments=64, ring_count=32)
    sun = smooth(bpy.context.active_object)
    sun.name = "Sun"
    assign(sun, make_star_material("SunMat", (1.0, 0.62, 0.18), 14.0))
    sun.visible_shadow = False

    earth_m = planet_mat("EarthMat", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), rim=2.2, rough=0.7)
    venus_m = planet_mat("VenusMat", ASSETS / "venus_nasa.jpg", (1.0, 0.78, 0.45), rim=1.0, rough=0.9)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, segments=96, ring_count=48)
    earth = smooth(bpy.context.active_object)
    earth.name = "Earth"
    assign(earth, earth_m)
    earth.rotation_euler = (math.radians(23.4), 0, 0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.20, segments=96, ring_count=48)
    venus = smooth(bpy.context.active_object)
    venus.name = "Venus"
    assign(venus, venus_m)

    ring_m = make_emissive_material("RingMat", (0.55, 0.65, 0.9), 0.6)
    ring("EarthOrbit", R_E, ring_m)
    ring("VenusOrbit", R_V, ring_m)

    lines, lmod, day_id, width_id = line_field(line_mat(pal[0], pal[1]))

    # meeting markers + pentagram chords
    star_rgb = hex_color(pal[2])[:3]
    mark_m = make_emissive_material("MarkMat", star_rgb, 9.0, core_white=0.4)
    chord_m = make_emissive_material("ChordMat", star_rgb, 5.0)
    marks, chords = [], []
    for k in range(6):
        d = day_at(meeting_time(k))
        e = pos(d, R_E, YEAR_E)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, segments=24, ring_count=12, location=e)
        mk = smooth(bpy.context.active_object)
        mk.name = f"Meet{k}"
        assign(mk, mark_m)
        marks.append((mk, e))
    for k in range(1, 6):
        a, b = marks[k - 1][1], marks[k][1]
        c = rod(f"Chord{k}", chord_m, radius=0.018)
        c.location = a
        c.rotation_euler = (0, 0, math.atan2(b[1] - a[1], b[0] - a[0]))
        chords.append((c, math.dist(a, b), k))

    # ---- camera (one camera keyed every frame)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.02
    cam_data.clip_end = 500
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

    def follow(t, d):
        e, v = pos(d, R_E, YEAR_E), pos(d, R_V, YEAR_V)
        mid = lerp3(e, v, 0.5)
        az = math.degrees(math.atan2(mid[1], mid[0])) - 35 * side
        sep = math.dist(e, v)
        return sph(az, 52, 2.4 + 2.2 * sep, mid), mid

    def overview(t):
        w = (t - 12.0) / (64.0 - 12.0)
        return sph(-90 + side * (-20 + 60 * w), 87, 21.5 - 1.5 * smoothstep((t - 22) / 24), (0, 0, 0)), (0, 0, 0)

    def shot(t):
        d = day_at(t)
        if t < T_DRAW0:  # hero: low behind Earth at the final meeting, looking past Venus to the Sun
            u = smoothstep(t / T_DRAW0)
            e = pos(TOTAL, R_E, YEAR_E)
            tgt = lerp3(e, (0, 0, 0), 0.35 + 0.1 * u)
            loc = (e[0] + 2.1 - 0.8 * u, e[1] + side * (1.5 - 0.6 * u), 0.55 + 0.25 * u)
            return loc, tgt, 30
        if t < 11.0:
            loc, tgt = follow(t, d)
            return loc, tgt, 30
        if t < 18.0:  # zoom out from the pair to the whole system
            w = smoother((t - 11.0) / 7.0)
            l1, t1 = follow(t, d)
            l2, t2 = overview(t)
            return lerp3(l1, l2, w), lerp3(t1, t2, w), 30
        if t < 47.0:
            loc, tgt = overview(t)
            return loc, tgt, 30
        w = smoother((t - 47.0) / 8.0)  # tilt down over the finished rose and drift
        l1, t1 = overview(t)
        az = -90 + side * (-20 + 60 * (t - 12.0) / 52.0) + side * 25 * w
        l2 = sph(az, 87 - 52 * w, 21.5 - 3.0 * w, (0, 0, -0.6 * w))
        return lerp3(l1, l2, w), lerp3(t1, (0, 0, -0.6 * w), w), 30

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        loc, tgt, lens = shot(t)
        cam.location = loc
        aim.location = tgt
        cam_data.lens = lens
        for ob, path in ((cam, "location"), (aim, "location")):
            ob.keyframe_insert(path, frame=f)
        cam_data.keyframe_insert("lens", frame=f)
        d = day_at(t)
        earth.location = pos(d, R_E, YEAR_E)
        venus.location = pos(d, R_V, YEAR_V)
        earth.rotation_euler[2] = d * 2 * math.pi * 0.02  # slow spin (not to scale) so the surface moves
        venus.rotation_euler[2] = -d * 2 * math.pi * 0.004
        earth.keyframe_insert("location", frame=f)
        earth.keyframe_insert("rotation_euler", frame=f)
        venus.keyframe_insert("location", frame=f)
        venus.keyframe_insert("rotation_euler", frame=f)
        lmod[day_id] = d
        lines.keyframe_insert(f'modifiers["Lines"]["{day_id}"]', frame=f)
        lmod[width_id] = 0.0026 + 0.0046 * smoother((t - 11.0) / 7.0) if t >= T_DRAW0 else 0.0026
        lines.keyframe_insert(f'modifiers["Lines"]["{width_id}"]', frame=f)
        sun.rotation_euler[2] = t * 0.05
        sun.keyframe_insert("rotation_euler", frame=f)

    # markers pop in at each meeting; chords draw from the previous meeting point
    for k, (mk, _) in enumerate(marks):
        tk = meeting_time(k)
        for f in range(1, frames + 1, 2):
            t = (f - 1) / fps / k_t
            if t < T_DRAW0:
                s = 1.0 if k < 5 else 1.0
            else:
                x = (t - tk) / 0.5
                s = 0.0 if x < 0 else (1.0 + 0.6 * math.sin(min(1.0, x) * math.pi)) * min(1.0, x * 2)
            if k == 0 and T_DRAW0 <= t < tk + 0.01:
                s = 0.0
            mk.scale = (max(1e-4, s),) * 3
            mk.keyframe_insert("scale", frame=f)
    for c, length, k in chords:
        tk = meeting_time(k)
        for f in range(1, frames + 1, 2):
            t = (f - 1) / fps / k_t
            if t < T_DRAW0:
                g = 1.0
            else:
                g = smoother((t - tk - 0.2) / 1.6)
            c.scale = (max(1e-4, length * g), 1.0 if g > 0 else 1e-4, 1.0 if g > 0 else 1e-4)
            c.keyframe_insert("scale", frame=f)

    for ob in [cam, aim, cam_data, earth, venus, lines, sun] + [m[0] for m in marks] + [c[0] for c in chords]:
        set_linear(ob)

    # ---- overlay
    def T(x):
        return x * k_t

    ye, yv = [], []
    for f in range(1, frames + 1):
        d = day_at((f - 1) / fps / k_t)
        ye.append(int(math.floor(d / YEAR_E + 1e-6)) if (f - 1) / fps / k_t >= T_DRAW0 else 8)
        yv.append(int(math.floor(d / YEAR_V + 1e-6)) if (f - 1) / fps / k_t >= T_DRAW0 else 13)
    ye = [min(8, v) for v in ye]
    yv = [min(13, v) for v in yv]
    beats = [
        {"t0": T(4.4), "t1": T(9.6), "style": "kicker", "text": "A LINE EVERY 4 DAYS", "y": 1500},
        {"t0": T(12.2), "t1": T(15.6), "style": "kicker", "text": "THEY LINE UP", "y": 1500, "color": pal[2]},
        {"t0": T(21.0), "t1": T(24.4), "style": "kicker", "text": "584 DAYS LATER... AGAIN", "y": 1500},
        {"t0": T(46.2), "t1": T(50.4), "style": "badge", "text": "A PERFECT STAR", "sub": "5 meetings in 8 years",
         "y": 1450, "color": pal[2]},
        {"t0": T(51.0), "t1": T(56.0), "style": "kicker", "text": "8 EARTH YEARS = 13 VENUS YEARS", "y": 1500},
        {"t0": T(58.6), "t1": T(64.0), "style": "end", "text": "THE PENTAGRAM OF VENUS",
         "sub": "5, 8 and 13 are Fibonacci numbers", "y": 1450, "color": pal[2]},
    ]
    readouts = [
        {"t0": T(4.2), "t1": T(58.0), "values": ye, "fmt": "{:d}", "y": 330, "size": 120, "x": 320,
         "color": pal[3], "label": "EARTH ORBITS"},
        {"t0": T(4.2), "t1": T(58.0), "values": yv, "fmt": "{:d}", "y": 330, "size": 120, "x": 760,
         "color": pal[4], "label": "VENUS ORBITS"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [4, 5, 8, 13, 144, 225, 365, 584, 0.72],
        "summary": ("Earth and Venus orbit the Sun while a line connects them every 4 days for 8 years, drawing a "
                    "5-petal rose. Each time they line up a gold marker appears; the 5 meetings join into a star."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(3.5),
        "minimal": True,
    }
