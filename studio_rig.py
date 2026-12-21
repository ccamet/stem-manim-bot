"""Blender 4.5 LTS studio rig for the STEM channel.

Runs through the official `bpy` module from PyPI (pip install bpy==4.5.18), so no
Blender binary, X server or OpenGL is needed. Renders with Cycles on the CPU and the
OpenImageDenoise denoiser at a native 1080x1920.

Scene modules in scenes/ call setup_studio(), build their objects with the helpers
below, then generate_manim.py renders frames with render_frames().
"""
import math
import os
import time

import bpy
from mathutils import Vector

WIDTH, HEIGHT = 1080, 1920

# Render presets. "final" is what gets posted; "preview" is the quick check frame.
QUALITY = {
    "final":   {"pct": 100, "samples": 160, "min_samples": 24, "threshold": 0.012, "bounces": 10},
    "draft":   {"pct": 50,  "samples": 48,  "min_samples": 8,  "threshold": 0.04,  "bounces": 6},
    "preview": {"pct": 34,  "samples": 20,  "min_samples": 4,  "threshold": 0.10,  "bounces": 4},
}

# Per-frame Python hooks (for things keyframes can't do, like deforming a mesh).
FRAME_HOOKS = []


# ----------------------------------------------------------------- basics
def _rgba(color, alpha=1.0):
    vals = [float(v) for v in color]
    if len(vals) >= 4:
        return tuple(vals[:4])
    while len(vals) < 3:
        vals.append(1.0)
    return (vals[0], vals[1], vals[2], float(alpha))


def hex_color(h):
    """'#38BDF8' -> linear RGBA tuple Blender expects."""
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (lin[0], lin[1], lin[2], 1.0)


def set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            try:
                node.inputs[n].default_value = value
            except (TypeError, ValueError):
                if isinstance(value, (tuple, list)):
                    node.inputs[n].default_value = _rgba(value)
                else:
                    raise
            return True
    return False


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def smooth(obj):
    if obj.type == "MESH":
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
        obj.data.update()
    return obj


