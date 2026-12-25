"""What if you fell through the Earth? (~45 s, hook-first loop, cutaway Earth, live clock + speed).

Drop into a straight tunnel from pole to pole (no air, no heat, no spin). The motion is integrated through a
simplified PREM model of Earth's layers (see _fall_table): gravity first rises about 8% down to the core boundary
(2,900 km down), then fades to zero at the centre; top speed ~35,000 km/h; the other side after ~38 minutes
(Klotz 2015: 38 min 11 s). A uniform Earth would take 42 minutes, so "the heavy core saves you 4 minutes".
Then you fall back (round trip ~77 minutes). The video ends at the centre crossing that frame 1 shows, so it loops.
Looks (Caleb, Dec 22 2026: "rn its just a circle and a dot"): an explorer in a blue suit jumps into a hole in
a city square (Madrid, night), falls down a shaft whose walls change with each layer (rock, glowing mantle cracks,
liquid iron, white-hot inner core), and pops out in a city in New Zealand (day); a few cutaway shots show where.
"""
import math
from pathlib import Path

import bpy

from studio_rig import assign, link, make_emissive_material, set_linear, setup_studio, smooth

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
R = 3.0
R_KM = 6371.0
# Simplified PREM (Dziewonski & Anderson 1981): shells (inner km, outer km, density g/cm3 at inner, at outer).
PREM = [(0, 1221.5, 13.09, 12.76), (1221.5, 3480, 12.17, 9.90), (3480, 3630, 5.57, 5.51), (3630, 5701, 5.51, 4.38),
        (5701, 5971, 3.99, 3.54), (5971, 6151, 3.54, 3.37), (6151, 6346.6, 3.37, 3.37), (6346.6, 6371, 2.9, 2.6)]


def _fall_table():
    """Integrate the fall from the surface to the centre in the layered Earth (no air, no spin).
    Returns rows (seconds, radius km, speed km/h, gravity as % of surface) and the time to the centre.
    Checked: 38.4 min pole to pole (Klotz 2015 gets 38 min 11 s), gravity peaks ~1.08 g at the core boundary,
    top speed ~35,500 km/h. The uniform-Earth textbook answer is 42 min."""
    G, n = 6.674e-11, 4000
    dr = R_KM * 1e3 / n
    mass = [0.0] * (n + 1)

    def rho(rk):
        for a, b, d0, d1 in PREM:
            if a <= rk <= b:
                return 1000 * (d0 + (d1 - d0) * (rk - a) / (b - a))
        return 2600.0
    for i in range(n):
        r = (i + 0.5) * dr
        mass[i + 1] = mass[i] + 4 * math.pi * r * r * rho(r / 1e3) * dr
    k = 5.972e24 / mass[-1]  # match Earth's mass (the shells are simplified)

    def g(r):
        return G * mass[min(n, int(r / dr))] * k / max(r, 1.0) ** 2
    g0 = g(R_KM * 1e3)
    rows, r, v, t, dt = [], R_KM * 1e3, 0.0, 0.0, 0.25
    while r > 0:
        rows.append((t, r / 1e3, v * 3.6, 100 * g(r) / g0))
        v += g(r) * dt
        r -= v * dt
        t += dt
    rows.append((t, 0.0, v * 3.6, 0.0))
    return rows, t


FALL, Q = _fall_table()          # Q = seconds from the surface to the centre (~1,150)
T_HALF = 2 * Q                   # to the other side (~38 min)
V_MAX = FALL[-1][2]              # km/h at the centre (~35,500)
DUR = 45.0

META = {
    "id": "earth_tunnel",
    "style": "deep_space",
    "mood": "epic_tension",
    "equation": "",
    "default_title": "What If You Fell Through the Earth?",
    "default_hook": "JUMP IN",
    "default_payoff": "38 minutes to the other side, then you fall back",
    "default_caption": ("What if you jumped into a tunnel straight through the Earth? Gravity gets stronger before it "
                        "fades, you'd pass the centre at 35,000 km/h and reach the other side 38 minutes later, then "
                        "fall right back. "
                        "#science #physics #earth #whatif"),
    "facts": [
        "The point on the exact opposite side of the Earth from Madrid is in New Zealand (its antipode), and when it "
        "is night in Madrid it is daytime there.",
        "A straight tunnel through the centre is about 12,742 km long (Earth's radius is 6,371 km).",
        "Ignoring air and Earth's spin, the fall to the other side takes about 38 minutes (Klotz 2015, using the "
        "PREM model of Earth's layers).",
        "If Earth had the same density all the way through, it would take about 42 minutes; the dense core makes "
        "the trip faster.",
        "Gravity gets slightly stronger at first, about 8% stronger at the core boundary 2,900 km down, then fades "
        "to zero at the centre.",
        "Top speed at the centre is about 35,000 km/h (about 9.9 km per second), faster than the Space Station "
        "(about 28,000 km/h).",
        "The outer core is liquid iron; the inner core is about 5,200 C, about as hot as the Sun's surface.",
        "You would stop at the other side and fall back: a round trip takes about 77 minutes.",
        "Earth image from NASA.",
    ],
    "variants": {"glow": ["cyan"], "side": ["left", "right"]},
    "loop": True,
}
GLOW = {"cyan": ((0.25, 0.85, 1.0), "#67E8F9"), "orange": ((1.0, 0.55, 0.15), "#FDBA74")}

# story time -> fall time in units of a uniform-Earth quarter (1,266 s), rescaled to the layered Earth's Q.
# Slow motion through the centre.
CLOCK = [  # story second -> seconds since the jump (real time near both city ends, slow motion at the centre)
    (2.4, 0.0), (4.6, 0.0), (6.6, 2.0), (8.0, 60.0), (9.5, 280.0), (12.0, 640.0), (13.6, 764.0), (15.2, 1022.0),
    (17.0, 1110.0), (19.0, 1140.0), (22.0, 1153.0), (23.5, 1300.0), (26.5, 1900.0), (28.0, 2250.0), (29.2, 2289.0),
    (30.0, 2293.0), (31.2, 2296.0), (33.5, 2400.0), (37.6, 2900.0), (42.0, 3420.0), (45.0, 3438.3)]


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def piecewise(t, keys):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / max(1e-9, t1 - t0)
    return keys[-1][1]


