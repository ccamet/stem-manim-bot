"""Which slide is fastest? (~45 s, hook-first loop, the brachistochrone and the tautochrone).

Three ice chutes start at the same gate and end at the same finish line, 20 m (66 ft) lower and 31.4 m along:
a straight ramp, a deep dip and a cycloid (the curve a point on a rolling wheel draws, radius 10 m). Riders slide
with no friction, so speed only depends on how far they have dropped: v = sqrt(2 g drop). Every run is integrated
here (g = 9.81 m/s^2):
    cycloid  3.17 s  (= pi * sqrt(r / g), the fastest possible path: Johann Bernoulli's 1696 problem)
    deep dip 3.43 s  (z = h - h x/L - 15 sin(pi x / L): it dips 6.4 m below the finish and climbs back)
    straight 3.76 s  (the shortest path is the slowest of the three)
All three cross the line at the same speed, sqrt(2 g 20 m) = 19.8 m/s = 44 mph.
Second race: every chute becomes the same cycloid and the riders start at three different heights (the top, a
third and two thirds of the way along). On a cycloid every start takes the same time to the bottom,
pi * sqrt(r / g) = 3.17 s, so they arrive together (the tautochrone, Christiaan Huygens 1659).
The video ends where it starts (riders at the gate, wide shot), so replays loop.
"""
import math
import random

import bpy

from studio_rig import (add_box, add_cylinder_between, add_sphere, assign, link, make_emissive_material,
                        set_linear, setup_studio, smooth)

G = 9.81
RC = 10.0                 # cycloid radius, m
H = 2 * RC                # drop, m
L = math.pi * RC          # 31.42 m along
DIP = 15.0
GROUND = -9.0
RUNOUT = 16.0             # flat run-out after the line, m
STOP = 12.0               # braking distance on the run-out, m
DUR = 45.0
LANES = [  # name, label, y, colour
    ("straight", "STRAIGHT", -2.7, (1.0, 0.22, 0.18)),
    ("dip", "DEEP DIP", 0.0, (0.22, 0.55, 1.0)),
    ("cycloid", "CYCLOID", 2.7, (1.0, 0.78, 0.12)),
]
STARTS2 = [0.0, math.pi / 3, 2 * math.pi / 3]   # race 2 start angles on the cycloid (top, 1/3, 2/3 along)
NSEC = 220                # cross sections along each chute

META = {
    "id": "slide_race",
    "style": "deep_space",
    "mood": "race",
    "equation": "",
    "default_title": "Which Slide Is Fastest?",
    "default_hook": "RACE",
    "default_payoff": "The curved one wins, and it's the only perfect tie in physics",
    "default_caption": ("Three ice slides, same start, same finish, 66 ft lower. The straight one is shortest, but it "
                        "loses: the cycloid wins in 3.17 seconds because it drops steeply first and builds speed "
                        "early. Then the weird part: start three riders anywhere on a cycloid and they all reach the "
                        "bottom at the same moment. #physics #science #math #satisfying"),
    "facts": [
        "Three frictionless ice slides start at the same gate and finish at the same line, 20 m (66 ft) lower.",
        "The cycloid slide wins in 3.17 seconds, the deep dip takes 3.43 seconds and the straight slide 3.76 seconds.",
        "The straight slide is the shortest path but the slowest of the three.",
        "The cycloid is the curve a point on a rolling wheel traces; it is the fastest possible slide between two "
        "points (the brachistochrone).",
        "Johann Bernoulli asked for the fastest slide in 1696.",
        "With no friction all three riders cross the line at the same speed, 44 mph, because they dropped the same "
        "66 ft.",
        "The deep dip goes 21 ft below the finish and wastes time climbing back up.",
        "On a cycloid, riders starting from any height reach the bottom at the same moment, 3.17 seconds "
        "(the tautochrone, found by Christiaan Huygens in 1659).",
    ],
    "variants": {"snow": ["day"]},
    "loop": True,
}


# ---------------------------------------------------------------- paths (x along, z up, metres)
def path_xy(kind, u):
    """Point on a chute at parameter u in [0, 1] (start to finish line)."""
    if kind == "cycloid":
        th = u * math.pi
        return RC * (th - math.sin(th)), H - RC * (1 - math.cos(th))
    x = u * L
    if kind == "straight":
        return x, H - H * x / L
    return x, H - H * x / L - DIP * math.sin(math.pi * x / L)


def run_table(kind, u0=0.0, n=6000):
    """Integrate a frictionless run from rest at u0: lists of (t, x, z, slope angle) up to the line."""
    z0 = path_xy(kind, u0)[1]
    # sample densely, finer near the start where speed is ~0
    us = [u0 + (1 - u0) * (i / n) ** 2 for i in range(n + 1)]
    pts = [path_xy(kind, u) for u in us]
    t = 0.0
    out = [(0.0, pts[0][0], pts[0][1])]
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        ds = math.hypot(x2 - x1, z2 - z1)
        zm = 0.5 * (z1 + z2)
        v = math.sqrt(max(2 * G * (z0 - zm), 1e-12))
        t += ds / v
        out.append((t, x2, z2))
    return out


def run_time(kind, u0=0.0):
    return run_table(kind, u0)[-1][0]


