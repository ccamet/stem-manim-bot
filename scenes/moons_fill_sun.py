"""How many Moons would it take to fill the Sun? (~45 s, hook-first loop, doubling counter, hard cuts).

The Sun's volume is about 64 million Moons (radius 695,700 km vs 1,737 km: 400.4 cubed), or about 1.3 million
Earths, and Earth holds about 49 Moons. The counter doubles: 1, 2, 4, 8 ... after 25 doublings (33.5 million) the
Sun is only half full, and one more doubling would overflow it.

Two sets, joined by hard cuts:
  A (near y = 60): Earth with a ball of real-size Moons packed beside it (1 -> 64; at 49 the ball matches Earth).
  B (origin): a see-through glowing Sun (R = 10) that fills with Moons from the bottom. The fill is drawn as a
     cap: a clipped sphere + a flat top with a packed-ball (Voronoi) surface the size of a Moon, so it is honest
     at every scale without millions of objects. Tiny Earth floats beside it for scale.
Frame 1 shows the payoff (the Sun full) and the last frame matches it, so replays loop.
"""
import math
from pathlib import Path

import bpy

from studio_rig import assign, link, make_emissive_material, set_linear, setup_studio, smooth

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"

META = {
    "id": "moons_fill_sun",
    "style": "deep_space",
    "mood": "epic_tension",
    "equation": "",
    "default_title": "How Many Moons Would It Take to Fill the Sun?",
    "default_hook": "KEEP DOUBLING",
    "default_payoff": "About 64 million Moons fill the Sun",
    "default_caption": ("How many Moons would it take to fill the Sun? Keep doubling: 49 Moons make one Earth, 33 "
                        "million only fill half the Sun, and one more doubling overflows it. About 64 million in "
                        "all. #space #science #moon #sun #astronomy"),
    "facts": [
        "The Sun's radius is about 695,700 km and the Moon's is about 1,737 km, about 400 times smaller.",
        "So the Sun's volume is about 64 million Moons (400 cubed).",
        "Earth's volume is about 49 Moons, and the Sun's is about 1.3 million Earths.",
        "Doubling from 1 Moon: 25 doublings give 33.5 million Moons, only about half the Sun.",
        "One more doubling (67 million) would overflow the Sun.",
        "Counting by volume, as if the Moons were melted down to fill the gaps.",
        "Moon and Earth images are from NASA.",
    ],
    "variants": {"glow": ["orange", "gold"], "side": ["left", "right"]},
    "loop": False,
}

N_FULL = 64.2e6          # Sun volume in Moons
R_SUN = 10.0
EARTH_IN_MOONS = 49.3
A_POS = (0.0, 400.0, 0.0)  # set A centre (far from the Sun, which sits behind the camera)
R_EARTH_A = 1.0
R_MOON_A = R_EARTH_A / EARTH_IN_MOONS ** (1 / 3)
DUR = 45.0
GLOW = {"orange": ((1.0, 0.42, 0.08), "#FDBA74"), "gold": ((1.0, 0.62, 0.15), "#FCD34D")}

# time of each doubling: count = 2**i (i = 0..25), then the last step fills to the brim
STEP_T = [2.6, 5.8, 6.8, 7.8, 9.0, 10.0, 11.0,           # 1 .. 64 (set A)
          12.0, 12.6, 13.2, 13.8,                        # 128 .. 1,024
          14.8, 15.5, 16.2, 16.9,                        # 2k .. 16k
          17.8, 18.6, 19.4, 20.2,                        # 32k .. 262k
          21.4, 22.4, 23.4,                              # 524k .. 2.1M
          25.0, 26.5, 29.0, 32.0]                        # 4.2M, 8.4M, 16.8M, 33.5M
T_FULL0, T_FULL1 = 36.0, 39.0                            # the last (partial) doubling: 33.5M -> 64M


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def doublings(t):
    """Continuous log2(count) for the fill animation; the counter itself steps."""
    if t < 2.4:
        return 25.0  # the hook: half full
    k = 0.0
    for i, ts in enumerate(STEP_T[1:], start=1):
        k = (i - 1) + smoothstep((t - ts) / 0.45) if t >= ts else k
        if t < ts:
            break
    if t >= T_FULL0:
        k = 25 + (math.log2(N_FULL) - 25) * smoothstep((t - T_FULL0) / (T_FULL1 - T_FULL0))
    return k