def fall_time(t):
    if t < 2.4:  # the hook: the centre crossing on the way back (3 Q), same as the last frame
        return 3 * Q - 1.2 + t * 0.5
    return piecewise(t, CLOCK)


def _row(s):
    """(radius km, speed, gravity %) at s seconds into the first quarter (surface -> centre)."""
    s = min(max(s, 0.0), Q)
    i = min(len(FALL) - 2, int(s / 0.25))
    a, b = FALL[i], FALL[i + 1]
    u = (s - a[0]) / max(1e-9, b[0] - a[0])
    return tuple(a[j] + (b[j] - a[j]) * u for j in (1, 2, 3))


def _quarter(s):
    """Map any time to (seconds into a surface->centre quarter, sign of z)."""
    p = s % (4 * Q)
    if p < Q:
        return p, 1.0
    if p < 2 * Q:
        return 2 * Q - p, -1.0
    if p < 3 * Q:
        return p - 2 * Q, -1.0
    return 4 * Q - p, 1.0


def depth_z(s):
    q, sign = _quarter(s)
    return sign * _row(q)[0] / R_KM * R


def speed_kmh(s):
    return _row(_quarter(s)[0])[1]


def gravity_pct(s):
    return _row(_quarter(s)[0])[2]


def story_time(fall_s):
    """First story second at which the fall clock reaches fall_s (for timing the layer labels)."""
    t = 2.4
    while t < DUR and fall_time(t) < fall_s:
        t += 0.02
    return t


