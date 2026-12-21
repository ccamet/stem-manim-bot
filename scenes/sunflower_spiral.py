"""Golden-angle sunflower (~64 s), built for a clean, almost text-free lesson.

A sunflower head is built seed by seed with one rule: turn by an angle, place a seed slightly farther out (Vogel's
model: r = c*sqrt(n), angle = n * turn). At 90 degrees the seeds form 4 straight lines with huge gaps. The turn then
sweeps up through 120 (3 lines) and 135 (8 lines), slows to 137 (spirals, still gaps) and creeps to the golden angle,
137.5 degrees, where the seeds pack with no gaps. Then the 34 and 55 spirals light up one by one, the petals unfold
and the camera pulls back on the finished flower.

All seeds are one Geometry Nodes object, driven by keyframed Count / Angle / spiral-reveal inputs, so ~1,100
seeds stay cheap to render. The overlay is minimal: a big angle readout, a spiral counter and a few short words.
"""
import math

import bpy
from mathutils import Vector

from studio_rig import assign, link, make_emissive_material, set_linear, setup_studio, smooth

GOLDEN = 360.0 * (2.0 - (1.0 + math.sqrt(5.0)) / 2.0)  # 137.5077...

META = {
    "id": "sunflower_spiral",
    "style": "studio",
    "mood": "wonder_crystal",
    "equation": r"$137.5^\circ = 360^\circ \times (2-\varphi)$",
    "default_title": "The Angle That Builds a Sunflower",
    "default_hook": "WATCH THE GAPS DISAPPEAR",
    "default_payoff": "One tiny angle packs every seed perfectly",
    "default_caption": ("A sunflower adds each new seed after turning about 137.5 degrees, the golden angle. "
                        "Turn 90 and you get 4 lines with huge gaps. Turn 137.5 and the seeds pack perfectly, "
                        "forming 34 and 55 spirals, both Fibonacci numbers. #math #nature #fibonacci #science"),
    "facts": [
        "Each new seed is placed after turning by the same angle, a little farther from the center.",
        "With a 90 degree turn the seeds line up in 4 straight lines with big gaps.",
        "120 degrees gives 3 lines and 135 degrees gives 8 lines.",
        "At 137 degrees the seeds curve into spirals but still leave gaps.",
        "The golden angle, about 137.5 degrees, packs the seeds with no gaps.",
        "The golden angle is 360 degrees times (2 minus the golden ratio), about 137.5 degrees.",
        "The seeds form 34 spirals one way and 55 the other; 21, 34, 55 and 89 are Fibonacci numbers.",
        "This seed-packing model is called Vogel's model, published in 1979.",
    ],
    "variants": {"look": ["classic", "sunset"], "orbit": ["left", "right"]},
    "loop": False,
}

N_SEEDS = 1100
C = 0.062          # spacing: r = C * sqrt(n)
DOME = 0.045       # head curvature: z = -DOME * r^2
HEAD_Z = 2.6       # height of the head's centre
R_HEAD = C * math.sqrt(N_SEEDS)

LOOKS = {
    # seed base, seed tip, petal, glow34 hex, glow55 hex
    "classic": ((0.030, 0.016, 0.008), (0.11, 0.07, 0.03), (0.95, 0.45, 0.0), "#22D3EE", "#FB923C"),
    "sunset": ((0.035, 0.012, 0.010), (0.14, 0.06, 0.025), (0.95, 0.28, 0.01), "#67E8F9", "#F472B6"),
}


