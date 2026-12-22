"""What if a watch ran the solar system? (~45 s, loops: starts and ends on the closed watch).

A glossy watch ticks, its crystal and dial lift away, and the gear train underneath slides to the centre and
grows: each gear becomes a planet's orbit (its teeth stay on the ring), the jewel on it becomes the planet, the
centre pinion becomes the Sun and the case becomes the frame. The gears turn at the planets' real rates (like a
real orrery): Mercury 88 days, Venus 225, Earth 365, Mars 687, Jupiter 4,333. A day counter runs to 4 years,
the system winds back to day 0 and closes into the same watch, so replays loop.

Geometry: every gear is one annulus mesh with a shape key ("Orbit") of identical topology, so the gear morphs
into its orbit ring. Orbit radii are not to scale (Jupiter would be far off screen); the periods are real.
"""
import math
from pathlib import Path

import bpy

from studio_rig import (assign, link, make_emissive_material, make_glass_material, make_metal_material,
                        make_planet_material, make_star_material, set_linear, setup_studio, smooth)

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "textures"

META = {
    "id": "watch_orrery",
    "style": "deep_space",
    "mood": "wonder_crystal",
    "equation": "",
    "default_title": "What If a Watch Ran the Solar System?",
    "default_hook": "EVERY GEAR IS AN ORBIT",
    "default_payoff": "Each gear turns at its planet's real pace",
    "default_caption": ("What if a watch ran the solar system? Each gear turns at its planet's real pace: Mercury "
                        "laps the Sun every 88 days, Earth every 365 and Jupiter every 4,333. Mechanical models "
                        "like this are called orreries. #space #science #solarsystem #watch"),
    "facts": [
        "Mercury orbits the Sun in 88 days, Venus in 225, Earth in 365, Mars in 687 and Jupiter in 4,333 days.",
        "Mercury laps the Sun about 4 times for every 1 Earth orbit; Jupiter needs almost 12 Earth years.",
        "Gear models of the solar system are called orreries; the gear ratios match the orbit periods.",
        "In 4 years (1,461 days) Earth goes round 4 times and Mercury about 16.6 times, so Mercury laps Earth about 12 times (once every 116 days).",
        "Orbit sizes are not to scale here; the speeds are.",
        "Earth and Venus images are from NASA.",
    ],
    "variants": {"metal": ["gold", "steel"], "side": ["left", "right"]},
    "loop": True,
}

DUR = 45.0
#        name,     period d, watch centre,     gear r, z,     teeth, orbit R, planet r
GEARS = [("Mercury", 88.0,   (0.05, 0.05),     0.30, -0.08, 30, 1.45, 0.10),
         ("Venus",   224.7,  (0.66, 0.34),     0.36, -0.15, 36, 2.15, 0.16),
         ("Earth",   365.25, (-0.52, 0.44),    0.42, -0.21, 42, 2.85, 0.17),
         ("Mars",    687.0,  (-0.32, -0.58),   0.40, -0.12, 40, 3.65, 0.13),
         ("Jupiter", 4333.0, (0.50, -0.56),    0.44, -0.25, 48, 5.10, 0.34)]
START_DEG = {"Mercury": 30.0, "Venus": 150.0, "Earth": -60.0, "Mars": 230.0, "Jupiter": 100.0}
METALS = {"gold": ((1.0, 0.78, 0.42), "#FCD34D"), "steel": ((0.86, 0.88, 0.92), "#E2E8F0")}
DAYS = [(0.0, 0.0), (1.5, 0.0), (8.0, 30.0), (12.0, 88.0), (15.0, 225.0), (19.0, 365.0), (23.0, 687.0),
        (30.0, 1461.0), (32.0, 1461.0), (37.5, 0.0), (45.0, 0.0)]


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
            u = (t - t0) / max(1e-9, t1 - t0)
            if v1 < v0:  # the rewind eases in and out
                u = smoothstep(u)
            return v0 + (v1 - v0) * u
    return keys[-1][1]


def days_at(t):
    return piecewise(t, DAYS)