def interior_material():
    """Cut faces coloured by distance from the centre: inner core, outer core, mantle, crust."""
    mat = bpy.data.materials.new("Interior")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord")
    vl = n.new("ShaderNodeVectorMath")
    vl.operation = "LENGTH"
    L.new(tc.outputs["Object"], vl.inputs[0])
    dv = n.new("ShaderNodeMath")
    dv.operation = "DIVIDE"
    dv.inputs[1].default_value = R
    L.new(vl.outputs["Value"], dv.inputs[0])
    # a little swirl so the layers don't look flat
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 6.0
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    nm = n.new("ShaderNodeMath")
    nm.operation = "MULTIPLY_ADD"
    nm.inputs[1].default_value = 0.025
    L.new(noise.outputs["Fac"], nm.inputs[0])
    L.new(dv.outputs[0], nm.inputs[2])
    ramp = n.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    stops = [(0.0, (1.0, 0.95, 0.70)), (0.17, (1.0, 0.85, 0.45)), (0.21, (1.0, 0.55, 0.12)),
             (0.52, (0.95, 0.35, 0.06)), (0.57, (0.75, 0.20, 0.05)), (0.97, (0.45, 0.10, 0.04)),
             (0.985, (0.35, 0.24, 0.16)), (1.0, (0.30, 0.22, 0.15))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*col, 1)
    L.new(nm.outputs[0], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    L.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    # hotter inside: emission falls off with radius
    em = n.new("ShaderNodeMapRange")
    em.inputs["From Min"].default_value = 0.0
    em.inputs["From Max"].default_value = 1.0
    em.inputs["To Min"].default_value = 0.8
    em.inputs["To Max"].default_value = 0.03
    L.new(dv.outputs[0], em.inputs["Value"])
    L.new(em.outputs[0], b.inputs["Emission Strength"])
    b.inputs["Roughness"].default_value = 0.7
    return mat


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


# ---------------------------------------------------------------- sets
SHAFT = (0.0, 400.0, 0.0)     # the tunnel interior (1 unit = 1 m), the diver hangs at its centre
CITY1 = (400.0, 0.0, 0.0)     # Madrid at night: the hole in a city square
CITY2 = (0.0, 0.0, 3000.0)    # the other side (New Zealand) in daylight, inside its own sky dome
HOLE_R = 2.4
SHAFT_R = 2.6
WALL_K = 9.0                  # km of depth per metre along the shaft wall (so layer boundaries pass visibly)


def _mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = strength
    return m


def make_diver(pose, outfit="explorer"):
    """A simple figure, feet at the root, about 1.8 m tall, facing -y: an explorer (blue suit, white helmet) or a
    baseball pitcher (outfit="pitcher": white uniform, navy cap, brown glove, no team marks)."""
    from studio_rig import add_box, add_cylinder_between, add_sphere
    if outfit == "pitcher":
        return _make_pitcher(pose)
    suit = bpy.data.materials.get("Suit") or _mat("Suit", (0.06, 0.32, 0.85), 0.45)
    dark = bpy.data.materials.get("SuitDark") or _mat("SuitDark", (0.05, 0.05, 0.06), 0.5)
    white = bpy.data.materials.get("Helmet") or _mat("Helmet", (0.92, 0.93, 0.95), 0.18)
    visor = bpy.data.materials.get("Visor") or _mat("Visor", (0.01, 0.02, 0.03), 0.04, 0.9)
    stripe = bpy.data.materials.get("Stripe") or make_emissive_material("Stripe", (1.0, 0.75, 0.2), 3.0)
    root = link(bpy.data.objects.new(f"Diver_{pose}", None))
    parts = []
    spread = pose == "fly"
    for sx in (-1, 1):
        hip = (0.1 * sx, 0, 0.92)
        ankle = (0.34 * sx, 0, 0.12) if spread else (0.11 * sx, 0, 0.1)
        if pose in ("windup", "throw"):  # stride: left foot ahead, right foot back
            ankle = (0.15 * sx, (-0.32 if sx < 0 else 0.3), 0.1)
        knee = ((hip[0] + ankle[0]) / 2 + (0.03 * sx if spread else 0), -0.04, 0.52)
        parts += [add_cylinder_between("Thigh", hip, knee, 0.085, suit),
                  add_cylinder_between("Shin", knee, ankle, 0.07, suit),
                  add_sphere("Knee", knee, 0.075, suit, 16, 8),
                  add_box("Boot", (ankle[0], -0.05, ankle[2] - 0.04), (0.12, 0.28, 0.11), dark, 0.03)]
        sh = (0.25 * sx, 0, 1.45)
        hand = (0.78 * sx, -0.05, 1.9) if spread else (0.3 * sx, -0.02, 0.86)
        if pose == "windup":  # throwing arm (right, +x) back and up, the other arm pointing ahead
            hand = (0.35, 0.45, 1.75) if sx > 0 else (-0.35, -0.55, 1.45)
        elif pose == "throw":  # follow-through: throwing arm forward and down
            hand = (0.15, -0.62, 1.25) if sx > 0 else (-0.45, 0.25, 1.05)
        elbow = ((sh[0] + hand[0]) / 2, -0.06, (sh[2] + hand[2]) / 2 - (0.05 if spread else 0))
        parts += [add_cylinder_between("UpperArm", sh, elbow, 0.062, suit),
                  add_cylinder_between("Forearm", elbow, hand, 0.055, suit),
                  add_sphere("Elbow", elbow, 0.058, suit, 16, 8),
                  add_sphere("Shoulder", sh, 0.085, suit, 16, 8),
                  add_sphere("Glove", hand, 0.065, dark, 16, 8)]
    parts += [add_box("Torso", (0, 0, 1.2), (0.42, 0.25, 0.62), suit, 0.09),
              add_box("Belt", (0, 0, 0.93), (0.4, 0.26, 0.08), dark, 0.03),
              add_box("Stripe", (0, -0.128, 1.27), (0.38, 0.01, 0.035), stripe),
              add_box("Pack", (0, 0.17, 1.24), (0.32, 0.13, 0.44), white, 0.04),
              add_cylinder_between("Neck", (0, 0, 1.5), (0, 0, 1.58), 0.06, suit),
              add_sphere("Helmet", (0, 0, 1.68), 0.155, white, 32, 16)]
    v = add_sphere("Visor", (0, -0.085, 1.69), 0.13, visor, 32, 16)
    v.scale = (0.95, 0.72, 0.66)
    parts.append(v)
    for o in parts:
        o.parent = root
    return root


def _make_pitcher(pose):
    from studio_rig import add_box, add_cylinder_between, add_sphere
    uni = bpy.data.materials.get("Uniform") or _mat("Uniform", (0.9, 0.9, 0.88), 0.6)
    navy = bpy.data.materials.get("Navy") or _mat("Navy", (0.04, 0.07, 0.18), 0.5)
    skin = bpy.data.materials.get("Skin") or _mat("Skin", (0.62, 0.42, 0.3), 0.5)
    leather = bpy.data.materials.get("GloveLeather") or _mat("GloveLeather", (0.4, 0.2, 0.08), 0.45)
    root = link(bpy.data.objects.new(f"Pitcher_{pose}", None))
    parts = []
    for sx in (-1, 1):
        hip = (0.1 * sx, 0, 0.92)
        ankle = (0.11 * sx, 0, 0.1)
        if pose in ("windup", "throw"):
            ankle = (0.15 * sx, (-0.38 if sx < 0 else 0.32), 0.1)
        knee = ((hip[0] + ankle[0]) / 2, (ankle[1] * 0.5) - 0.05, 0.5)
        parts += [add_cylinder_between("Thigh", hip, knee, 0.085, uni),
                  add_cylinder_between("Shin", knee, ankle, 0.065, navy),  # long socks
                  add_sphere("Knee", knee, 0.08, uni, 16, 8),
                  add_box("Cleat", (ankle[0], ankle[1] - 0.05, ankle[2] - 0.04), (0.11, 0.27, 0.09), navy, 0.03)]
        sh = (0.24 * sx, 0, 1.44)
        hand = (0.3 * sx, -0.02, 0.86)
        if pose == "windup":
            hand = (0.4, 0.5, 1.72) if sx > 0 else (-0.3, -0.5, 1.4)
        elif pose == "throw":
            hand = (0.12, -0.65, 1.2) if sx > 0 else (-0.4, 0.2, 1.05)
        elbow = ((sh[0] + hand[0]) / 2, (sh[1] + hand[1]) / 2 - 0.05, (sh[2] + hand[2]) / 2 - 0.05)
        parts += [add_cylinder_between("UpperArm", sh, elbow, 0.06, uni),
                  add_cylinder_between("Forearm", elbow, hand, 0.045, skin),
                  add_sphere("Shoulder", sh, 0.08, uni, 16, 8)]
        if sx < 0:
            g = add_sphere("Glove", hand, 0.11, leather, 20, 10)
            g.scale = (1.0, 0.6, 1.15)
            parts.append(g)
        else:
            parts.append(add_sphere("Hand", hand, 0.05, skin, 16, 8))
    parts += [add_box("Jersey", (0, 0, 1.2), (0.42, 0.24, 0.6), uni, 0.09),
              add_box("Belt", (0, 0, 0.93), (0.4, 0.25, 0.06), navy, 0.02),
              add_box("Piping", (0, -0.122, 1.2), (0.02, 0.01, 0.56), navy),
              add_cylinder_between("Neck", (0, 0, 1.5), (0, 0, 1.58), 0.055, skin),
              add_sphere("Head", (0, 0, 1.68), 0.12, skin, 32, 16)]
    cap = add_sphere("Cap", (0, 0.0, 1.72), 0.128, navy, 32, 16)
    cap.scale = (1.0, 1.0, 0.75)
    brim = add_box("Brim", (0, -0.15, 1.74), (0.2, 0.12, 0.015), navy, 0.01)
    parts += [cap, brim]
    for o in parts:
        o.parent = root
    return root


def wall_material():
    """Shaft wall coloured by the radius of each point: crust rock, mantle rock with glowing cracks, liquid iron,
    solid inner core. Values 'Rad' (diver radius, km), 'Sgn' (+1 = points above are farther out) and 'Scroll'
    (metres travelled, so the walls stream past) are keyframed per frame."""
    m = bpy.data.materials.new("ShaftWall")
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.85

    def val(name, v):
        nd = n.new("ShaderNodeValue")
        nd.name = nd.label = name
        nd.outputs[0].default_value = v
        return nd

    def math_(op, a, bb=None, v=None):
        nd = n.new("ShaderNodeMath")
        nd.operation = op
        if isinstance(a, float):
            nd.inputs[0].default_value = a
        else:
            L.new(a, nd.inputs[0])
        if bb is not None:
            L.new(bb, nd.inputs[1])
        elif v is not None:
            nd.inputs[1].default_value = v
        return nd.outputs[0]
    rad, sgn, scroll = val("Rad", 6371.0), val("Sgn", 1.0), val("Scroll", 0.0)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    # radius of this wall point = Rad + Sgn * z * K
    zk = math_("MULTIPLY", sep.outputs["Z"], v=WALL_K)
    r_pt = math_("MULTIPLY_ADD", zk, sgn.outputs[0])
    nd = r_pt.node
    L.new(rad.outputs[0], nd.inputs[2])
    # streaming coordinates: z + Scroll
    zs = math_("ADD", sep.outputs["Z"], scroll.outputs[0])
    comb = n.new("ShaderNodeCombineXYZ")
    L.new(sep.outputs["X"], comb.inputs["X"])
    L.new(sep.outputs["Y"], comb.inputs["Y"])
    L.new(zs, comb.inputs["Z"])
    co = comb.outputs[0]

    def noise(scale, detail=6.0, dist=0.0):
        nd = n.new("ShaderNodeTexNoise")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Distortion"].default_value = dist
        L.new(co, nd.inputs["Vector"])
        return nd

    def ramp(fac, stops):
        nd = n.new("ShaderNodeValToRGB")
        cr = nd.color_ramp
        cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
        for pos, c in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = (*c, 1)
        L.new(fac, nd.inputs["Fac"])
        return nd.outputs["Color"]
    # crust: layered rock (stretched noise = strata)
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.6, 0.6, 2.2)
    L.new(co, mp.inputs["Vector"])
    cn = n.new("ShaderNodeTexNoise")
    cn.inputs["Scale"].default_value = 1.4
    cn.inputs["Detail"].default_value = 10.0
    L.new(mp.outputs[0], cn.inputs["Vector"])
    crust = ramp(cn.outputs["Fac"], [(0.3, (0.16, 0.12, 0.09)), (0.5, (0.36, 0.29, 0.22)), (0.62, (0.5, 0.44, 0.36)),
                                       (0.75, (0.24, 0.2, 0.17))])
    # mantle: dark hot rock with glowing cracks
    vo = n.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 1.8
    vo.inputs["Randomness"].default_value = 1.0
    L.new(co, vo.inputs["Vector"])
    crack = ramp(vo.outputs["Distance"], [(0.0, (1.0, 0.45, 0.08)), (0.05, (0.55, 0.12, 0.03)), (0.12, (0.13, 0.04, 0.03)),
                                           (1.0, (0.09, 0.03, 0.02))])
    crack_e = ramp(vo.outputs["Distance"], [(0.0, (1, 1, 1)), (0.06, (0.08, 0.08, 0.08)), (1.0, (0.02, 0.02, 0.02))])
    # outer core: swirling liquid iron
    lq = noise(0.35, 4.0, 3.5)
    liquid = ramp(lq.outputs["Fac"], [(0.38, (0.22, 0.03, 0.01)), (0.47, (0.8, 0.22, 0.03)), (0.53, (1.0, 0.62, 0.18)),
                                      (0.6, (0.75, 0.18, 0.02)), (0.7, (0.2, 0.03, 0.01))])
    # inner core: solid crystalline iron, white-hot
    ic = n.new("ShaderNodeTexVoronoi")
    ic.feature = "DISTANCE_TO_EDGE"
    ic.inputs["Scale"].default_value = 0.7
    L.new(co, ic.inputs["Vector"])
    inner = ramp(ic.outputs["Distance"], [(0.0, (1.0, 0.95, 0.78)), (0.04, (1.0, 0.7, 0.3)), (0.12, (0.6, 0.3, 0.08)),
                                         (1.0, (0.4, 0.17, 0.04))])

    def step(edge):  # 1 where the point is deeper than this radius
        return math_("LESS_THAN", r_pt, v=edge)
    m_mantle, m_oc, m_ic = step(6336.0), step(3480.0), step(1221.5)

    def mix(a, bcol, fac):
        nd = n.new("ShaderNodeMix")
        nd.data_type = "RGBA"
        L.new(fac, nd.inputs["Factor"])
        L.new(a, nd.inputs[6])
        L.new(bcol, nd.inputs[7])
        return nd.outputs[2]
    col = mix(mix(mix(crust, crack, m_mantle), liquid, m_oc), inner, m_ic)
    L.new(col, b.inputs["Base Color"])
    L.new(col, b.inputs["Emission Color"])
    # emission: none in the crust, cracks in the mantle (brighter deeper), liquid and inner core glow
    m_e = n.new("ShaderNodeMapRange")
    m_e.inputs["From Min"].default_value = 6336.0
    m_e.inputs["From Max"].default_value = 3480.0
    m_e.inputs["To Min"].default_value = 0.9
    m_e.inputs["To Max"].default_value = 2.6
    L.new(r_pt, m_e.inputs["Value"])
    sep2 = n.new("ShaderNodeSeparateColor")
    L.new(crack_e, sep2.inputs[0])
    mant_e = math_("MULTIPLY", sep2.outputs[0], m_e.outputs[0])
    e1 = math_("MULTIPLY", mant_e, m_mantle)
    mf = n.new("ShaderNodeMix")
    mf.data_type = "FLOAT"
    L.new(m_oc, mf.inputs["Factor"])
    L.new(e1, mf.inputs[2])
    mf.inputs[3].default_value = 1.1
    mf2 = n.new("ShaderNodeMix")
    mf2.data_type = "FLOAT"
    L.new(m_ic, mf2.inputs["Factor"])
    L.new(mf.outputs[0], mf2.inputs[2])
    mf2.inputs[3].default_value = 0.6
    L.new(mf2.outputs[0], b.inputs["Emission Strength"])
    return m, rad.outputs[0], sgn.outputs[0], scroll.outputs[0]


