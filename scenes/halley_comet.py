"""Where does Halley's Comet go for 76 years? (~45 s, hook-first loop, Kepler's laws on a real comet orbit).

Halley's orbit (JPL elements, rounded): a = 17.834 AU, e = 0.96714, so perihelion q = 0.586 AU (54 million miles)
and aphelion Q = 35.08 AU (3.26 billion miles); period a^1.5 = 75.3 years (returns vary 74-79 years because the
planets tug on it). Inclination 162 degrees: it goes around the Sun the opposite way to the planets.
Speeds from vis-viva, v = sqrt(GM (2/r - 1/a)), GM = 1.327e20 m^3/s^2:
    at perihelion 54.6 km/s = 122,000 mph, at aphelion 0.91 km/s = 2,000 mph (60x slower).
Dates: perihelion 9 Feb 1986, aphelion Dec 2023, next perihelion 28 July 2061.
Positions come from Kepler's equation, so the drawn orbit is a true ellipse with the Sun at one focus and the
comet sweeps equal areas in equal times (15 slices of 5.02 years each are shown).
Planets use real a, e and periods (Mercury/Venus/Earth/Mars rounded to a whole number of laps per comet orbit,
under 0.4% off, so the video loops); their places along their orbits are chosen to be in frame. Sizes are drawn
far bigger than real, and the video says so.
"""
import math
import random

import numpy as np
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from studio_rig import link, make_glowing_curve, make_star_material, set_linear, setup_studio

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
A, E = 17.834, 0.96714
P = A ** 1.5                      # 75.31 years
B = A * math.sqrt(1 - E * E)
GM = 1.32712440018e20
AU = 1.495978707e11
MPH = 2.23694
MILES_PER_AU = 92.955807
YEAR0 = 1986.11                   # perihelion, 9 Feb 1986
INC = math.radians(162.0)
PHAT = Vector((1.0, 0.0, 0.0))                       # towards perihelion
QHAT = Vector((0.0, math.cos(INC), math.sin(INC)))   # in-plane, 90 deg ahead (retrograde: world y < 0)
NUP = Vector((0.0, -QHAT.z, QHAT.y)) * -1.0          # orbit-plane normal, pointing to world +z side
ZUP = Vector((0.0, 0.0, 1.0))
DUR = 45.0
NSLICE = 15
SUN_R = 0.08

# name, a, e, longitude of perihelion (deg), period (years), drawn radius, laps per comet orbit (None = real)
PLANETS = [
    ("Mercury", 0.387, 0.206, 77, 0.2408, 0.012, 313),
    ("Venus", 0.723, 0.007, 131, 0.6152, 0.026, 122),
    ("Earth", 1.000, 0.017, 103, 1.0, 0.030, 75),
    ("Mars", 1.524, 0.093, 336, 1.8808, 0.020, 40),
    ("Jupiter", 5.203, 0.048, 14, 11.862, 0.17, None),
    ("Saturn", 9.537, 0.054, 93, 29.457, 0.14, None),
    ("Uranus", 19.19, 0.047, 173, 84.01, 0.085, None),
    ("Neptune", 30.07, 0.009, 48, 164.8, 0.085, None),
]

META = {
    "id": "halley_comet",
    "style": "deep_space",
    "mood": "weightless",
    "equation": "",
    "default_title": "Where Does Halley's Comet Go for 76 Years?",
    "default_hook": "1986 -> 2061",
    "default_payoff": "Out past Neptune, crawling at 2,000 mph, then back in 2061",
    "default_caption": ("Halley's Comet whipped past the Sun at 122,000 mph in 1986. Then it coasted out past Neptune, "
                        "slowing the whole way, and turned around in December 2023 at just 2,000 mph, 3.26 billion "
                        "miles out. Now it's falling back: next visit 2061. #space #astronomy #science #comet"),
    "facts": [
        "Halley's Comet passed closest to the Sun in February 1986, 54 million miles from it.",
        "At its closest to the Sun, Halley's Comet moves at about 122,000 mph.",
        "In December 2023 it reached the far end of its orbit, 3.26 billion miles from the Sun, beyond Neptune.",
        "At the far end it moves at only about 2,000 mph, 60 times slower than at the Sun.",
        "It comes back every 75 to 76 years; the next visit is in 2061.",
        "Its orbit is a long ellipse with the Sun near one end, not in the middle.",
        "A comet's tail always points away from the Sun, so when it heads back out it flies tail-first.",
        "Far from the Sun its ice freezes and the tail disappears.",
        "Halley's Comet goes around the Sun in the opposite direction to the planets.",
        "Kepler's second law (1609): the line from the Sun to the comet sweeps equal areas in equal times, "
        "so each 5-year slice of its orbit has the same area.",
    ],
    "variants": {"view": ["default"]},
    "loop": True,
}


