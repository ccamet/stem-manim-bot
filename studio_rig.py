import bpy
import math
import os


def set_input(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return


def _point_at(obj, target_empty):
    c = obj.constraints.new(type='TRACK_TO')
    c.target = target_empty
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'


def _configure_eevee(scene, fps, duration_sec):
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            scene.render.engine = eng
            break
        except Exception:
            pass

    eevee = scene.eevee
    for attr, val in (
        ('taa_render_samples', 24),
        ('use_bloom', True),
        ('bloom_threshold', 0.85),
        ('bloom_knee', 0.5),
        ('bloom_radius', 6.5),
        ('bloom_intensity', 0.09),
        ('use_ssr', True),
        ('use_ssr_refraction', True),
        ('use_ssr_halfres', False),
        ('ssr_quality', 0.5),
        ('use_gtao', True),
        ('gtao_distance', 1.2),
        ('use_soft_shadows', True),
        ('shadow_cube_size', '1024'),
        ('shadow_cascade_size', '1024'),
    ):
        try:
            setattr(eevee, attr, val)
        except Exception:
            pass

    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.fps = min(int(fps), 24)
    scene.frame_end = int(round(scene.render.fps * min(float(duration_sec), 10.0)))

    # Only use compositor glare if Blender 4.2+ removed native EEVEE bloom
    if not hasattr(eevee, 'use_bloom'):
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        rl = tree.nodes.new('CompositorNodeRLayers')
        glare = tree.nodes.new('CompositorNodeGlare')
        glare.glare_type = 'FOG_GLOW'
        glare.quality = 'LOW'
        glare.threshold = 1.1
        glare.size = 7
        glare.mix = -0.35
        comp = tree.nodes.new('CompositorNodeComposite')
        tree.links.new(rl.outputs['Image'], glare.inputs['Image'])
        tree.links.new(glare.outputs['Image'], comp.inputs['Image'])
    else:
        scene.use_nodes = False


def _configure_cycles_fallback(scene, fps, duration_sec):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 10
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.10
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_indirect = 4.0
    for attr, val in (
        ('time_limit', 1.0),
        ('caustics_reflective', False),
        ('caustics_refractive', False),
        ('use_denoising', True),
        ('denoiser', 'OPENIMAGEDENOISE'),
        ('denoising_input_passes', 'RGB'),
    ):
        try:
            setattr(scene.cycles, attr, val)
        except Exception:
            pass
    try:
        scene.render.use_persistent_data = True
    except Exception:
        pass
    scene.use_nodes = False
    scene.render.resolution_x = 432
    scene.render.resolution_y = 768
    scene.render.fps = 16
    scene.frame_end = int(round(16 * min(float(duration_sec), 8.0)))


def setup_studio(fps=24, duration_sec=10, style='grid_floor', floor_z=0.0, samples=24):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.render.resolution_percentage = 100

    engine_mode = os.environ.get('RENDER_ENGINE', 'EEVEE').upper()
    if engine_mode == 'CYCLES':
        _configure_cycles_fallback(scene, fps, duration_sec)
    else:
        _configure_eevee(scene, fps, duration_sec)

    # Cinematic tone-mapping
    for vt in ('AgX', 'Filmic'):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            pass
    for look in ('AgX - Punchy', 'AgX - High Contrast', 'High Contrast', 'None'):
        try:
            scene.view_settings.look = look
            break
        except Exception:
            pass

    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'

    # World lighting
    world = bpy.data.worlds.new('StudioWorld')
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    wl = world.node_tree.links
    wn.clear()
    wout = wn.new('ShaderNodeOutputWorld')

    if style == 'deep_space':
        tc = wn.new('ShaderNodeTexCoord')
        vor = wn.new('ShaderNodeTexVoronoi')
        vor.inputs['Scale'].default_value = 180.0
        cr = wn.new('ShaderNodeValToRGB')
        cr.color_ramp.elements[0].position = 0.0
        cr.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        cr.color_ramp.elements[1].position = 0.055
        cr.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        bg_stars = wn.new('ShaderNodeBackground')
        bg_stars.inputs['Strength'].default_value = 2.8
        bg_void = wn.new('ShaderNodeBackground')
        bg_void.inputs['Color'].default_value = (0.004, 0.008, 0.022, 1.0)
        bg_void.inputs['Strength'].default_value = 0.35
        add_sh = wn.new('ShaderNodeAddShader')
        wl.new(tc.outputs['Generated'], vor.inputs['Vector'])
        wl.new(vor.outputs['Distance'], cr.inputs['Fac'])
        wl.new(cr.outputs['Color'], bg_stars.inputs['Color'])
        wl.new(bg_stars.outputs['Background'], add_sh.inputs[0])
        wl.new(bg_void.outputs['Background'], add_sh.inputs[1])
        wl.new(add_sh.outputs['Shader'], wout.inputs['Surface'])

        sun_data = bpy.data.lights.new('SpaceSun', type='SUN')
        sun_data.energy = 5.5
        sun_data.angle = 0.025
        sun_data.color = (1.0, 0.96, 0.88)
        sun_obj = bpy.data.objects.new('SpaceSun', sun_data)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(52), math.radians(15), math.radians(-38))

        fill_data = bpy.data.lights.new('SpaceFill', type='AREA')
        fill_data.energy = 80.0
        fill_data.size = 12.0
        fill_data.color = (0.25, 0.55, 1.0)
        fill_obj = bpy.data.objects.new('SpaceFill', fill_data)
        scene.collection.objects.link(fill_obj)
        fill_obj.location = (-8.0, 7.0, 4.0)
        aim = bpy.data.objects.new('LightAim', None)
        scene.collection.objects.link(aim)
        aim.location = (0.0, 0.0, 0.0)
        _point_at(fill_obj, aim)
    else:
        bg = wn.new('ShaderNodeBackground')
        bg.inputs['Color'].default_value = (0.006, 0.010, 0.022, 1.0)
        bg.inputs['Strength'].default_value = 0.30
        wl.new(bg.outputs['Background'], wout.inputs['Surface'])

        bpy.ops.mesh.primitive_plane_add(size=60.0, location=(0.0, 0.0, floor_z))
        floor = bpy.context.active_object
        floor.name = 'ReflectiveGridFloor'
        fmat = bpy.data.materials.new('ObsidianGrid')
        fmat.use_nodes = True
        fn = fmat.node_tree.nodes
        fl = fmat.node_tree.links
        bsdf = fn.get('Principled BSDF')
        tc = fn.new('ShaderNodeTexCoord')
        brick = fn.new('ShaderNodeTexBrick')
        brick.offset = 0.0
        brick.squash = 1.0
        brick.inputs['Scale'].default_value = 1.0
        brick.inputs['Brick Width'].default_value = 1.0
        brick.inputs['Row Height'].default_value = 1.0
        brick.inputs['Mortar Size'].default_value = 0.016
        brick.inputs['Mortar Smooth'].default_value = 0.25
        brick.inputs['Color1'].default_value = (0.008, 0.011, 0.018, 1.0)
        brick.inputs['Color2'].default_value = (0.008, 0.011, 0.018, 1.0)
        brick.inputs['Mortar'].default_value = (0.18, 0.36, 0.50, 1.0)
        mr = fn.new('ShaderNodeMapRange')
        mr.inputs['To Min'].default_value = 0.12
        mr.inputs['To Max'].default_value = 0.40
        mul = fn.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = 0.85
        fl.new(tc.outputs['Object'], brick.inputs['Vector'])
        fl.new(brick.outputs['Color'], bsdf.inputs['Base Color'])
        fl.new(brick.outputs['Fac'], mr.inputs['Value'])
        fl.new(mr.outputs['Result'], bsdf.inputs['Roughness'])
        fl.new(brick.outputs['Fac'], mul.inputs[0])
        set_input(bsdf, ['Metallic'], 0.35)
        set_input(bsdf, ['Emission Color', 'Emission'], (0.20, 0.62, 0.90, 1.0))
        if 'Emission Strength' in bsdf.inputs:
            fl.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])
        floor.data.materials.append(fmat)

        aim = bpy.data.objects.new('StudioAim', None)
        scene.collection.objects.link(aim)
        aim.location = (0.0, 0.0, floor_z + 1.6)
        lights = [
            ('KeyLight', (6.5, -6.5, 8.5), 480.0, 5.5, (1.0, 0.96, 0.90)),
            ('RimCyan', (-7.0, 6.5, 6.0), 420.0, 5.0, (0.18, 0.78, 1.0)),
            ('FillViolet', (-6.0, -5.0, 3.8), 180.0, 6.5, (0.55, 0.35, 1.0)),
        ]
        for lname, loc, energy, size, col in lights:
            ld = bpy.data.lights.new(lname, type='AREA')
            ld.energy = energy
            ld.size = size
            ld.color = col
            lo = bpy.data.objects.new(lname, ld)
            scene.collection.objects.link(lo)
            lo.location = loc
            _point_at(lo, aim)

    return scene


