"""What if you fell through the Earth? (~45 s, hook-first loop, cutaway Earth, live clock + speed).

Drop into a straight tunnel from pole to pole (no air, no heat, no spin). The motion is integrated through a
simplified PREM model of Earth's layers (see _fall_table): gravity first rises about 8% down to the core boundary
(2,900 km down), then fades to zero at the centre; top speed ~35,000 km/h; the other side after ~38 minutes
(Klotz 2015: 38 min 11 s). A uniform Earth would take 42 minutes, so "the heavy core saves you 4 minutes".
Then you fall back (round trip ~77 minutes). The video ends at the centre crossing that frame 1 shows, so it loops.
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
        "A straight tunnel from pole to pole is about 12,742 km long (Earth's radius is 6,371 km).",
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
CLOCK = [(2.4, 0.0), (5.0, 0.0), (8.0, 300.0), (10.5, 780.0), (12.0, 900.0), (15.0, 1160.0), (19.5, 1266.0), (23.0, 1380.0),
         (27.0, 2100.0), (30.0, 2532.0), (33.0, 2600.0), (36.0, 3000.0), (40.0, 3500.0), (45.0, 3798.0)]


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
    return piecewise(t, [(a, v * Q / 1266.0) for a, v in CLOCK])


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


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    glow_rgb, glow_hex = GLOW.get(p.get("glow", "cyan"), GLOW["cyan"])
    side = 1.0 if p.get("side", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.7, exposure=0.3)
    frames = scene.frame_end
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.0
    key = bpy.data.objects.get("KeySun")
    if key is not None:
        from mathutils import Vector
        az, el = math.radians(-90 - 30 * side), math.radians(35)
        d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        key.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        key.data.energy = 4.5

    # Earth with a quarter wedge cut away (x > 0, y < 0): both cut faces contain the pole-to-pole tunnel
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
    earth.rotation_euler = (0, 0, 0)

    # the tunnel: a glowing line down the wedge's inner edge
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.012, depth=R * 2 + 0.1)
    tunnel = bpy.context.active_object
    assign(tunnel, make_emissive_material("Tunnel", (0.05, 0.05, 0.07), 0.0))
    # the faller: a small glowing capsule with a trail
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, segments=32, ring_count=16)
    pod = smooth(bpy.context.active_object)
    pod.name = "Pod"
    assign(pod, make_emissive_material("PodMat", glow_rgb, 6.0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.014, depth=1.0)
    trail = bpy.context.active_object
    assign(trail, make_emissive_material("Trail", glow_rgb, 3.0))
    trail.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0.5)))  # base at origin, grows +z
    pl = bpy.data.lights.new("PodLight", "POINT")
    pl.energy = 8.0
    pl.color = (1.0, 0.85, 0.6)
    pl.shadow_soft_size = 0.05
    pod_light = link(bpy.data.objects.new("PodLight", pl))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 300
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

    WEDGE_AZ = -90.0 + 45.0 * side  # looking straight into the cut (wedge at x*side > 0, y < 0)

    def pod_z(t):
        return depth_z(fall_time(t))

    def shot(az0, az1, el0, el1, d0, d1, tz=None, lens=35):
        def fn(t, u):
            e = smoothstep(u)
            z = pod_z(t) if tz == "pod" else (tz or 0.0)
            tg = (0.0, 0.0, z)
            return sph(WEDGE_AZ + (az0 + (az1 - az0) * e) * side, el0 + (el1 - el0) * e,
                       d0 + (d1 - d0) * e, tg), tg, lens
        return fn

    def surface(pole, d0, d1, el):
        def fn(t, u):
            zc = pole * R
            e = smoothstep(u)
            return sph(WEDGE_AZ + 50 * side, el * pole, d0 + (d1 - d0) * e, (0, 0, zc)), (0, 0, zc * 0.96), 35
        return fn

    SHOTS = [  # hard cuts
        (0.0, 2.4, shot(0, 4, 10, 11, 10.8, 10.4, 0.0, 35)),          # hook: through the centre, fastest
        (2.4, 5.6, surface(1, 2.2, 1.6, 40)),                         # standing at the North Pole
        (5.6, 9.0, shot(-10, 10, 18, 14, 13.5, 12.5, 0.4, 35)),       # the cutaway, wide
        (9.0, 12.5, shot(30, 38, 4, 6, 2.0, 1.8, "pod", 35)),         # close: through the mantle
        (12.5, 15.5, shot(-20, -15, 30, 26, 6.0, 5.6, -0.2, 35)),     # half way down
        (15.5, 19.0, shot(10, 0, 6, 3, 2.2, 1.9, "pod", 40)),         # into the core
        (19.0, 23.0, shot(-30, -20, 6, 8, 2.6, 3.0, "pod", 30)),        # slow motion at the centre
        (23.0, 27.0, shot(35, 45, 8, 10, 11.5, 10.8, -0.3, 35)),      # wide: the short tunnel too
        (27.0, 30.0, surface(-1, 1.8, 2.1, 35)),                      # slowing to a stop at the South Pole
        (30.0, 33.0, shot(40, 45, -6, -4, 10.8, 10.4, -0.6, 35)),     # both arrive together
        (33.0, 37.0, shot(0, 10, 12, 10, 13.0, 12.0, 0.0, 35)),       # and back down
        (37.0, 41.0, shot(-30, -25, -10, -8, 2.0, 1.8, "pod", 35)),   # through the mantle again
        (41.0, 45.0, shot(-12, 0, 14, 10, 11.8, 10.4, 0.0, 35)),         # back to frame 1
    ]

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        for ob, k in ((cam, "location"), (aim, "location"), (cam_data, "lens")):
            ob.keyframe_insert(k, frame=f)

        s = fall_time(t)
        z = depth_z(s)
        z = min(z, R + 0.06) if z > 0 else max(z, -R - 0.06)
        if 2.4 <= t < 5.0:  # standing on the surface before the jump
            z = R + 0.06
        pod.location = (0, 0, z)
        pod_light.location = (0, 0, z)
        # trail behind the motion, longer when faster
        v = speed_kmh(s) / V_MAX
        down = math.sin(math.pi * s / T_HALF) >= 0  # moving south (z decreasing)?
        ln = max(1e-4, 0.9 * v)
        trail.location = (0, 0, z)
        trail.rotation_euler = (0, 0, 0) if down else (math.pi, 0, 0)
        trail.scale = (1.0, 1.0, ln)
        for ob in (pod, pod_light, trail):
            ob.keyframe_insert("location", frame=f)
        trail.keyframe_insert("rotation_euler", frame=f)
        trail.keyframe_insert("scale", frame=f)
        earth.rotation_euler[2] = 0.0

    for ob in (cam, aim, cam_data, pod, pod_light, trail):
        set_linear(ob)

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    clock, speed = [], []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        s = fall_time(t)
        clock.append(f"{int(s // 60)}:{int(s % 60):02d}")
        g = gravity_pct(s) if not (2.4 <= t < 5.0) else 100.0
        speed.append(f"{int(round(speed_kmh(s) / 100.0) * 100):,} KM/H  ·  GRAVITY {g:.0f}%")
    def _t_at(r_km):  # fall seconds when you reach radius r_km on the way down
        for row in FALL:
            if row[1] <= r_km:
                return row[0]
        return Q
    t_cmb, t_ic = story_time(_t_at(3480.0)), story_time(_t_at(1221.5))
    beats = [
        {"t0": T(2.6), "t1": T(5.4), "style": "kicker", "text": "JUMP IN AT THE NORTH POLE", "y": 1500},
        {"t0": T(5.8), "t1": T(8.6), "style": "kicker", "text": "12,742 KM STRAIGHT DOWN", "y": 1500},
        {"t0": T(8.8), "t1": T(t_cmb + 0.4), "style": "kicker", "text": "WAIT... GRAVITY GETS STRONGER?", "y": 1500,
         "color": glow_hex},
        {"t0": T(t_cmb + 0.6), "t1": T(t_ic - 0.2), "style": "kicker", "text": "OUTER CORE: LIQUID IRON", "y": 1500,
         "color": "#FDBA74"},
        {"t0": T(t_ic), "t1": T(18.8), "style": "kicker", "text": "INNER CORE: HOT AS THE SUN'S SURFACE", "y": 1500,
         "color": "#FDE68A"},
        {"t0": T(19.4), "t1": T(22.8), "style": "badge", "text": "35,000 KM/H", "sub": "Faster than the Space Station",
         "y": 1460, "color": glow_hex},
        {"t0": T(23.3), "t1": T(26.8), "style": "kicker", "text": "NOW GRAVITY PULLS YOU BACK", "y": 1500},
        {"t0": T(27.2), "t1": T(29.8), "style": "kicker", "text": "SLOWER... SLOWER...", "y": 1500},
        {"t0": T(30.2), "t1": T(33.0), "style": "badge", "text": "38 MINUTES", "sub": "You stop at the South Pole",
         "y": 1460, "color": glow_hex},
        {"t0": T(33.3), "t1": T(37.6), "style": "kicker", "text": "THE HEAVY CORE SAVES YOU 4 MINUTES", "y": 1500,
         "color": glow_hex},
        {"t0": T(38.0), "t1": T(41.8), "style": "kicker", "text": "THEN YOU FALL BACK. FOREVER.", "y": 1500},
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