# ---------------------------------------------------------------- orbit maths
def kepler_E(M, e=E):
    """Solve M = E - e sin E (Newton, Danby's starting guess; stays continuous for any M)."""
    Ee = M + 0.85 * e * (1.0 if math.sin(M) >= 0 else -1.0)
    for _ in range(60):
        f = Ee - e * math.sin(Ee) - M
        Ee -= f / (1 - e * math.cos(Ee))
        if abs(f) < 1e-13:
            break
    return Ee


def comet_E(tau):
    return kepler_E(2 * math.pi * tau / P)


def comet_pos_E(Ee):
    xp = A * (math.cos(Ee) - E)
    yp = B * math.sin(Ee)
    return PHAT * xp + QHAT * yp


def comet_pos(tau):
    return comet_pos_E(comet_E(tau))


def comet_vel(tau):
    h = 1e-4
    return (comet_pos(tau + h) - comet_pos(tau - h)) / (2 * h)


def speed_mph(r):
    return math.sqrt(GM * (2 / (r * AU) - 1 / (A * AU))) * MPH


def planet_pos(pl, tau, M0):
    name, a, e, varpi, per, rad, laps = pl
    per = P / laps if laps else per
    Ee = kepler_E(M0 + 2 * math.pi * tau / per, e)
    x = a * (math.cos(Ee) - e)
    y = a * math.sqrt(1 - e * e) * math.sin(Ee)
    w = math.radians(varpi)
    return Vector((x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w), 0.0))