def animate_orbit_camera(target=(0.0, 0.0, 1.2), radius=9.5, height=4.2, start_deg=-35, end_deg=55, lens=42, fstop=2.8):
    scene = bpy.context.scene
    tgt = bpy.data.objects.new('CamTarget', None)
    scene.collection.objects.link(tgt)
    tgt.location = target

    cam_data = bpy.data.cameras.new('MainCam')
    cam_data.lens = lens
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = tgt
    cam_data.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new('MainCam', cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    _point_at(cam, tgt)

    f_start, f_end = scene.frame_start, scene.frame_end
    steps = 12
    for i in range(steps + 1):
        t = i / steps
        frame = int(round(f_start + t * (f_end - f_start)))
        ang = math.radians(start_deg + t * (end_deg - start_deg))
        r = radius * (1.0 - 0.06 * math.sin(t * math.pi))
        z = target[2] + height + 0.45 * math.sin(t * math.pi * 2.0)
        cam.location = (target[0] + r * math.cos(ang), target[1] + r * math.sin(ang), z)
        cam.keyframe_insert(data_path='location', frame=frame)
    return cam, tgt


def make_glass_material(name, color=(0.35, 0.85, 1.0), roughness=0.06, ior=1.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    for attr, val in (('use_screen_refraction', True), ('refraction_depth', 0.25)):
        try:
            setattr(mat, attr, val)
        except Exception:
            pass
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    set_input(bsdf, ['Base Color'], (*color, 1.0))
    set_input(bsdf, ['Roughness'], roughness)
    set_input(bsdf, ['IOR'], ior)
    set_input(bsdf, ['Transmission Weight', 'Transmission'], 0.88)
    set_input(bsdf, ['Coat Weight', 'Clearcoat'], 0.6)
    return mat


def make_metal_material(name, color=(0.85, 0.72, 0.35), roughness=0.20, metallic=0.95):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    set_input(bsdf, ['Base Color'], (*color, 1.0))
    set_input(bsdf, ['Metallic'], metallic)
    set_input(bsdf, ['Roughness'], roughness)
    return mat


def make_emissive_material(name, color=(0.0, 0.95, 0.85), strength=8.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    set_input(bsdf, ['Base Color'], (*color, 1.0))
    set_input(bsdf, ['Roughness'], 0.25)
    set_input(bsdf, ['Emission Color', 'Emission'], (*color, 1.0))
    set_input(bsdf, ['Emission Strength'], strength)
    return mat


def make_planet_material(name, color1=(0.08, 0.28, 0.72), color2=(0.85, 0.74, 0.52), noise_scale=5.0, bump_strength=0.35, rim_color=(0.25, 0.68, 1.0)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    tc = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = noise_scale
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Roughness'].default_value = 0.6
    cr = nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.35
    cr.color_ramp.elements[0].color = (*color1, 1.0)
    cr.color_ramp.elements[1].position = 0.68
    cr.color_ramp.elements[1].color = (*color2, 1.0)
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = bump_strength
    lw = nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    pwr = nodes.new('ShaderNodeMath')
    pwr.operation = 'POWER'
    pwr.inputs[1].default_value = 3.2
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 2.4

    links.new(tc.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], cr.inputs['Fac'])
    links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(lw.outputs['Facing'], pwr.inputs[0])
    links.new(pwr.outputs['Value'], mul.inputs[0])
    set_input(bsdf, ['Roughness'], 0.55)
    set_input(bsdf, ['Emission Color', 'Emission'], (*rim_color, 1.0))
    if 'Emission Strength' in bsdf.inputs:
        links.new(mul.outputs['Value'], bsdf.inputs['Emission Strength'])
    return mat


def make_glowing_curve(name, points, color=(0.0, 0.95, 0.85), radius=0.035, strength=8.5, animate_draw=True, start_frame=1, end_frame=None):
    scene = bpy.context.scene
    cd = bpy.data.curves.new(name=name, type='CURVE')
    cd.dimensions = '3D'
    cd.bevel_depth = radius
    cd.bevel_resolution = 4
    cd.resolution_u = 6
    sp = cd.splines.new('POLY')
    sp.points.add(len(points) - 1)
    for i, pt in enumerate(points):
        sp.points[i].co = (float(pt[0]), float(pt[1]), float(pt[2]), 1.0)
    obj = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(obj)
    obj.data.materials.append(make_emissive_material(f'{name}_Mat', color=color, strength=strength))
    if animate_draw:
        ef = end_frame if end_frame is not None else int(scene.frame_end * 0.85)
        cd.bevel_factor_start = 0.0
        cd.bevel_factor_end = 0.25
        cd.keyframe_insert(data_path='bevel_factor_end', frame=start_frame)
        cd.bevel_factor_end = 1.0
        cd.keyframe_insert(data_path='bevel_factor_end', frame=ef)
    return obj


def make_3d_surface(name, func_uv, u_range=(-3.0, 3.0), v_range=(-3.0, 3.0), steps=44, material=None):
    verts, faces = [], []
    u0, u1 = u_range
    v0, v1 = v_range
    for i in range(steps + 1):
        u = u0 + (u1 - u0) * (i / steps)
        for j in range(steps + 1):
            v = v0 + (v1 - v0) * (j / steps)
            verts.append(tuple(float(c) for c in func_uv(u, v)))
    stride = steps + 1
    for i in range(steps):
        for j in range(steps):
            a = i * stride + j
            faces.append((a, a + 1, a + stride + 1, a + stride))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if material is not None:
        obj.data.materials.append(material)
    return obj


def render_output(output_mp4='output/raw_3d.mp4'):
    scene = bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(output_mp4)), exist_ok=True)
    if os.environ.get('RENDER_MODE', 'FULL') == 'TEST':
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.abspath('output/test_frame.png')
        scene.frame_set((scene.frame_start + scene.frame_end) // 2)
        bpy.ops.render.render(write_still=True)
    else:
        scene.render.image_settings.file_format = 'FFMPEG'
        scene.render.filepath = os.path.abspath(output_mp4)
        bpy.ops.render.render(animation=True)
