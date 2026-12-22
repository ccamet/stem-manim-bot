"""What if the Sun vanished? (~45 s, hook-first, hard cuts, live clock).

Light (and gravity's pull) take time to travel. If the Sun vanished, its last light would keep racing outward as a
shell, and each planet would stay sunlit and keep orbiting until that shell passed it: Mercury after ~3 min 13 s,
Venus ~6 min 1 s, Earth ~8 min 19 s, Mars ~12 min 40 s. Then it goes dark and carries on in a straight line
(Earth at about 107,000 km/h).

Distances are to scale (1 AU = 4 units); planet sizes are not. Orbits before the vanish are sped up; after it,
13 minutes is far too short to see the planets move, so the new straight paths are drawn as lines.
Shots cut every ~3-4 s (wide / extreme close / new angle), the payoff (Earth going dark) is on frame 1.
"""
import math
from pathlib import Path

import bpy

from studio_rig import (assign, link, make_emissive_material, make_planet_material, make_star_material, set_linear,
                        setup_studio, smooth)

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"
AU = 4.0
LIGHT_S_PER_AU = 499.0

META = {
    "id": "sun_vanishes",
    "style": "deep_space",
    "mood": "epic_tension",
    "equation": "",
    "default_title": "What If the Sun Vanished Right Now?",
    "default_hook": "WATCH THE CLOCK",
    "default_payoff": "We would not notice for 8 minutes and 20 seconds",
    "default_caption": ("What if the Sun vanished right now? Its last light is still on the way, so Earth would stay "
                        "bright and keep orbiting for about 8 minutes and 20 seconds, then go dark and fly off in a "
                        "straight line. #space #science #whatif #astronomy"),
    "facts": [
        "Sunlight takes about 8 minutes and 20 seconds (499 seconds) to reach Earth.",
        "Changes in gravity also travel at the speed of light, so Earth would keep orbiting for those 8 minutes too.",
        "The last light would reach Mercury after about 3 minutes 13 seconds, Venus after 6 minutes 1 second and "
        "Mars after about 12 minutes 40 seconds.",
        "Jupiter would go dark after about 43 minutes.",
        "Without the Sun's pull, Earth would fly off in a straight line at about 107,000 km/h (30 km per second).",
        "Light travels about 300,000 km every second.",
        "Planet textures for Earth and Venus are from NASA.",
    ],
    "variants": {"palette": ["cyan", "gold"], "orbit": ["left", "right"]},
    "loop": False,
}

PLANETS = [  # name, AU, radius (not to scale), angle at the vanish (deg)
    ("Mercury", 0.387, 0.10, 150.0),
    ("Venus", 0.723, 0.17, 35.0),
    ("Earth", 1.000, 0.18, -75.0),
    ("Mars", 1.524, 0.13, 200.0),
]
FRONT = {"cyan": ((0.25, 0.80, 1.0), "#7DD3FC"), "gold": ((1.0, 0.72, 0.25), "#FCD34D")}
T_VANISH = 4.6
DUR = 45.0
# story time (s) -> seconds since the Sun vanished; slow motion around each planet's moment
CLOCK = [(T_VANISH, 0.0), (8.5, 150.0), (10.4, 193.0), (12.0, 230.0), (15.2, 330.0), (16.8, 361.0),
         (19.0, 420.0), (22.0, 478.0), (27.0, 499.0), (30.0, 540.0), (33.5, 700.0), (35.2, 760.0),
         (38.5, 1100.0), (45.0, 2700.0)]


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def piecewise(t, keys):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / max(1e-9, t1 - t0)
    return keys[-1][1]


def sim_seconds(t):
    """Seconds since the Sun vanished. The hook (t < 2.4) shows Earth's moment: 8:17 -> 8:21."""
    if t < 2.4:
        return 497.0 + 4.0 * t / 2.4
    if t < T_VANISH:
        return -1.0
    return piecewise(t, CLOCK)


def front_radius(s):
    return max(0.0, s) / LIGHT_S_PER_AU * AU


def planet_pos(au, ang_deg, t):
    """Sped-up orbit before the vanish (a visual time-lapse), frozen after (13 min is nothing to an orbit)."""
    tt = min(t, T_VANISH) if t >= 2.4 else T_VANISH
    a = math.radians(ang_deg) + (tt - T_VANISH) * 0.25 / math.sqrt(au ** 3)
    return (au * AU * math.cos(a), au * AU * math.sin(a), 0.0)