def open_amount(i, t):
    """0 = watch gear, 1 = orbit. Gears open one after another, and close in reverse."""
    a = smoother((t - (6.6 + 0.45 * i)) / 3.0)
    b = smoother((t - (38.0 + 0.4 * (4 - i))) / 2.8)
    return a * (1 - b)


def ring_mesh(name, teeth, rin, rout, depth, thick, rin2, rout2, depth2, thick2, per=8):
    """Annulus with trapezoid teeth; the 'Orbit' shape key has the same topology at another size."""
    n = teeth * per

    def prof(j):
        f = (j % per) / per  # position within one tooth
        tip = 1.0 if 0.3 <= f <= 0.6 else (f / 0.3 if f < 0.3 and f > 0.15 else 0.0)
        if 0.6 < f < 0.75:
            tip = 1 - (f - 0.6) / 0.15
        if f <= 0.15:
            tip = 0.0
        return min(1.0, max(0.0, tip))

    def verts(ri, ro, dp, th):
        out = []
        for j in range(n):
            a = 2 * math.pi * j / n
            c, s = math.cos(a), math.sin(a)
            r_o = ro + dp * prof(j)
            out += [(ri * c, ri * s, th / 2), (r_o * c, r_o * s, th / 2),
                    (ri * c, ri * s, -th / 2), (r_o * c, r_o * s, -th / 2)]
        return out

    faces = []
    for j in range(n):
        k = (j + 1) % n
        it, ot, ib, ob = 4 * j, 4 * j + 1, 4 * j + 2, 4 * j + 3
        it2, ot2, ib2, ob2 = 4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3
        faces += [(it, ot, ot2, it2), (ib, ib2, ob2, ob), (ot, ob, ob2, ot2), (it, it2, ib2, ib)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts(rin, rout, depth, thick), [], faces)
    me.update()
    obj = link(bpy.data.objects.new(name, me))
    obj.shape_key_add(name="Basis")
    key = obj.shape_key_add(name="Orbit")
    for i, v in enumerate(verts(rin2, rout2, depth2, thick2)):
        key.data[i].co = v
    return obj


