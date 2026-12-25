"""How fast would you have to pitch a baseball into orbit? (~45 s, hook-first loop, Newton's cannonball).

Newton's thought experiment (Principia, 1687), thrown from the top of Mount Everest (8.849 km) and pretending there
is no air. Every path is integrated here with Newton's gravity (GM = 398,600 km^3/s^2, Earth radius 6,371 km),
thrown sideways, no spin:
    6,700 mph lands 86 miles away, 13,400 mph 243 mi, 16,800 mph 637 mi, 17,400 mph 1,161 mi,
    17,700 mph (sqrt(GM / r) = 7.90 km/s) never lands: a circular orbit, one lap every 85 minutes,
    20,000 mph: an ellipse with Earth at one focus (it slows down far away, up to 3,080 miles high),
    25,000 mph (sqrt(2 GM / r) = 11.18 km/s): escape speed, it never comes back.
The video ends on the circular orbit that frame 1 shows, so replays loop.
Drawing: heights close to the ground are drawn taller (about 23x at Everest's height, fading to a fixed +300 km
far out) so the low paths separate from the Earth's edge; every number on screen is the true one.
"""
import math
from pathlib import Path

import bpy

from studio_rig import assign, link, make_emissive_material, set_linear, setup_studio, smooth

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
MU = 398600.4418        # km^3/s^2
R_KM = 6371.0
H_KM = 8.849            # launch height: the top of Mount Everest
R0 = R_KM + H_KM
R = 3.0                 # Earth's radius in scene units
U = R / R_KM            # units per km
DUR = 45.0
MPH = 1.609344 / 3600.0           # km/s per mph
V_CIRC = math.sqrt(MU / R0)       # 7.90 km/s = 17,681 mph
V_ESC = math.sqrt(2 * MU / R0)    # 11.18 km/s = 25,005 mph
EVEREST = (27.9881, 86.9250)      # summit, degrees N / E
BEARING = 213.0                   # throw direction: south-west, over Nepal's lowlands and the Ganges plain into India
RELIEF_X = 4.0                    # on the terrain map, heights (ground and ball) are drawn 4x taller
MAPC = (0.0, 0.0, -90000.0)       # terrain map set, 1 unit = 1 km; sea level at Everest's foot sits here