# ------------------------------------------------------------------ timing helpers
def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def keyed(t, keys, curve=smoother):
    """Piecewise interpolation through [(t, value), ...] with an eased curve between keys."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = (t - t0) / max(1e-9, t1 - t0)
            return v0 + (v1 - v0) * curve(u)
    return keys[-1][1]


T_HERO, T_BUILD, T_SWEEP, T_SPIRALS, T_BLOOM, T_END = 0.0, 3.6, 13.0, 35.6, 48.5, 58.5
ANGLE_KEYS = [(T_BUILD, 90.0), (13.2, 90.0), (16.5, 120.0), (18.0, 120.0), (21.5, 135.0), (23.0, 135.0),
              (26.0, 137.0), (29.0, 137.0), (34.5, GOLDEN)]


def count_at(t):
    if t < T_BUILD:
        return float(N_SEEDS)
    u = t - T_BUILD
    if u < 4.4:  # the rule, one seed at a time, in slow motion
        return 1.0 + u / 0.85
    # then speed up: ~6 -> all seeds by 12.5 s
    v = min(1.0, (u - 4.4) / (12.5 - T_BUILD - 4.4))
    return 1.0 + 4.4 / 0.85 + (N_SEEDS - 6.2) * (v ** 2.2)


def angle_at(t):
    if t < T_BUILD:
        return GOLDEN
    return keyed(t, ANGLE_KEYS)


# ------------------------------------------------------------------ meshes
def lathe(name, profile, segments=96):
    """Revolve [(r, z), ...] around Z."""
    verts, faces = [], []
    for s in range(segments):
        a = 2 * math.pi * s / segments
        for r, z in profile:
            verts.append((r * math.cos(a), r * math.sin(a), z))
    n = len(profile)
    for s in range(segments):
        s2 = (s + 1) % segments
        for i in range(n - 1):
            faces.append((s * n + i, s2 * n + i, s2 * n + i + 1, s * n + i + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    return smooth(link(bpy.data.objects.new(name, me)))


def seed_mesh():
    """A plump teardrop seed lying along +X (radially outward), ~1 unit long."""
    verts, faces = [], []
    nu, nv = 14, 12
    for i in range(nu + 1):
        u = i / nu
        x = u - 0.5
        rad = math.sin(math.pi * u) ** 0.75 * (0.75 + 0.5 * u)  # fatter at the outer end
        for j in range(nv):
            a = 2 * math.pi * j / nv
            verts.append((x, 0.40 * rad * math.cos(a), 0.26 * rad * math.sin(a) + 0.08 * rad))
    for i in range(nu):
        for j in range(nv):
            j2 = (j + 1) % nv
            faces.append((i * nv + j, i * nv + j2, (i + 1) * nv + j2, (i + 1) * nv + j))
    me = bpy.data.meshes.new("SeedMesh")
    me.from_pydata(verts, [], faces)
    o = smooth(link(bpy.data.objects.new("Seed", me)))
    o.hide_render = True
    o.hide_viewport = True
    o.location = (0, 0, -50)
    return o


def petal_mesh(name, length, width, cup=0.10, curl=0.18):
    verts, faces = [], []
    nu, nv = 16, 8
    for i in range(nu + 1):
        u = i / nu
        half = width / 2 * (math.sin(math.pi * min(1.0, u * 1.08)) ** 0.8) * (1 - 0.15 * u) + 0.004
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            x = u * length
            y = v * half
            z = cup * (v * v) * math.sin(math.pi * u) + curl * (u ** 2) * length * 0.3 - 0.02 * math.sin(math.pi * u)
            verts.append((x, y, z))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            faces.append((a, a + 1, a + nv + 2, a + nv + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = smooth(link(bpy.data.objects.new(name, me)))
    m = o.modifiers.new("Thick", "SOLIDIFY")
    m.thickness = 0.012
    return o


# ------------------------------------------------------------------ materials
def seed_material(base, tip, c34, c55):
    mat = bpy.data.materials.new("SeedMat")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.32
    for k in ("Coat Weight", "Clearcoat"):
        if k in b.inputs:
            b.inputs[k].default_value = 0.35
    # stripes along the seed + per-seed variation
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs["Vector"])
    wave = n.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 2.0
    L.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.55
    ramp.color_ramp.elements[0].color = (*base, 1.0)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (*tip, 1.0)
    L.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    oi = n.new("ShaderNodeObjectInfo")
    hue = n.new("ShaderNodeHueSaturation")
    vmap = n.new("ShaderNodeMapRange")
    vmap.inputs["To Min"].default_value = 0.7
    vmap.inputs["To Max"].default_value = 1.35
    L.new(oi.outputs["Random"], vmap.inputs["Value"])
    L.new(vmap.outputs["Result"], hue.inputs["Value"])
    L.new(ramp.outputs["Color"], hue.inputs["Color"])
    L.new(hue.outputs["Color"], b.inputs["Base Color"])

    # glow from the instancer attributes (spiral reveals and the newest seed)
    def attr(name):
        a = n.new("ShaderNodeAttribute")
        a.attribute_type = "INSTANCER"
        a.attribute_name = name
        return a.outputs["Fac"]

    def scaled(sock, rgb, k):
        mul = n.new("ShaderNodeMixRGB")
        mul.blend_type = "MULTIPLY"
        mul.inputs["Fac"].default_value = 1.0
        mul.inputs[1].default_value = (rgb[0] * k, rgb[1] * k, rgb[2] * k, 1.0)
        L.new(sock, mul.inputs[2])
        return mul.outputs["Color"]

    def add(a, b2):
        m = n.new("ShaderNodeMixRGB")
        m.blend_type = "ADD"
        m.inputs["Fac"].default_value = 1.0
        L.new(a, m.inputs[1])
        L.new(b2, m.inputs[2])
        return m.outputs["Color"]

    e = add(add(scaled(attr("g34"), c34, 1.0), scaled(attr("g55"), c55, 1.0)),
            scaled(attr("fresh"), (1.0, 0.72, 0.35), 0.22))
    L.new(e, b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.8
    return mat


def principled(name, color, rough=0.5, sss=0.0, sheen=0.0, coat=0.0, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    for keys, val in ((("Subsurface Weight", "Subsurface"), sss), (("Sheen Weight", "Sheen"), sheen),
                      (("Coat Weight", "Clearcoat"), coat)):
        for k in keys:
            if k in b.inputs:
                b.inputs[k].default_value = val
                break
    if sss > 0 and "Subsurface Radius" in b.inputs:
        b.inputs["Subsurface Radius"].default_value = (0.4, 0.2, 0.05)
    return mat


# ------------------------------------------------------------------ geometry nodes: the seed head
def seed_head(seed_obj, mat):
    ng = bpy.data.node_groups.new("Phyllotaxis", "GeometryNodeTree")
    itf = ng.interface
    itf.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    itf.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    socks = {}
    for nm in ("Count", "Angle", "R34", "R55", "Pop"):
        socks[nm] = itf.new_socket(name=nm, in_out="INPUT", socket_type="NodeSocketFloat")
    nodes, L = ng.nodes, ng.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")

    def val(x):
        if isinstance(x, (int, float)):
            v = nodes.new("ShaderNodeValue")
            v.outputs[0].default_value = float(x)
            return v.outputs[0]
        return x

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
    n = idx
    count = gin.outputs["Count"]
    ang = gin.outputs["Angle"]
    r = m("MULTIPLY", m("SQRT", m("ADD", n, 0.5)), C)
    theta = m("MULTIPLY", m("MULTIPLY", n, ang), math.pi / 180.0)
    x = m("MULTIPLY", r, m("COSINE", theta))
    y = m("MULTIPLY", r, m("SINE", theta))
    z = m("MULTIPLY", m("MULTIPLY", r, r), -DOME)
    pos = nodes.new("ShaderNodeCombineXYZ")
    L.new(x, pos.inputs[0])
    L.new(y, pos.inputs[1])
    L.new(z, pos.inputs[2])

    pts = nodes.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = N_SEEDS
    L.new(pos.outputs[0], pts.inputs["Position"])

    oi = nodes.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = seed_obj
    if "As Instance" in oi.inputs:
        oi.inputs["As Instance"].default_value = True

    # visible once placed: grows in over ~1.2 seeds with a small overshoot ("pop")
    k = m("SUBTRACT", count, n)  # >0 once placed
    vis = m("SMOOTH_MIN", m("MAXIMUM", m("DIVIDE", k, 1.2), 0.0), 1.0, 0.25)
    vis = m("MINIMUM", m("MAXIMUM", vis, 0.0), 1.0)
    fresh = m("MULTIPLY", m("MAXIMUM", m("SUBTRACT", 1.0, m("DIVIDE", k, 3.0)), 0.0), gin.outputs["Pop"])
    fresh = m("MULTIPLY", fresh, m("MINIMUM", m("MULTIPLY", k, 4.0), 1.0))
    size = m("MULTIPLY", m("ADD", 0.78, m("MULTIPLY", m("DIVIDE", n, float(N_SEEDS)), 0.30)), C * 2.3)
    scale = m("MULTIPLY", m("MULTIPLY", size, vis), m("ADD", 1.0, m("MULTIPLY", fresh, 0.6)))

    tilt = m("MULTIPLY", m("ARCTANGENT", m("MULTIPLY", r, 2 * DOME)), 1.0)
    rot = nodes.new("ShaderNodeCombineXYZ")
    L.new(tilt, rot.inputs[1])
    L.new(theta, rot.inputs[2])

    iop = nodes.new("GeometryNodeInstanceOnPoints")
    L.new(pts.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    try:
        e2r = nodes.new("FunctionNodeEulerToRotation")
        L.new(rot.outputs[0], e2r.inputs[0])
        L.new(e2r.outputs[0], iop.inputs["Rotation"])
    except RuntimeError:
        L.new(rot.outputs[0], iop.inputs["Rotation"])
    L.new(scale, iop.inputs["Scale"])
    sel = m("GREATER_THAN", k, 0.0)
    L.new(sel, iop.inputs["Selection"])

    # spiral ids: neighbours in the 34-family differ by 21 (21*13 = 1 mod 34), in the 55-family by 34
    # (34*34 = 1 mod 55), so p = (n mod F) * inverse sweeps round the head one spiral at a time.
    def spiral_glow(F, inv, reveal):
        p = m("FLOORED_MODULO", m("MULTIPLY", m("FLOORED_MODULO", n, float(F)), float(inv)), float(F))
        on = m("MINIMUM", m("MAXIMUM", m("SUBTRACT", reveal, p), 0.0), 1.0)
        alt = m("FLOORED_MODULO", p, 2.0)
        return m("MULTIPLY", on, alt)

    geo = iop.outputs[0]
    for name, sock in (("g34", spiral_glow(34, 13, gin.outputs["R34"])),
                       ("g55", spiral_glow(55, 34, gin.outputs["R55"])),
                       ("fresh", fresh)):
        st = nodes.new("GeometryNodeStoreNamedAttribute")
        st.data_type = "FLOAT"
        st.domain = "INSTANCE"
        st.inputs["Name"].default_value = name
        L.new(geo, st.inputs["Geometry"])
        L.new(sock, st.inputs["Value"])
        geo = st.outputs[0]
    sm = nodes.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    L.new(geo, sm.inputs["Geometry"])
    L.new(sm.outputs[0], gout.inputs[0])

    me = bpy.data.meshes.new("HeadSeedsMesh")
    obj = link(bpy.data.objects.new("HeadSeeds", me))
    mod = obj.modifiers.new("Phyllotaxis", "NODES")
    mod.node_group = ng
    ids = {nm: s.identifier for nm, s in socks.items()}
    obj.location = (0, 0, HEAD_Z)
    seed_obj.data.materials.append(mat)
    return obj, mod, ids


# ------------------------------------------------------------------ build
def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", 64.0))
    scale_t = dur / 64.0
    look = LOOKS.get(p.get("look", "classic"), LOOKS["classic"])
    side = 1.0 if p.get("orbit", "left") == "left" else -1.0
    scene = setup_studio("studio", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.5)
    frames = scene.frame_end

    def T(t):  # timeline in seconds, stretched if a shorter test duration is asked for
        return t * scale_t

    def tsec(f):
        return (f - 1) / fps / scale_t  # "story time" (0-64) for frame f

    # ---- materials
    from studio_rig import hex_color
    c34 = hex_color(look[3])[:3]
    c55 = hex_color(look[4])[:3]
    smat = seed_material(look[0], look[1], c34, c55)
    petal_mat = principled("PetalMat", look[2], rough=0.5, sss=0.1)
    disk_mat = principled("DiskMat", (0.018, 0.010, 0.004), rough=0.6)
    green = principled("GreenMat", (0.035, 0.12, 0.02), rough=0.55, sheen=0.5)
    back_mat = principled("BackMat", (0.05, 0.16, 0.03), rough=0.6, sheen=0.6)

    # ---- the head: seeds (geometry nodes), dark floret bed, green back, bracts, stem
    seed = seed_mesh()
    head, mod, ids = seed_head(seed, smat)

    prof = []
    for i in range(0, 25):
        rr = R_HEAD * 1.04 * i / 24
        prof.append((rr, -DOME * rr * rr - 0.035))
    for i in range(1, 13):  # rolled rim down to the back
        a = math.pi / 2 * i / 12
        rr = R_HEAD * 1.04 + 0.13 * math.sin(a)
        prof.append((rr, -DOME * (R_HEAD * 1.04) ** 2 - 0.035 - 0.13 * (1 - math.cos(a)) - 0.05 * i / 12))
    bed = lathe("FloretBed", prof)
    assign(bed, disk_mat)
    bed.location = (0, 0, HEAD_Z)

    z_rim = -DOME * R_HEAD ** 2 - 0.25
    back = lathe("HeadBack", [(R_HEAD * 1.10, z_rim + 0.06), (R_HEAD * 1.0, z_rim - 0.10), (R_HEAD * 0.7, z_rim - 0.30),
                              (0.45, z_rim - 0.45), (0.17, z_rim - 0.58), (0.12, z_rim - 0.75)], segments=64)
    assign(back, back_mat)
    back.location = (0, 0, HEAD_Z)

    z0 = HEAD_Z + z_rim - 0.62
    stem_pts = [(0.0, 0.0, z0)]
    for i in range(1, 9):
        u = i / 8
        stem_pts.append((0.08 * math.sin(u * 2.2), 0.25 * u * u, z0 - u * (z0 + 0.3)))
    cd = bpy.data.curves.new("StemCurve", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.11
    cd.bevel_resolution = 4
    sp = cd.splines.new("BEZIER")
    sp.bezier_points.add(len(stem_pts) - 1)
    for bp, q in zip(sp.bezier_points, stem_pts):
        bp.co = q
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    stem = link(bpy.data.objects.new("Stem", cd))
    assign(stem, green)

    # bracts: two rings of pointed green leaves under the rim
    bract_src = petal_mesh("BractSrc", 0.55, 0.28, cup=0.06, curl=0.3)
    bracts = []
    for i in range(34):
        o = bract_src.copy()
        o.data = bract_src.data
        link(o)
        a = math.radians(i * GOLDEN)
        ring = i % 2
        rr = R_HEAD * (0.98 - 0.12 * ring)
        o.location = (rr * math.cos(a), rr * math.sin(a), HEAD_Z + z_rim - 0.08 - 0.12 * ring)
        o.rotation_euler = (0.0, math.radians(35 + 15 * ring), a)
        assign(o, green)
        bracts.append(o)
    bpy.data.objects.remove(bract_src)

    # petals: 34 ray petals, each placed by the golden angle around the rim; they unfold for the hero shots
    petals = []
    psrc = petal_mesh("PetalSrc", 1.55, 0.46, cup=0.09, curl=0.25)
    for i in range(34):
        o = psrc.copy()
        o.data = psrc.data
        o.modifiers.clear()
        sm = o.modifiers.new("Thick", "SOLIDIFY")
        sm.thickness = 0.012
        link(o)
        a = math.radians(i * GOLDEN)
        ring = i % 2
        rr = R_HEAD * (1.0 - 0.03 * ring)
        o.location = (rr * math.cos(a), rr * math.sin(a), HEAD_Z - DOME * R_HEAD ** 2 - 0.10 - 0.04 * ring)
        o.scale = (1.0 + 0.08 * math.sin(i * 1.7), 1.0, 1.0)
        assign(o, petal_mat)
        petals.append((o, a, ring, (i * 0.618) % 1.0))
    bpy.data.objects.remove(psrc)

    # the "rule" arm: a glowing hand from the centre to the newest seed (only while the rule is shown)
    arm_mat = make_emissive_material("ArmMat", (1.0, 0.85, 0.5), 2.5)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.006, depth=1.0, location=(0.5, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    arm = bpy.context.active_object
    arm.name = "RuleArm"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    assign(arm, arm_mat)
    hub = bpy.data.objects.new("RuleHub", None)
    link(hub)
    arm.parent = hub

    # ---- cameras (one camera, keyed every frame; "cuts" are jumps between two frames)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.02
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.8
    cam = link(bpy.data.objects.new("Cam", cam_data))
    focus = link(bpy.data.objects.new("Focus", None))
    cam_data.dof.focus_object = focus
    scene.camera = cam
    trk = cam.constraints.new("TRACK_TO")
    trk.target = focus
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    def sph(az, el, dist, tgt):
        az, el = math.radians(az), math.radians(el)
        return (tgt[0] + dist * math.cos(el) * math.cos(az), tgt[1] + dist * math.cos(el) * math.sin(az),
                tgt[2] + dist * math.sin(el))

    centre = (0.0, 0.0, HEAD_Z)

    def shot(t):
        """Camera (location, target, lens, fstop) at story time t."""
        if t < T_BUILD:  # hero: slow push across the finished flower, low and close, shallow focus
            u = smoothstep(t / T_BUILD)
            tgt = (0.35 * side * (1 - u), -0.2, HEAD_Z - 0.05)
            return sph(-90 + side * (30 - 14 * u), 30 + 8 * u, 5.4 - 1.9 * u, tgt), tgt, 50, 2.2
        if t < T_SWEEP:  # the rule, from above: start tight on seed 1, pull out as the head grows
            cnt = count_at(t)
            reach = C * math.sqrt(max(cnt, 2.5)) * 1.15 + 0.10
            dist = 5.85 * reach
            spin = -90 + side * 12 * (t - T_BUILD) / (T_SWEEP - T_BUILD)
            return sph(spin, 84, dist, centre), centre, 35, 8.0
        if t < T_SPIRALS:  # angle sweep: top view, slow drift; push in on the gaps at 137 and pull back out
            push = keyed(t, [(13.0, 0.0), (24.5, 0.0), (26.5, 1.0), (29.5, 1.0), (34.5, 0.0)])
            dist = 14.4 - 4.5 * push
            spin = -78 + side * 25 * (t - T_SWEEP) / (T_SPIRALS - T_SWEEP)
            return sph(spin, 86 - 4 * push, dist, centre), centre, 35, 11.0
        if t < T_BLOOM:  # spirals light up: swing down to a 3/4 view and slowly back up
            u = smoothstep((t - T_SPIRALS) / 2.2)
            w = (t - T_SPIRALS) / (T_BLOOM - T_SPIRALS)
            el = 86 - 26 * u + 10 * smoothstep(w)
            return sph(-78 + side * (25 + 20 * w), el, 14.4 - 1.6 * u, centre), centre, 35, 8.0
        if t < T_END:  # bloom: petals unfold, camera pulls back and drops to reveal the whole flower
            u = smoother((t - T_BLOOM) / (T_END - T_BLOOM))
            tgt = (0.0, 0.0, HEAD_Z - 1.2 * u)
            return sph(-78 + side * (45 + 40 * u), 70 - 48 * u, 12.8 + 1.5 * u, tgt), tgt, 35, 6.0
        u = smoothstep((t - T_END) / (64.0 - T_END))  # end card: slow drift up, flower lower in frame
        tgt = (0.0, 0.0, HEAD_Z - 1.2 - 0.3 * u)
        return sph(-78 + side * (85 + 8 * u), 22 + 6 * u, 14.3 - 0.8 * u, tgt), tgt, 35, 6.0

    def petal_open(t):
        if t < T_BUILD:
            return 1.0
        if t < T_BLOOM:
            return 0.0
        return 1.0

    for f in range(1, frames + 1):
        t = tsec(f)
        loc, tgt, lens, fstop = shot(t)
        cam.location = loc
        focus.location = tgt
        cam_data.lens = lens
        cam_data.dof.aperture_fstop = fstop
        cam.keyframe_insert("location", frame=f)
        focus.keyframe_insert("location", frame=f)
        cam_data.keyframe_insert("lens", frame=f)
        cam_data.dof.keyframe_insert("aperture_fstop", frame=f)

        cnt = count_at(t)
        mod[ids["Count"]] = cnt
        mod[ids["Angle"]] = angle_at(t)
        mod[ids["R34"]] = keyed(t, [(37.0, -1.0), (41.5, 34.5), (42.4, 34.5), (43.2, -1.0)], curve=lambda x: x)
        mod[ids["R55"]] = keyed(t, [(43.0, -1.0), (46.6, 55.5), (47.6, 55.5), (48.4, -1.0)], curve=lambda x: x)
        mod[ids["Pop"]] = 1.0 if T_BUILD <= t < 8.5 else (1.0 - smoothstep((t - 8.5) / 1.5) if t < 10.0 else 0.0)
        for nm in ("Count", "Angle", "R34", "R55", "Pop"):
            head.keyframe_insert(f'modifiers["Phyllotaxis"]["{ids[nm]}"]', frame=f)

        # the rule arm points at the newest seed
        show_arm = T_BUILD <= t < 8.7
        newest = max(0.0, cnt - 1.0)
        hub.location = (0, 0, HEAD_Z + 0.03)
        hub.rotation_euler = (0, 0, math.radians(newest * angle_at(t)))
        reach = C * math.sqrt(newest + 0.5) if show_arm else 0.0
        hub.scale = (max(1e-4, reach), 1.0, 1.0) if show_arm else (1e-4, 1e-4, 1e-4)
        hub.keyframe_insert("location", frame=f)
        hub.keyframe_insert("rotation_euler", frame=f)
        hub.keyframe_insert("scale", frame=f)

    # petals: closed bud (pointing up) when hidden, unfolding with a stagger in the bloom
    for o, a, ring, jitter in petals:
        for f in range(1, frames + 1, 2):
            t = tsec(f)
            if t < T_BUILD:
                k = 1.0
            elif t < T_BLOOM:
                k = 0.0
            else:
                k = smoother((t - T_BLOOM - 0.9 * jitter - 0.4 * ring) / 3.2)
            droop = math.radians(-8 - 6 * ring + 4 * math.sin(a * 3))
            closed = math.radians(95)
            pitch = closed + (droop - closed) * k
            o.rotation_euler = (math.radians(8 * math.sin(a * 5)), pitch * -1, a)
            vis = 1.0 if (t < T_BUILD or t >= T_BLOOM) else 0.0
            s = max(1e-4, vis * (0.35 + 0.65 * min(1.0, k * 1.6)))
            o.scale = (s * (1.0 + 0.08 * math.sin(a * 7)), s, s)
            o.keyframe_insert("rotation_euler", frame=f)
            o.keyframe_insert("scale", frame=f)
    # bracts / back / stem hide from the top-down shots? They are under the head and out of view: keep them.

    for ob in [cam, focus, cam_data, cam_data.dof, head, hub] + [pp[0] for pp in petals]:
        set_linear(ob)

    # ---- overlay: per-frame readouts (angle, spiral counters) and a few words
    def fr(t):
        return T(t)

    angles, c34s, c55s = [], [], []
    for f in range(1, frames + 1):
        t = tsec(f)
        angles.append(round(angle_at(t), 1))
        c34s.append(int(max(0, min(34, math.floor(keyed(t, [(37.0, -1.0), (41.5, 34.5)], curve=lambda x: x) + 0.5)))))
        c55s.append(int(max(0, min(55, math.floor(keyed(t, [(43.0, -1.0), (46.6, 55.5)], curve=lambda x: x) + 0.5)))))
    angles = [GOLDEN_ROUND if abs(a - GOLDEN) < 0.05 else a for a in angles]

    beats = [
        {"t0": fr(4.0), "t1": fr(8.4), "style": "kicker", "text": "TURN. PLACE A SEED. REPEAT.", "y": 1500},
        {"t0": fr(10.2), "t1": fr(13.4), "style": "kicker", "text": "4 LINES. HUGE GAPS.", "y": 1500},
        {"t0": fr(16.6), "t1": fr(18.0), "style": "kicker", "text": "3 LINES", "y": 1500},
        {"t0": fr(21.6), "t1": fr(23.0), "style": "kicker", "text": "8 LINES", "y": 1500},
        {"t0": fr(26.2), "t1": fr(29.2), "style": "kicker", "text": "SPIRALS... STILL GAPS", "y": 1500},
        {"t0": fr(34.4), "t1": fr(37.6), "style": "badge", "text": "NO GAPS", "sub": "The golden angle",
         "y": 1450, "color": "#FDE047"},
        {"t0": fr(46.8), "t1": fr(49.6), "style": "kicker", "text": "FIBONACCI NUMBERS", "y": 1500,
         "color": "#FDE047"},
        {"t0": fr(59.0), "t1": fr(64.0), "style": "end", "text": "THE GOLDEN ANGLE", "sub": "Every seed: turn 137.5°",
         "y": 1450, "color": "#FDE047"},
    ]
    readouts = [
        {"t0": fr(3.9), "t1": fr(37.6), "values": angles, "fmt": "{:.1f}°", "y": 330, "size": 132,
         "color": "#FFFFFF", "label": "TURN PER SEED", "highlight": {"value": GOLDEN_ROUND, "color": "#FDE047"}},
        {"t0": fr(36.9), "t1": fr(47.6), "values": c34s, "fmt": "{:d}", "y": 330, "size": 132, "x": 330,
         "color": look[3], "label": "SPIRALS ↺"},
        {"t0": fr(42.9), "t1": fr(47.6), "values": c55s, "fmt": "{:d}", "y": 330, "size": 132, "x": 750,
         "color": look[4], "label": "SPIRALS ↻"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [90, 120, 135, 137, 137.5, 3, 4, 8, 21, 34, 55, 89, 360, 2, 1979],
        "summary": ("A 3D sunflower head is rebuilt seed by seed with one rule: turn, then place a seed. At 90 "
                    "degrees the seeds form 4 lines with gaps; the angle sweeps through 120 and 135 to 137 "
                    "(spirals with gaps) and finally 137.5, the golden angle, where they pack with no gaps. "
                    "Then 34 and 55 spirals light up and the petals unfold."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(3.5),
        "minimal": True,
    }


GOLDEN_ROUND = 137.5