class Run:
    """Position and pitch of a rider at time tau (s) after release, run-out braking included."""

    def __init__(self, kind, u0=0.0):
        self.tab = run_table(kind, u0)
        self.T = self.tab[-1][0]
        self.z0 = path_xy(kind, u0)[1]
        self.vend = math.sqrt(2 * G * self.z0)

    def at(self, tau):
        tab = self.tab
        if tau <= 0:
            a, b = tab[0], tab[1]
        elif tau < self.T:
            lo, hi = 0, len(tab) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if tab[mid][0] <= tau:
                    lo = mid
                else:
                    hi = mid
            a, b = tab[lo], tab[hi]
            k = (tau - a[0]) / max(1e-9, b[0] - a[0])
            x = a[1] + (b[1] - a[1]) * k
            z = a[2] + (b[2] - a[2]) * k
            return x, z, math.atan2(b[2] - a[2], b[1] - a[1]), math.sqrt(max(0.0, 2 * G * (self.z0 - z)))
        else:
            # run-out: flat, braking evenly to a stop over STOP metres
            dt = tau - self.T
            dec = self.vend ** 2 / (2 * STOP)
            tstop = self.vend / dec
            dt = min(dt, tstop)
            d = self.vend * dt - 0.5 * dec * dt * dt
            return L + d, 0.0, 0.0, self.vend - dec * dt
        x, z = a[1], a[2]
        return x, z, math.atan2(b[2] - a[2], b[1] - a[1]), 0.0


# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.5, metal=0.0, coat=0.0, emit=None, strength=0.0):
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
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = strength
    return m