def window_material(name, lit):
    """Facade with a grid of windows (Brick texture): warm lit windows at night, sky-blue glass by day."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord")
    br = n.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 1.6
    br.inputs["Row Height"].default_value = 3.2
    br.inputs["Mortar Size"].default_value = 0.45
    br.inputs["Bias"].default_value = 0.35 if lit else 0.0
    br.inputs["Color1"].default_value = (1.0, 0.72, 0.38, 1) if lit else (0.35, 0.5, 0.65, 1)
    br.inputs["Color2"].default_value = (0.05, 0.06, 0.08, 1) if lit else (0.25, 0.38, 0.5, 1)
    br.inputs["Mortar"].default_value = (0.32, 0.3, 0.29, 1) if lit else (0.78, 0.74, 0.68, 1)
    rot = n.new("ShaderNodeMapping")
    L.new(tc.outputs["Object"], rot.inputs["Vector"])
    rot.inputs["Rotation"].default_value = (math.radians(90), 0, 0)  # rows run along z (floors)
    L.new(rot.outputs[0], br.inputs["Vector"])
    L.new(br.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.4
    if lit:
        inv = n.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        L.new(br.outputs["Fac"], inv.inputs[1])
        mul = n.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 3.0
        L.new(inv.outputs[0], mul.inputs[0])
        L.new(br.outputs["Color"], b.inputs["Emission Color"])
        L.new(mul.outputs[0], b.inputs["Emission Strength"])
    return m


def build_city(origin, night, seed):
    """A city square with the hole in the middle, streets, buildings with windows and lamps."""
    import random
    from studio_rig import add_box, add_sphere, add_torus
    rnd = random.Random(seed)
    ox, oy, oz = origin
    objs = []
    ground = _mat(f"Ground{seed}", (0.05, 0.05, 0.055) if night else (0.22, 0.22, 0.23), 0.8)
    paving = _mat(f"Paving{seed}", (0.2, 0.19, 0.18) if night else (0.62, 0.6, 0.56), 0.7)
    # ground slab with the hole
    g = add_box(f"Ground{seed}", (ox, oy, oz - 0.5), (320, 320, 1.0), ground)
    sq = add_box(f"Square{seed}", (ox, oy, oz + 0.02), (34, 34, 0.08), paving)
    for slab in (g, sq):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=HOLE_R, depth=4, location=(ox, oy, oz))
        cut = bpy.context.active_object
        md = slab.modifiers.new("Hole", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.solver = "EXACT"
        md.object = cut
        bpy.context.view_layer.objects.active = slab
        bpy.ops.object.modifier_apply(modifier="Hole")
        bpy.data.objects.remove(cut)
    objs += [g, sq]
    # the shaft below the street: rock wall with ring lights every few metres
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=HOLE_R, depth=120, end_fill_type="NOTHING",
                                        location=(ox, oy, oz - 60))
    tube = bpy.context.active_object
    tube.data.materials.append(_mat(f"TubeRock{seed}", (0.2, 0.18, 0.16), 0.9))
    ringm = make_emissive_material(f"RingLight{seed}", (0.25, 0.85, 1.0), 5.0)
    for k in range(1, 14):
        add_torus(f"Ring{seed}_{k}", (ox, oy, oz - 3.5 * k), HOLE_R - 0.02, 0.03, ringm)
    # rim: hazard ring, low wall and warning beacons
    yellow = _mat(f"Hazard{seed}", (1.0, 0.72, 0.05), 0.4)
    add_torus(f"Rim{seed}", (ox, oy, oz + 0.08), HOLE_R + 0.18, 0.16, yellow)
    beacon = make_emissive_material(f"Beacon{seed}", (1.0, 0.18, 0.1), 12.0)
    for k in range(8):
        a = 2 * math.pi * k / 8
        add_box(f"Post{seed}_{k}", (ox + (HOLE_R + 0.5) * math.cos(a), oy + (HOLE_R + 0.5) * math.sin(a), oz + 0.45),
                (0.1, 0.1, 0.9), yellow)
        add_sphere(f"Beacon{seed}_{k}", (ox + (HOLE_R + 0.5) * math.cos(a), oy + (HOLE_R + 0.5) * math.sin(a),
                                         oz + 0.95), 0.07, beacon, 12, 6)
    # streets and buildings around the square (blocks on a grid, a gap for the streets)
    facades = [window_material(f"Facade{seed}_{i}", night) for i in range(3)]
    roof = _mat(f"Roof{seed}", (0.12, 0.12, 0.13) if night else (0.45, 0.42, 0.4), 0.8)
    for gx in range(-5, 6):
        for gy in range(-5, 6):
            if abs(gx) <= 1 and abs(gy) <= 1:
                continue  # the square
            cx, cy = ox + gx * 26.0, oy + gy * 26.0
            for _ in range(2):
                w, d = rnd.uniform(8, 17), rnd.uniform(8, 17)
                h = rnd.choice([12.8, 16.0, 19.2, 22.4, 25.6, 32.0, 41.6, 54.4]) * (1.3 if abs(gx) + abs(gy) > 5 else 1)
                x = cx + rnd.uniform(-4, 4)
                y = cy + rnd.uniform(-4, 4)
                bld = add_box("Bld", (x, y, oz + h / 2), (w, d, h), facades[rnd.randrange(3)])
                add_box("BldRoof", (x, y, oz + h + 0.3), (w + 0.4, d + 0.4, 0.6), roof)
    # street lamps around the square
    lampm = make_emissive_material(f"Lamp{seed}", (1.0, 0.8, 0.5), 15.0)
    pole = _mat(f"Pole{seed}", (0.1, 0.1, 0.1), 0.4, 0.8)
    for k in range(10):
        a = 2 * math.pi * k / 10 + 0.3
        lx, ly = ox + 14 * math.cos(a), oy + 14 * math.sin(a)
        add_box(f"LampPole{seed}_{k}", (lx, ly, oz + 2.5), (0.12, 0.12, 5.0), pole)
        add_sphere(f"LampBulb{seed}_{k}", (lx, ly, oz + 5.1), 0.22, lampm, 16, 8)
        if night:
            ld = bpy.data.lights.new(f"Lamp{seed}_{k}", "POINT")
            ld.energy = 900.0
            ld.color = (1.0, 0.78, 0.5)
            ld.shadow_soft_size = 0.3
            lo = link(bpy.data.objects.new(f"Lamp{seed}_{k}", ld))
            lo.location = (lx, ly, oz + 5.0)
    return objs


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    glow_rgb, glow_hex = GLOW.get(p.get("glow", "cyan"), GLOW["cyan"])
    side = 1.0 if p.get("side", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.4, exposure=0.15)
    frames = scene.frame_end
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.0
    from mathutils import Vector
    recv_earth = bpy.data.collections.new("LitByKeySun")
    key = bpy.data.objects.get("KeySun")
    if key is not None:
        az, el = math.radians(-90 - 30 * side), math.radians(35)
        d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        key.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        key.data.energy = 4.5
        key.light_linking.receiver_collection = recv_earth  # the Sun only lights the space shots

    # ---------------- the cutaway Earth (wide shots) ----------------
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=192, ring_count=96)
    earth = smooth(bpy.context.active_object)
    earth.name = "Earth"
    earth.data.materials.append(earth_material())
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    cutter = bpy.context.active_object
    cutter.scale = (R * 1.2, R * 1.2, R * 2.6)
    cutter.location = (R * 0.6 * side, -R * 0.6, 0)
    cutter.data.materials.append(interior_material())
    mod = earth.modifiers.new("Wedge", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    if hasattr(mod, "material_mode"):
        mod.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = earth
    bpy.ops.object.modifier_apply(modifier="Wedge")
    bpy.data.objects.remove(cutter)
    recv_earth.objects.link(earth)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.012, depth=R * 2 + 0.1)
    tunnel = bpy.context.active_object
    assign(tunnel, make_emissive_material("Tunnel", (0.05, 0.05, 0.07), 0.0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, segments=32, ring_count=16)
    pod = smooth(bpy.context.active_object)
    pod.name = "Pod"
    assign(pod, make_emissive_material("PodMat", glow_rgb, 6.0))
    # the two cities, as glowing dots at both ends of the tunnel
    cm = make_emissive_material("CityGlow", (1.0, 0.75, 0.4), 8.0)
    for zc in (R, -R):
        for k in range(26):
            a, rr = k * 2.39996, 0.05 * math.sqrt(k + 0.5)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, segments=8, ring_count=4,
                                                 location=(rr * math.cos(a), rr * math.sin(a) - 0.0, zc * 1.002))
            assign(bpy.context.active_object, cm)

    # ---------------- the shaft and the cities ----------------
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=SHAFT_R, depth=260, end_fill_type="NOTHING",
                                        location=SHAFT)
    shaft = bpy.context.active_object
    sub = shaft.modifiers.new("Sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    wmat, w_rad, w_sgn, w_scroll = wall_material()
    shaft.data.materials.append(wmat)
    for k in range(-14, 15):  # steel rings so speed reads even in the plain crust
        bpy.ops.mesh.primitive_torus_add(major_radius=SHAFT_R - 0.03, minor_radius=0.04, major_segments=96,
                                         minor_segments=8, location=(SHAFT[0], SHAFT[1], SHAFT[2] + 9.0 * k))
    rings = [o for o in bpy.data.objects if o.name.startswith("Torus")]
    ringmat = _mat("ShaftRing", (0.25, 0.27, 0.3), 0.3, 0.9)
    ring_root = link(bpy.data.objects.new("RingRoot", None))
    ring_root.location = SHAFT
    for o in rings:
        assign(o, ringmat)
        o.parent = ring_root
        o.location = (0, 0, o.location[2] - SHAFT[2])
    build_city(CITY1, True, 1)
    build_city(CITY2, False, 2)
    # daylight for the far side: a sky dome and its own sun, linked to the far city only
    dome = bpy.data.materials.new("Sky")
    dome.use_nodes = True
    dn, dl = dome.node_tree.nodes, dome.node_tree.links
    for nd in list(dn):
        dn.remove(nd)
    dout = dn.new("ShaderNodeOutputMaterial")
    dtc = dn.new("ShaderNodeTexCoord")
    dsep = dn.new("ShaderNodeSeparateXYZ")
    dl.new(dtc.outputs["Normal"], dsep.inputs[0])
    dr = dn.new("ShaderNodeValToRGB")
    dr.color_ramp.elements[0].position, dr.color_ramp.elements[0].color = 0.0, (0.75, 0.85, 0.95, 1)
    dr.color_ramp.elements[1].position, dr.color_ramp.elements[1].color = 0.5, (0.18, 0.42, 0.85, 1)
    dmap = dn.new("ShaderNodeMapRange")
    dmap.inputs["From Min"].default_value = 0.0
    dmap.inputs["From Max"].default_value = -1.0
    dl.new(dsep.outputs["Z"], dmap.inputs["Value"])
    dl.new(dmap.outputs[0], dr.inputs["Fac"])
    dem = dn.new("ShaderNodeEmission")
    dem.inputs["Strength"].default_value = 1.6
    dl.new(dr.outputs["Color"], dem.inputs["Color"])
    dl.new(dem.outputs[0], dout.inputs["Surface"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=420, segments=64, ring_count=32, location=CITY2)
    sky = bpy.context.active_object
    sky.data.materials.append(dome)
    recv_day = bpy.data.collections.new("LitByDaySun")
    for o in list(bpy.data.objects):
        if o.type == "MESH" and math.dist(o.location, CITY2) < 400 and o is not sky:
            recv_day.objects.link(o)
    sun2 = bpy.data.lights.new("DaySun", "SUN")
    sun2.energy = 4.0
    sun2.angle = math.radians(1.5)
    sun2.color = (1.0, 0.96, 0.9)
    so = link(bpy.data.objects.new("DaySun", sun2))
    so.rotation_euler = (math.radians(40), 0, math.radians(30))
    so.light_linking.receiver_collection = recv_day

    # the explorer: a standing pose (city 1) and a spread pose (falling), swapped by scale
    stand, fly = make_diver("stand"), make_diver("fly")
    for o in fly.children:
        recv_day.objects.link(o)
    lamp = bpy.data.lights.new("HelmetLamp", "POINT")
    lamp.energy = 160.0
    lamp.color = (0.85, 0.95, 1.0)
    lamp.shadow_soft_size = 0.2
    lamp_o = link(bpy.data.objects.new("HelmetLamp", lamp))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.02
    cam_data.clip_end = 2000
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

    WEDGE_AZ = -90.0 + 45.0 * side

    def earth_shot(az0, az1, el0, el1, d0, d1, tz=0.0, lens=35):
        def fn(t, u):
            e = smoothstep(u)
            z = pod_z(t) if tz == "pod" else tz
            tg = (0.0, 0.0, z)
            return sph(WEDGE_AZ + (az0 + (az1 - az0) * e) * side, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e,
                       tg), tg, lens, "earth"
        return fn

    def diver_shot(where, az0, az1, el0, el1, d0, d1, tz=1.0, lens=30, follow=True):
        def fn(t, u):
            e = smoothstep(u)
            base = diver_pos(t, where) if follow else where_origin(where)
            tg = (base[0], base[1], base[2] + tz)
            return sph(az0 + (az1 - az0) * e, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e, tg), tg, lens, where
        return fn

    def where_origin(where):
        return {"shaft": SHAFT, "city1": CITY1, "city2": CITY2}[where]

    def pod_z(t):
        return depth_z(fall_time(t))

    def city_height(t):
        """Height of the diver's feet above the street (m) near either end, from the fall clock."""
        s = fall_time(t)
        tau = min(abs(s), abs(s - 2 * Q), abs(s - 4 * Q))
        return -0.5 * 9.81 * tau * tau

    def diver_pos(t, where):
        if where == "shaft":
            return SHAFT
        o = where_origin(where)
        if where == "city1" and t < 4.6:  # walking up to the edge, then stepping off
            x = -HOLE_R - 0.6 + 0.35 * smoothstep((t - 2.4) / 2.0) * 1.0
            return (o[0] + x, o[1], o[2] + 0.08)
        if where == "city1":
            k = smoothstep((t - 4.6) / 0.5)
            x = (-HOLE_R + 0.25) * (1 - k)
            return (o[0] + x, o[1], o[2] + 0.08 + 0.35 * math.sin(math.pi * min(1, (t - 4.6) / 0.5))
                    + city_height(t))
        return (o[0], o[1], o[2] + city_height(t))

    SHOTS = [  # hard cuts every 2-4 s
        (0.0, 2.4, diver_shot("shaft", 60, 75, -58, -54, 3.4, 3.2, 0.9, 24)),           # hook: through the centre
        (2.4, 4.6, diver_shot("city1", -130, -118, 8, 12, 6.5, 5.5, 1.2, 28, True)),  # Madrid: the hole in the square
        (4.6, 6.6, diver_shot("city1", -90, -90, 80, 82, 7.5, 7.0, -4.0, 26, False)),  # looking down: gone
        (6.6, 9.5, diver_shot("shaft", 30, 60, 48, 40, 2.6, 2.4, 1.0, 22)),             # the crust rushing past
        (9.5, 12.0, earth_shot(-10, 10, 18, 14, 13.5, 12.5, 0.4)),                  # where you are
        (12.0, 13.4, diver_shot("shaft", 150, 165, 60, 55, 3.0, 2.8, 0.6)),         # looking down: the glow ahead
        (13.4, 15.4, diver_shot("shaft", 200, 230, -35, -25, 2.3, 2.1, 1.0, 22)),         # liquid iron
        (15.4, 17.2, diver_shot("shaft", 300, 320, -55, -45, 2.9, 2.6, 1.0, 22)),       # inner core
        (17.2, 19.2, earth_shot(10, 0, 6, 3, 2.2, 1.9, "pod", 40)),                 # into the core, from outside
        (19.2, 23.2, diver_shot("shaft", 0, 140, 20, 30, 2.1, 2.0, 1.0, 22)),            # slow motion at the centre
        (23.2, 26.5, earth_shot(35, 45, 8, 10, 11.5, 10.8, -0.3)),                  # gravity pulls you back
        (26.5, 28.8, diver_shot("shaft", 100, 120, 50, 45, 3.2, 3.0, 0.8)),         # slowing through the crust
        (28.8, 31.4, diver_shot("city2", -110, -100, 6, 9, 10.0, 8.5, 1.4, 28, False)),  # pop out: New Zealand
        (31.4, 33.6, diver_shot("city2", 40, 60, 25, 30, 26.0, 30.0, 4.0, 30, False)),  # the city, it falls back
        (33.6, 37.6, earth_shot(0, 10, 12, 10, 13.0, 12.0, 0.0)),                   # 4 minutes
        (37.6, 42.0, diver_shot("shaft", 230, 260, 40, 32, 2.4, 2.2, 1.0, 22)),         # back down
        (42.0, 45.0, diver_shot("shaft", 60, 75, -58, -54, 3.4, 3.2, 0.9, 24)),         # back to frame 1
    ]

    scroll = 0.0
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens, where = fn(t, (t - t0) / (t1 - t0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, k in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(k, frame=f)

        s = fall_time(t)
        z = depth_z(s)
        z = min(z, R + 0.06) if z > 0 else max(z, -R - 0.06)
        if 2.4 <= t < 4.6:
            z = R + 0.06
        pod.location = (0, 0, z)
        pod.keyframe_insert("location", frame=f)

        # the explorer goes wherever the camera is
        standing = where == "city1" and t < 4.6
        place = where if where != "earth" else "shaft"
        pos = diver_pos(t, place)
        for root, on in ((stand, standing), (fly, not standing)):
            root.location = pos
            sc = 1.0 if on else 0.0
            root.scale = (sc, sc, sc)
            root.rotation_euler = (0.0, 0.0, 0.0) if standing else (
                0.18 * math.sin(t * 0.9), 0.12 * math.sin(t * 1.3 + 1), 0.35 * t)
            for k in ("location", "scale", "rotation_euler"):
                root.keyframe_insert(k, frame=f)
        lamp_o.location = (pos[0] + 0.6, pos[1] - 0.8, pos[2] + 2.2)
        lamp_o.keyframe_insert("location", frame=f)

        # the shaft walls: radius of the diver, direction, and distance travelled
        r_km = _row(_quarter(s)[0])[0]
        p_cyc = s % (2 * Q)
        sgn = 1.0 if p_cyc < Q else -1.0  # before the centre the wall above you is farther out
        v = speed_kmh(s)
        scroll += v * (1.0 / fps / k_t) * 0.0014 + 0.4 / fps
        for sock, val in ((w_rad, r_km), (w_sgn, sgn), (w_scroll, scroll)):
            sock.default_value = val
            sock.keyframe_insert("default_value", frame=f)
        ring_root.location = (SHAFT[0], SHAFT[1], SHAFT[2] + (scroll % 9.0))
        ring_root.keyframe_insert("location", frame=f)

    for ob in (cam, aim, cam_data, pod, stand, fly, lamp_o, ring_root):
        set_linear(ob)
    set_linear(wmat.node_tree)

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    clock, speed = [], []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        s = fall_time(t)
        clock.append(f"{int(s // 60)}:{int(s % 60):02d}")
        g = gravity_pct(s) if not (2.4 <= t < 4.6) else 100.0
        speed.append(f"{int(round(speed_kmh(s) / 100.0) * 100):,} KM/H  ·  GRAVITY {g:.0f}%")
    beats = [
        {"t0": T(2.6), "t1": T(4.5), "style": "kicker", "text": "MADRID: A HOLE THROUGH THE EARTH", "y": 1500},
        {"t0": T(4.8), "t1": T(6.5), "style": "kicker", "text": "JUMP!", "y": 1500, "color": glow_hex},
        {"t0": T(6.8), "t1": T(9.4), "style": "kicker", "text": "12,742 KM STRAIGHT DOWN", "y": 1500},
        {"t0": T(9.7), "t1": T(13.4), "style": "kicker", "text": "WAIT... GRAVITY GETS STRONGER?", "y": 1500,
         "color": glow_hex},
        {"t0": T(13.6), "t1": T(15.2), "style": "kicker", "text": "OUTER CORE: LIQUID IRON", "y": 1500,
         "color": "#FDBA74"},
        {"t0": T(15.5), "t1": T(18.9), "style": "kicker", "text": "INNER CORE: HOT AS THE SUN'S SURFACE", "y": 1500,
         "color": "#FDE68A"},
        {"t0": T(19.4), "t1": T(22.8), "style": "badge", "text": "35,000 KM/H", "sub": "Faster than the Space Station",
         "y": 1460, "color": glow_hex},
        {"t0": T(23.4), "t1": T(26.3), "style": "kicker", "text": "NOW GRAVITY PULLS YOU BACK", "y": 1500},
        {"t0": T(26.6), "t1": T(28.7), "style": "kicker", "text": "SLOWER... SLOWER...", "y": 1500},
        {"t0": T(30.0), "t1": T(33.4), "style": "badge", "text": "38 MINUTES", "sub": "You pop out in New Zealand",
         "y": 1460, "color": glow_hex},
        {"t0": T(33.8), "t1": T(37.4), "style": "kicker", "text": "THE HEAVY CORE SAVES YOU 4 MINUTES", "y": 1500,
         "color": glow_hex},
        {"t0": T(37.8), "t1": T(41.8), "style": "kicker", "text": "THEN YOU FALL BACK. FOREVER.", "y": 1500},
    ]
    readouts = [
        {"t0": T(2.5), "t1": T(45.0), "values": clock, "fmt": "{}", "y": 330, "size": 116, "color": "#FFFFFF",
         "label": "FALLING FOR"},
        {"t0": T(5.0), "t1": T(45.0), "values": speed, "fmt": "{}", "y": 540, "size": 44, "color": glow_hex},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [38, 42, 4, 35000, 28000, 12742, 6371, 77, 9.9, 8, 2900, 5200],
        "summary": ("Jump into a tunnel through the Earth: gravity first gets stronger, then fades to zero; you pass "
                    "the centre at 35,000 km/h, stop at the South Pole after 38 minutes (42 in a uniform Earth) and "
                    "fall back."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.3),
        "intro": "question",
        "minimal": True,
    }
