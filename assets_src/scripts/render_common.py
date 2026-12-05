"""
Shared Blender 3D Scene, Material, Lighting & Uniform Isometric Camera Module
for Champions of Honor.

Guarantees identical 2:1 isometric projection (64x32 px per 1x1 Blender unit tile),
uniform warm-sun + cool-sky lighting, and crisp shadow-catcher ground shadows
across EVERY single character, building, pickup, and nature sprite.
"""
import os
import math
import bpy
from mathutils import Vector, Euler

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_SRC_DIR = os.path.dirname(SCRIPTS_DIR)
REPO_ROOT = os.path.dirname(ASSETS_SRC_DIR)
TEX_DIR = os.path.join(ASSETS_SRC_DIR, "textures")
MODELS_DIR = os.path.join(ASSETS_SRC_DIR, "models")
SPRITES_DIR = os.path.join(REPO_ROOT, "assets", "sprites")
PREVIEW_DIR = os.path.join(REPO_ROOT, "visuals-preview")

TILE_W = 64
TILE_H = 32
SQRT2 = math.sqrt(2.0)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.compression = 15
    # Crisp vibrant 2000s HoMM / King's Bounty / Wesnoth color transform
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.08
    scene.view_settings.gamma = 1.0
    return scene


def setup_uniform_lighting(scene):
    """
    Uniform HoMM3 / Diablo II style sunlit outdoor lighting:
    - Key Sun from upper-left/NW casting crisp soft shadow toward SE
    - Soft cool-azure sky ambient world
    - Subtle warm bounce rim sun from opposite side so shadows stay painterly
    """
    world = bpy.data.worlds.new("CoH_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.64, 0.76, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.58

    # Primary Key Sun (from W/NW shining toward SE — matches champions.jpg!)
    sun_data = bpy.data.lights.new("Sun_Key", type='SUN')
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.95, 0.84)
    sun_data.angle = math.radians(4.5)  # soft painterly shadow edge
    sun_obj = bpy.data.objects.new("Sun_Key", sun_data)
    scene.collection.objects.link(sun_obj)
    # Point sun from NW-West down-right toward SE
    sun_obj.rotation_euler = Euler((math.radians(32), math.radians(14), math.radians(-122)), 'XYZ')

    # Gentle Fill Sun (from East/SE to lift dark shadow faces slightly)
    fill_data = bpy.data.lights.new("Sun_Fill", type='SUN')
    fill_data.energy = 0.65
    fill_data.color = (0.78, 0.86, 1.0)
    fill_data.angle = math.radians(25.0)
    fill_obj = bpy.data.objects.new("Sun_Fill", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = Euler((math.radians(55), math.radians(-20), math.radians(50)), 'XYZ')

    return sun_obj, fill_obj


def create_shadow_catcher(size=24.0, z=0.0):
    """Invisible Cycles shadow catcher ground plane for crisp baked isometric ground shadows."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, z))
    plane = bpy.context.active_object
    plane.name = "ShadowCatcher"
    plane.is_shadow_catcher = True
    # Slight diffuse neutral material so shadows look natural
    mat = bpy.data.materials.new("ShadowCatcherMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.35, 0.45, 0.25, 1.0)
        bsdf.inputs["Roughness"].default_value = 1.0
    plane.data.materials.append(mat)
    return plane


def setup_iso_camera(scene, res_x, res_y, target=(0.0, 0.0, 0.0), tile_px_w=TILE_W, dist=24.0):
    """
    Exact 2:1 orthographic isometric camera where:
      +X -> SE (down-right on screen)
      -Y -> SW (down-left on screen)
      +Z -> Up on screen
      1.0 Blender unit square = exactly tile_px_w x (tile_px_w/2) pixels!
    """
    cam_data = bpy.data.cameras.new("IsoCam")
    cam_data.type = 'ORTHO'
    cam_data.sensor_fit = 'HORIZONTAL'
    cam_data.ortho_scale = (float(res_x) / float(tile_px_w)) * SQRT2
    cam_data.clip_start = 0.1
    cam_data.clip_end = 200.0

    cam_obj = bpy.data.objects.new("IsoCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    scene.render.resolution_percentage = 100

    # Camera placed along (+1, -1) horizontal azimuth at 30 deg elevation
    tx, ty, tz = target
    elev = math.radians(30.0)
    horiz = dist * SQRT2
    cz = tz + horiz * math.tan(elev)
    cam_obj.location = Vector((tx + dist, ty - dist, cz))

    direction = Vector((tx, ty, tz)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return cam_obj


def setup_preview_camera(scene, res_x, res_y, location, target, lens=55.0):
    """Perspective camera for crisp high-res T-pose / character previews."""
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.type = 'PERSP'
    cam_data.lens = lens
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    cam_obj.location = Vector(location)
    direction = Vector(target) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return cam_obj


def load_image_cached(filename):
    path = os.path.join(TEX_DIR, filename)
    for img in bpy.data.images:
        if img.filepath == path or img.name == filename:
            return img
    img = bpy.data.images.load(path)
    img.name = filename
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_textured_mat(name, tex_file=None, tint=(1.0, 1.0, 1.0, 1.0),
                      roughness=0.72, metallic=0.0, specular=0.35,
                      scale=(1.0, 1.0, 1.0), bump_strength=0.18,
                      emission_color=None, emission_strength=0.0):
    """Create a rich Cycles PBR material using generated Box-mapped painterly texture."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = specular

    if tex_file:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = scale
        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.image = load_image_cached(tex_file)
        tex_node.projection = 'BOX'
        tex_node.projection_blend = 0.25
        links.new(mapping.outputs["Vector"], tex_node.inputs["Vector"])

        # Multiply by tint
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Fac"].default_value = 1.0
        mix.inputs["Color2"].default_value = tint
        links.new(tex_node.outputs["Color"], mix.inputs["Color1"])
        links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])

        if bump_strength > 0.0:
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.05
            links.new(tex_node.outputs["Color"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = tint

    if emission_color is not None and emission_strength > 0.0:
        if "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emission_color[:3], 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def set_smooth(obj, smooth=True):
    if obj.type != 'MESH':
        return
    for poly in obj.data.polygons:
        poly.use_smooth = smooth


def add_bevel(obj, width=0.02, segments=2):
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    return mod


def add_subsurf(obj, levels=1):
    mod = obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = levels
    mod.render_levels = levels
    return mod


def save_blend(filename):
    os.makedirs(MODELS_DIR, exist_ok=True)
    path = os.path.join(MODELS_DIR, filename)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print(f"Saved 3D model source: {path}")


def render_to(filepath):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.context.scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    print(f"Rendered: {filepath}")