def count_at(t):
    if t < 2.4:
        return 2 ** 25
    if t >= T_FULL1:
        return N_FULL
    if t >= T_FULL0:
        return 2 ** doublings(t)
    n = 1
    for i, ts in enumerate(STEP_T):
        if t >= ts:
            n = 2 ** i
    return n


def count_txt(n):
    if n >= N_FULL:
        return "64 MILLION"
    return f"{int(n):,}"


def pct_txt(n):
    p = 100.0 * n / N_FULL
    if p >= 99.95:
        return "SUN: 100% FULL"
    if p >= 1:
        return f"SUN: {p:.0f}% FULL" if p >= 10 else f"SUN: {p:.1f}% FULL"
    d = -math.floor(math.log10(p)) + 1
    return f"SUN: {p:.{d}f}% FULL"


def cap_height(frac):
    """Height of a spherical cap holding `frac` of the sphere's volume (R = 1)."""
    lo, hi = 0.0, 2.0
    for _ in range(60):
        h = (lo + hi) / 2
        if h * h * (3 - h) / 4 < frac:
            lo = h
        else:
            hi = h
    return (lo + hi) / 2


def fcc_points(n, r):
    """The n face-centred-cubic lattice points nearest the origin (spheres of radius r, touching)."""
    pts = []
    m = 5
    for i in range(-m, m + 1):
        for j in range(-m, m + 1):
            for k in range(-m, m + 1):
                if (i + j + k) % 2 == 0:
                    s = r * math.sqrt(2)
                    pts.append((i * s, j * s, k * s))
    pts.sort(key=lambda p: (round(p[0] ** 2 + p[1] ** 2 + p[2] ** 2, 6), p[2], p[0], p[1]))
    return pts[:n]


GOLDEN = math.pi * (3 - math.sqrt(5))
R_MOON_B = R_SUN / 400.4
C_DISC = 2 * R_MOON_B * math.sqrt(0.9 / math.pi)       # Vogel spiral: one Moon per point, nearly touching
N_SPHERE = int(4 * math.pi * (R_SUN * 0.985) ** 2 / (0.9 * (2 * R_MOON_B) ** 2))