def assign(obj, mat):
    if obj.data is not None and hasattr(obj.data, "materials"):
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def point_at(obj, target):
    c = obj.constraints.new(type="TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return c


def empty(name, loc=(0.0, 0.0, 0.0)):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    return link(e)


# ----------------------------------------------------------------- scene setup
def setup_studio(style="studio", fps=30, duration_sec=12.0, quality=None, motion_blur=True,
                 floor_z=0.0, bloom=0.6, exposure=0.0):
    """Reset Blender and build the stage. style: studio | grid_floor | deep_space."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    FRAME_HOOKS.clear()
    scene = bpy.context.scene
    q = QUALITY[quality or os.environ.get("RENDER_QUALITY", "final")]

    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device = "CPU"
    cy.samples = q["samples"]
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = q["threshold"]
    cy.adaptive_min_samples = q["min_samples"]
    cy.use_denoising = True
    for attr, val in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
                      ("denoising_prefilter", "ACCURATE"), ("denoising_quality", "HIGH"),
                      ("use_light_tree", True), ("caustics_reflective", False),
                      ("caustics_refractive", False), ("blur_glossy", 0.6),
                      ("sample_clamp_indirect", 8.0), ("sample_clamp_direct", 0.0)):
        try:
            setattr(cy, attr, val)
        except (AttributeError, TypeError):
            pass
    cy.max_bounces = q["bounces"]
    cy.diffuse_bounces = min(4, q["bounces"])
    cy.glossy_bounces = min(6, q["bounces"])
    cy.transmission_bounces = q["bounces"]
    cy.transparent_max_bounces = 12
    cy.volume_bounces = 0
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False
    try:
        scene.render.threads_mode = "AUTO"
    except AttributeError:
        pass

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = q["pct"]
    scene.render.fps = int(fps)
    scene.frame_start = 1
    scene.frame_end = max(2, int(round(fps * float(duration_sec))))
    scene.render.use_motion_blur = bool(motion_blur)
    scene.render.motion_blur_shutter = 0.5

    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "None"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass
    scene.view_settings.exposure = exposure

    # JPEG q95 frames: visually lossless before the x264 encode, ~10x smaller than PNG (1,500+ frames per video)
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 95

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    if style == "deep_space":
        _world_space(world)
        _lights_space()
    elif style == "grid_floor":
        _world_flat(world, (0.004, 0.007, 0.016), 0.6)
        _grid_floor(floor_z)
        _lights_studio(floor_z)
    else:
        _world_flat(world, (0.006, 0.007, 0.010), 0.5)
        _cyclorama(floor_z)
        _lights_studio(floor_z)

    if bloom > 0:
        _compositor_bloom(scene, bloom)
    return scene


def _world_flat(world, color, strength):
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = _rgba(color)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _world_space(world):
    """Black sky with crisp stars and a faint coloured nebula haze."""
    nt = world.node_tree
    nt.nodes.clear()
    L = nt.links
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    stars = nt.nodes.new("ShaderNodeTexVoronoi")
    stars.inputs["Scale"].default_value = 420.0
    star_ramp = nt.nodes.new("ShaderNodeValToRGB")
    star_ramp.color_ramp.elements[0].position = 0.0
    star_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    star_ramp.color_ramp.elements[1].position = 0.035
    star_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    # vary brightness so stars aren't uniform
    twinkle = nt.nodes.new("ShaderNodeTexNoise")
    twinkle.inputs["Scale"].default_value = 90.0
    mul = nt.nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs["Fac"].default_value = 1.0

    neb = nt.nodes.new("ShaderNodeTexNoise")
    neb.inputs["Scale"].default_value = 1.6
    neb.inputs["Detail"].default_value = 8.0
    neb.inputs["Roughness"].default_value = 0.62
    neb_ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = neb_ramp.color_ramp.elements
    e[0].position = 0.45
    e[0].color = (0.0, 0.0, 0.0, 1.0)
    e[1].position = 0.85
    e[1].color = (0.10, 0.03, 0.22, 1.0)
    mid = neb_ramp.color_ramp.elements.new(0.66)
    mid.color = (0.01, 0.04, 0.10, 1.0)

    add = nt.nodes.new("ShaderNodeMixRGB")
    add.blend_type = "ADD"
    add.inputs["Fac"].default_value = 1.0
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0

    L.new(tc.outputs["Generated"], stars.inputs["Vector"])
    L.new(stars.outputs["Distance"], star_ramp.inputs["Fac"])
    L.new(tc.outputs["Generated"], twinkle.inputs["Vector"])
    L.new(star_ramp.outputs["Color"], mul.inputs[1])
    L.new(twinkle.outputs["Fac"], mul.inputs[2])
    L.new(tc.outputs["Generated"], neb.inputs["Vector"])
    L.new(neb.outputs["Fac"], neb_ramp.inputs["Fac"])
    L.new(mul.outputs["Color"], add.inputs[1])
    L.new(neb_ramp.outputs["Color"], add.inputs[2])
    L.new(add.outputs["Color"], bg.inputs["Color"])
    L.new(bg.outputs["Background"], out.inputs["Surface"])


def _lights_space():
    sun = bpy.data.lights.new("KeySun", type="SUN")
    sun.energy = 4.0
    sun.angle = math.radians(0.6)
    sun.color = (1.0, 0.95, 0.88)
    o = link(bpy.data.objects.new("KeySun", sun))
    o.rotation_euler = (math.radians(55), math.radians(10), math.radians(-35))
    fill = bpy.data.lights.new("SpaceFill", type="AREA")
    fill.energy = 140.0
    fill.size = 14.0
    fill.color = (0.30, 0.55, 1.0)
    fo = link(bpy.data.objects.new("SpaceFill", fill))
    fo.location = (-10.0, 8.0, 6.0)
    point_at(fo, empty("FillAim"))


def _cyclorama(floor_z):
    """Seamless curved backdrop with a dark, softly glossy floor (product-shot look)."""
    import bmesh
    me = bpy.data.meshes.new("Cyc")
    bm = bmesh.new()
    prof = []
    R = 6.0
    for i in range(0, 14):
        prof.append((0.0, -30.0 + i * (24.0 / 13), floor_z))
    for i in range(1, 17):
        a = (i / 16) * (math.pi / 2)
        prof.append((0.0, -6.0 + R * math.sin(a), floor_z + R * (1 - math.cos(a))))
    for i in range(1, 8):
        prof.append((0.0, 0.0, floor_z + R + i * 4.0))
    # extrude the profile along x, then shift so the curve sits behind the stage
    rows = []
    for x in (-40.0, -20.0, 0.0, 20.0, 40.0):
        rows.append([bm.verts.new((x, y + 18.0, z)) for (_, y, z) in prof])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(len(prof) - 1):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    bm.to_mesh(me)
    bm.free()
    cyc = link(bpy.data.objects.new("Cyclorama", me))
    smooth(cyc)
    mat = bpy.data.materials.new("CycFloor")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    set_input(bsdf, ["Base Color"], (0.018, 0.020, 0.026, 1.0))
    set_input(bsdf, ["Roughness"], 0.38)
    set_input(bsdf, ["Specular IOR Level", "Specular"], 0.5)
    assign(cyc, mat)


def _grid_floor(floor_z):
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, floor_z))
    floor = bpy.context.active_object
    floor.name = "GridFloor"
    mat = bpy.data.materials.new("ObsidianGrid")
    mat.use_nodes = True
    n = mat.node_tree.nodes
    L = mat.node_tree.links
    bsdf = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord")
    brick = n.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Mortar Smooth"].default_value = 0.4
    brick.inputs["Color1"].default_value = (0.006, 0.008, 0.013, 1.0)
    brick.inputs["Color2"].default_value = (0.006, 0.008, 0.013, 1.0)
    brick.inputs["Mortar"].default_value = (0.10, 0.30, 0.45, 1.0)
    inv = n.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    # fade the grid with distance so the horizon stays clean
    grad = n.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mapn = n.new("ShaderNodeMapping")
    mapn.inputs["Scale"].default_value = (0.045, 0.045, 0.045)
    mul = n.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    em = n.new("ShaderNodeMath")
    em.operation = "MULTIPLY"
    em.inputs[1].default_value = 2.2
    L.new(tc.outputs["Object"], brick.inputs["Vector"])
    L.new(tc.outputs["Object"], mapn.inputs["Vector"])
    L.new(mapn.outputs["Vector"], grad.inputs["Vector"])
    L.new(brick.outputs["Fac"], inv.inputs[1])
    L.new(inv.outputs["Value"], mul.inputs[0])
    L.new(grad.outputs["Fac"], mul.inputs[1])
    L.new(mul.outputs["Value"], em.inputs[0])
    L.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    set_input(bsdf, ["Metallic"], 0.2)
    set_input(bsdf, ["Roughness"], 0.18)
    set_input(bsdf, ["Emission Color"], (0.20, 0.62, 0.95, 1.0))
    L.new(em.outputs["Value"], bsdf.inputs["Emission Strength"])
    floor.data.materials.append(mat)


def _lights_studio(floor_z):
    aim = empty("StudioAim", (0.0, 0.0, floor_z + 1.8))
    for name, loc, energy, size, col in (
        ("KeySoftbox", (4.0, -5.0, 9.0), 1400.0, 5.0, (1.0, 0.97, 0.93)),
        ("RimCyan", (-7.5, 4.0, 4.5), 900.0, 3.0, (0.20, 0.75, 1.0)),
        ("RimMagenta", (7.5, 4.5, 3.5), 650.0, 3.0, (1.0, 0.30, 0.75)),
        ("TopFill", (0.0, 0.0, 12.0), 500.0, 10.0, (0.85, 0.9, 1.0)),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = link(bpy.data.objects.new(name, ld))
        lo.location = loc
        point_at(lo, aim)


def _compositor_bloom(scene, strength):
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    rl = tree.nodes.new("CompositorNodeRLayers")
    comp = tree.nodes.new("CompositorNodeComposite")
    glare = tree.nodes.new("CompositorNodeGlare")
    ok = False
    for gt in ("BLOOM", "FOG_GLOW"):
        try:
            glare.glare_type = gt
            ok = True
            break
        except TypeError:
            pass
    if not ok:
        tree.links.new(rl.outputs["Image"], comp.inputs["Image"])
        return
    for attr, val in (("quality", "HIGH"), ("threshold", 1.0), ("size", 9), ("mix", -1.0 + strength)):
        try:
            setattr(glare, attr, val)
        except (AttributeError, TypeError):
            pass
    # Blender 4.5 moved some glare settings to sockets
    for sock, val in (("Threshold", 1.0), ("Strength", strength), ("Size", 0.6)):
        if sock in glare.inputs:
            try:
                glare.inputs[sock].default_value = val
            except (TypeError, ValueError):
                pass
    tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], comp.inputs["Image"])


# ----------------------------------------------------------------- camera
def add_camera(target=(0.0, 0.0, 1.8), location=(0.0, -12.0, 3.0), lens=50.0, dof_fstop=0.0, focus_obj=None):
    scene = bpy.context.scene
    tgt = empty("CamTarget", target)
    cd = bpy.data.cameras.new("MainCam")
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 1000.0
    cd.sensor_fit = "VERTICAL"
    if dof_fstop > 0:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = dof_fstop
        cd.dof.focus_object = focus_obj or tgt
    cam = link(bpy.data.objects.new("MainCam", cd))
    cam.location = location
    point_at(cam, tgt)
    scene.camera = cam
    return cam, tgt


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def animate_orbit_camera(target=(0.0, 0.0, 1.8), radius=11.0, height=3.0, start_deg=-100.0,
                         end_deg=-60.0, lens=50.0, fstop=0.0, push_in=0.12, bob=0.25, steps=24):
    """Slow cinematic orbit (degrees around +z, -90 = looking from -y) with a gentle push-in."""
    scene = bpy.context.scene
    cam, tgt = add_camera(target, (0, -radius, target[2] + height), lens, fstop)
    f0, f1 = scene.frame_start, scene.frame_end
    for i in range(steps + 1):
        t = i / steps
        e = ease(t)
        ang = math.radians(start_deg + (end_deg - start_deg) * e)
        r = radius * (1.0 - push_in * e)
        z = target[2] + height + bob * math.sin(t * math.pi)
        cam.location = (target[0] + r * math.cos(ang), target[1] + r * math.sin(ang), z)
        cam.keyframe_insert("location", frame=f0 + t * (f1 - f0))
    return cam, tgt


# ----------------------------------------------------------------- materials
def _principled(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes.get("Principled BSDF")


def make_glass_material(name, color=(0.85, 0.95, 1.0), roughness=0.02, ior=1.50, dispersion=0.0):
    mat, b = _principled(name)
    set_input(b, ["Base Color"], _rgba(color))
    set_input(b, ["Roughness"], roughness)
    set_input(b, ["IOR"], ior)
    set_input(b, ["Transmission Weight", "Transmission"], 1.0)
    if dispersion:
        set_input(b, ["Dispersion"], dispersion)
    return mat


def make_metal_material(name, color=(0.92, 0.78, 0.45), roughness=0.16, metallic=1.0, anisotropic=0.0):
    mat, b = _principled(name)
    set_input(b, ["Base Color"], _rgba(color))
    set_input(b, ["Metallic"], metallic)
    set_input(b, ["Roughness"], roughness)
    if anisotropic:
        set_input(b, ["Anisotropic"], anisotropic)
    return mat


def make_glossy_material(name, color=(0.02, 0.02, 0.03), roughness=0.25, coat=0.8):
    mat, b = _principled(name)
    set_input(b, ["Base Color"], _rgba(color))
    set_input(b, ["Roughness"], roughness)
    set_input(b, ["Coat Weight", "Clearcoat"], coat)
    set_input(b, ["Coat Roughness"], 0.05)
    return mat


def make_emissive_material(name, color=(0.1, 0.9, 1.0), strength=6.0, core_white=0.0):
    """Glowing material. core_white mixes toward white for a hot-core neon look."""
    mat, b = _principled(name)
    c = _rgba(color)
    if core_white:
        c = tuple(min(1.0, ch + (1.0 - ch) * core_white) for ch in c[:3]) + (1.0,)
    set_input(b, ["Base Color"], (0.0, 0.0, 0.0, 1.0))
    set_input(b, ["Roughness"], 0.4)
    set_input(b, ["Emission Color", "Emission"], c)
    set_input(b, ["Emission Strength"], strength)
    return mat


def make_emissive_glass(name, color=(0.1, 0.9, 1.0), strength=2.0):
    mat, b = _principled(name)
    c = _rgba(color)
    set_input(b, ["Base Color"], c)
    set_input(b, ["Roughness"], 0.05)
    set_input(b, ["Transmission Weight", "Transmission"], 0.85)
    set_input(b, ["Emission Color", "Emission"], c)
    set_input(b, ["Emission Strength"], strength)
    return mat


PLANETS = {
    # base, accent, noise scale, banded?
    "earth":   ((0.02, 0.12, 0.42), (0.10, 0.36, 0.12), 3.2, False, (0.35, 0.65, 1.0)),
    "venus":   ((0.75, 0.55, 0.25), (0.95, 0.82, 0.55), 2.0, True, (1.0, 0.8, 0.45)),
    "mars":    ((0.45, 0.12, 0.04), (0.80, 0.40, 0.18), 4.0, False, (1.0, 0.5, 0.3)),
    "mercury": ((0.30, 0.28, 0.26), (0.55, 0.52, 0.48), 6.0, False, (0.8, 0.8, 0.8)),
    "jupiter": ((0.60, 0.40, 0.22), (0.92, 0.85, 0.72), 1.2, True, (1.0, 0.85, 0.6)),
    "saturn":  ((0.78, 0.66, 0.42), (0.95, 0.88, 0.66), 1.0, True, (1.0, 0.9, 0.6)),
    "neptune": ((0.05, 0.15, 0.65), (0.25, 0.45, 0.95), 1.5, True, (0.4, 0.6, 1.0)),
    "moon":    ((0.35, 0.35, 0.36), (0.62, 0.62, 0.60), 7.0, False, (0.7, 0.75, 0.85)),
    "ice":     ((0.55, 0.75, 0.95), (0.92, 0.97, 1.0), 3.0, False, (0.5, 0.8, 1.0)),
}


def make_planet_material(name, kind="earth", rim_strength=1.6):
    base, accent, scale, banded, rim = PLANETS.get(kind, PLANETS["earth"])
    mat, b = _principled(name)
    n = mat.node_tree.nodes
    L = mat.node_tree.links
    tc = n.new("ShaderNodeTexCoord")
    mapn = n.new("ShaderNodeMapping")
    if banded:
        mapn.inputs["Scale"].default_value = (0.25, 0.25, 6.0)
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.58
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[0].color = _rgba(base)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = _rgba(accent)
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    fres = n.new("ShaderNodeLayerWeight")
    fres.inputs["Blend"].default_value = 0.25
    pw = n.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 3.0
    ms = n.new("ShaderNodeMath")
    ms.operation = "MULTIPLY"
    ms.inputs[1].default_value = rim_strength
    L.new(tc.outputs["Object"], mapn.inputs["Vector"])
    L.new(mapn.outputs["Vector"], noise.inputs["Vector"])
    L.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    L.new(noise.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    L.new(fres.outputs["Facing"], pw.inputs[0])
    L.new(pw.outputs["Value"], ms.inputs[0])
    set_input(b, ["Roughness"], 0.6)
    set_input(b, ["Emission Color"], _rgba(rim))
    L.new(ms.outputs["Value"], b.inputs["Emission Strength"])
    return mat


def make_star_material(name, color=(1.0, 0.72, 0.30), strength=18.0):
    """A glowing star with a turbulent surface."""
    mat, b = _principled(name)
    n = mat.node_tree.nodes
    L = mat.node_tree.links
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 12.0
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = _rgba(color)
    ramp.color_ramp.elements[1].color = (1.0, 0.95, 0.85, 1.0)
    L.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    set_input(b, ["Base Color"], (0, 0, 0, 1))
    L.new(ramp.outputs["Color"], b.inputs["Emission Color"])
    set_input(b, ["Emission Strength"], strength)
    return mat


# ----------------------------------------------------------------- geometry
def add_sphere(name, loc=(0, 0, 0), radius=0.5, mat=None, segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=radius, location=loc)
    o = bpy.context.active_object
    o.name = name
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def add_cylinder_between(name, p1, p2, radius=0.03, mat=None, vertices=16):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=d.length, location=(p1 + p2) / 2)
    o = bpy.context.active_object
    o.name = name
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def add_box(name, loc=(0, 0, 0), size=(1, 1, 1), mat=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width = bevel
        m.segments = 4
        m.limit_method = "ANGLE"
    if mat:
        assign(o, mat)
    return o


def add_torus(name, loc=(0, 0, 0), major=1.0, minor=0.05, mat=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=96,
                                     minor_segments=16, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def make_glowing_curve(name, points, color=(0.1, 0.9, 1.0), radius=0.03, strength=6.0,
                       animate_draw=False, start_frame=1, end_frame=None, start_fill=0.0, mat=None):
    """A tube along `points`. With animate_draw, it draws itself from start_fill to 100%."""
    scene = bpy.context.scene
    cd = bpy.data.curves.new(name=name, type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 3
    cd.use_fill_caps = True
    sp = cd.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (float(p[0]), float(p[1]), float(p[2]), 1.0)
    o = link(bpy.data.objects.new(name, cd))
    assign(o, mat or make_emissive_material(f"{name}_Mat", color, strength))
    if animate_draw:
        ef = end_frame if end_frame is not None else scene.frame_end
        cd.bevel_factor_start = 0.0
        cd.bevel_factor_end = max(0.0005, start_fill)
        cd.keyframe_insert("bevel_factor_end", frame=start_frame)
        cd.bevel_factor_end = 1.0
        cd.keyframe_insert("bevel_factor_end", frame=ef)
        set_linear(cd)
    return o


def make_3d_surface(name, func_uv, u_range=(-3.0, 3.0), v_range=(-3.0, 3.0), steps=80, material=None):
    verts, faces = [], []
    u0, u1 = u_range
    v0, v1 = v_range
    for i in range(steps + 1):
        u = u0 + (u1 - u0) * i / steps
        for j in range(steps + 1):
            v = v0 + (v1 - v0) * j / steps
            verts.append(tuple(float(c) for c in func_uv(u, v)))
    s = steps + 1
    for i in range(steps):
        for j in range(steps):
            a = i * s + j
            faces.append((a, a + 1, a + s + 1, a + s))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = link(bpy.data.objects.new(name, me))
    smooth(o)
    if material is not None:
        assign(o, material)
    return o


def set_linear(id_data):
    ad = getattr(id_data, "animation_data", None)
    if not ad or not ad.action:
        return
    try:
        curves = ad.action.fcurves
    except AttributeError:  # layered actions (Blender 4.4+)
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def keyframe_path(obj, positions, start=1, data_path="location"):
    """Keyframe obj along a list of positions, one per frame from `start`."""
    for i, p in enumerate(positions):
        setattr(obj, data_path, p)
        obj.keyframe_insert(data_path, frame=start + i)
    set_linear(obj)


def fade_in(obj, start, length=12, final_scale=None):
    """Grow an object from nothing (scale 0 -> 1) between two frames."""
    s = Vector(final_scale or obj.scale)
    obj.scale = (0.0001, 0.0001, 0.0001)
    obj.keyframe_insert("scale", frame=max(1, start - 1))
    obj.keyframe_insert("scale", frame=start)
    obj.scale = s
    obj.keyframe_insert("scale", frame=start + length)


# ----------------------------------------------------------------- rendering
def scene_stats():
    dg = bpy.context.evaluated_depsgraph_get()
    verts = 0
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type == "MESH":
            verts += len(ob.data.vertices)
    return {"vertices": verts, "objects": len(bpy.data.objects), "frames": bpy.context.scene.frame_end}


def render_frames(out_dir, frames, log=print):
    """Render the given frame numbers as JPEGs (skips ones already on disk)."""
    scene = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    times = []
    for i, f in enumerate(frames):
        path = os.path.join(out_dir, f"{f:04d}.jpg")
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        t0 = time.monotonic()
        scene.frame_set(f)
        for hook in FRAME_HOOKS:
            hook(f)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        times.append(time.monotonic() - t0)
        if i == 0 or (i + 1) % 10 == 0 or i == len(frames) - 1:
            avg = sum(times) / len(times)
            left = (len(frames) - i - 1) * avg
            log(f"  frame {f} ({i + 1}/{len(frames)}) {times[-1]:.1f}s, avg {avg:.1f}s, ~{left / 60:.1f} min left")
    return times


def set_shots(shots):
    """Camera cuts. shots = [(start_frame, camera_object), ...]; switches scene.camera on every frame."""
    shots = sorted(shots, key=lambda s: s[0])

    def hook(f):
        cam = shots[0][1]
        for start, c in shots:
            if f >= start:
                cam = c
        bpy.context.scene.camera = cam

    FRAME_HOOKS.append(hook)
    hook(1)


def seconds(t):
    """Seconds -> frame number (frame 1 = t 0)."""
    return 1 + int(round(t * bpy.context.scene.render.fps))


def track_positions(names, frames):
    """Screen positions (1080x1920 px) of objects on each frame, for labels drawn in the finish step."""
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    out = {n: [] for n in names}
    for f in frames:
        scene.frame_set(f)
        for hook in FRAME_HOOKS:
            hook(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = scene.camera.evaluated_get(dg)
        for n in names:
            ob = bpy.data.objects[n].evaluated_get(dg)
            p = world_to_camera_view(scene, cam, ob.matrix_world.translation)
            out[n].append([round(p.x * WIDTH, 1), round((1.0 - p.y) * HEIGHT, 1), round(p.z, 2)])
    return out


def render_output(output_mp4="output/raw_3d.mp4"):
    """Kept for older generated scripts: renders all frames to output/frames/."""
    scene = bpy.context.scene
    render_frames(os.path.join(os.path.dirname(os.path.abspath(output_mp4)), "frames"),
                  list(range(scene.frame_start, scene.frame_end + 1)))