def _geo():
    import importlib.util
    spec = importlib.util.spec_from_file_location("geo_relief", Path(__file__).with_name("geo_relief.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

META = {
    "id": "orbit_throw",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "How Fast Would You Have to Pitch a Baseball Into Orbit?",
    "default_hook": "PITCH IT",
    "default_payoff": "17,700 mph and it never lands",
    "default_caption": ("How fast would you have to pitch a baseball off Mount Everest so it never comes down? "
                        "(Pretend there's no air.) At 17,400 mph it still lands 1,161 miles away, but at 17,700 mph, "
                        "177 times a 100 mph fastball, the ground curves away as fast as it falls, so it orbits "
                        "forever. #space #physics #baseball #science"),
    "facts": [
        "This is Isaac Newton's cannonball thought experiment from 1687: a ball thrown sideways from a mountain, "
        "pretending there is no air.",
        "Mount Everest is 8,849 m (29,032 ft) tall.",
        "Thrown sideways from the top of Everest with no air: 6,700 mph lands 86 miles away, 13,400 mph lands 243 "
        "miles away, 16,800 mph lands 637 miles away and 17,400 mph lands 1,161 miles away.",
        "At 17,700 mph it never lands: it falls around the Earth in a circle, one lap every 85 minutes.",
        "17,700 mph is 177 times a 100 mph fastball.",
        "An orbit is falling while always missing the ground: the ground curves away as fast as the ball falls.",
        "At 20,000 mph the path is an ellipse with Earth at one focus; the ball slows down far from Earth and "
        "climbs about 3,080 miles high.",
        "At 25,000 mph, escape speed, it leaves and never comes back.",
        "The Space Station is in this kind of free fall, at about 17,100 mph, one lap about every 93 minutes.",
        "Real air would slow and burn up a ball this fast; that's why rockets climb above the air first.",
        "Earth image from NASA.",
    ],
    "variants": {"glow": ["cyan"], "side": ["right"]},
    "loop": True,
}

THROWS = [  # (km/s, story launch time, story seconds of flight shown, colour); speeds picked in mph
    (6700 * MPH, 4.6, 1.6, (1.0, 0.45, 0.12)),
    (13400 * MPH, 7.3, 1.9, (1.0, 0.62, 0.15)),
    (16800 * MPH, 10.6, 2.4, (1.0, 0.80, 0.20)),
    (17400 * MPH, 14.3, 3.6, (0.95, 0.95, 0.35)),
    (V_CIRC, 19.2, 4.6, (0.25, 0.85, 1.0)),
    (20000 * MPH, 25.0, 5.6, (0.65, 0.55, 1.0)),
    (V_ESC, 31.4, 3.8, (1.0, 0.40, 0.75)),
]
PITCH_KMH = 160.0  # a top fastball, about 100 mph
CIRC = 4  # index of the orbit throw
HOOK_RATE = 0.06  # laps per story second on the circular orbit in the hook and the ending
HOOK_PHASE = 0.32


# Story time (all timings above) -> real video time. The start plays slower so every line can be read (Caleb,
# 2026-12-23: "slow down the start"), and each launch gets a short slow-motion beat for more oomph.
SLOW = [(2.4, 3.7, 3.2), (3.7, 8.0, 2.0), (8.0, 19.5, 1.5)]  # Everest held ~4 s  # story seconds, real seconds per story second
LAUNCH_SLOWMO = 2.5   # extra slow-down right around each release
LAUNCH_WIN = 0.3      # story seconds either side of a release


def _rate(sv):
    r = 1.0
    for a, b, k in SLOW:
        if a <= sv < b:
            r = k
    for th in THROWS:
        if abs(sv - th[1]) < LAUNCH_WIN:
            r *= 1.0 + (LAUNCH_SLOWMO - 1.0) * 0.5 * (1 + math.cos(math.pi * (sv - th[1]) / LAUNCH_WIN))
    return r


_SS = [i * 0.005 for i in range(int(45.0 / 0.005) + 1)]
_RR = [0.0]
for _a, _b in zip(_SS, _SS[1:]):
    _RR.append(_RR[-1] + _rate(0.5 * (_a + _b)) * (_b - _a))
REAL_DUR = _RR[-1]


def real_of(sv):
    """Story seconds -> real seconds."""
    i = min(len(_SS) - 2, max(0, int(sv / 0.005)))
    return _RR[i] + (_RR[i + 1] - _RR[i]) * (sv - _SS[i]) / 0.005


def story_of(rv):
    """Real seconds -> story seconds."""
    import bisect
    j = min(len(_RR) - 2, max(0, bisect.bisect_right(_RR, rv) - 1))
    return _SS[j] + 0.005 * (rv - _RR[j]) / max(1e-9, _RR[j + 1] - _RR[j])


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
    rv = R + (alt + 300.0 * math.tanh(alt * 26.0 / 300.0)) * U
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
    big = ASSETS / "earth_8k.jpg"
    img.image = bpy.data.images.load(str(big if big.exists() else ASSETS / "earth_nasa.jpg"))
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


def curve_from_points(name, pts, color, radius=0.01, strength=5.0):
    cd = bpy.data.curves.new(name=name, type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 2
    sp = cd.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, q in enumerate(pts):
        sp.points[i].co = (float(q[0]), float(q[1]), float(q[2]), 1.0)
    o = link(bpy.data.objects.new(name, cd))
    mat = make_emissive_material(f"{name}_Mat", color, strength)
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


def map_point(a, alt_km, c=0.0):
    """Throw-plane angle a (rad from Everest) and height above sea level (km) -> point on the terrain map."""
    rr = R_KM + RELIEF_X * alt_km
    return (MAPC[0] + rr * math.sin(a) * math.cos(c), MAPC[1] + rr * math.sin(c),
            MAPC[2] - R_KM + rr * math.cos(a) * math.cos(c))


def build_map(G, M, elev):
    """NASA colour + topography draped on a patch of the real-size Earth around the throw line (heights x4)."""
    import numpy as np
    s = np.arange(-260.0, 2160.1, 2.5)
    n = np.arange(-520.0, 520.1, 2.5)
    S, N = np.meshgrid(s, n, indexing="xy")
    a, c = S / R_KM, N / R_KM
    d = np.stack([np.sin(a) * np.cos(c), np.sin(c), np.cos(a) * np.cos(c)], -1)
    lat, lon = G.vec_geo(d @ M)
    h = elev(lat, lon) / 1000.0
    P = d * (R_KM + RELIEF_X * h)[..., None]
    P[..., 2] -= R_KM
    P += np.array(MAPC)
    u, v = G.crop_uv(lat, lon)
    ny, nx = S.shape
    me = bpy.data.meshes.new("Terrain")
    me.vertices.add(nx * ny)
    me.vertices.foreach_set("co", P.reshape(-1).astype(np.float32))
    idx = np.arange(nx * ny).reshape(ny, nx)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    nf = len(q)
    me.loops.add(nf * 4)
    me.loops.foreach_set("vertex_index", q.reshape(-1).astype(np.int32))
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    uvl = me.uv_layers.new(name="UV")
    uvs = np.stack([u, v], -1).reshape(-1, 2)[q.reshape(-1)]
    uvl.data.foreach_set("uv", uvs.reshape(-1).astype(np.float32))
    me.polygons.foreach_set("use_smooth", np.ones(nf, dtype=bool))
    me.validate()
    ob = link(bpy.data.objects.new("Terrain", me))
    mat = bpy.data.materials.new("TerrainMat")
    mat.use_nodes = True
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    img = nt.nodes.new("ShaderNodeTexImage")
    col = ASSETS / "asia_color.jpg"
    if col.exists():
        img.image = bpy.data.images.load(str(col))
    img.extension = "EXTEND"
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UV"
    nt.links.new(uvn.outputs["UV"], img.inputs["Vector"])
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 1.15
    hsv.inputs["Value"].default_value = 1.35
    nt.links.new(img.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    ob.data.materials.append(mat)
    # a soft blue haze shell over the map (the air seen from above)
    return ob


SUMMIT = (0.0, -3000.0, 0.0)      # the summit close-ups (1 unit = 1 m)
PEAKW = (0.0, 0.0, -40000.0)      # the whole mountain above the clouds (1 unit = 1 km), Earth below it
EARTH_KM = 6371.0


def _noise_mat(name, rock=(0.28, 0.25, 0.23), snow=(0.92, 0.94, 0.98), snow_from=0.72, scale=0.08, zsnow=None):
    """Rock with snow on the flatter slopes (and above zsnow, object z)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    geo = n.new("ShaderNodeNewGeometry")
    sep = n.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], sep.inputs[0])
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 12.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.25
    L.new(nz.outputs["Fac"], add.inputs[0])
    L.new(sep.outputs["Z"], add.inputs[2])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = snow_from + 0.08
    mr.inputs["From Max"].default_value = snow_from + 0.16
    L.new(add.outputs[0], mr.inputs["Value"])
    rr = n.new("ShaderNodeValToRGB")
    rr.color_ramp.elements[0].color = (rock[0] * 0.6, rock[1] * 0.6, rock[2] * 0.6, 1)
    rr.color_ramp.elements[1].color = (*rock, 1)
    L.new(nz.outputs["Fac"], rr.inputs["Fac"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(mr.outputs[0], mix.inputs["Factor"])
    L.new(rr.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*snow, 1)
    L.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    L.new(nz.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def terrain(name, loc, size, res, height_fn, mat):
    """A grid displaced by height_fn(x, y) (local units)."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res, y_subdivisions=res, size=size, location=loc)
    o = bpy.context.active_object
    o.name = name
    for v in o.data.vertices:
        v.co.z = height_fn(v.co.x, v.co.y)
    o.data.update()
    smooth(o)
    o.data.materials.append(mat)
    return o


def cloud_material(name, scale, cover=0.5, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    for nd in list(n):
        n.remove(nd)
    out = n.new("ShaderNodeOutputMaterial")
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10.0
    nz.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = cover
    mr.inputs["From Max"].default_value = cover + 0.18
    L.new(nz.outputs["Fac"], mr.inputs["Value"])
    df = n.new("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (strength, strength, strength, 1)
    tr = n.new("ShaderNodeBsdfTransparent")
    mx = n.new("ShaderNodeMixShader")
    L.new(mr.outputs[0], mx.inputs["Fac"])
    L.new(tr.outputs[0], mx.inputs[1])
    L.new(df.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    m.blend_method = "HASHED" if hasattr(m, "blend_method") else None
    return m


def air_material(name, strength=1.6, blend=0.15):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    an = m.node_tree.nodes
    for nd in list(an):
        an.remove(nd)
    out = an.new("ShaderNodeOutputMaterial")
    lw = an.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = blend
    emi = an.new("ShaderNodeEmission")
    emi.inputs["Color"].default_value = (0.35, 0.65, 1.0, 1.0)
    mul = an.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    tr = an.new("ShaderNodeBsdfTransparent")
    mix = an.new("ShaderNodeMixShader")
    lk = m.node_tree.links
    lk.new(lw.outputs["Fresnel"], mul.inputs[0])
    lk.new(mul.outputs[0], mix.inputs["Fac"])
    lk.new(tr.outputs[0], mix.inputs[1])
    lk.new(emi.outputs[0], mix.inputs[2])
    lk.new(mix.outputs[0], out.inputs["Surface"])
    return m


def summit_height(x, y):
    from mathutils import Vector, noise
    r = math.hypot(x, y)
    base = 34.0 * math.exp(-(r / 40.0) ** 1.4)
    ridge = noise.ridged_multi_fractal(Vector((x / 26.0, y / 26.0, 0.3)), 1.0, 2.0, 5, 1.0, 2.0)
    return base + 5.0 * ridge * (0.3 + base / 34.0) + 0.8 * noise.noise(Vector((x / 4.0, y / 4.0, 0.0))) - 0.002 * r * r


def peak_height(x, y):
    """Everest and the Himalaya around it, km (summit 8.85 km), on the curved Earth."""
    from mathutils import Vector, noise
    r = math.hypot(x, y)
    plateau = 4.2 * math.exp(-(r / 90.0) ** 2)
    th = math.atan2(y, x)
    base = 4.4 * max(0.0, 1.0 - r / (7.0 * (1.0 + 0.18 * math.cos(3.0 * th)))) ** 1.5  # the summit pyramid
    ridge = noise.ridged_multi_fractal(Vector((x / 5.0, y / 5.0, 0.7)), 1.0, 2.0, 6, 1.0, 2.0)
    rough = 1.3 * ridge * (0.3 + plateau / 4.2) * (1.0 - 0.75 * math.exp(-(r / 2.0) ** 2)) - 0.5
    return plateau + base + rough - r * r / (2 * EARTH_KM)


def make_baseball():
    """A baseball (radius 1 before scaling): stitched leather with the red figure-eight seam."""
    from studio_rig import add_sphere
    leather = bpy.data.materials.new("Leather")
    leather.use_nodes = True
    lb = leather.node_tree.nodes.get("Principled BSDF")
    lb.inputs["Base Color"].default_value = (0.92, 0.9, 0.84, 1)
    lb.inputs["Roughness"].default_value = 0.55
    ball = add_sphere("Ball", (0, 0, 0), 1.0, leather, 48, 24)
    a, bb = 0.68, 0.32
    pts = []
    for i in range(241):
        t = 2 * math.pi * i / 240
        pts.append((a * math.cos(t) + bb * math.cos(3 * t), a * math.sin(t) - bb * math.sin(3 * t),
                    2 * math.sqrt(a * bb) * math.sin(2 * t)))
    cd = bpy.data.curves.new("Seam", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.035
    sp = cd.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, q in enumerate(pts):
        nrm = math.sqrt(sum(c * c for c in q))
        sp.points[i].co = (q[0] / nrm * 1.01, q[1] / nrm * 1.01, q[2] / nrm * 1.01, 1)
    seam = link(bpy.data.objects.new("Seam", cd))
    red = bpy.data.materials.new("SeamRed")
    red.use_nodes = True
    red.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.75, 0.05, 0.04, 1)
    seam.data.materials.append(red)
    seam.parent = ball
    # a hot glow shell so the ball reads in the wide shots
    glow = add_sphere("BallGlow", (0, 0, 0), 1.6, make_emissive_material("BallGlowMat", (1.0, 0.8, 0.5), 2.5), 24, 12)
    glow.parent = ball
    return ball, glow


def build_mountain_sets(earth_material):
    """The summit (metres) with a sea of clouds below, and the whole mountain on the curved Earth (km)."""
    from mathutils import Vector
    before = set(bpy.data.objects)
    # summit
    terrain("Summit", SUMMIT, 260.0, 220, summit_height, _noise_mat("SummitRock", snow_from=0.62, scale=0.12))
    cl = bpy.data.objects.new("SeaOfClouds", None)
    bpy.ops.mesh.primitive_plane_add(size=60000, location=(SUMMIT[0], SUMMIT[1], SUMMIT[2] - 2500))
    bpy.context.active_object.data.materials.append(cloud_material("SummitClouds", 0.0006, 0.42, 1.0))
    bpy.ops.mesh.primitive_plane_add(size=60000, location=(SUMMIT[0], SUMMIT[1], SUMMIT[2] - 6000))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("FarGround")
    gm.use_nodes = True
    gm.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.1, 0.2, 0.35, 1)
    ground.data.materials.append(gm)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=20000.0, segments=64, ring_count=32, location=SUMMIT)
    sky = bpy.context.active_object
    sm = bpy.data.materials.new("SummitSky")
    sm.use_nodes = True
    n, lk = sm.node_tree.nodes, sm.node_tree.links
    n.remove(n.get("Principled BSDF"))
    tc, sep = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ")
    mr, ramp, em = n.new("ShaderNodeMapRange"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeEmission")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -1500.0, 16000.0
    ramp.color_ramp.elements[0].color = (0.45, 0.62, 0.9, 1)   # pale at the horizon
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.02, 0.07, 0.25, 1)  # deep blue overhead (thin air, 8.8 km up)
    lk.new(tc.outputs["Object"], sep.inputs[0])
    lk.new(sep.outputs["Z"], mr.inputs["Value"])
    lk.new(mr.outputs["Result"], ramp.inputs["Fac"])
    lk.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    lk.new(em.outputs[0], n.get("Material Output").inputs["Surface"])
    sky.data.materials.append(sm)
    summit_objs = [o for o in bpy.data.objects if o not in before]
    before = set(bpy.data.objects)
    # the whole mountain, on a 1:1 km Earth
    top_z = PEAKW[2]
    terrain("Peak", PEAKW, 140.0, 560, peak_height, _noise_mat("PeakRock", snow_from=0.80, scale=0.4))
    centre = (PEAKW[0], PEAKW[1], top_z - EARTH_KM)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=EARTH_KM, segments=256, ring_count=128, location=centre)
    big = smooth(bpy.context.active_object)
    big.data.materials.append(earth_material())
    # put the Himalaya (28 N, 87 E) under the mountain
    lat, lon = math.radians(28.0), math.radians(87.0 + 180.0)
    pnt = Vector((math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)))
    big.rotation_mode = "QUATERNION"
    big.rotation_quaternion = pnt.rotation_difference(Vector((0, 0, 1)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=EARTH_KM + 6.0, segments=512, ring_count=256, location=centre)
    bpy.context.active_object.data.materials.append(cloud_material("BigClouds", 0.05, 0.36, 1.0))  # Everest pokes out
    bpy.ops.mesh.primitive_uv_sphere_add(radius=EARTH_KM + 90.0, segments=256, ring_count=128, location=centre)
    bpy.context.active_object.data.materials.append(air_material("BigAir", 2.2, 0.08))
    peak_objs = [o for o in bpy.data.objects if o not in before]
    return top_z + peak_height(0.0, 0.0), summit_objs, peak_objs


def build(params=None):
    import importlib.util
    _spec = importlib.util.spec_from_file_location("earth_tunnel_rig", Path(__file__).with_name("earth_tunnel.py"))
    _et = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_et)
    make_diver = _et.make_diver
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = REAL_DUR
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
    import numpy as np
    from mathutils import Matrix
    G = _geo()
    Mg = G.frame(*EVEREST, BEARING)   # real geography: Everest on top, the throw heading south-west along +x
    earth.rotation_euler = Matrix(Mg.tolist()).to_euler()
    elev = G.Elev()

    def ground_km(a):
        lat, lon = G.vec_geo(np.array([math.sin(a), 0.0, math.cos(a)]) @ Mg)
        return float(elev(lat, lon)) / 1000.0, float(lat), float(lon)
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
    # Newton's mountain on the globe (drawn taller, like the paths), rock and snow
    top = vis(0.0, R0)[1]
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=0.2, radius2=0.002, depth=top - R + 0.1,
                                    location=(0, 0, (top + R - 0.1) / 2))
    mount = smooth(bpy.context.active_object)
    sd = mount.modifiers.new("Sub", "SUBSURF")
    sd.levels = sd.render_levels = 3
    tex = bpy.data.textures.new("Ridges", "CLOUDS")
    tex.noise_scale = 0.03
    dp = mount.modifiers.new("Rough", "DISPLACE")
    dp.texture = tex
    dp.strength = 0.012
    mount.data.materials.append(_noise_mat("GlobePeak", snow_from=0.55, scale=30.0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 1.004, segments=192, ring_count=96)
    smooth(bpy.context.active_object).data.materials.append(cloud_material("GlobeClouds", 1.6, 0.5, 1.0))
    peak_top, summit_objs, peak_objs = build_mountain_sets(earth_material)
    pitchers = {k: make_diver(k, "pitcher") for k in ("stand", "windup", "throw")}
    summit_top = (SUMMIT[0], SUMMIT[1], SUMMIT[2] + summit_height(0.0, 0.0))
    for root in pitchers.values():
        root.location = summit_top
        root.rotation_euler = (0, 0, math.radians(90))  # facing +x, the throw direction

    # every throw: its path (drawn at the real pace) and where the ball is
    data = []
    for i, (v, t_launch, t_show, col) in enumerate(THROWS):
        samples, kind, end = fly(v, n=2400)
        land = None
        if kind == "land":
            # the ball comes down where its height meets the real ground (NASA topography), not at sea level
            for k in range(1, len(samples)):
                t1_, x1, z1 = samples[k]
                a1 = math.atan2(x1, z1)
                if a1 * R_KM < 5.0:
                    continue
                g1 = ground_km(a1)[0]
                if math.hypot(x1, z1) - R_KM <= g1:
                    t0_, x0, z0 = samples[k - 1]
                    g0 = ground_km(math.atan2(x0, z0))[0]
                    h0, h1 = math.hypot(x0, z0) - R_KM - g0, math.hypot(x1, z1) - R_KM - g1
                    w = h0 / max(1e-9, h0 - h1)
                    end = t0_ + (t1_ - t0_) * w
                    break
            samples = [at(samples, min(1.0, end / samples[-1][0]) * j / 600) for j in range(601)]
            al = math.atan2(samples[-1][1], samples[-1][2])
            gk, lat, lon = ground_km(al)
            land = {"km": al * R_KM, "lat": lat, "lon": lon, "ground_m": gk * 1000.0}
            print(f"[orbit] throw {i}: {v / MPH:,.0f} mph lands {al * R_KM / 1.609344:,.0f} mi away at "
                  f"{lat:.2f}N {lon:.2f}E, ground {gk * 1000:.0f} m, flight {end:.0f} s")
        else:
            samples = [at(samples, j / 600) for j in range(601)]
        ob, cd, em = trail_curve(f"Path{i}", samples, col, radius=0.006)
        hob, hcd, hem = trail_curve(f"Head{i}", samples, (1.0, 0.97, 0.9), radius=0.012)
        d = {"v": v, "t0": t_launch, "show": t_show, "col": col, "samples": samples, "kind": kind,
             "end": end, "ob": ob, "cd": cd, "em": em, "hob": hob, "hcd": hcd, "hem": hem, "land": land}
        if land is not None:
            mp = [map_point(math.atan2(x, z), math.hypot(x, z) - R_KM) for _, x, z in samples]
            d["mpts"] = mp
            d["mob"], d["mcd"], d["mem"] = curve_from_points(f"MapPath{i}", mp, col, 1.0, 5.0)
            d["mhob"], d["mhcd"], d["mhem"] = curve_from_points(f"MapHead{i}", mp, (1.0, 0.97, 0.9), 2.0, 14.0)
        data.append(d)
    terrain = build_map(G, Mg, elev)
    map_objs = [terrain]
    # landing markers on the map: a glowing ring on the ground and a thin beam, plus a dust flash on impact
    map_marks = []
    for i, d in enumerate(data):
        if d["land"] is None:
            continue
        L_ = d["land"]["km"]
        q = d["mpts"][-1]
        al = math.atan2(d["samples"][-1][1], d["samples"][-1][2])
        mk = link(bpy.data.objects.new(f"Mark{i}", None))
        mk.location = q
        mk.rotation_euler = (0, al, 0)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.08, major_segments=64, minor_segments=8)
        ring = bpy.context.active_object
        assign(ring, make_emissive_material(f"MarkRing{i}", d["col"], 12.0))
        ring.parent = mk
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.025, depth=1.0, location=(0, 0, 0.5))
        beam = bpy.context.active_object
        assign(beam, make_emissive_material(f"MarkBeam{i}", d["col"], 10.0))
        beam.parent = mk
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=12)
        dust = smooth(bpy.context.active_object)
        assign(dust, make_emissive_material(f"MarkDust{i}", (1.0, 0.75, 0.45), 6.0))
        dust.parent = mk
        size = max(6.0, 0.045 * L_)
        map_marks.append((d, mk, ring, beam, dust, size))
        map_objs += [d["mob"], d["mhob"]]
    circ = data[CIRC]

    ball, ball_glow = make_baseball()
    # landing flashes (dust and light where each short throw hits)
    flashes = []
    for i, d in enumerate(data):
        if d["kind"] != "land":
            continue
        lx, lz = vis(*d["samples"][-1][1:])
        fl = link(bpy.data.objects.new(f"Flash{i}", None))
        fm = make_emissive_material(f"FlashMat{i}", (1.0, 0.7, 0.35), 8.0)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=12)
        core = smooth(bpy.context.active_object)
        assign(core, fm)
        core.parent = fl
        bpy.ops.mesh.primitive_torus_add(major_radius=1.6, minor_radius=0.18, major_segments=48, minor_segments=8)
        ring = bpy.context.active_object
        assign(ring, make_emissive_material(f"DustMat{i}", (0.9, 0.75, 0.6), 2.0))
        ring.parent = fl
        ang = math.atan2(lx, lz)
        fl.location = (lx, 0, lz)
        fl.rotation_euler = (0, ang, 0)
        flashes.append((d, fl))
    # release bursts: a flash and a shock ring at the hand on each pitch, bigger for faster throws (oomph)
    bursts = []
    for i, d in enumerate(data[:5]):
        b = link(bpy.data.objects.new(f"Burst{i}", None))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=12)
        core = smooth(bpy.context.active_object)
        assign(core, make_emissive_material(f"BurstCore{i}", (1.0, 0.85, 0.55), 14.0))
        core.parent = b
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.06, major_segments=64, minor_segments=8)
        ring = bpy.context.active_object
        ring.rotation_euler = (0, math.pi / 2, 0)  # ring faces the throw direction (+x)
        assign(ring, make_emissive_material(f"BurstRing{i}", (0.7, 0.9, 1.0), 6.0))
        ring.parent = b
        b.scale = (0, 0, 0)
        bursts.append((d, b, core, ring, 1.0 + 0.35 * i))
    pl = bpy.data.lights.new("BallLight", "POINT")
    pl.energy = 6.0
    pl.shadow_soft_size = 0.05
    ball_light = link(bpy.data.objects.new("BallLight", pl))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 30000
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

    def summit_shot(az0, az1, el0, el1, d0, d1, tz=1.3, lens=32):
        def fn(t, u):
            e = smoothstep(u)
            tg = (summit_top[0], summit_top[1], summit_top[2] + tz)
            return sph(az0 + (az1 - az0) * e, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e, tg), tg, lens, "summit"
        return fn

    def peak_shot(az0, az1, el0, el1, d0, d1, lens=30):
        def fn(t, u):
            e = smoothstep(u)
            tg = (PEAKW[0], PEAKW[1], PEAKW[2] + 5.5)
            return sph(az0 + (az1 - az0) * e, el0 + (el1 - el0) * e, d0 + (d1 - d0) * e, tg), tg, lens, "peak"
        return fn

    def map_ball(i, t):
        d = data[i]
        u = min(1.0, max(0.0, (t - d["t0"]) / d["show"]))
        k = u * (len(d["mpts"]) - 1)
        j = min(len(d["mpts"]) - 2, int(k))
        w = k - j
        return tuple(a + (b - a) * w for a, b in zip(d["mpts"][j], d["mpts"][j + 1])), u

    def map_shot(i, side=0.35, lens=28):
        """Chase the ball low over the real ground, then rise to look straight down on where it landed."""
        def fn(t, u_shot):
            d = data[i]
            L_ = max(80.0, d["land"]["km"])
            pos, u = map_ball(i, t)
            a = math.atan2(pos[0] - MAPC[0], pos[2] - MAPC[2] + R_KM)
            up = (math.sin(a), 0.0, math.cos(a))
            fwd = (math.cos(a), 0.0, -math.sin(a))
            back, hgt, ahead = 0.30 * L_, 0.16 * L_, 0.30 * L_
            cam = tuple(p_ - f_ * back + u_ * hgt + s_ * side * back
                        for p_, f_, u_, s_ in zip(pos, fwd, up, (0.0, -1.0, 0.0)))
            tg = tuple(p_ + f_ * ahead for p_, f_ in zip(pos, fwd))
            land_t = d["t0"] + d["show"]
            if t > land_t:  # rise over the landing spot and look down on the whole throw
                e = smoothstep((t - land_t) / 0.9)
                q = d["mpts"][-1]
                al = math.atan2(q[0] - MAPC[0], q[2] - MAPC[2] + R_KM)
                upl = (math.sin(al), 0.0, math.cos(al))
                fwl = (math.cos(al), 0.0, -math.sin(al))
                mid = tuple(MAPC[k] + (d["mpts"][0][k] - MAPC[k]) * 0.35 + (q[k] - MAPC[k]) * 0.65 for k in range(3))
                cam2 = tuple(m_ + u2 * 0.95 * L_ - f2 * 0.25 * L_ + s2 * 0.12 * L_
                             for m_, u2, f2, s2 in zip(mid, upl, fwl, (0.0, -1.0, 0.0)))
                cam = tuple(c1 + (c2 - c1) * e for c1, c2 in zip(cam, cam2))
                tg = tuple(t1 + (t2 - t1) * e for t1, t2 in zip(tg, mid))
            return cam, tg, lens, "map"
        return fn

    WIDE = shot(-4, 4, 6, 8, 17.5, 16.8, (0.0, 0.0, -0.1))
    SHOTS = [  # hard cuts; globe paths lie in the y = 0 plane, the camera looks at it face-on from -y
        (0.0, 2.4, WIDE),                                                           # hook: in orbit
        (2.4, 3.7, peak_shot(-120, -110, 6, 8, 28.0, 24.0)),                        # Everest above the clouds
        (3.7, 4.9, summit_shot(-150, -135, 8, 5, 4.2, 3.4)),                        # the pitcher, wind-up
        (4.9, 7.0, map_shot(0)),                                                    # the first throw over the map
        (7.0, 7.7, summit_shot(-30, -40, 4, 6, 3.0, 2.8, 1.5, 28)),                 # again, faster
        (7.7, 10.3, map_shot(1, -0.35)),
        (10.3, 11.0, summit_shot(-100, -92, 15, 12, 3.4, 3.2, 1.4, 30)),            # faster
        (11.0, 13.6, map_shot(2)),
        (13.6, 14.6, summit_shot(150, 140, 6, 8, 3.6, 3.3, 1.3, 30)),               # 7.8 km/s
        (14.6, 18.6, map_shot(3, -0.3)),
        (18.6, 19.5, summit_shot(-60, -70, 2, 3, 2.4, 2.1, 1.6, 26)),               # 7.85 km/s
        (19.5, 25.0, shot(4, -4, 8, 6, 17.0, 16.5, (0.0, 0, -0.1))),                # the circle
        (25.0, 27.6, shot(8, 3, 8, 6, 12.0, 14.0, (0.8, 0, 0.8))),                  # faster: it climbs
        (27.6, 31.2, shot(-3, 3, 6, 5, 23.0, 22.0, (0.0, 0, -1.5))),                # the ellipse, Earth off-centre
        (31.2, 33.2, shot(-12, -8, 4, 3, 2.8, 2.5, (0.5, 0, top - 0.1))),           # escape launch
        (33.2, 36.0, shot(-5, 0, 8, 6, 28.0, 36.0, (2.0, 0, 0.0), (5.0, 0, -1.0))),  # gone
        (36.0, 39.6, shot(5, -2, 8, 6, 23.5, 22.5, (0.0, 0, -1.3))),               # all the paths
        (39.6, 42.0, shot(-6, 0, 6, 5, 7.5, 7.0, (1.4, 0, 2.2))),                   # the orbit, closer
        (42.0, 45.0, WIDE),                                                         # back to frame 1
    ]

    def hand_pos(pose):
        loc = {"windup": (0.4, 0.5, 1.72), "throw": (0.12, -0.65, 1.2), "stand": (0.3, -0.02, 0.86)}[pose]
        # rotate +90 degrees about z (the pitcher faces +x)
        return (summit_top[0] - loc[1], summit_top[1] + loc[0], summit_top[2] + loc[2])

    def pitch_pose(t):
        """stand / windup / throw for the pitcher, from the next or last launch."""
        pose = "stand"
        for d in data[:5]:
            if d["t0"] - 0.55 <= t < d["t0"]:
                pose = "windup"
            elif d["t0"] <= t < d["t0"] + 0.9:
                pose = "throw"
        return pose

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
        t = story_of((f - 1) / fps)
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                res = fn(t, (t - t0) / (t1 - t0))
        loc, tgt, lens = res[:3]
        where = res[3] if len(res) > 3 else "globe"
        if where == "summit":
            # camera kick on each release, stronger for faster throws
            for i, d in enumerate(data[:5]):
                k = t - d["t0"]
                if 0 <= k < 0.6:
                    amp = (0.010 + 0.006 * i) * math.exp(-k * 7.0)
                    loc = (loc[0] + amp * math.sin(k * 97.0), loc[1] + amp * math.sin(k * 71.0 + 1.0),
                           loc[2] + amp * math.sin(k * 83.0 + 2.0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, k in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(k, frame=f)

        # each set is only visible in its own shots (the planes and the big Earth would show behind the globe)
        for objs, name in ((summit_objs, "summit"), (peak_objs, "peak"), (map_objs, "map")):
            for o in objs:
                o.hide_render = where != name
                o.keyframe_insert("hide_render", frame=f)
        pos, cur, _ = ball_state(t)
        pose = pitch_pose(t)
        for k, root in pitchers.items():
            on = 1.0 if k == pose else 0.0
            root.scale = (on, on, on)
            root.keyframe_insert("scale", frame=f)
        if where == "summit":
            d = data[cur]
            if t < d["t0"]:
                pos = hand_pos("windup" if t >= d["t0"] - 0.55 else "stand")
                pos = (pos[0] + 0.03, pos[1], pos[2])
            else:
                hp = hand_pos("throw")
                pos = (hp[0] + 160.0 * (t - d["t0"]), hp[1], hp[2] + 6.0 * (t - d["t0"]))
            sc = 0.06  # a baseball is 7.4 cm across; drawn a bit bigger so it reads
            ball_glow.hide_render = t < d["t0"]
        elif where == "map":
            pos, _u = map_ball(cur, t)
            sc = math.dist(loc, pos) * 0.0045
            ball_glow.hide_render = False
        elif where == "peak":
            pos = (PEAKW[0], PEAKW[1], peak_top + 1.0)
            sc = 0.0001
            ball_glow.hide_render = True
        else:
            dcam = math.dist(loc, pos)
            sc = min(1.8, max(0.12, dcam / 9.0)) * 0.05
            ball_glow.hide_render = False
        ball_glow.keyframe_insert("hide_render", frame=f)
        ball.location = pos
        ball_light.location = pos
        ball.scale = (sc, sc, sc)
        ball.keyframe_insert("scale", frame=f)
        ball.keyframe_insert("location", frame=f)
        ball_light.keyframe_insert("location", frame=f)
        ending = t < 2.4 or t >= 39.6
        dview = math.dist(loc, tgt)
        g_rad = min(0.02, max(0.0012, 0.00045 * dview))   # thin lines that stay thin at every distance
        m_rad = 0.0011 * dview
        for i, d in enumerate(data):
            if ending:
                fac, shown, bright, hu = (1.0, i == CIRC, 4.0, (HOOK_PHASE + HOOK_RATE * (t if t < 2.4 else t - DUR)) % 1.0)
            else:
                u = (t - d["t0"]) / d["show"]
                fac = min(1.0, max(0.0, u))
                shown = u > 0
                bright = 4.0 if i == cur else 1.2
                hu = (u % 1.0 if u > 1 else u) if d["kind"] == "orbit" else fac
            head_on = shown and i == cur and (d["kind"] != "land" or fac < 1.0)
            d["cd"].bevel_factor_end = max(0.0005, fac)
            d["cd"].bevel_depth = g_rad
            d["hcd"].bevel_factor_start = max(0.0, hu - 0.06)
            d["hcd"].bevel_factor_end = max(0.0006, hu)
            d["hcd"].bevel_depth = g_rad * 2.0
            for cdx in (d["cd"], d["hcd"]):
                for k in ("bevel_factor_end", "bevel_depth", "bevel_factor_start"):
                    cdx.keyframe_insert(k, frame=f)
            d["ob"].hide_render = not shown or where == "map"
            d["hob"].hide_render = not head_on or where == "map"
            for o in (d["ob"], d["hob"]):
                o.keyframe_insert("hide_render", frame=f)
            if d["em"] is not None:
                d["em"].default_value = bright
                d["em"].keyframe_insert("default_value", frame=f)
            if "mcd" in d:
                d["mcd"].bevel_factor_end = max(0.0005, fac)
                d["mcd"].bevel_depth = m_rad
                d["mhcd"].bevel_factor_start = max(0.0, fac - 0.08)
                d["mhcd"].bevel_factor_end = max(0.0006, fac)
                d["mhcd"].bevel_depth = m_rad * 2.0
                for cdx in (d["mcd"], d["mhcd"]):
                    for k in ("bevel_factor_end", "bevel_depth", "bevel_factor_start"):
                        cdx.keyframe_insert(k, frame=f)
                d["mob"].hide_render = where != "map" or not shown
                d["mhob"].hide_render = where != "map" or not (shown and fac < 1.0)
                for o in (d["mob"], d["mhob"]):
                    o.keyframe_insert("hide_render", frame=f)
                if d["mem"] is not None:
                    d["mem"].default_value = 5.0 if i == cur else 1.5
                    d["mem"].keyframe_insert("default_value", frame=f)
        for d, mk, ring, beam, dust, size in map_marks:
            k = t - (d["t0"] + d["show"])
            on = where == "map" and k >= 0 and not ending
            mk.scale = (1, 1, 1) if on else (0, 0, 0)
            ring.scale = [size * (0.6 + 0.4 * smoothstep(k / 0.5))] * 3 if on else [0] * 3
            beam.scale = (size * 0.5, size * 0.5, size * 2.2 * smoothstep(k / 0.4)) if on else (0, 0, 0)
            ds = size * 1.6 * math.sqrt(min(1.0, k / 0.9)) * (1 - min(1.0, k / 0.9)) if on else 0.0
            dust.scale = (ds, ds, ds * 0.35)
            for o in (mk, ring, beam, dust):
                o.keyframe_insert("scale", frame=f)

        for d, b, core, ring, big in bursts:
            k = (t - d["t0"]) / 0.5
            hp = hand_pos("throw")
            b.location = (hp[0] + 0.05, hp[1], hp[2])
            if 0 <= k <= 1 and where == "summit" and not ending:
                core.scale = [0.05 * big * (1 - k) ** 1.5] * 3
                ring.scale = [0.05 + 0.5 * big * math.sqrt(k)] * 3
                b.scale = (1, 1, 1)
            else:
                b.scale = (0, 0, 0)
            for o in (b, core, ring):
                o.keyframe_insert("scale", frame=f)
            b.keyframe_insert("location", frame=f)
        for d, fl in flashes:
            land_t = d["t0"] + d["show"]
            k = (t - land_t) / 0.9
            sc = 0.0 if (k < 0 or k > 1 or ending) else 0.012 + 0.06 * math.sqrt(k)
            fl.scale = (sc, sc, sc)
            fl.keyframe_insert("scale", frame=f)

    for ob in (cam, aim, cam_data, ball, ball_light):
        set_linear(ob)
    for d in data:
        for k in ("cd", "hcd", "mcd", "mhcd"):
            if k in d:
                set_linear(d[k])

    # ---------------- overlay ----------------
    def T(x):
        return real_of(x)

    def mph(v):
        return int(round(v / MPH / 100.0) * 100)  # 17,681 -> 17,700; 25,005 -> 25,000

    MI = {i: int(round(d["land"]["km"] / 1.609344)) for i, d in enumerate(data) if d["land"]}
    top_vals, sub_vals = [], []
    for f in range(1, frames + 1):
        t = story_of((f - 1) / fps)
        _, cur, fl = ball_state(t)
        d = data[cur]
        top_vals.append(f"{mph(d['v']):,} MPH")
        if t < 2.4 or t >= 39.6:
            sub_vals.append("ONE LAP EVERY 85 MIN")
            continue
        if t >= 36.0:
            sub_vals.append("17,700 MPH = ORBIT  ·  25,000 MPH = ESCAPE")
            continue
        u = (t - d["t0"]) / d["show"]
        if u <= 0:
            sub_vals.append(f"{round(mph(d['v']) / 100)}X A 100 MPH FASTBALL")
        elif d["kind"] == "land" and u >= 1:
            sub_vals.append(f"LANDED {MI[cur]:,} MILES AWAY")
        elif d["kind"] == "escape":
            r = (math.hypot(*at(d["samples"], u)[1:]) - R_KM) / 1.609344
            sub_vals.append(f"{int(round(r / 100.0) * 100):,} MILES UP  ·  FLYING {clock(fl)}")
        elif d["kind"] == "orbit" and cur != CIRC:
            r = (math.hypot(*at(d["samples"], u % 1.0)[1:]) - R_KM) / 1.609344
            sub_vals.append(f"{int(round(r / 10.0) * 10):,} MILES UP  ·  FLYING {clock(fl)}")
        else:
            sub_vals.append(f"IN THE AIR {clock(fl)}")
    beats = [
        {"t0": T(2.5), "t1": T(3.65), "style": "badge", "text": "MOUNT EVEREST",
         "sub": "29,032 ft. Pretend there's no air", "y": 1460, "color": "#E0F2FE"},
        {"t0": T(3.8), "t1": T(4.85), "style": "kicker", "text": "PITCH IT SIDEWAYS", "y": 1500},
        {"t0": T(6.0), "t1": T(6.95), "style": "kicker", "text": f"{MI[0]} MILES. FASTER!", "y": 1500, "color": "#FDBA74"},
        {"t0": T(9.2), "t1": T(10.5), "style": "kicker", "text": f"{MI[1]} MILES", "y": 1500, "color": "#FDBA74"},
        {"t0": T(11.2), "t1": T(13.5), "style": "kicker", "text": "THE GROUND CURVES AWAY UNDER IT", "y": 1500},
        {"t0": T(17.2), "t1": T(18.55), "style": "kicker", "text": f"{MI[3]:,} MILES. SO CLOSE", "y": 1500,
         "color": "#FDE68A"},
        {"t0": T(19.5), "t1": T(21.0), "style": "kicker", "text": "177 TIMES A 100 MPH FASTBALL", "y": 1500,
         "color": "#67E8F9"},
        {"t0": T(21.2), "t1": T(24.8), "style": "badge", "text": "IT NEVER LANDS",
         "sub": "An orbit: falling, but always missing the ground", "y": 1460, "color": "#67E8F9"},
        {"t0": T(25.6), "t1": T(27.6), "style": "kicker", "text": "FASTER: IT CLIMBS AND SLOWS", "y": 1500,
         "color": "#C4B5FD"},
        {"t0": T(28.0), "t1": T(31.2), "style": "kicker", "text": "AN ELLIPSE. EARTH SITS OFF-CENTRE", "y": 1500,
         "color": "#C4B5FD"},
        {"t0": T(33.4), "t1": T(36.0), "style": "badge", "text": "ESCAPE SPEED", "sub": "25,000 mph: it never comes back",
         "y": 1460, "color": "#F9A8D4"},
        {"t0": T(36.3), "t1": T(39.5), "style": "kicker", "text": "ONE SPEED DECIDES IT ALL", "y": 1500},
        {"t0": T(39.8), "t1": T(42.8), "style": "kicker", "text": "THE SPACE STATION IS FALLING RIGHT NOW", "y": 1500,
         "color": "#67E8F9"},
    ]
    note_vals = [""] * frames
    for f in range(1, frames + 1):
        t = story_of((f - 1) / fps)
        for a0, a1, fn in SHOTS:
            if a0 <= t < a1 or (a1 == SHOTS[-1][1] and t >= a0):
                res = fn(t, 0.0)
        where = res[3] if len(res) > 3 else "globe"
        note_vals[f - 1] = ("HEIGHTS DRAWN 4X TALLER, BALL DRAWN BIGGER" if where == "map" else
                            "HEIGHTS AND BALL DRAWN BIGGER TO BE SEEN" if (where == "globe" and 4.9 <= t < 39.6) else "")
    readouts = [
        {"t0": T(2.5), "t1": T(36.0), "values": top_vals, "fmt": "{}", "y": 330, "size": 108, "color": "#FFFFFF",
         "label": "THROW SPEED"},
        {"t0": T(2.5), "t1": T(42.5), "values": sub_vals, "fmt": "{}", "y": 530, "size": 44, "color": "#67E8F9"},
        {"t0": T(4.9), "t1": T(39.6), "values": note_vals, "fmt": "{}", "y": 605, "size": 26, "color": "#CBD5E1"},
    ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [6700, 13400, 16800, 17400, 17700, 20000, 25000, *MI.values(), 85, 3080, 29032, 8849, 1687,
                    93, 177, 100, 17100],
        "summary": ("Newton's cannonball from the top of Mount Everest (no air): a pitch thrown sideways lands farther "
                    "away as it goes faster (1,161 miles at 17,400 mph); at 17,700 mph it falls around Earth forever "
                    "(an orbit, 85 minutes a lap); at 20,000 mph the orbit is an ellipse with Earth off-centre; at "
                    "25,000 mph it escapes."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.3),
        "intro": "question",
        "minimal": True,
    }