def snow_material(name="Snow", scale=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    b = n.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.86, 0.9, 0.97, 1)
    b.inputs["Roughness"].default_value = 0.55
    try:
        b.inputs["Subsurface Weight"].default_value = 0.15
        b.inputs["Subsurface Radius"].default_value = (0.4, 0.5, 0.7)
    except KeyError:
        pass
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    lk.new(nz.outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def sky_world(scene):
    w = scene.world
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(1.5)
        sky.sun_rotation = math.radians(200.0)
        sky.altitude = 1800.0
        sky.air_density = 1.0
        sky.dust_density = 0.6
    except (AttributeError, TypeError):
        pass
    bg.inputs["Strength"].default_value = 0.9
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 0.35
    sun.angle = math.radians(1.2)
    sun.color = (1.0, 0.6, 0.35)
    so = link(bpy.data.objects.new("Sun", sun))
    # light from the sky's sun direction (elevation 24 deg, from behind-left of the side camera)
    so.rotation_euler = (math.radians(90 - 6), 0, math.radians(200.0 + 90))


# ---------------------------------------------------------------- objects
def chute_mesh(name, kind, ycen, color):
    """An ice chute (U trough) along a path, with a shape key that turns it into the cycloid."""
    import bmesh
    prof = []
    for i in range(13):  # U from one rim to the other
        a = -math.pi / 2 + math.pi * i / 12
        prof.append((0.78 * math.sin(a), 0.55 * (1 - math.cos(a))))
    prof = [(-1.0, 0.62)] + prof + [(1.0, 0.62)]  # flat lips

    def sections(kind_):
        secs = []
        us = [i / NSEC for i in range(NSEC + 1)]
        for u in us:
            secs.append(path_xy(kind_, u))
        # run-out
        for k in range(1, 9):
            secs.append((L + RUNOUT * k / 8, 0.0))
        return secs

    def verts(secs):
        out = []
        for i, (x, z) in enumerate(secs):
            j0, j1 = max(0, i - 1), min(len(secs) - 1, i + 1)
            dx, dz = secs[j1][0] - secs[j0][0], secs[j1][1] - secs[j0][1]
            ln = math.hypot(dx, dz) or 1.0
            nx, nz = -dz / ln, dx / ln  # up-normal in the x-z plane
            for py, pn in prof:
                out.append((x + nx * (pn - 0.05), ycen + py, z + nz * (pn - 0.05)))
        return out

    base = verts(sections(kind))
    cyc = verts(sections("cycloid"))
    me = bpy.data.meshes.new(name)
    npf = len(prof)
    nsec = len(base) // npf
    faces = []
    mats = []
    for i in range(nsec - 1):
        for j in range(npf - 1):
            a = i * npf + j
            faces.append((a, a + 1, a + npf + 1, a + npf))
            mats.append(1 if j in (0, npf - 2) else 0)
    me.from_pydata(base, [], faces)
    me.update()
    o = link(bpy.data.objects.new(name, me))
    for p, mi in zip(me.polygons, mats):
        p.material_index = mi
        p.use_smooth = True
    me.materials.append(mat("Ice", (0.78, 0.9, 1.0), rough=0.07, coat=1.0))
    me.materials.append(make_emissive_material(f"Rim_{name}", color, 9.0))
    sol = o.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.12
    sol.offset = -1
    o.shape_key_add(name="Basis")
    sk = o.shape_key_add(name="Cycloid")
    for v, co in zip(sk.data, cyc):
        v.co = co
    return o, sk


def make_rider(name, jacket):
    """A rider sitting on a plastic sled, facing +x, sled bottom at the root."""
    root = link(bpy.data.objects.new(name, None))
    sled_m = mat(f"Sled_{name}", tuple(0.85 * c for c in jacket), rough=0.3, coat=0.6)
    jm = mat(f"Jacket_{name}", jacket, rough=0.6)
    pants = mat("Pants", (0.05, 0.06, 0.09), 0.7)
    boots = mat("Boots", (0.12, 0.08, 0.05), 0.6)
    helm = mat("Helmet", (0.95, 0.95, 0.97), 0.25, coat=0.8)
    gog = mat("Goggles", (0.9, 0.55, 0.1), 0.05, metal=0.8)
    skin = mat("Skin", (0.62, 0.42, 0.3), 0.5)
    parts = [add_box("Sled", (0.0, 0, 0.06), (1.35, 0.62, 0.08), sled_m, 0.03),
             add_box("SledNose", (0.72, 0, 0.16), (0.14, 0.62, 0.26), sled_m, 0.05),
             add_box("SledRailL", (0.0, 0.32, 0.13), (1.3, 0.04, 0.1), sled_m, 0.015),
             add_box("SledRailR", (0.0, -0.32, 0.13), (1.3, 0.04, 0.1), sled_m, 0.015)]
    parts[1].rotation_euler = (0, math.radians(-25), 0)
    for sy in (-1, 1):
        hip, knee, foot = (-0.15, 0.12 * sy, 0.28), (0.25, 0.14 * sy, 0.5), (0.58, 0.13 * sy, 0.24)
        parts += [add_cylinder_between("Thigh", hip, knee, 0.085, pants),
                  add_cylinder_between("Shin", knee, foot, 0.07, pants),
                  add_sphere("Knee", knee, 0.08, pants, 16, 8),
                  add_box("Boot", (foot[0] + 0.05, foot[1], foot[2] - 0.02), (0.24, 0.11, 0.13), boots, 0.03)]
        sh, hand = (-0.2, 0.22 * sy, 0.86), (0.3, 0.3 * sy, 0.3)
        el = (0.02, 0.3 * sy, 0.55)
        parts += [add_cylinder_between("UpperArm", sh, el, 0.065, jm),
                  add_cylinder_between("Forearm", el, hand, 0.058, jm),
                  add_sphere("Mitt", hand, 0.07, boots, 16, 8)]
    torso = add_box("Torso", (-0.22, 0, 0.62), (0.3, 0.44, 0.58), jm, 0.1)
    torso.rotation_euler = (0, math.radians(-12), 0)
    parts += [torso,
              add_cylinder_between("Neck", (-0.24, 0, 0.92), (-0.24, 0, 1.0), 0.055, skin),
              add_sphere("Head", (-0.23, 0, 1.08), 0.13, skin, 24, 12),
              add_sphere("HelmetShell", (-0.25, 0, 1.12), 0.15, helm, 24, 12)]
    g = add_box("Goggles", (-0.11, 0, 1.08), (0.06, 0.22, 0.07), gog, 0.02)
    parts.append(g)
    lamp = add_sphere("Headlamp", (-0.1, 0, 1.17), 0.035, make_emissive_material("Lamp", (1.0, 0.95, 0.8), 30.0), 12, 6)
    parts.append(lamp)
    pl = bpy.data.lights.new(f"Glow_{name}", "POINT")
    pl.energy = 60.0
    pl.color = tuple(0.5 + 0.5 * c for c in jacket)
    pl.shadow_soft_size = 0.3
    plo = link(bpy.data.objects.new(f"Glow_{name}", pl))
    plo.location = (0.4, 0, 1.6)
    parts.append(plo)
    sc = add_box("Scarf", (-0.22, 0, 0.92), (0.2, 0.3, 0.07), mat("Scarf", (0.95, 0.95, 0.95), 0.8), 0.03)
    parts.append(sc)
    for o in parts:
        o.parent = root
    return root


def make_tree(name, loc, h, rng):
    """A snowy fir: a trunk and stacked, slightly ragged tiers of needles with snow on top."""
    needle = mat("Needles", (0.04, 0.16, 0.08), 0.85)
    snow = mat("TreeSnow", (0.9, 0.93, 0.98), 0.6)
    bark = mat("Bark", (0.2, 0.12, 0.07), 0.9)
    root = link(bpy.data.objects.new(name, None))
    root.location = loc
    parts = [add_cylinder_between("Trunk", (0, 0, 0), (0, 0, h * 0.3), h * 0.035, bark, 8)]
    tiers = 5
    for k in range(tiers):
        z0 = h * (0.18 + 0.15 * k)
        r = h * (0.32 - 0.055 * k)
        bpy.ops.mesh.primitive_cone_add(vertices=11, radius1=r, radius2=r * 0.12, depth=h * 0.32,
                                        location=(0, 0, z0 + h * 0.16))
        c = bpy.context.active_object
        for v in c.data.vertices:
            if v.co.z < 0:
                f = 1.0 + 0.18 * (rng.random() - 0.5)
                v.co.x *= f
                v.co.y *= f
                v.co.z -= 0.05 * h * rng.random()
        assign(c, needle)
        parts.append(c)
        bpy.ops.mesh.primitive_cone_add(vertices=11, radius1=r * 0.72, radius2=r * 0.08, depth=h * 0.13,
                                        location=(0, 0, z0 + h * 0.255))
        s = bpy.context.active_object
        assign(s, snow)
        parts.append(s)
    for o in parts:
        o.parent = root
        o.rotation_euler[2] = rng.random() * 6.28
    return root


def make_person(name, loc, jacket, rng, face=0.0):
    """A standing spectator in winter clothes (feet at loc)."""
    jm = mat(f"Coat_{name}", jacket, 0.65)
    pants = mat("Pants", (0.05, 0.06, 0.09), 0.7)
    hat = mat(f"Hat_{name}", (rng.random() * 0.9, rng.random() * 0.5, rng.random() * 0.9), 0.8)
    skin = mat("Skin", (0.62, 0.42, 0.3), 0.5)
    root = link(bpy.data.objects.new(name, None))
    parts = []
    for sx in (-1, 1):
        parts += [add_cylinder_between("Leg", (0.1 * sx, 0, 0.9), (0.11 * sx, 0, 0.08), 0.075, pants, 10),
                  add_box("Boot", (0.11 * sx, -0.04, 0.05), (0.12, 0.26, 0.1), mat("Boots", (0.12, 0.08, 0.05), 0.6))]
        up = rng.random() < 0.35
        hand = (0.42 * sx, -0.1, 1.85) if (up and sx > 0) else (0.3 * sx, -0.05, 0.9)
        parts += [add_cylinder_between("Arm", (0.25 * sx, 0, 1.42), hand, 0.065, jm, 10)]
    parts += [add_box("Coat", (0, 0, 1.18), (0.46, 0.3, 0.66), jm, 0.1),
              add_sphere("Head", (0, 0, 1.66), 0.13, skin, 16, 8),
              add_sphere("Beanie", (0, 0, 1.72), 0.135, hat, 16, 8),
              add_sphere("Pom", (0, 0, 1.87), 0.05, mat("Pom", (0.95, 0.95, 0.95), 0.9), 12, 6)]
    for o in parts:
        o.parent = root
    root.location = loc
    root.rotation_euler[2] = face
    return root


def ground_height(x, y):
    from mathutils import Vector, noise
    plateau = 8.3 * smooth01((x - (L + 1.5)) / 5.0) * smooth01((14.0 - abs(y)) / 6.0)  # finish area
    return (GROUND + plateau + 0.9 * noise.noise(Vector((x / 18.0, y / 18.0, 0.2)))
            + 0.25 * noise.noise(Vector((x / 4, y / 4, 1))))


def mountain_height(x, y):
    from mathutils import Vector, noise
    r = math.hypot(x, y)
    ridge = noise.ridged_multi_fractal(Vector((x / 260.0, y / 260.0, 0.5)), 1.0, 2.1, 6, 1.0, 2.0)
    rise = max(0.0, (r - 650.0) / 600.0)
    return GROUND - 4 + 360.0 * min(1.0, rise) ** 1.4 * (0.35 + 0.65 * ridge)


def terrain(name, loc, size, res, fn, material):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=res, y_subdivisions=res, size=size, location=loc)
    o = bpy.context.active_object
    o.name = name
    for v in o.data.vertices:
        v.co.z = fn(v.co.x + loc[0], v.co.y + loc[1]) - loc[2]
    o.data.update()
    smooth(o)
    o.data.materials.append(material)
    return o