def tau_at_r(r_target):
    lo, hi = 0.0, P / 2
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if comet_pos(mid).length < r_target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def pchip(xs, ys):
    """Monotone cubic through the knots (Fritsch-Carlson)."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        if x <= xs[0]:
            return ys[0] + m[0] * (x - xs[0])
        if x >= xs[-1]:
            return ys[-1] + m[-1] * (x - xs[-1])
        i = max(k for k in range(n - 1) if xs[k] <= x)
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])
    return f


KNOTS = [(0.0, -0.10), (2.5, -0.05), (5.5, 0.06), (9.0, 0.16), (12.0, 0.30), (15.0, 1.2), (18.0, 3.2),
         (21.0, 9.0), (24.0, 21.0), (26.5, 34.5), (28.0, 37.66), (29.5, 40.5), (37.0, 66.0), (40.0, 72.5),
         (42.0, 74.6), (43.0, 75.08), (45.0, P - 0.10)]
TAU = pchip([k[0] for k in KNOTS], [k[1] for k in KNOTS])


def activity(r):
    x = max(0.0, min(1.0, (4.5 - r) / 3.6))
    return x * x * (3 - 2 * x)


def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- materials
def _math(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def lit_mat(name, color=(0.5, 0.5, 0.5), tex=None, ambient=0.04, gain=2.2, rim=(0.3, 0.5, 1.0), rim_k=0.0,
            bands=0.0, noise_scale=3.0, color2=None):
    """Shaded by the direction to the Sun at the origin (no lamps): emission = colour * (ambient + gain * N.L)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L.new(geo.outputs["Position"], nrm.inputs[0])
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(nrm.outputs[0], dot.inputs[0])
    L.new(geo.outputs["Normal"], dot.inputs[1])
    lam = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", dot.outputs["Value"], -1.0), 0.0)
    shade = _math(nt, "ADD", _math(nt, "MULTIPLY", lam, gain), ambient)
    if tex is not None:
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(tex))
        img.interpolation = "Cubic"
        col = img.outputs["Color"]
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        if bands:
            mp.inputs["Scale"].default_value = (0.4, 0.4, bands)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = noise_scale
        nz.inputs["Detail"].default_value = 8.0
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = (*color, 1)
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[1].color = (*(color2 or [min(1.0, c * 1.35 + 0.05) for c in color]), 1)
        L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        col = ramp.outputs["Color"]
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "SCALE"
    L.new(col, mix.inputs[0])
    L.new(shade, mix.inputs["Scale"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    if rim_k > 0:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.3
        rk = _math(nt, "MULTIPLY", _math(nt, "POWER", lw.outputs["Facing"], 3.0), rim_k)
        rk = _math(nt, "MULTIPLY", rk, _math(nt, "ADD", _math(nt, "MULTIPLY", lam, 1.0), 0.15))
        rv = nt.nodes.new("ShaderNodeVectorMath")
        rv.operation = "SCALE"
        rv.inputs[0].default_value = rim
        L.new(rk, rv.inputs["Scale"])
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        L.new(mix.outputs[0], add.inputs[0])
        L.new(rv.outputs[0], add.inputs[1])
        L.new(add.outputs[0], em.inputs["Color"])
    else:
        L.new(mix.outputs[0], em.inputs["Color"])
    L.new(em.outputs[0], out.inputs["Surface"])
    return m


def glow_mat(name, color, strength, kind="coma", streaks=0.0):
    """Additive see-through glow. kind: coma (bright core, soft edge), tail (fades along local +y), flat."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.blend_method = "BLEND"
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    L.new(em.outputs[0], add.inputs[0])
    L.new(tr.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs["Surface"])
    if kind == "flat":
        em.inputs["Strength"].default_value = strength
        return m
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    core = _math(nt, "POWER", _math(nt, "SUBTRACT", 1.0, lw.outputs["Facing"]), 4.0 if kind == "coma" else 1.6)
    if kind == "coma":
        L.new(_math(nt, "MULTIPLY", core, strength), em.inputs["Strength"])
        return m
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    y = sep.outputs["Y"]
    fade = _math(nt, "POWER", _math(nt, "MAXIMUM", _math(nt, "SUBTRACT", 1.0, y), 0.0), 1.7)
    head = _math(nt, "MINIMUM", _math(nt, "MULTIPLY", y, 25.0), 1.0)
    val = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", fade, head), core)
    if streaks > 0:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (40.0, 1.5, 40.0)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 2.0
        nz.inputs["Detail"].default_value = 3.0
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        st = _math(nt, "ADD", _math(nt, "MULTIPLY", nz.outputs["Fac"], streaks), 1.0 - streaks * 0.5)
        val = _math(nt, "MULTIPLY", val, st)
    L.new(_math(nt, "MULTIPLY", val, strength), em.inputs["Strength"])
    return m


# ---------------------------------------------------------------- geometry
def uv_sphere(name, radius, mat, seg=64, rings=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=radius)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def tail_mesh(name, bend, r0, r1, flat, mat, nseg=48, nring=24):
    """Unit-length tube along local +y, centre line bent towards +x by bend*y^2, cross-section flattened in z."""
    verts, faces = [], []
    for i in range(nseg + 1):
        y = i / nseg
        rad = r0 + (r1 - r0) * math.sqrt(y)
        cx = bend * y * y
        for j in range(nring):
            a = 2 * math.pi * j / nring
            verts.append((cx + rad * math.cos(a), y, rad * flat * math.sin(a)))
    for i in range(nseg):
        for j in range(nring):
            a0 = i * nring + j
            a1 = i * nring + (j + 1) % nring
            faces.append((a0, a1, a1 + nring, a0 + nring))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = link(bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return o


def rock(name, radius, mat, seed=3):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=radius)
    o = bpy.context.active_object
    o.name = name
    for k, (sc, st) in enumerate(((0.55, 0.5), (0.16, 0.14), (0.05, 0.04))):
        tex = bpy.data.textures.new(f"{name}Tex{k}", "CLOUDS")
        tex.noise_scale = radius * sc
        tex.noise_depth = 3
        d = o.modifiers.new(f"D{k}", "DISPLACE")
        d.texture = tex
        d.strength = radius * st
        d.mid_level = 0.5
    o.scale = (1.5, 1.0, 0.85)  # Halley's nucleus is peanut-like, about 15 x 8 km
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def ring_mesh(name, r_in, r_out, mat, n=128):
    verts, faces = [], []
    for j in range(n):
        a = 2 * math.pi * j / n
        verts += [(r_in * math.cos(a), r_in * math.sin(a), 0), (r_out * math.cos(a), r_out * math.sin(a), 0)]
    for j in range(n):
        k = (j + 1) % n
        faces.append((2 * j, 2 * k, 2 * k + 1, 2 * j + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = link(bpy.data.objects.new(name, me))
    o.data.materials.append(mat)
    return o


def fan_mesh(name, pts, mat):
    verts = [(0.0, 0.0, 0.0)] + [tuple(p) for p in pts]
    faces = [(0, i, i + 1) for i in range(1, len(pts))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = link(bpy.data.objects.new(name, me))
    o.data.materials.append(mat)
    return o


def look_quat(loc, tgt, up):
    z = (Vector(loc) - Vector(tgt)).normalized()
    x = Vector(up).cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_quaternion()


# ---------------------------------------------------------------- build
def build(params=None):
    p = params or {}
    fps = int(p.get("fps", 24))
    scene = setup_studio("deep_space", fps=fps, duration_sec=DUR, motion_blur=False, bloom=0.7, exposure=0.0)
    for nm in ("KeySun", "SpaceFill", "FillAim"):
        ob = bpy.data.objects.get(nm)
        if ob:
            bpy.data.objects.remove(ob, do_unlink=True)
    frames = scene.frame_end
    rng = random.Random(11)

    # ---- Sun
    sun = uv_sphere("Sun", SUN_R, make_star_material("SunM", (1.0, 0.62, 0.22), 30.0))
    halo = uv_sphere("SunHalo", 1.0, glow_mat("SunHaloM", (1.0, 0.7, 0.35), 3.0, "coma"), 32, 16)

    # ---- planets on true (slightly) elliptical orbits
    def crossing_M0(pl, tau_c, target_xy, lead_deg):
        best, bm = 1e9, 0.0
        want = math.atan2(target_xy[1], target_xy[0]) + math.radians(lead_deg)
        for k in range(720):
            m0 = 2 * math.pi * k / 720
            q = planet_pos(pl, tau_c, m0)
            dd = abs(math.atan2(math.sin(math.atan2(q.y, q.x) - want), math.cos(math.atan2(q.y, q.x) - want)))
            if dd < best:
                best, bm = dd, m0
        return bm

    M0 = {}
    for pl in PLANETS:
        name, a = pl[0], pl[1]
        if name == "Earth":
            tc = 0.22
            # Earth placed about 0.6 AU from the comet then (Halley passed 0.42 AU from Earth in April 1986)
            c = comet_pos(tc)
            best = None
            for k in range(360):
                m0 = 2 * math.pi * k / 360
                q = planet_pos(pl, tc, m0)
                dist = (q - c).length
                score = abs(dist - 0.6) + (0 if (q - c).dot(comet_vel(tc)) < 0 else 0.3)
                if best is None or score < best[0]:
                    best = (score, m0)
            M0[name] = best[1]
        elif name in ("Mercury", "Venus", "Mars"):
            M0[name] = rng.uniform(0, 2 * math.pi)
        else:
            tc = tau_at_r(a)
            c = comet_pos(tc)
            M0[name] = crossing_M0(pl, tc, (c.x, c.y), -8)

    planet_objs = {}
    orbit_curves = []
    pmats = {
        "Mercury": lit_mat("MercuryM", (0.45, 0.42, 0.40), noise_scale=8),
        "Venus": lit_mat("VenusM", (0.85, 0.72, 0.45), noise_scale=3, rim=(1.0, 0.8, 0.5), rim_k=0.6),
        "Earth": lit_mat("EarthM", tex=ASSETS / "earth_nasa.jpg", ambient=0.035, gain=2.0, rim=(0.3, 0.6, 1.0),
                         rim_k=2.2),
        "Mars": lit_mat("MarsM", (0.62, 0.25, 0.12), noise_scale=6, color2=(0.85, 0.45, 0.25)),
        "Jupiter": lit_mat("JupiterM", (0.62, 0.48, 0.34), bands=9.0, noise_scale=2.2, color2=(0.95, 0.88, 0.76)),
        "Saturn": lit_mat("SaturnM", (0.75, 0.64, 0.45), bands=10.0, noise_scale=2.0, color2=(0.95, 0.88, 0.68)),
        "Uranus": lit_mat("UranusM", (0.45, 0.78, 0.82), noise_scale=1.5, rim=(0.5, 0.9, 1.0), rim_k=0.8),
        "Neptune": lit_mat("NeptuneM", (0.18, 0.32, 0.85), bands=5.0, noise_scale=2.0, rim=(0.4, 0.6, 1.0),
                           rim_k=0.8),
    }
    for pl in PLANETS:
        name, a, e, varpi, per, rad, laps = pl
        o = uv_sphere(name, rad, pmats[name])
        if name == "Saturn":
            rg = ring_mesh("SaturnRing", rad * 1.3, rad * 2.3, lit_mat("RingM", (0.78, 0.7, 0.55), ambient=0.25,
                                                                         gain=0.0, noise_scale=40))
            rg.parent = o
            rg.rotation_euler = (math.radians(27), 0, 0)
        if name == "Earth":
            o.rotation_euler = (math.radians(23.4), 0, 0)
        planet_objs[name] = o
        pts = [tuple(planet_pos(pl, per * k / 360 if not laps else (P / laps) * k / 360, 0.0)) for k in range(361)]
        col = (0.35, 0.55, 0.9) if a < 2 else (0.45, 0.5, 0.65)
        cu = make_glowing_curve(f"Orbit_{name}", pts, color=col, radius=0.004, strength=1.4)
        orbit_curves.append((cu, 0.0022, np.array(pts)))

    # ---- comet orbit: faint full ellipse + bright recent trail (last half orbit)
    ell = [tuple(comet_pos_E(2 * math.pi * k / 1200)) for k in range(1201)]
    full = make_glowing_curve("CometOrbit", ell, color=(0.55, 0.75, 1.0), radius=0.004, strength=0.8)
    orbit_curves.append((full, 0.0018, np.array(ell)))
    NTR = 4000
    tr_E = [-2 * math.pi + 4 * math.pi * k / NTR for k in range(NTR + 1)]
    tr_pts = [comet_pos_E(x) for x in tr_E]
    cum = [0.0]
    for k in range(1, len(tr_pts)):
        cum.append(cum[-1] + (tr_pts[k] - tr_pts[k - 1]).length)
    trail = make_glowing_curve("CometTrail", [tuple(v) for v in tr_pts], color=(0.45, 0.9, 1.0), radius=0.006,
                               strength=5.0)
    orbit_curves.append((trail, 0.0034, np.array([tuple(v) for v in tr_pts[::3]])))

    def trail_factor(Ee):
        x = (Ee + 2 * math.pi) / (4 * math.pi) * NTR
        i = max(0, min(NTR - 1, int(x)))
        f = x - i
        return (cum[i] + (cum[i + 1] - cum[i]) * f) / cum[-1]

    # ---- equal-area slices
    slice_objs = []
    for k in range(NSLICE):
        t0, t1 = k * P / NSLICE, (k + 1) * P / NSLICE
        pts = [comet_pos(t0 + (t1 - t0) * j / 60) for j in range(61)]
        col = (0.13, 0.83, 0.93) if k % 2 == 0 else (1.0, 0.42, 0.17)
        so = fan_mesh(f"Slice{k}", pts, glow_mat(f"SliceM{k}", col, 0.55, "flat"))
        slice_objs.append(so)

    # ---- the comet
    nucleus = rock("Nucleus", 0.0045, lit_mat("NucleusM", (0.1, 0.09, 0.085), ambient=0.05, gain=1.6, noise_scale=1200,
                                              color2=(0.3, 0.28, 0.26)))
    coma = uv_sphere("Coma", 1.0, glow_mat("ComaM", (0.7, 0.95, 1.0), 2.2, "coma"), 32, 16)
    ion = tail_mesh("IonTail", 0.0, 0.015, 0.05, 1.0, glow_mat("IonM", (0.35, 0.65, 1.0), 1.5, "tail", streaks=0.9))
    dust = tail_mesh("DustTail", 0.32, 0.02, 0.2, 0.35, glow_mat("DustM", (1.0, 0.9, 0.72), 1.2, "tail",
                                                                 streaks=0.5))
    center_mark = link(bpy.data.objects.new("EllipseCenter", None))
    center_mark.location = PHAT * (-A * E)

    # ---------------- camera (rotation computed directly so any "up" works)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.0005
    cam_data.clip_end = 400
    cam = link(bpy.data.objects.new("Cam", cam_data))
    cam.rotation_mode = "QUATERNION"
    scene.camera = cam

    def frame_of(tau):
        c = comet_pos(tau)
        v = comet_vel(tau).normalized()
        s = c.normalized()
        return c, v, s

    def hook(tau):
        c, v, s = frame_of(tau)
        r = c.length
        return c * 0.8 + NUP * (1.8 * r) + v * 0.1 * r, c * 0.8, s, 24

    def chase(tau):
        c, v, s = frame_of(tau)
        loc = c - v * 0.55 + NUP * 0.32 + s * 0.15
        return loc, c * 0.55, NUP, 22

    def top_out(tau):
        c, v, s = frame_of(tau)
        r = c.length
        return c * 0.8 + NUP * (1.8 * r), c * 0.8, s, 24

    def earth_shot(tau):
        e = planet_pos(PLANETS[2], tau, M0["Earth"])
        c = comet_pos(tau)
        d = (c - e).normalized()
        sunw = (-e).normalized()
        loc = e - d * 0.11 + sunw * 0.05 + ZUP * 0.03
        a1 = (c - loc).normalized()
        a2 = (e - loc).normalized()
        view = (a1 * 0.55 + a2 * 0.45).normalized()
        up = (a1 - a2) - view * (a1 - a2).dot(view)
        return loc, loc + view, up, 22

    def planet_shot(name, tau):
        pl = next(x for x in PLANETS if x[0] == name)
        rad = pl[5]
        pp = planet_pos(pl, tau, M0[name])
        c = comet_pos(tau)
        d = (c - pp).normalized()
        side = d.cross(ZUP).normalized()
        back = (-pp.normalized() * 0.75 - d * 0.65).normalized()
        loc = pp + back * rad * 8.0 + ZUP * rad * 1.0 + side * rad * 0.8
        a1 = (c - loc).normalized()
        a2 = (pp - loc).normalized()
        # planet held at a fixed spot (6 deg below centre), the comet's side towards the top of the frame
        axis = a2.cross(a1)
        if axis.length < 1e-6:
            axis = ZUP.cross(a2)
        view = Matrix.Rotation(math.radians(6.0), 3, axis.normalized()) @ a2
        up = a1 - view * a1.dot(view)
        return loc, loc + view, up, 21

    def toward_sun(tau):
        c, v, s = frame_of(tau)
        side = v.cross(s).normalized()
        loc = c + s * 0.05 + side * 0.012 + NUP * 0.009
        return loc, loc - s, NUP, 26

    def nucleus_lit(tau):
        c, v, s = frame_of(tau)
        loc = c - s * 0.036 + NUP * 0.014 + v * 0.01
        return loc, c, NUP, 30

    cc = PHAT * (-A * E)
    WIDE_LOC = cc + NUP * 44.0 + PHAT * 14.0
    WIDE_UP = -PHAT

    def wide(tau):
        return WIDE_LOC, cc + PHAT * 1.0, WIDE_UP, 28

    def zoom_in(tau, u):
        l1, t1, u1, f1 = follow_in(tau)
        w = smooth01(u) ** 1.4
        lerp = lambda a_, b_: a_ + (b_ - a_) * w  # noqa: E731
        return lerp(WIDE_LOC, l1), lerp(cc + PHAT, t1), lerp(WIDE_UP, u1), 28 + (f1 - 28) * w

    def follow_in(tau):
        c, v, s = frame_of(tau)
        d = 0.35 + 0.22 * c.length
        loc = c - v * d * 0.9 + NUP * d * 0.5 + s * d * 0.25
        return loc, c + v * d * 0.3, NUP, 22

    SHOTS = [
        (0.0, 2.5, lambda t, tau, u: hook(tau)),
        (2.5, 5.5, lambda t, tau, u: chase(tau)),
        (5.5, 9.0, lambda t, tau, u: top_out(tau)),
        (9.0, 12.0, lambda t, tau, u: earth_shot(tau)),
        (12.0, 15.0, lambda t, tau, u: planet_shot("Jupiter", tau)),
        (15.0, 18.0, lambda t, tau, u: planet_shot("Saturn", tau)),
        (18.0, 21.0, lambda t, tau, u: planet_shot("Uranus", tau)),
        (21.0, 24.0, lambda t, tau, u: planet_shot("Neptune", tau)),
        (24.0, 26.5, lambda t, tau, u: toward_sun(tau)),
        (26.5, 29.5, lambda t, tau, u: nucleus_lit(tau)),
        (29.5, 37.0, lambda t, tau, u: wide(tau)),
        (37.0, 43.0, lambda t, tau, u: zoom_in(tau, u)),
        (43.0, 45.0, lambda t, tau, u: hook(tau)),
    ]

    # slice timing: hidden until the wide shot, then revealed one by one, then live, then fade before the loop
    REVEAL0, REVEAL_STEP = 32.5, 0.22
    FADE0, FADE1 = 37.1, 38.6
    slice_done_t = []
    for k in range(NSLICE):
        tk = (k + 1) * P / NSLICE
        tt = None
        for f in range(frames):
            if TAU(f / fps) >= tk:
                tt = f / fps
                break
        slice_done_t.append(tt)

    def slice_scale(k, t):
        td = slice_done_t[k]
        if td is None:
            return 0.0
        show = max(td, REVEAL0 + REVEAL_STEP * k) if td < REVEAL0 + REVEAL_STEP * k else td
        if t < show:
            return 0.0
        g = smooth01((t - show) / 0.35)
        if t >= FADE0:
            g *= 1.0 - smooth01((t - FADE0) / (FADE1 - FADE0))
        return g

    taus, cam_dist = [], []
    prev_q = None
    for f in range(1, frames + 1):
        t = (f - 1) / fps
        tau = TAU(t)
        taus.append(tau)
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, up, lens = fn(t, tau, (t - t0) / (t1 - t0))
                break
        q = look_quat(loc, tgt, up)
        if prev_q is not None and q.dot(prev_q) < 0:
            q.negate()
        prev_q = q
        cam.location = loc
        cam.rotation_quaternion = q
        cam_data.lens = lens
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam_data.keyframe_insert("lens", frame=f)

        c = comet_pos(tau)
        r = c.length
        dist = (Vector(loc) - c).length
        cam_dist.append(dist)
        act = activity(r)
        v = comet_vel(tau).normalized()
        s = c.normalized()
        xl = (-v - s * (-v).dot(s)).normalized()
        zl = xl.cross(s)
        rot = Matrix((xl, s, zl)).transposed().to_4x4()

        nucleus.location = c
        nucleus.rotation_euler = (0.3 * t, 0.7 * t, 0.2 * t)
        phys = 0.006 + 0.03 * act if act > 0.02 else 0.0
        marker = 0.011 * dist * (22 / lens) if dist > 0.3 else 0.0
        coma_r = max(phys, marker)
        coma.location = c
        coma.scale = (coma_r,) * 3 if coma_r > 0 else (0, 0, 0)
        li = act * 0.95 * min(1.3, (1.0 / max(r, 0.55)) ** 0.5)
        for ob, ln, wd in ((ion, li, 0.45 * li + 0.01), (dust, 0.72 * li, 0.55 * li + 0.01)):
            m = Matrix.Translation(c) @ rot @ Matrix.Diagonal((wd if ln > 1e-3 else 0, ln if ln > 1e-3 else 0,
                                                               wd if ln > 1e-3 else 0, 1.0))
            ob.matrix_world = m
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
            ob.keyframe_insert("scale", frame=f)
        for ob, ks in ((nucleus, ("location", "rotation_euler")), (coma, ("location", "scale"))):
            for k_ in ks:
                ob.keyframe_insert(k_, frame=f)

        for pl in PLANETS:
            o = planet_objs[pl[0]]
            o.location = planet_pos(pl, tau, M0[pl[0]])
            o.keyframe_insert("location", frame=f)
        hr = max(SUN_R * 2.6, 0.012 * Vector(loc).length * (22 / lens))
        halo.scale = (hr, hr, hr)
        halo.keyframe_insert("scale", frame=f)
        planet_objs["Earth"].rotation_euler = (math.radians(23.4), 0, 0.25 * t)
        planet_objs["Earth"].keyframe_insert("rotation_euler", frame=f)

        # line widths follow the camera distance so orbits read in close-ups and in the wide shot
        lv = np.array(tuple(loc))
        for cu, k_, arr in orbit_curves:
            near = float(np.sqrt(((arr - lv) ** 2).sum(axis=1)).min())
            cu.data.bevel_depth = max(0.0002, k_ * near * (22 / lens))
            cu.data.keyframe_insert("bevel_depth", frame=f)
        Ee = comet_E(tau)
        trail.data.bevel_factor_start = trail_factor(Ee - math.pi * 1.0)
        trail.data.bevel_factor_end = trail_factor(Ee)
        trail.data.keyframe_insert("bevel_factor_start", frame=f)
        trail.data.keyframe_insert("bevel_factor_end", frame=f)

        for k, so in enumerate(slice_objs):
            g = slice_scale(k, t)
            so.scale = (g, g, g) if g > 1e-3 else (0, 0, 0)
            so.keyframe_insert("scale", frame=f)

    for ob in [cam, cam_data, nucleus, coma, ion, dust, halo] + list(planet_objs.values()) + slice_objs:
        set_linear(ob)
    for cu, _, _ in orbit_curves:
        set_linear(cu.data)

    # ---------------- overlay
    years, speeds, dists, note = [""] * frames, [""] * frames, [""] * frames, [""] * frames
    for i, tau in enumerate(taus):
        r = comet_pos(tau).length
        years[i] = f"{int(YEAR0 + tau)}"
        vm = speed_mph(r)
        speeds[i] = f"{round(vm, -3):,.0f} MPH" if vm >= 10000 else f"{round(vm, -2):,.0f} MPH"
        mi = r * MILES_PER_AU
        dists[i] = (f"{mi:.0f} MILLION MILES FROM THE SUN" if mi < 1000 else
                    f"{mi / 1000:.2f} BILLION MILES FROM THE SUN")
        note[i] = "PLANET AND SUN SIZES DRAWN FAR BIGGER THAN REAL"
    readouts = [
        {"t0": 2.5, "t1": 43.0, "values": years, "fmt": "{}", "y": 330, "size": 104, "color": "#FFFFFF",
         "label": "YEAR"},
        {"t0": 2.5, "t1": 43.0, "values": speeds, "fmt": "{}", "y": 505, "size": 52, "color": "#FDE68A"},
        {"t0": 2.5, "t1": 43.0, "values": dists, "fmt": "{}", "y": 568, "size": 32, "color": "#93C5FD"},
        {"t0": 9.0, "t1": 24.0, "values": note, "fmt": "{}", "y": 622, "size": 24, "color": "#94A3B8"},
    ]
    beats = [
        {"t0": 2.6, "t1": 5.4, "style": "badge", "text": "122,000 MPH PAST THE SUN",
         "sub": "Its closest pass: 54 million miles", "y": 1460, "color": "#FDE68A"},
        {"t0": 5.55, "t1": 8.9, "style": "badge", "text": "THE TAIL ALWAYS POINTS AWAY FROM THE SUN",
         "sub": "So now it flies out tail-first", "y": 1460},
        {"t0": 9.05, "t1": 11.9, "style": "kicker", "text": "SEEN FROM EARTH IN 1986", "y": 1500},
        {"t0": 12.05, "t1": 14.9, "style": "badge", "text": "PAST JUPITER, ITS ICE FREEZES",
         "sub": "Too far from the Sun: no more tail", "y": 1460, "color": "#93C5FD"},
        {"t0": 15.05, "t1": 17.9, "style": "kicker", "text": "SLOWING DOWN THE WHOLE WAY", "y": 1500},
        {"t0": 18.05, "t1": 20.9, "style": "badge", "text": "IT ORBITS BACKWARDS",
         "sub": "The planets all go the other way", "y": 1460, "color": "#FDE68A"},
        {"t0": 21.05, "t1": 23.9, "style": "kicker", "text": "OUT PAST NEPTUNE", "y": 1500},
        {"t0": 24.05, "t1": 26.4, "style": "kicker", "text": "THE SUN IS JUST A BRIGHT STAR NOW", "y": 1500},
        {"t0": 26.55, "t1": 29.4, "style": "badge", "text": "DEC 2023: THE FAR END",
         "sub": "2,000 mph, 60x slower than at the Sun", "y": 1460, "color": "#FDE68A"},
        {"t0": 29.55, "t1": 32.4, "style": "kicker", "text": "THE SUN ISN'T IN THE MIDDLE", "y": 1500},
        {"t0": 32.55, "t1": 36.9, "style": "badge", "text": "EVERY SLICE = 5 YEARS",
         "sub": "Same area every time (Kepler, 1609)", "y": 1460, "color": "#FDE68A"},
        {"t0": 37.05, "t1": 39.9, "style": "kicker", "text": "NOW IT FALLS BACK IN", "y": 1500},
        {"t0": 40.05, "t1": 42.9, "style": "badge", "text": "NEXT VISIT: 2061", "sub": "Every 75 to 76 years",
         "y": 1460, "color": "#FDE68A"},
    ]
    labels = [
        {"obj": "Earth", "t0": 9.0, "t1": 12.0, "kind": "text", "text": "EARTH", "dy": -90, "color": "#93C5FD"},
        {"obj": "Jupiter", "t0": 12.0, "t1": 15.0, "kind": "text", "text": "JUPITER", "dy": -60, "color": "#FDE68A"},
        {"obj": "Saturn", "t0": 15.0, "t1": 18.0, "kind": "text", "text": "SATURN", "dy": -60, "color": "#FDE68A"},
        {"obj": "Uranus", "t0": 18.0, "t1": 21.0, "kind": "text", "text": "URANUS", "dy": -50, "color": "#93C5FD"},
        {"obj": "Neptune", "t0": 21.0, "t1": 24.0, "kind": "text", "text": "NEPTUNE", "dy": -50, "color": "#93C5FD"},
        {"obj": "Sun", "t0": 29.5, "t1": 37.0, "kind": "text", "text": "SUN", "dy": 60, "color": "#FDE68A"},
        {"obj": "EllipseCenter", "t0": 29.6, "t1": 32.4, "kind": "text", "text": "+ CENTER", "dy": 0,
         "color": "#FFFFFF"},
    ]
    bells = [max(slice_done_t[k], REVEAL0 + REVEAL_STEP * k) for k in range(NSLICE)
             if slice_done_t[k] is not None and k > 0 and max(slice_done_t[k], REVEAL0 + REVEAL_STEP * k) < FADE0]
    peri_t = next(f / fps for f in range(frames) if TAU(f / fps) >= 0)
    sound = {"bell": REVEAL0, "bells": bells, "hits": [[peri_t, 0.7], [28.0, 0.5], [40.05, 0.9]]}
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [122000, 54, 1986, 2023, 3.26, 2000, 60, 2061, 5, 1609, 75, 76],
        "summary": ("Halley's Comet on its real orbit: 122,000 mph past the Sun in 1986 (54 million miles out), tail "
                    "always pointing away from the Sun, then out past Neptune, slowing to 2,000 mph at the far end in "
                    "December 2023 (3.26 billion miles), the ellipse with the Sun near one end, equal 5-year slices "
                    "of equal area (Kepler), and back in 2061."),
        "beats": beats,
        "readouts": readouts,
        "labels": labels,
        "track": ["Earth", "Jupiter", "Saturn", "Uranus", "Neptune", "Sun", "EllipseCenter"],
        "intro_end": 2.3,
        "intro": "question",
        "minimal": True,
        "sound": sound,
    }