def lit_material(name, base_mat):
    """Insert a keyable 'Lit' multiplier on the base colour (and rim) of a Principled material."""
    nt = base_mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    val = nt.nodes.new("ShaderNodeValue")
    val.name = "Lit"
    val.outputs[0].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 1.0
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    if src is not None:
        nt.links.new(src, mix.inputs[1])
    else:
        mix.inputs[1].default_value = b.inputs["Base Color"].default_value
    nt.links.new(val.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    if b.inputs["Emission Strength"].is_linked:
        es = b.inputs["Emission Strength"].links[0].from_socket
        m2 = nt.nodes.new("ShaderNodeMath")
        m2.operation = "MULTIPLY_ADD"
        nt.links.new(es, m2.inputs[0])
        nt.links.new(val.outputs[0], m2.inputs[1])
        m2.inputs[2].default_value = 0.0
        # keep a faint rim even in the dark (0.25) so the planet stays readable
        m3 = nt.nodes.new("ShaderNodeMath")
        m3.operation = "MAXIMUM"
        nt.links.new(m2.outputs[0], m3.inputs[0])
        m4 = nt.nodes.new("ShaderNodeMath")
        m4.operation = "MULTIPLY"
        m4.inputs[1].default_value = 0.25
        nt.links.new(es, m4.inputs[0])
        nt.links.new(m4.outputs[0], m3.inputs[1])
        nt.links.new(m3.outputs[0], b.inputs["Emission Strength"])
    base_mat.name = name
    return base_mat, val


def textured(name, tex, rim_rgb, rim):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    img = n.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(tex))
    L.new(img.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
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


def shell_material(rgb):
    mat = bpy.data.materials.new("FrontMat")
    mat.use_nodes = True
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    for x in list(n):
        n.remove(x)
    out = n.new("ShaderNodeOutputMaterial")
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = 3.0
    tr = n.new("ShaderNodeBsdfTransparent")
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.12
    pw = n.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 4.0
    mix = n.new("ShaderNodeMixShader")
    L.new(lw.outputs["Facing"], pw.inputs[0])
    L.new(pw.outputs[0], mix.inputs["Fac"])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    front_rgb, front_hex = FRONT.get(p.get("palette", "cyan"), FRONT["cyan"])
    side = 1.0 if p.get("orbit", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.9, exposure=0.35)
    frames = scene.frame_end

    # brighter sky than the default deep_space (the hits are much brighter than our first videos)
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.2
    if "KeySun" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["KeySun"])
    if "SpaceFill" in bpy.data.lights:
        bpy.data.lights["SpaceFill"].energy = 60.0
    sl = bpy.data.lights.new("SunLight", "POINT")
    sl.energy = 9000.0
    sl.shadow_soft_size = 0.6
    sl.color = (1.0, 0.94, 0.85)
    link(bpy.data.objects.new("SunLight", sl))

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, segments=64, ring_count=32)
    sun = smooth(bpy.context.active_object)
    sun.name = "Sun"
    assign(sun, make_star_material("SunMat", (1.0, 0.60, 0.15), 16.0))
    sun.visible_shadow = False

    planets = {}
    for name, au, rad, ang in PLANETS:
        if name == "Earth":
            base = textured("EarthTex", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), 2.4)
        elif name == "Venus":
            base = textured("VenusTex", ASSETS / "venus_nasa.jpg", (1.0, 0.78, 0.45), 1.2)
        else:
            base = make_planet_material(f"{name}Proc", name.lower(), rim_strength=0.8)
            pb = base.node_tree.nodes.get("Principled BSDF")
            pb.inputs["Roughness"].default_value = 0.95
            for k in ("Specular IOR Level", "Specular"):
                if k in pb.inputs:
                    pb.inputs[k].default_value = 0.05
                    break
        mat, lit = lit_material(f"{name}Mat", base)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, segments=96, ring_count=48)
        o = smooth(bpy.context.active_object)
        o.name = name
        assign(o, mat)
        if name == "Earth":
            o.rotation_euler = (math.radians(23.4), 0, 0)
        planets[name] = (o, au, rad, ang, lit)

    ring_m = make_emissive_material("OrbitMat", (0.55, 0.65, 0.95), 0.9)
    orbit_rings = []
    for name, au, rad, ang in PLANETS:
        bpy.ops.mesh.primitive_torus_add(major_radius=au * AU, minor_radius=0.008, major_segments=256,
                                         minor_segments=6)
        assign(bpy.context.active_object, ring_m)
        orbit_rings.append(bpy.context.active_object)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=128, ring_count=64)
    shell = smooth(bpy.context.active_object)
    shell.name = "LightFront"
    assign(shell, shell_material(front_rgb))
    shell.visible_shadow = False

    # Earth's new straight path (drawn after it goes dark)
    path_m = make_emissive_material("PathMat", (1.0, 0.85, 0.4), 4.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=1.0, depth=1.0, location=(0.5, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    path = bpy.context.active_object
    path.name = "EarthPath"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    assign(path, path_m)

    # ---- camera with hard cuts
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.01
    cam_data.clip_end = 400
    cam_data.dof.use_dof = False
    cam = link(bpy.data.objects.new("Cam", cam_data))
    aim = link(bpy.data.objects.new("Aim", None))
    tc = cam.constraints.new("TRACK_TO")
    tc.target = aim
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"
    scene.camera = cam

    def P(name, t):
        _, au, _, ang, _ = planets[name]
        return planet_pos(au, ang, t)

    def sph(az, el, dist, tgt):
        az, el = math.radians(az), math.radians(el)
        return (tgt[0] + dist * math.cos(el) * math.cos(az), tgt[1] + dist * math.cos(el) * math.sin(az),
                tgt[2] + dist * math.sin(el))

    def toward_sun_az(pos):
        return math.degrees(math.atan2(-pos[1], -pos[0]))

    def planet_shot(name, t, u, dist0, dist1, el, off, lens=35):
        """Close on a planet, camera roughly on the night side looking back toward the Sun (terminator view)."""
        pos = P(name, t)
        az = toward_sun_az(pos) + off * side  # day side, so we watch the light go out
        d = dist0 + (dist1 - dist0) * smoothstep(u)
        return sph(az, el, d, pos), pos, lens

    def wide(t, u, az0, az1, el, dist, tgt=(0, 0, 0), lens=30):
        return sph(az0 + (az1 - az0) * u, el, dist, tgt), tgt, lens

    SHOTS = [  # (t0, t1, fn(t, u)) - every boundary is a hard cut
        (0.0, 2.4, lambda t, u: planet_shot("Earth", t, u, 1.05, 0.9, 12, 70, 35)),
        (2.4, 5.6, lambda t, u: wide(t, u, -100, -80, 58, 24.0)),
        (5.6, 8.5, lambda t, u: wide(t, u, -40 * side, -20 * side, 10, 6.0, (0, 0, 0), 28)),
        (8.5, 12.0, lambda t, u: planet_shot("Mercury", t, u, 0.9, 0.7, 14, 60, 35)),
        (12.0, 15.2, lambda t, u: wide(t, u, 20, 40, 32, 12.0, (0, 0, 0), 30)),
        (15.2, 19.0, lambda t, u: planet_shot("Venus", t, u, 1.0, 0.85, 10, 55, 35)),
        (19.0, 22.0, lambda t, u: wide(t, u, -60, -50, 18, 6.5, P("Earth", t), 30)),
        (22.0, 25.0, lambda t, u: planet_shot("Earth", t, u, 0.62, 0.55, 6, 85, 45)),
        (25.0, 28.6, lambda t, u: planet_shot("Earth", t, u, 1.3, 1.0, 16, 60, 35)),
        (28.6, 32.4, lambda t, u: wide(t, u, -80, -95, 88, 9.0, P("Earth", t), 30)),
        (32.4, 36.0, lambda t, u: planet_shot("Mars", t, u, 0.8, 0.65, 12, 50, 35)),
        (36.0, 40.5, lambda t, u: wide(t, u, -120, -60, 40, 30.0 + 6 * u, (0, 0, 0), 28)),
        (40.5, 45.0, lambda t, u: planet_shot("Earth", t, u, 1.1, 1.5, 10, 70, 35)),
    ]

    def lit_value(name, t):
        _, au, _, _, _ = planets[name]
        s = sim_seconds(t)
        if s < 0:
            return 1.0
        arrive = au * LIGHT_S_PER_AU
        return 1.0 - smoothstep((s - arrive) / 1.6)

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        close = False
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
                close = "planet_shot" in fn.__code__.co_freevars
        for rg in orbit_rings:  # orbit lines only in wide shots (up close they turn into big bars)
            rg.hide_render = close
            rg.keyframe_insert("hide_render", frame=f)
        cam.location = loc
        aim.location = tgt
        cam_data.lens = lens
        cam.keyframe_insert("location", frame=f)
        aim.keyframe_insert("location", frame=f)
        cam_data.keyframe_insert("lens", frame=f)

        s = sim_seconds(t)
        for name, (o, au, rad, ang, lit) in planets.items():
            o.location = P(name, t)
            o.rotation_euler[2] = t * (0.25 if name == "Earth" else 0.05)
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
            # even out inverse-square brightness so Mercury isn't blown out and Mars isn't dim
            gain = {"Mercury": 0.07, "Venus": 0.45, "Earth": 1.0, "Mars": 1.2}[name]
            lit.outputs[0].default_value = gain * lit_value(name, t)
            lit.outputs[0].keyframe_insert("default_value", frame=f)

        # the Sun: blinks out at T_VANISH (with a quick flare); in the hook it is already gone
        if 2.4 <= t < T_VANISH:
            sc = 1.0
        elif T_VANISH <= t < T_VANISH + 0.35:
            sc = 1.0 + 0.6 * math.sin((t - T_VANISH) / 0.35 * math.pi) * (1 - (t - T_VANISH) / 0.35)
            sc *= 1 - smoothstep((t - T_VANISH) / 0.35)
        else:
            sc = 0.0
        sun.scale = (max(1e-4, sc),) * 3
        sun.keyframe_insert("scale", frame=f)
        r = front_radius(s)
        shell.scale = (max(1e-4, r),) * 3 if s > 0 else (1e-4,) * 3
        shell.keyframe_insert("scale", frame=f)

        # Earth's straight-line path appears once it goes dark
        e = P("Earth", t)
        ea = math.atan2(e[1], e[0]) + math.pi / 2  # orbits counter-clockwise
        g = smoother((s - 499.0) / 2.5) if (t >= T_VANISH and s >= 499.0) else 0.0
        if t < 2.4:
            g = 0.0
        path.location = e
        path.rotation_euler = (0, 0, ea)
        path.scale = (max(1e-4, 3.5 * g), 0.012 if g > 0 else 1e-4, 0.012 if g > 0 else 1e-4)
        path.keyframe_insert("location", frame=f)
        path.keyframe_insert("rotation_euler", frame=f)
        path.keyframe_insert("scale", frame=f)

    for ob in [cam, aim, cam_data, sun, shell, path] + [v[0] for v in planets.values()]:
        set_linear(ob)
    for name, (o, au, rad, ang, lit) in planets.items():
        set_linear(o.active_material.node_tree)

    # ---- overlay: one big live clock + short words
    def T(x):
        return x * k_t

    def clock_txt(s):
        s = max(0.0, s)
        return f"{int(s // 60)}:{int(s % 60):02d}"

    clock = []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        clock.append(clock_txt(sim_seconds(t)) if t < 2.4 or t >= T_VANISH else "0:00")
    beats = [
        {"t0": T(4.6), "t1": T(7.8), "style": "kicker", "text": "THE SUN IS GONE", "y": 1500},
        {"t0": T(8.8), "t1": T(11.8), "style": "kicker", "text": "MERCURY: 3:13", "y": 1500, "color": front_hex},
        {"t0": T(12.3), "t1": T(15.0), "style": "kicker", "text": "ITS LAST LIGHT IS STILL TRAVELING", "y": 1500},
        {"t0": T(15.5), "t1": T(18.8), "style": "kicker", "text": "VENUS: 6:01", "y": 1500, "color": front_hex},
        {"t0": T(19.3), "t1": T(24.8), "style": "kicker", "text": "EARTH STILL SEES THE SUN", "y": 1500},
        {"t0": T(25.4), "t1": T(28.4), "style": "badge", "text": "8:19", "sub": "Lights out on Earth",
         "y": 1460, "color": front_hex},
        {"t0": T(28.8), "t1": T(32.2), "style": "kicker", "text": "STRAIGHT LINE AT 107,000 KM/H", "y": 1500},
        {"t0": T(32.6), "t1": T(35.8), "style": "kicker", "text": "MARS: 12:40", "y": 1500, "color": front_hex},
        {"t0": T(36.4), "t1": T(40.3), "style": "kicker", "text": "JUPITER WAITS 43 MINUTES", "y": 1500},
        {"t0": T(40.8), "t1": T(45.0), "style": "end", "text": "SUNLIGHT IS 8 MINUTES OLD",
         "sub": "You always see the Sun as it was", "y": 1450, "color": front_hex},
    ]
    readouts = [{"t0": T(2.5), "t1": T(45.0), "values": clock, "fmt": "{}", "y": 330, "size": 130,
                 "color": "#FFFFFF", "label": "SINCE THE SUN VANISHED"},
                ]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [8, 20, 499, 3, 13, 6, 1, 12, 40, 43, 107000, 30, 300000, 19],
        "summary": ("The Sun vanishes; its last light races outward as a glowing shell on a live clock. Mercury goes "
                    "dark at 3:13, Venus at 6:01, Earth at 8:19 (then flies off in a straight line), Mars at "
                    "12:40."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.3),
        "intro": "question",
        "minimal": True,
    }