def moon_pack(proto):
    """Real 3D Moons on the visible fill: a Vogel (sunflower) disc on the flat top, whose point count sets its
    radius, and a Fibonacci sphere ordered bottom-up for the curved part below the level (count = how high)."""
    ng = bpy.data.node_groups.new("MoonPack", "GeometryNodeTree")
    itf = ng.interface
    itf.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    itf.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    socks = {nm: itf.new_socket(name=nm, in_out="INPUT", socket_type="NodeSocketFloat")
             for nm in ("DiscCount", "DiscZ", "SphereCount")}
    nodes, L = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")

    def m(op, a, b=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                node.inputs[i].default_value = float(x)
            else:
                L.new(x, node.inputs[i])
        return node.outputs[0]

    def xyz(x, y, z):
        c = nodes.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                c.inputs[i].default_value = float(v)
            else:
                L.new(v, c.inputs[i])
        return c.outputs[0]

    idx = nodes.new("GeometryNodeInputIndex").outputs[0]
    # disc
    r = m("MULTIPLY", m("SQRT", m("ADD", idx, 0.5)), C_DISC)
    th = m("MULTIPLY", idx, GOLDEN)
    disc = nodes.new("GeometryNodePoints")
    L.new(gin.outputs["DiscCount"], disc.inputs["Count"])
    L.new(xyz(m("MULTIPLY", r, m("COSINE", th)), m("MULTIPLY", r, m("SINE", th)), gin.outputs["DiscZ"]),
          disc.inputs["Position"])
    # sphere, from the bottom up
    zz = m("SUBTRACT", m("DIVIDE", m("MULTIPLY", m("ADD", idx, 0.5), 2.0), float(N_SPHERE)), 1.0)
    rr = m("SQRT", m("MAXIMUM", m("SUBTRACT", 1.0, m("MULTIPLY", zz, zz)), 0.0))
    Rf = R_SUN * 0.985
    sp = nodes.new("GeometryNodePoints")
    L.new(gin.outputs["SphereCount"], sp.inputs["Count"])
    L.new(xyz(m("MULTIPLY", m("MULTIPLY", rr, m("COSINE", th)), Rf), m("MULTIPLY", m("MULTIPLY", rr, m("SINE", th)), Rf),
              m("MULTIPLY", zz, Rf)), sp.inputs["Position"])
    # jitter so the lattice doesn't make moire patterns
    jit = nodes.new("FunctionNodeRandomValue")
    jit.data_type = "FLOAT_VECTOR"
    j = 0.45 * C_DISC * math.sqrt(math.pi)
    jit.inputs["Min"].default_value = (-j, -j, -0.15 * j)
    jit.inputs["Max"].default_value = (j, j, 0.15 * j)
    jit.inputs["Seed"].default_value = 3
    jv = [o for o in jit.outputs if o.type == "VECTOR" and o.enabled][0]
    join = nodes.new("GeometryNodeJoinGeometry")
    for pts_node in (sp, disc):
        sp_ = nodes.new("GeometryNodeSetPosition")
        L.new(pts_node.outputs[0], sp_.inputs["Geometry"])
        L.new(jv, sp_.inputs["Offset"])
        L.new(sp_.outputs[0], join.inputs[0])

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto
    if "As Instance" in oi.inputs:
        oi.inputs["As Instance"].default_value = True
    rnd = nodes.new("FunctionNodeRandomValue")
    rnd.data_type = "FLOAT_VECTOR"
    rnd.inputs["Max"].default_value = (6.283, 6.283, 6.283)
    rsc = nodes.new("FunctionNodeRandomValue")
    rsc.data_type = "FLOAT"
    rsc.inputs[2].default_value = 0.92
    rsc.inputs[3].default_value = 1.05
    rsc.inputs["Seed"].default_value = 7
    iop = nodes.new("GeometryNodeInstanceOnPoints")
    L.new(join.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    vec_out = [o for o in rnd.outputs if o.type == "VECTOR" and o.enabled][0]
    try:
        e2r = nodes.new("FunctionNodeEulerToRotation")
        L.new(vec_out, e2r.inputs[0])
        L.new(e2r.outputs[0], iop.inputs["Rotation"])
    except RuntimeError:
        L.new(vec_out, iop.inputs["Rotation"])
    f_out = [o for o in rsc.outputs if o.type == "VALUE" and o.enabled][0]
    L.new(f_out, iop.inputs["Scale"])
    L.new(iop.outputs[0], gout.inputs[0])

    obj = link(bpy.data.objects.new("MoonPack", bpy.data.meshes.new("MoonPackMesh")))
    mod = obj.modifiers.new("MoonPack", "NODES")
    mod.node_group = ng
    return obj, {nm: sk.identifier for nm, sk in socks.items()}


def textured(name, tex, rim_rgb, rim, rough=0.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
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


def fill_material(clip):
    """Packed Moons seen from afar: Voronoi cells one Moon wide, domed with a bump. With clip=True, anything
    above the keyed 'Level' (object z) is transparent, so a sphere turns into the filled cap."""
    mat = bpy.data.materials.new("FillClip" if clip else "FillTop")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    out = n.get("Material Output")
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 1.0 / (2 * R_SUN / 400.4)  # cells one Moon across
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    # dome: height = 1 - (d / 0.5)^2
    sq = n.new("ShaderNodeMath")
    sq.operation = "MULTIPLY"
    sq.inputs[1].default_value = 4.0
    d2 = n.new("ShaderNodeMath")
    d2.operation = "MULTIPLY"
    L.new(vor.outputs["Distance"], d2.inputs[0])
    L.new(vor.outputs["Distance"], d2.inputs[1])
    L.new(d2.outputs[0], sq.inputs[0])
    inv = n.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(sq.outputs[0], inv.inputs[1])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.9
    bump.inputs["Distance"].default_value = 0.02
    L.new(inv.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    # grey with per-Moon variation and dark gaps
    sep = n.new("ShaderNodeSeparateColor")
    L.new(vor.outputs["Color"], sep.inputs[0])
    shade = n.new("ShaderNodeMapRange")
    shade.inputs["To Min"].default_value = 0.06
    shade.inputs["To Max"].default_value = 0.12
    L.new(sep.outputs[0], shade.inputs["Value"])
    gap = n.new("ShaderNodeMapRange")
    gap.inputs["From Min"].default_value = 0.0
    gap.inputs["From Max"].default_value = 0.6
    gap.inputs["To Min"].default_value = 0.35
    gap.inputs["To Max"].default_value = 1.0
    L.new(inv.outputs[0], gap.inputs["Value"])
    mul = n.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(shade.outputs[0], mul.inputs[0])
    L.new(gap.outputs[0], mul.inputs[1])
    comb = n.new("ShaderNodeCombineColor")
    L.new(mul.outputs[0], comb.inputs[0])
    L.new(mul.outputs[0], comb.inputs[1])
    m3 = n.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    m3.inputs[1].default_value = 0.95
    L.new(mul.outputs[0], m3.inputs[0])
    L.new(m3.outputs[0], comb.inputs[2])
    L.new(comb.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    level = None
    if clip:
        level = n.new("ShaderNodeValue")
        level.name = "Level"
        sxyz = n.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Object"], sxyz.inputs[0])
        gt = n.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        L.new(sxyz.outputs["Z"], gt.inputs[0])
        L.new(level.outputs[0], gt.inputs[1])
        tr = n.new("ShaderNodeBsdfTransparent")
        mix = n.new("ShaderNodeMixShader")
        L.new(gt.outputs[0], mix.inputs["Fac"])
        L.new(b.outputs[0], mix.inputs[1])
        L.new(tr.outputs[0], mix.inputs[2])
        L.new(mix.outputs[0], out.inputs["Surface"])
    return mat, level


def sun_shell_material(rgb):
    """See-through glowing Sun: bright limb, faint glowing body, boiling granulation."""
    mat = bpy.data.materials.new("SunShell")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    for x in list(n):
        n.remove(x)
    out = n.new("ShaderNodeOutputMaterial")
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 6.0
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.9, rgb[1] * 0.35, rgb[2] * 0.1, 1)
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (1.0, min(1.0, rgb[1] * 1.6), min(1.0, rgb[2] * 2.0), 1)
    L.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    em = n.new("ShaderNodeEmission")
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 7.0
    tr = n.new("ShaderNodeBsdfTransparent")
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    pw = n.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    L.new(lw.outputs["Facing"], pw.inputs[0])
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.85
    add.inputs[2].default_value = 0.018
    L.new(pw.outputs[0], add.inputs[0])
    # seen from inside (camera within the Sun), the walls glow: keyed 'Inside' value x backfacing
    inside = n.new("ShaderNodeValue")
    inside.name = "Inside"
    geo = n.new("ShaderNodeNewGeometry")
    ib = n.new("ShaderNodeMath")
    ib.operation = "MULTIPLY"
    L.new(inside.outputs[0], ib.inputs[0])
    L.new(geo.outputs["Backfacing"], ib.inputs[1])
    ib2 = n.new("ShaderNodeMath")
    ib2.operation = "MULTIPLY_ADD"
    ib2.inputs[1].default_value = 0.22
    ib2.use_clamp = True
    L.new(ib.outputs[0], ib2.inputs[0])
    L.new(add.outputs[0], ib2.inputs[2])
    mix = n.new("ShaderNodeMixShader")
    L.new(ib2.outputs[0], mix.inputs["Fac"])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    return mat, inside


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    glow_rgb, glow_hex = GLOW.get(p.get("glow", "orange"), GLOW["orange"])
    side = 1.0 if p.get("side", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.6, exposure=0.3)
    frames = scene.frame_end
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.2

    # ---------------- set B: the Sun (origin) ----------------
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_SUN, segments=128, ring_count=64)
    shell = smooth(bpy.context.active_object)
    shell.name = "SunShell"
    shell_mat, inside = sun_shell_material(glow_rgb)
    assign(shell, shell_mat)
    shell.visible_shadow = False
    sl = bpy.data.lights.new("SunGlow", "POINT")
    sl.energy = 2500.0
    sl.shadow_soft_size = 3.0
    sl.color = (1.0, 0.75, 0.45)
    sun_light = link(bpy.data.objects.new("SunGlow", sl))
    sun_light.location = (0, 0, 2.0)

    clip_mat, level = fill_material(True)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_SUN * 0.985, segments=128, ring_count=64)
    fill = smooth(bpy.context.active_object)
    fill.name = "FillCap"
    assign(fill, clip_mat)
    top_mat, _ = fill_material(False)
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=1.0, fill_type="NGON")
    top = bpy.context.active_object
    top.name = "FillTop"
    assign(top, top_mat)

    moon_b_mat = textured("MoonB", ASSETS / "moon_nasa.jpg", (0.75, 0.8, 0.9), 0.5, 0.95)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_MOON_B, segments=16, ring_count=10, location=(0, 0, -500))
    proto_b = smooth(bpy.context.active_object)
    proto_b.name = "MoonProtoB"
    assign(proto_b, moon_b_mat)
    proto_b.hide_render = True
    pack, pack_ids = moon_pack(proto_b)

    # tiny Earth beside the Sun for scale (radius 1/109 of the Sun's)
    earth_b_mat = textured("EarthB", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), 3.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_SUN / 109.0, segments=48, ring_count=24,
                                         location=(-(R_SUN + 0.9) * side, -4.0, -6.0))
    earth_b = smooth(bpy.context.active_object)
    earth_b.name = "EarthB"
    assign(earth_b, earth_b_mat)
    tag_m = make_emissive_material("EarthTag", (0.45, 0.75, 1.0), 6.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=R_SUN / 109.0 * 3.2, minor_radius=0.012, major_segments=64,
                                     minor_segments=6, location=earth_b.location)
    tag = bpy.context.active_object
    assign(tag, tag_m)

    # ---------------- set A: Earth + a ball of Moons ----------------
    earth_mat = textured("EarthA", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), 2.2, 0.7)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_EARTH_A, segments=96, ring_count=48,
                                         location=(A_POS[0], A_POS[1], A_POS[2] + 1.5))
    earth = smooth(bpy.context.active_object)
    earth.name = "EarthA"
    earth.rotation_euler = (math.radians(23.4), 0, 0)
    assign(earth, earth_mat)
    moon_mat = textured("MoonA", ASSETS / "moon_nasa.jpg", (0.75, 0.8, 0.9), 0.8, 0.95)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R_MOON_A, segments=48, ring_count=24)
    proto = smooth(bpy.context.active_object)
    assign(proto, moon_mat)
    mesh = proto.data
    bpy.data.objects.remove(proto)
    ball_c = (A_POS[0], A_POS[1], A_POS[2] - 1.45)
    pts = fcc_points(64, R_MOON_A)
    moons = []
    for i, (x, y, z) in enumerate(pts):
        o = link(bpy.data.objects.new(f"Moon{i}", mesh))
        o.location = (ball_c[0] + x, ball_c[1] + y, ball_c[2] + z)
        o.rotation_euler = (0.3 * i, 0.7 * i, 1.1 * i) if i else (0.0, 0.0, math.radians(90))
        moons.append(o)

    key = bpy.data.objects.get("KeySun")
    if key is not None:
        from mathutils import Vector
        az, el = math.radians(-90 + 55 * side), math.radians(30)
        d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        key.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        key.data.energy = 4.5

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.01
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

    def level_z(t):
        frac = min(1.0, 2 ** doublings(t) / N_FULL)
        return (-1.0 + cap_height(frac)) * R_SUN * 0.985

    def shot(az0, az1, el0, el1, d0, d1, tgt, lens=35):
        def fn(t, u):
            tg = tgt(t) if callable(tgt) else tgt
            e = smoothstep(u)
            return sph(-90 + ((az0 + (az1 - az0) * e) + 90) * side, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e, tg), tg, lens
        return fn

    A = A_POS
    def sea(dx0, dx1, h):
        """Low over the fill, looking across the Moons at the glowing dome (z follows the level)."""
        def fn(t, u):
            zl_ = level_z(t)
            x = (dx0 + (dx1 - dx0) * smoothstep(u)) * side
            return (x, -5.0, zl_ + h), (x * 0.3, 6.0, zl_ + h + 0.9), 24
        return fn

    HOOK_T = 33.0  # the hook shows the "only half full" moment

    def hook(t, u):
        return sea(0.0, 0.3, 0.3)(HOOK_T, u)
    BALL = (A[0], A[1], A[2] - 1.45)
    SHOTS = [  # every boundary is a hard cut
        (0.0, 2.4, hook),
        (2.4, 5.6, shot(-80, -70, 10, 12, 2.6, 2.2, BALL, 40)),                               # one Moon, close
        (5.6, 8.6, shot(-112, -100, 22, 18, 17.5, 16.8, (A[0], A[1], A[2] + 0.2), 35)),        # Earth + 2..8
        (8.6, 11.6, shot(-76, -84, 8, 12, 17.0, 16.4, (A[0], A[1], A[2] - 0.05), 35)),                                # 16..64, 49 = Earth
        (11.6, 14.6, shot(-96, -90, 10, 12, 70.0, 64.0, (-2.0 * side, 0, 0), 35)),           # the Sun + tiny Earth
        (14.6, 17.6, lambda t, u: (sph(-90 + 30 * side, 14, 7.5 - 1.0 * u, (2.0, 0, level_z(t))),
                                   (0, 0, level_z(t) + 0.2), 30)),                           # down at the puddle
        (17.6, 21.0, shot(-120, -105, 34, 30, 62.0, 58.0, (0, 0, -1.0), 35)),
        (21.0, 24.5, lambda t, u: (sph(-90 + (60 + 10 * u) * side, 4, 30.0, (0, 0, level_z(t))),
                                   (0, 0, level_z(t) + 1.0), 35)),                           # side, at the level
        (24.5, 28.0, shot(-90, -70, 62, 58, 56.0, 53.0, (0, 0, -1.0), 35)),                  # from above
        (28.0, 31.5, shot(-150, -140, 6, 8, 60.0, 57.0, (0, 0, 0), 35)),                     # low and wide
        (31.5, 35.0, sea(0.3, 0.7, 0.3)),                                                   # half full, up close
        (35.0, 39.5, shot(-60, -80, 24, 16, 66.0, 62.0, (0, 0, 0), 35)),                     # last doubling
        (39.5, 45.0, shot(-96, -90, 16, 14, 66.0, 62.0, (0, 0, 0), 35)),                     # full Sun
    ]

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
        if t >= SHOTS[-1][1] - 1e-6:
            loc, tgt, lens = SHOTS[-1][2](t, 1.0)
        cam.location = loc
        aim.location = tgt
        cam_data.lens = lens
        cam.keyframe_insert("location", frame=f)
        aim.keyframe_insert("location", frame=f)
        cam_data.keyframe_insert("lens", frame=f)

        inside.outputs[0].default_value = 1.0 if (t < 2.4 or 31.5 <= t < 35.0) else 0.0
        inside.outputs[0].keyframe_insert("default_value", frame=f)
        # the fill
        zl = level_z(t)
        level.outputs[0].default_value = zl
        level.outputs[0].keyframe_insert("default_value", frame=f)
        rr = math.sqrt(max(0.0, (R_SUN * 0.985) ** 2 - zl * zl))
        top.location = (0, 0, zl)
        top.scale = (max(1e-4, rr),) * 2 + (1.0,)
        top.keyframe_insert("location", frame=f)
        top.keyframe_insert("scale", frame=f)
        frac_z = (zl / (R_SUN * 0.985) + 1.0) / 2.0
        for nm, v in (("DiscCount", (rr / C_DISC) ** 2 if frac_z < 0.999 else 0.0),
                      ("DiscZ", zl + R_MOON_B * 0.6),
                      ("SphereCount", N_SPHERE * frac_z)):
            pack.modifiers["MoonPack"][pack_ids[nm]] = float(v)
            pack.keyframe_insert(f'modifiers["MoonPack"]["{pack_ids[nm]}"]', frame=f)
        # the Sun's inner glow light sits above the fill (and dims once it is buried)
        sun_light.location = (0, 0, min(R_SUN * 0.6, zl + 2.5))
        sun_light.keyframe_insert("location", frame=f)
        sl.energy = 2500.0 * (1.0 - smoothstep((zl / R_SUN - 0.3) / 0.6))
        sl.keyframe_insert("energy", frame=f)

        # set A: each Moon pops in at its doubling, a few at a time
        n_now = count_at(t) if 2.4 <= t < 12.0 else 0
        for i, o in enumerate(moons):
            if i == 0:
                t_in = STEP_T[0]
            else:
                step = int(math.log2(i)) + 1
                k_in = (i - 2 ** (step - 1)) / max(1, 2 ** (step - 1))
                t_in = STEP_T[step] + 0.35 * k_in
            g = smoothstep((t - t_in) / 0.18) if (2.4 <= t < 12.0) else 0.0
            pop = 1.0 + 0.25 * math.sin(min(1.0, max(0.0, (t - t_in) / 0.3)) * math.pi)
            s = max(1e-4, g * pop)
            o.scale = (s, s, s)
            o.keyframe_insert("scale", frame=f)
        earth.rotation_euler[2] = 0.08 * t
        earth.keyframe_insert("rotation_euler", frame=f)
        del n_now

    for ob in [cam, aim, cam_data, top, sun_light, sl, earth, pack] + moons:
        set_linear(ob)
    set_linear(clip_mat.node_tree)

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    counts, pcts = [], []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        n = count_at(t)
        counts.append(count_txt(n))
        pcts.append(pct_txt(n))
    beats = [
        {"t0": T(2.6), "t1": T(5.5), "style": "kicker", "text": "START WITH ONE MOON", "y": 1500},
        {"t0": T(5.9), "t1": T(8.5), "style": "kicker", "text": "KEEP DOUBLING", "y": 1500},
        {"t0": T(10.2), "t1": T(11.6), "style": "badge", "text": "49", "sub": "Moons make one Earth",
         "y": 1530, "color": glow_hex},
        {"t0": T(12.0), "t1": T(14.5), "style": "kicker", "text": "NOW FILL THE SUN", "y": 1500},
        {"t0": T(15.0), "t1": T(17.5), "style": "kicker", "text": "THEY SINK TO THE BOTTOM", "y": 1500},
        {"t0": T(22.6), "t1": T(24.4), "style": "kicker", "text": "2 MILLION MOONS: 3%", "y": 1500,
         "color": glow_hex},
        {"t0": T(29.1), "t1": T(31.4), "style": "kicker", "text": "16 MILLION: A QUARTER", "y": 1500,
         "color": glow_hex},
        {"t0": T(32.1), "t1": T(35.0), "style": "kicker", "text": "33 MILLION: ONLY HALF FULL", "y": 1500,
         "color": glow_hex},
        {"t0": T(35.2), "t1": T(39.3), "style": "kicker", "text": "ONE MORE DOUBLING OVERFLOWS IT", "y": 1500},
        {"t0": T(39.6), "t1": T(45.0), "style": "end", "text": "64 MILLION MOONS",
         "sub": "That's 1.3 million Earths", "y": 1450, "color": glow_hex},
    ]
    readouts = [
        {"t0": T(2.5), "t1": T(45.0), "values": counts, "fmt": "{}", "y": 330, "size": 116, "color": "#FFFFFF",
         "label": "MOONS"},
        {"t0": T(11.8), "t1": T(45.0), "values": pcts, "fmt": "{}", "y": 520, "size": 50, "color": glow_hex},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [64, 49, 1.3, 400, 695700, 1737, 25, 33.5, 33, 67, 2, 3, 16, 100, 50],
        "summary": ("Start with one Moon and keep doubling. 49 Moons make one Earth; the Sun fills from the bottom, "
                    "is only half full at 33 million after 25 doublings, and one more doubling overflows it: about "
                    "64 million Moons."),
        "beats": beats,
        "readouts": readouts,
        "labels": [{"obj": "EarthB", "t0": T(12.0), "t1": T(14.5), "kind": "text", "text": "EARTH", "dy": -60}],
        "track": ["EarthB"],
        "intro_end": T(2.3),
        "intro": "question",
        "minimal": True,
    }