def morph_material(name, metal_rgb, glow_rgb):
    """Polished metal that turns into a glowing orbit line (keyed 'Glow' value 0..1)."""
    mat = make_metal_material(name, metal_rgb, roughness=0.12)
    nt = mat.node_tree
    n, L = nt.nodes, nt.links
    b = n.get("Principled BSDF")
    out = n.get("Material Output")
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*glow_rgb, 1.0)
    em.inputs["Strength"].default_value = 1.5
    val = n.new("ShaderNodeValue")
    val.name = "Glow"
    mix = n.new("ShaderNodeMixShader")
    L.new(val.outputs[0], mix.inputs["Fac"])
    L.new(b.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    return mat, val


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


def box(name, size, loc, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.location = loc
    assign(o, mat)
    if parent is not None:
        o.parent = parent
    return o


def build(params=None):
    p = dict(params or {})
    fps = int(p.get("fps", 24))
    dur = float(p.get("duration", DUR))
    k_t = dur / DUR
    metal_rgb, metal_hex = METALS.get(p.get("metal", "gold"), METALS["gold"])
    side = 1.0 if p.get("side", "left") == "left" else -1.0
    scene = setup_studio("deep_space", fps=fps, duration_sec=dur, motion_blur=False, bloom=0.7, exposure=0.35)
    frames = scene.frame_end
    bg = [nd for nd in scene.world.node_tree.nodes if nd.type == "BACKGROUND"][0]
    bg.inputs["Strength"].default_value = 2.0
    # two soft studio lights for glossy highlights on the watch
    for nm, loc, en in (("WatchKey", (-3.0, -4.0, 6.0), 2200.0), ("WatchRim", (4.0, 3.0, 3.0), 1200.0), ("WatchTop", (0.5, -1.0, 7.0), 900.0)):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = en
        ld.size = 3.0
        lo = link(bpy.data.objects.new(nm, ld))
        lo.location = loc
        from mathutils import Vector
        lo.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    glow = (0.45, 0.78, 1.0)
    gears = []
    for i, (name, period, ctr, rg, z, teeth, R, pr) in enumerate(GEARS):
        g = ring_mesh(f"Gear{name}", teeth, rg * 0.70, rg, rg * 0.10, 0.05,
                      R - 0.012, R + 0.012, 0.028, 0.012)
        mat, gv = morph_material(f"GearMat{name}", metal_rgb, glow)
        assign(g, mat)
        # spokes + hub (fade out as the gear opens)
        sp_mat = make_metal_material(f"Spoke{name}", metal_rgb, roughness=0.15)
        spokes = []
        for s_i in range(4):
            a = s_i * math.pi / 4
            o = box(f"Spoke{name}{s_i}", (rg * 1.42, rg * 0.09, 0.035), (0, 0, 0), sp_mat)
            o.rotation_euler = (0, 0, a)
            spokes.append(o)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rg * 0.16, depth=0.08)
        hub = bpy.context.active_object
        assign(hub, sp_mat)
        spokes.append(hub)
        for o in spokes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = hub
        bpy.ops.object.join()
        hub.name = f"Hub{name}"
        hub.parent = g
        # jewel -> planet
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
        jewel = bpy.context.active_object
        jewel.name = f"Jewel{name}"
        jm = make_glass_material(f"Ruby{name}", (1.0, 0.12, 0.18), roughness=0.05, ior=1.77)
        assign(jewel, jm)
        if name == "Earth":
            pm = textured("EarthTex", ASSETS / "earth_nasa.jpg", (0.35, 0.65, 1.0), 2.2)
        elif name == "Venus":
            pm = textured("VenusTex", ASSETS / "venus_nasa.jpg", (1.0, 0.78, 0.45), 1.0)
        else:
            pm = make_planet_material(f"{name}Mat", name.lower(), rim_strength=1.0)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
        planet = smooth(bpy.context.active_object)
        planet.name = name
        assign(planet, pm)
        if name == "Earth":
            planet.rotation_euler = (math.radians(23.4), 0, 0)
        gears.append(dict(name=name, period=period, ctr=ctr, rg=rg, z=z, R=R, pr=pr, obj=g, glow=gv, hub=hub,
                          jewel=jewel, planet=planet))

    # centre pinion -> Sun
    pin = ring_mesh("Pinion", 10, 0.05, 0.11, 0.035, 0.10, 0.05, 0.11, 0.035, 0.10)
    assign(pin, make_metal_material("PinMat", metal_rgb, roughness=0.12))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32)
    sun = smooth(bpy.context.active_object)
    sun.name = "Sun"
    assign(sun, make_star_material("SunMat", (1.0, 0.55, 0.12), 5.0))
    sun.visible_shadow = False
    sld = bpy.data.lights.new("SunLight", "POINT")
    sld.shadow_soft_size = 0.4
    sld.color = (1.0, 0.9, 0.75)
    sun_light = link(bpy.data.objects.new("SunLight", sld))

    # watch case (bezel) -> the frame around the system
    case = ring_mesh("Case", 120, 1.42, 1.62, 0.012, 0.34, 5.85, 5.95, 0.01, 0.03, per=4)
    case_mat = make_metal_material("CaseMat", metal_rgb, roughness=0.08)
    assign(case, case_mat)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.11, depth=0.22, location=(1.72, 0, 0),
                                        rotation=(0, math.pi / 2, 0))
    crown = bpy.context.active_object
    assign(crown, case_mat)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.44, depth=0.04, location=(0, 0, -0.32))
    back = bpy.context.active_object
    assign(back, make_metal_material("BackMat", tuple(c * 0.35 for c in metal_rgb), roughness=0.3))

    # dial rig: dial, indices, hands, crystal (lifts away together)
    rig = link(bpy.data.objects.new("DialRig", None))
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.42, depth=0.02)
    dial = bpy.context.active_object
    dial_m = make_metal_material("DialMat", (0.10, 0.22, 0.55), roughness=0.28, metallic=0.85, anisotropic=0.6)
    assign(dial, dial_m)
    dial.parent = rig
    idx_m = make_metal_material("IdxMat", metal_rgb, roughness=0.1)
    for h in range(12):
        a = math.pi / 2 - h * math.pi / 6
        L_ = 0.22 if h % 3 == 0 else 0.13
        o = box(f"Idx{h}", (L_, 0.045, 0.03), (1.18 * math.cos(a), 1.18 * math.sin(a), 0.02), idx_m, rig)
        o.rotation_euler = (0, 0, a)
    hands = {}
    for nm, ln, w, z in (("Hour", 0.72, 0.07, 0.04), ("Minute", 1.08, 0.05, 0.055), ("Second", 1.22, 0.018, 0.07)):
        pivot = link(bpy.data.objects.new(f"{nm}Pivot", None))
        pivot.parent = rig
        pivot.location = (0, 0, z)
        hm = idx_m if nm != "Second" else make_emissive_material("SecMat", (1.0, 0.35, 0.2), 3.0)
        box(f"{nm}Hand", (w, ln, 0.012), (0, ln * 0.42, 0), hm, pivot)
        hands[nm] = pivot
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=96, ring_count=24)
    crystal = smooth(bpy.context.active_object)
    crystal.scale = (1.48, 1.48, 0.16)
    crystal.location = (0, 0, 0.12)
    assign(crystal, make_glass_material("Crystal", (0.95, 0.98, 1.0), roughness=0.0, ior=1.5))
    crystal.parent = rig

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.01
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

    def gear_state(gd, i, t):
        u = open_amount(i, t)
        cx = gd["ctr"][0] * (1 - u)
        cy = gd["ctr"][1] * (1 - u)
        cz = gd["z"] * (1 - u)
        r = gd["rg"] + (gd["R"] - gd["rg"]) * u
        ang = math.radians(START_DEG[gd["name"]]) + 2 * math.pi * days_at(t) / gd["period"]
        return u, (cx, cy, cz), r, ang

    def planet_pos(i, t):
        gd = gears[i]
        u, c, r, ang = gear_state(gd, i, t)
        rr = r * 0.85 * (1 - u) + r * u  # jewel sits on the gear's rim, the planet on its orbit
        return (c[0] + rr * math.cos(ang), c[1] + rr * math.sin(ang), c[2] + 0.04 * (1 - u))

    def shot(az0, az1, el0, el1, d0, d1, tgt=(0, 0, 0), lens=35):
        def fn(t, u):
            tg = tgt(t) if callable(tgt) else tgt
            e = smoothstep(u)
            return sph(-90 + (az0 + (az1 - az0) * e + 90) * side, el0 + (el1 - el0) * e,
                       d0 + (d1 - d0) * e, tg), tg, lens
        return fn

    def follow(i, d0, d1, el, off, lens=40):
        def fn(t, u):
            pp = planet_pos(i, t)
            az = math.degrees(math.atan2(pp[1], pp[0])) + off * side  # outside, looking in past the planet
            return sph(az, el, d0 + (d1 - d0) * smoothstep(u), pp), (pp[0] * 0.8, pp[1] * 0.8, 0), lens
        return fn

    HOOK = (-90, 52, 5.2)
    SHOTS = [  # every boundary is a hard cut, except the opening and closing moves
        (0.0, 4.2, shot(-90, -84, 50, 56, 9.6, 8.6, (0, 0, -0.05), 40)),            # the watch; dial lifts
        (4.2, 7.0, shot(-130, -110, 22, 26, 3.4, 3.0, (0, 0, -0.15), 40)),           # down among the gears
        (7.0, 11.0, shot(-90, -86, 84, 82, 6.0, 17.0, (0, 0, 0), 35)),               # top: gears become orbits
        (11.0, 14.8, follow(0, 1.5, 1.3, 18, 40)),                                   # Mercury lapping
        (14.8, 18.6, shot(-60, -40, 34, 30, 17.0, 16.0, (0, 0, 0), 35)),             # oblique wide
        (18.6, 22.6, follow(2, 1.6, 1.4, 14, 35)),                                   # Earth
        (22.6, 26.5, shot(-150, -130, 9, 12, 15.5, 14.5, (0, 0, -0.4), 35)),         # low across the orbits
        (26.5, 30.0, shot(-90, -80, 88, 86, 18.5, 18.0, (0, 0, 0), 35)),             # top: whole system
        (30.0, 34.0, shot(-20, -40, 30, 26, 15.0, 13.5, (0, 0, 0), 35)),             # wind back
        (34.0, 38.0, shot(-110, -120, 18, 22, 6.5, 6.0, (0, 0, 0), 35)),             # close on the Sun
        (38.0, 41.5, shot(-90, -90, 80, 70, 17.0, 6.5, (0, 0, 0), 35)),              # closing
        (41.5, 45.0, shot(-60, -90, 60, 50, 10.5, 9.6, (0, 0, -0.05), 40)),           # back to frame 1
    ]

    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        for t0, t1, fn in SHOTS:
            if t0 <= t < t1 or (t1 == SHOTS[-1][1] and t >= t0):
                loc, tgt, lens = fn(t, (t - t0) / (t1 - t0))
        cam.location, aim.location = loc, tgt
        cam_data.lens = lens
        cam.keyframe_insert("location", frame=f)
        aim.keyframe_insert("location", frame=f)
        cam_data.keyframe_insert("lens", frame=f)

        u_all = max(open_amount(i, t) for i in range(len(gears)))
        for i, gd in enumerate(gears):
            u, c, r, ang = gear_state(gd, i, t)
            g = gd["obj"]
            g.location = c
            g.rotation_euler = (0, 0, ang)
            g.keyframe_insert("location", frame=f)
            g.keyframe_insert("rotation_euler", frame=f)
            kb = g.data.shape_keys.key_blocks["Orbit"]
            kb.value = u
            kb.keyframe_insert("value", frame=f)
            gd["glow"].outputs[0].default_value = smoothstep((u - 0.55) / 0.4)
            gd["glow"].outputs[0].keyframe_insert("default_value", frame=f)
            hs = max(1e-4, 1 - smoothstep(u / 0.35))
            gd["hub"].scale = (hs, hs, hs)
            gd["hub"].keyframe_insert("scale", frame=f)
            pp = planet_pos(i, t)
            js = 0.035 * max(1e-4, 1 - smoothstep((u - 0.3) / 0.3))
            gd["jewel"].location = pp
            gd["jewel"].scale = (js, js, js)
            gd["jewel"].keyframe_insert("location", frame=f)
            gd["jewel"].keyframe_insert("scale", frame=f)
            ps = gd["pr"] * max(1e-4, smoothstep((u - 0.45) / 0.45))
            gd["planet"].location = pp
            gd["planet"].scale = (ps, ps, ps)
            gd["planet"].rotation_euler[2] = 0.4 * t
            for k in ("location", "scale", "rotation_euler"):
                gd["planet"].keyframe_insert(k, frame=f)

        # sun from the pinion
        su = smoother((t - 7.2) / 2.5) * (1 - smoother((t - 39.4) / 2.2))
        sun.scale = (max(1e-4, 0.55 * su),) * 3
        sun.keyframe_insert("scale", frame=f)
        ps_ = max(1e-4, 1 - su)
        pin.scale = (ps_, ps_, ps_)
        pin.rotation_euler = (0, 0, -days_at(t) * 0.05)
        pin.keyframe_insert("scale", frame=f)
        pin.keyframe_insert("rotation_euler", frame=f)
        sld.energy = 1500.0 * su
        sld.keyframe_insert("energy", frame=f)

        # case grows into the frame; crown and back plate go away
        cu = smoother((t - 7.0) / 3.5) * (1 - smoother((t - 38.0) / 3.5))
        kb = case.data.shape_keys.key_blocks["Orbit"]
        kb.value = cu
        kb.keyframe_insert("value", frame=f)
        cs = max(1e-4, 1 - smoothstep(cu / 0.25))
        crown.scale = (cs, cs, cs)
        back.scale = (cs, cs, 1.0)
        crown.keyframe_insert("scale", frame=f)
        back.keyframe_insert("scale", frame=f)

        # dial rig lifts away, comes back at the end
        lu = smoother((t - 1.4) / 3.0) * (1 - smoother((t - 41.3) / 3.0))
        rig.location = (0, 0, 0.02 + 3.0 * lu)
        rs = max(1e-4, 1 - smoothstep((lu - 0.55) / 0.45))
        rig.scale = (rs, rs, rs)
        rig.rotation_euler = (0, 0, 0.6 * lu)
        for k in ("location", "scale", "rotation_euler"):
            rig.keyframe_insert(k, frame=f)
        # hands: 10:10, the second hand ticks (same pose at 0 s and 45 s)
        ws = t if t < 6 else (45.0 - t if t > 39 else 6.0)
        ticks = math.floor(ws) + smoothstep((ws - math.floor(ws)) / 0.12)
        hands["Second"].rotation_euler = (0, 0, -2 * math.pi * ticks / 60)
        hands["Minute"].rotation_euler = (0, 0, -2 * math.pi * (10 + ws / 60) / 60)
        hands["Hour"].rotation_euler = (0, 0, -2 * math.pi * (10 + 10 / 60) / 12)
        for h in hands.values():
            h.keyframe_insert("rotation_euler", frame=f)
        del u_all

    for ob in [cam, aim, cam_data, sun, pin, sld, crown, back, rig] + list(hands.values()):
        set_linear(ob)
    for gd in gears:
        for ob in (gd["obj"], gd["hub"], gd["jewel"], gd["planet"]):
            set_linear(ob)
        set_linear(gd["obj"].data.shape_keys)
        set_linear(gd["obj"].active_material.node_tree)
    set_linear(case.data.shape_keys)

    # ---------------- overlay ----------------
    def T(x):
        return x * k_t

    days = []
    for f in range(1, frames + 1):
        t = (f - 1) / fps / k_t
        days.append(f"{int(round(days_at(t))):,}")
    beats = [
        {"t0": T(4.4), "t1": T(6.9), "style": "kicker", "text": "EVERY GEAR...", "y": 1500},
        {"t0": T(8.0), "t1": T(10.9), "style": "kicker", "text": "...IS AN ORBIT", "y": 1500, "color": metal_hex},
        {"t0": T(11.6), "t1": T(14.7), "style": "kicker", "text": "MERCURY: 88 DAYS", "y": 1500},
        {"t0": T(15.0), "t1": T(18.5), "style": "kicker", "text": "VENUS: 225 DAYS", "y": 1500},
        {"t0": T(19.0), "t1": T(22.5), "style": "badge", "text": "365", "sub": "days for one Earth lap",
         "y": 1460, "color": metal_hex},
        {"t0": T(23.0), "t1": T(26.4), "style": "kicker", "text": "MARS: 687 DAYS", "y": 1500},
        {"t0": T(26.8), "t1": T(29.9), "style": "kicker", "text": "JUPITER: 4,333 DAYS", "y": 1500},
        {"t0": T(30.4), "t1": T(33.9), "style": "kicker", "text": "4 YEARS: MERCURY LAPPED US 12 TIMES", "y": 1500},
        {"t0": T(34.3), "t1": T(37.8), "style": "kicker", "text": "WIND IT BACK", "y": 1500, "color": metal_hex},
    ]
    readouts = [{"t0": T(5.0), "t1": T(38.6), "values": days, "fmt": "DAY {}", "y": 330, "size": 116,
                 "color": "#FFFFFF"}]
    return {
        "frames": frames,
        "fps": fps,
        "numbers": [88, 225, 365, 687, 4333, 4, 1461, 16.6, 12],
        "summary": ("A watch opens: its gears slide out and grow into planet orbits, each turning at its real pace "
                    "(Mercury 88 days, Earth 365, Jupiter 4,333). After 4 years it winds back and closes into "
                    "the same watch."),
        "beats": beats,
        "readouts": readouts,
        "intro_end": T(2.0),
        "intro": "question",
        "minimal": True,
    }