def rock_snow_material():
    """Snowy peaks with dark rock on the steep faces."""
    m = bpy.data.materials.new("Peaks")
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    b = n.get("Principled BSDF")
    geo, sep = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeSeparateXYZ")
    lk.new(geo.outputs["Normal"], sep.inputs[0])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.02
    nz.inputs["Detail"].default_value = 12
    add = n.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.3
    lk.new(nz.outputs["Fac"], add.inputs[0])
    lk.new(sep.outputs["Z"], add.inputs[2])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.78
    mr.inputs["From Max"].default_value = 0.86
    lk.new(add.outputs[0], mr.inputs["Value"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    lk.new(mr.outputs[0], mix.inputs["Factor"])
    mix.inputs[6].default_value = (0.12, 0.11, 0.11, 1)
    mix.inputs[7].default_value = (0.88, 0.92, 0.98, 1)
    lk.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    return m


def wood():
    return mat("Wood", (0.36, 0.22, 0.12), 0.75)


def build_course(rng):
    """Ground, far mountains, trees, the start tower, the finish line and the crowd."""
    terrain("Ground", (20, 10, 0), 220.0, 160, ground_height, snow_material())
    terrain("Mountains", (0, 0, 0), 2400.0, 240, mountain_height, rock_snow_material())
    # start tower: a deck across the three lanes at the top, on posts
    w = wood()
    add_box("StartDeck", (-2.3, 0, H + 0.05), (3.0, 11.0, 0.3), w, 0.03)
    for px in (-3.6, -1.0):
        for py in (-5.2, -1.7, 1.7, 5.2):
            add_cylinder_between("TowerPost", (px, py, GROUND), (px, py, H - 0.1), 0.16, w, 10)
    for py in (-5.4, 5.4):
        add_box("Rail", (-2.3, py, H + 0.9), (3.0, 0.08, 0.08), w)
    for k in range(4):  # cross braces
        z = GROUND + 2 + k * 6.5
        add_cylinder_between("Brace", (-3.0, -5.2, z), (-0.3, -5.2, z + 4.5), 0.06, w, 6)
    flag_cols = [(1.0, 0.22, 0.18), (0.22, 0.55, 1.0), (1.0, 0.78, 0.12)]
    for (_, _, y, col), fc in zip(LANES, flag_cols):
        add_cylinder_between("FlagPole", (-2.8, y + 1.0, H + 0.6), (-2.8, y + 1.0, H + 3.2), 0.03, w, 6)
        fl = add_box("Flag", (-2.45, y + 1.0, H + 2.9), (0.7, 0.03, 0.45), mat(f"Flag{y}", fc, 0.7))
        fl.rotation_euler[2] = 0.1
    # finish line: a deck with a banner arch over the run-out
    fx = L + 0.6
    add_box("FinishLine", (fx, 0, 0.66), (0.25, 11.0, 0.02), make_emissive_material("Line", (1, 1, 1), 2.0))
    for py in (-5.6, 5.6):
        add_cylinder_between("ArchPost", (fx, py, GROUND), (fx, py, 5.0), 0.18, mat("ArchRed", (0.8, 0.08, 0.06), 0.5))
    add_box("Banner", (fx, 0, 4.6), (0.15, 11.6, 1.1), mat("Banner", (0.8, 0.08, 0.06), 0.5), 0.03)
    bpy.ops.object.text_add(location=(fx - 0.09, 0, 4.25), rotation=(math.pi / 2, 0, -math.pi / 2))
    txt = bpy.context.active_object
    txt.data.body = "FINISH"
    txt.data.align_x = "CENTER"
    txt.data.size = 0.85
    txt.data.extrude = 0.02
    assign(txt, mat("BannerText", (1, 1, 1), 0.4))
    # run-out deck and stands
    add_box("RunoutDeck", (L + RUNOUT / 2, 0, -0.35), (RUNOUT + 2, 11.0, 0.5), w, 0.03)
    for px in range(int(L), int(L + RUNOUT) + 1, 4):
        for py in (-5.2, 5.2):
            add_cylinder_between("DeckPost", (px, py, GROUND), (px, py, -0.4), 0.14, w, 8)
    cols = [(0.9, 0.2, 0.2), (0.1, 0.5, 0.9), (0.95, 0.7, 0.1), (0.2, 0.7, 0.35), (0.6, 0.3, 0.8), (0.95, 0.45, 0.1)]
    k = 0
    for px in (L + 3, L + 6.5, L + 10, L + 13.5):
        for py in (-6.6, 6.6):
            jx = rng.uniform(-0.6, 0.6)
            make_person(f"Fan{k}", (px + jx, py + rng.uniform(-0.3, 0.3), ground_height(px + jx, py)),
                        cols[k % len(cols)], rng, face=(0.0 if py < 0 else math.pi))
            k += 1
    # people on the start deck (judges) and a few skiers below
    make_person("Judge", (-2.8, -4.6, H + 0.2), (0.1, 0.1, 0.12), rng, face=math.pi / 2)
    for i, (px, py) in enumerate([(10, -14), (16, -12), (24, 14), (6, 13)]):
        make_person(f"Walker{i}", (px, py, ground_height(px, py)), cols[(i + 2) % 6], rng, face=rng.uniform(0, 6))
    # floodlights: tall poles with warm lamps along the far side of the course (a night run)
    lampm = make_emissive_material("Flood", (1.0, 0.85, 0.6), 25.0)
    steel = mat("Steel", (0.5, 0.52, 0.55), 0.4, metal=0.8)
    for px in (-4, 8, 20, 32, 44):
        py = 8.5
        top = H + 6 if px < 14 else 12
        add_cylinder_between("FloodPole", (px, py, ground_height(px, py)), (px, py, top), 0.14, steel, 10)
        add_box("FloodHead", (px, py - 0.3, top + 0.2), (1.0, 0.25, 0.5), lampm)
        sl = bpy.data.lights.new(f"Flood{px}", "SPOT")
        sl.energy = 9000.0
        sl.spot_size = math.radians(95)
        sl.spot_blend = 0.6
        sl.color = (1.0, 0.86, 0.66)
        so = link(bpy.data.objects.new(f"Flood{px}", sl))
        so.location = (px, py - 0.5, top)
        so.rotation_euler = (math.radians(42), 0, 0)
    # trees
    for i in range(70):
        while True:
            x, y = rng.uniform(-40, 80), rng.uniform(-60, 70)
            if not (-8 < x < L + RUNOUT + 4 and -9 < y < 9) and not (y < -9 and -20 < x < 70):
                break
        make_tree(f"Tree{i}", (x, y, ground_height(x, y) - 0.2), rng.uniform(6, 14), rng)


def build(params=None):
    p = params or {}
    fps = int(p.get("fps", 24))
    scene = setup_studio("deep_space", fps=fps, duration_sec=DUR, motion_blur=False, bloom=0.6, exposure=0.0)
    sky_world(scene)
    frames = scene.frame_end
    rng = random.Random(7)
    build_course(rng)

    chutes, keys = [], []
    for kind, label, y, col in LANES:
        o, sk = chute_mesh(f"Chute_{kind}", kind, y, col)
        chutes.append(o)
        keys.append(sk)
    # stilts under each chute, keyed to follow the morph
    posts = []
    for (kind, label, y, col) in LANES:
        for i in range(1, 7):
            u = i / 7
            b = path_xy(kind, u)
            c = path_xy("cycloid", u)
            pst = add_cylinder_between(f"Stilt_{kind}_{i}", (0, 0, 0), (0, 0, 1), 0.09, wood(), 8)
            pst.rotation_mode = "XYZ"
            pst.rotation_euler = (0, 0, 0)
            for v in pst.data.vertices:  # origin at the foot, so scaling z sets the height
                v.co.z += 0.5
            posts.append((pst, y, b, c))

    riders = []
    for kind, label, y, col in LANES:
        r = make_rider(f"Rider_{kind}", col)
        riders.append(r)
    # snow spray puffs behind each sled
    spray_m = mat("Spray", (0.95, 0.97, 1.0), 0.9)
    sprays = []
    for i in range(3):
        ps = []
        for k in range(7):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
            s = bpy.context.active_object
            s.name = f"Spray{i}_{k}"
            assign(s, spray_m)
            ps.append(s)
        sprays.append(ps)
    # glowing trails drawn behind each rider in the first race
    trails = []
    for (kind, label, y, col) in LANES:
        cu = bpy.data.curves.new(f"Trail_{kind}", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        pts = [path_xy(kind, i / 300) for i in range(301)]
        sp.points.add(len(pts) - 1)
        for pt, (x, z) in zip(sp.points, pts):
            pt.co = (x, y, z + 0.14, 1)
        cu.bevel_depth = 0.07
        cu.bevel_resolution = 3
        ob = link(bpy.data.objects.new(f"Trail_{kind}", cu))
        ob.data.materials.append(make_emissive_material(f"TrailM_{kind}", col, 14.0))
        trails.append(ob)

    runs1 = [Run(kind) for kind, *_ in LANES]
    runs2 = [Run("cycloid", u0 / math.pi) for u0 in STARTS2]
    times1 = [r.T for r in runs1]

    # ---------------- timeline (seconds) ----------------
    R1, R1_END = 9.0, 14.8            # race 1 (real time)
    RP0, RP1, RP_RATE = 14.8, 22.4, 0.5   # replay at half speed
    MORPH0, MORPH1 = 28.0, 29.4
    R2 = 31.0
    SM0, SM1, SM_FROM, SM_RATE = 34.2, 37.0, 2.6, 0.25  # race-2 slow-mo through the arrival
    BACK0, BACK1 = 41.0, 42.4

    def phase(t):
        """('r1', tau) | ('r2', tau) | ('hide', 0)"""
        if t < R1:
            return "r1", 0.0
        if t < R1_END:
            return "r1", t - R1
        if t < RP1:
            return "r1", (t - RP0) * RP_RATE
        if t < MORPH0:
            return "r1", 99.0
        if t < MORPH1:
            return "hide", 0.0
        if t < R2:
            return "r2", 0.0
        if t < SM0:
            return "r2", t - R2
        if t < SM1:
            return "r2", SM_FROM + (t - SM0) * SM_RATE
        if t < BACK0:
            return "r2", 99.0
        if t < BACK1:
            return "hide", 0.0
        return "r1", 0.0

    def morph(t):
        if t < MORPH0 or t >= BACK1:
            return 0.0
        if t < MORPH1:
            return smooth01((t - MORPH0) / (MORPH1 - MORPH0))
        if t < BACK0:
            return 1.0
        return 1.0 - smooth01((t - BACK0) / (BACK1 - BACK0))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.05
    cam_data.clip_end = 6000
    cam = link(bpy.data.objects.new("Cam", cam_data))
    scene.camera = cam
    aim = link(bpy.data.objects.new("Aim", None))
    tc = cam.constraints.new("TRACK_TO")
    tc.target = aim
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"

    def lerp3(a, b, k):
        return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))

    def still(loc0, loc1, tgt0, tgt1, lens0, lens1):
        return lambda t, u: (lerp3(loc0, loc1, u), lerp3(tgt0, tgt1, u), lens0 + (lens1 - lens0) * u)

    WIDE = still((18, -70, 8), (18, -69, 8), (18, 0, 7.5), (18, 0, 7.5), 20, 20)
    SIDE = still((18, -68, 7), (18, -62, 7), (18, 0, 7), (18, 0, 7), 20, 21)

    def follow(t, u):
        ph, tau = phase(t)
        xs = [r.at(tau)[0] for r in runs1]
        zs = [r.at(tau)[1] for r in runs1]
        x = max(xs)
        zc = 0.5 * (max(zs) + min(zs))
        x = min(x, L + 6)
        return (x - 4, -16, zc + 3), (x + 0.5, 0, zc), 18

    def follow2(t, u):
        ph, tau = phase(t)
        xs = [r.at(tau)[0] for r in runs2]
        zs = [r.at(tau)[1] for r in runs2]
        xc = 0.5 * (max(xs) + min(xs))
        zc = 0.5 * (max(zs) + min(zs))
        return (xc - 3, -19, zc + 4), (xc + 0.5, 0, zc), 18

    SHOTS = [
        (0.0, 2.4, WIDE),
        (2.4, 4.6, still((5.5, -9.0, H + 3.2), (5.0, -8.2, H + 2.8), (0.2, 0.5, H + 0.4), (0.2, 0.5, H + 0.4), 24, 27)),
        (4.6, 7.2, still((L + 9, -7, 1.6), (L + 7, -6, 2.4), (6, 0, 13), (6, 0, 12), 24, 27)),
        (7.2, 9.0, still((10.5, 0.0, H + 2.2), (9.5, 0.0, H + 2.0), (0.0, 0.0, H + 0.6), (0.0, 0.0, H + 0.6), 16, 17)),
        (9.0, 12.9, follow),
        (12.9, 14.8, still((L + 22, -2.5, 3.2), (L + 21, -2.0, 3.0), (L + 10, 0, 0.9), (L + 10, 0, 0.9), 18, 19)),
        (14.8, 18.6, SIDE),
        (18.6, 22.4, follow),
        (22.4, 25.4, still((L / 2 - 4, -7.5, -5.0), (L / 2 - 1, -7.0, -4.6), (L / 2 + 3, 0, -4.0), (L / 2 + 4, 0, -3.5), 22, 22)),
        (25.4, 28.0, still((L + 21, 3.0, 2.8), (L + 20, 2.5, 2.6), (L + 6, 0, 1.0), (L + 6, 0, 1.0), 18, 19)),
        (28.0, 29.4, still((L / 2 + 1, -58, 9), (L / 2 + 1, -57, 9), (L / 2 + 2, 0, 6), (L / 2 + 2, 0, 6), 24, 24)),
        (29.4, 31.0, still((9, -16, 15), (9.5, -15, 14.5), (11, 0, 10), (11, 0, 10), 24, 25)),
        (31.0, 34.2, follow2),
        (34.2, 37.0, still((L + 13, 0.0, 2.5), (L + 12, 0.0, 2.4), (L - 6, 0, 1.7), (L - 5, 0, 1.5), 15, 16)),
        (37.0, 41.0, SIDE),
        (41.0, 42.4, still((L / 2 + 1, -54, 9), (L / 2 + 2, -58, 12), (L / 2 + 2, 0, 6), (L / 2 + 2, 0, 6.5), 25, 24)),
        (42.4, 45.0, WIDE),
    ]

    lane_y = [y for _, _, y, _ in LANES]
    for f in range(1, frames + 1):
        t = (f - 1) / fps
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, k in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(k, frame=f)

        m = morph(t)
        for sk in keys:
            sk.value = m
            sk.keyframe_insert("value", frame=f)
        for pst, y, b, c in posts:
            x = b[0] + (c[0] - b[0]) * m
            z = b[1] + (c[1] - b[1]) * m
            pst.location = (x, y, GROUND)
            pst.scale = (1, 1, max(0.05, z - 0.1 - GROUND))
            pst.keyframe_insert("location", frame=f)
            pst.keyframe_insert("scale", frame=f)

        ph, tau = phase(t)
        for i, r in enumerate(riders):
            if ph == "hide":
                r.scale = (0, 0, 0)
                x, z, ang, v = 0, H, 0, 0
            else:
                run = runs1[i] if ph == "r1" else runs2[i]
                x, z, ang, v = run.at(tau)
                r.scale = (1, 1, 1)
            # sit in the trough: offset along the up-normal
            nx, nz = -math.sin(ang), math.cos(ang)
            r.location = (x + nx * 0.02, lane_y[i], z + nz * 0.02)
            r.rotation_euler = (0, -ang, 0)
            for k in ("location", "rotation_euler", "scale"):
                r.keyframe_insert(k, frame=f)
            # spray grows with speed
            sp = min(1.0, v / 20.0) if ph != "hide" else 0.0
            for k, s in enumerate(sprays[i]):
                rr = random.Random(f * 31 + k * 7 + i)
                back = 0.7 + 0.5 * rr.random() + 0.3 * k / 7
                s.location = (x - math.cos(ang) * back + nx * 0.25, lane_y[i] + (rr.random() - 0.5) * 0.7,
                              z - math.sin(ang) * back + nz * (0.25 + 0.3 * rr.random()))
                sc = sp * (0.12 + 0.12 * rr.random())
                s.scale = (sc, sc, sc)
                s.keyframe_insert("location", frame=f)
                s.keyframe_insert("scale", frame=f)

        for i, tr in enumerate(trails):
            if ph == "r1" and t < MORPH0:
                prog = min(1.0, tau / times1[i])
                tr.data.bevel_factor_end = max(0.0005, prog)
                tr.hide_render = tau <= 0.0
            else:
                tr.data.bevel_factor_end = 0.0005
                tr.hide_render = True
            tr.data.keyframe_insert("bevel_factor_end", frame=f)
            tr.keyframe_insert("hide_render", frame=f)

    for ob in (cam, aim, cam_data):
        set_linear(ob)
    for o in riders + [s for ps in sprays for s in ps] + [p[0] for p in posts]:
        set_linear(o)
    for o in chutes:
        set_linear(o.data.shape_keys)
    for o in trails:
        set_linear(o.data)

    # ---------------- overlay ----------------
    t2 = runs2[0].T
    clock, l1, l2, l3 = [""] * frames, [""] * frames, [""] * frames, [""] * frames
    order = [2, 1, 0]  # show cycloid, dip, straight
    for f in range(1, frames + 1):
        t = (f - 1) / fps
        ph, tau = phase(t)
        if 7.2 <= t < R1:
            clock[f - 1] = "3" if t < 7.8 else ("2" if t < 8.4 else "1")
        elif ph == "r1" and R1 <= t < RP1:
            clock[f - 1] = f"{min(tau, max(times1)):.2f} s"
            lines = []
            for i in order:
                name = LANES[i][1]
                lines.append(f"{name}  {times1[i]:.2f} s" if tau >= times1[i] else name)
            l1[f - 1], l2[f - 1], l3[f - 1] = lines
        elif ph == "r2" and R2 <= t < SM1 + 1.5:
            clock[f - 1] = f"{min(tau, t2):.2f} s"
            names = ["TOP START", "THIRD WAY DOWN", "TWO THIRDS DOWN"]
            lines = [f"{n}  {t2:.2f} s" if tau >= t2 else n for n in names]
            l1[f - 1], l2[f - 1], l3[f - 1] = lines
        elif ph == "r2" and MORPH1 <= t < R2:
            l1[f - 1], l2[f - 1], l3[f - 1] = "TOP START", "THIRD WAY DOWN", "TWO THIRDS DOWN"
    readouts = [
        {"t0": 7.2, "t1": RP1, "values": clock, "fmt": "{}", "y": 330, "size": 104, "color": "#FFFFFF",
         "label": "TIME"},
        {"t0": R2 - 0.2, "t1": SM1 + 1.5, "values": clock, "fmt": "{}", "y": 330, "size": 104, "color": "#FFFFFF",
         "label": "TIME"},
        {"t0": R1 - 0.2, "t1": RP1, "values": l1, "fmt": "{}", "y": 505, "size": 40, "color": "#FCD34D"},
        {"t0": R1 - 0.2, "t1": RP1, "values": l2, "fmt": "{}", "y": 560, "size": 40, "color": "#93C5FD"},
        {"t0": R1 - 0.2, "t1": RP1, "values": l3, "fmt": "{}", "y": 615, "size": 40, "color": "#FCA5A5"},
        {"t0": MORPH1, "t1": SM1 + 1.5, "values": l1, "fmt": "{}", "y": 505, "size": 40, "color": "#FCD34D"},
        {"t0": MORPH1, "t1": SM1 + 1.5, "values": l2, "fmt": "{}", "y": 560, "size": 40, "color": "#FCD34D"},
        {"t0": MORPH1, "t1": SM1 + 1.5, "values": l3, "fmt": "{}", "y": 615, "size": 40, "color": "#FCD34D"},
    ]
    beats = [
        {"t0": 2.5, "t1": 4.55, "style": "badge", "text": "SAME START. SAME FINISH.", "sub": "66 ft lower. No friction.",
         "y": 1460},
        {"t0": 4.7, "t1": 7.1, "style": "kicker", "text": "STRAIGHT IS SHORTEST. WHO WINS?", "y": 1500},
        {"t0": 12.95, "t1": 14.75, "style": "badge", "text": "THE CYCLOID WINS", "sub": "aka the brachistochrone: shortest time",
         "y": 1460, "color": "#FDE68A"},
        {"t0": 14.85, "t1": 18.5, "style": "kicker", "text": "REPLAY: HALF SPEED", "y": 1500},
        {"t0": 18.65, "t1": 22.3, "style": "kicker", "text": "STEEP START = SPEED EARLY", "y": 1500, "color": "#FDE68A"},
        {"t0": 22.45, "t1": 25.3, "style": "badge", "text": "TOO DEEP IS SLOW TOO", "sub": "The dip loses time climbing back up",
         "y": 1460, "color": "#93C5FD"},
        {"t0": 25.45, "t1": 27.9, "style": "kicker", "text": "ALL 3 CROSS AT 44 MPH", "y": 1500},
        {"t0": 28.05, "t1": 29.35, "style": "kicker", "text": "NOW: 3 CYCLOIDS", "y": 1500, "color": "#FDE68A"},
        {"t0": 29.45, "t1": 30.95, "style": "kicker", "text": "WHO REACHES THE BOTTOM FIRST?", "y": 1500},
        {"t0": 34.25, "t1": 36.9, "style": "kicker", "text": "SLOW MOTION...", "y": 1500},
        {"t0": 37.05, "t1": 39.6, "style": "badge", "text": "A PERFECT TIE. EVERY TIME.",
         "sub": "Higher start, steeper slope, exactly enough faster", "y": 1460, "color": "#FDE68A"},
        {"t0": 39.7, "t1": 42.3, "style": "kicker", "text": "BERNOULLI ASKED THIS IN 1696", "y": 1500},
    ]
    labels = []
    for i, (kind, label, y, col) in enumerate(LANES):
        labels.append({"obj": f"Rider_{kind}", "t0": 2.5, "t1": 9.0, "kind": "text", "text": label, "dy": -70,
                       "color": "#" + "".join(f"{int(c * 255):02X}" for c in col)})
    tie = SM0 + (t2 - SM_FROM) / SM_RATE
    sound = {
        "countdown": [7.2, 7.8, 8.4],
        "go": [R1, R2],
        "runs": [[R1, R1 + max(times1)], [RP0, RP0 + max(times1) / RP_RATE], [R2, SM0], [SM0, tie]],
        "finish": [[R1 + tt, 0.8 + 0.4 * k] for k, tt in enumerate(sorted(times1))]
        + [[RP0 + tt / RP_RATE, 0.5] for tt in sorted(times1)] + [[tie, 2.2]],
        "cheer": [R1 + min(times1), tie],
        "drop": [[SM0, tie]],
        "hits": [[MORPH0, 0.8], [BACK0, 0.8]],
    }
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [66, 3.17, 3.43, 3.76, 44, 1696, 1659, 3, 21],
        "summary": ("Three frictionless ice slides from the same start to the same finish 66 ft lower: the cycloid "
                    "wins in 3.17 s, the deep dip takes 3.43 s, the straight (shortest) slide 3.76 s; all cross at "
                    "44 mph. Then on three cycloids, riders starting at different heights all reach the bottom "
                    "together in 3.17 s."),
        "beats": beats,
        "readouts": readouts,
        "labels": labels,
        "track": [f"Rider_{k}" for k, *_ in LANES],
        "intro_end": 2.3,
        "intro": "question",
        "minimal": True,
        "sound": sound,
    }


def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)
