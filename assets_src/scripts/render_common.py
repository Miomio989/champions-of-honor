"""
Shared Blender 3D Scene, Painterly Material, Cinematic Lighting, 2D Leaf-Card Shader,
Post-Grading & Uniform Isometric Camera Module for Champions of Honor (v0.02).

Guarantees identical 2:1 isometric projection (64x32 px per 1x1 Blender unit tile),
cinematic Frazetta / King's Bounty / HoMM3 sunlit lighting, deep AO crevice shading,
translucent alpha-cutout 2D foliage cards, and crisp shadow-catcher ground shadows.
"""
import os
import math
import bpy
from mathutils import Vector, Euler
import numpy as np
from PIL import Image, ImageFilter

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
    scene.cycles.samples = 28
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    # Crucial for layered 2D sprite-based alpha-cutout foliage canopies!
    scene.cycles.transparent_max_bounces = 20
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.compression = 15

    # Vibrant cinematic high-fantasy transform (Filmic Medium High Contrast)
    try:
        scene.view_settings.view_transform = 'Filmic'
        scene.view_settings.look = 'Medium High Contrast'
        scene.view_settings.exposure = 0.22
    except Exception:
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = 0.10
    scene.view_settings.gamma = 1.0
    return scene


def setup_uniform_lighting(scene):
    """
    Vibrant cinematic HoMM3 / King's Bounty / Frank Frazetta outdoor golden-hour lighting:
    - Key Sun from NW/West casting crisp grounded shadows SE
    - Rich cerulean-to-warm-horizon sky dome so shadow cavities glow cool sapphire-indigo
    - Subtle warm-amber rim sun + sky fill so dark silhouettes stay readable at 480p & 720p
    """
    world = bpy.data.worlds.new("CoH_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.72

    tex_coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.34, 0.42, 0.36, 1.0)   # warm meadow bounce below
    e_mid = ramp.color_ramp.elements.new(0.48)
    e_mid.color = (0.76, 0.84, 0.96, 1.0)                         # luminous horizon
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.36, 0.56, 0.92, 1.0)   # rich fantasy sky zenith

    links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Primary Key Sun (golden afternoon sun from NW shining SE)
    sun_data = bpy.data.lights.new("Sun_Key", type='SUN')
    sun_data.energy = 4.2
    sun_data.color = (1.0, 0.92, 0.76)
    sun_data.angle = math.radians(3.4)
    sun_obj = bpy.data.objects.new("Sun_Key", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(34), math.radians(14), math.radians(-124)), 'XYZ')

    # Cool Azure Sky Fill from SE (keeps shaded faces painterly instead of muddy black)
    fill_data = bpy.data.lights.new("Sun_Fill", type='SUN')
    fill_data.energy = 0.85
    fill_data.color = (0.68, 0.84, 1.0)
    fill_data.angle = math.radians(28.0)
    fill_obj = bpy.data.objects.new("Sun_Fill", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = Euler((math.radians(52), math.radians(-18), math.radians(52)), 'XYZ')

    # Heroic Golden Grazing Rim Light (separates silhouettes cleanly against dark foliage/terrain!)
    rim_data = bpy.data.lights.new("Sun_Rim", type='SUN')
    rim_data.energy = 1.05
    rim_data.color = (1.0, 0.84, 0.58)
    rim_data.angle = math.radians(12.0)
    rim_obj = bpy.data.objects.new("Sun_Rim", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.rotation_euler = Euler((math.radians(66), math.radians(8), math.radians(148)), 'XYZ')

    return sun_obj, fill_obj


def create_shadow_catcher(size=26.0, z=0.0):
    """Invisible Cycles shadow catcher ground plane for crisp baked isometric ground shadows."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, z))
    plane = bpy.context.active_object
    plane.name = "ShadowCatcher"
    plane.is_shadow_catcher = True
    mat = bpy.data.materials.new("ShadowCatcherMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.38, 0.22, 1.0)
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
    # Reuse or replace IsoCam cleanly
    old = bpy.data.objects.get("IsoCam")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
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

    tx, ty, tz = target
    elev = math.radians(30.0)
    horiz = dist * SQRT2
    cz = tz + horiz * math.tan(elev)
    cam_obj.location = Vector((tx + dist, ty - dist, cz))

    direction = Vector((tx, ty, tz)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return cam_obj


def setup_preview_camera(scene, res_x, res_y, location, target, lens=60.0):
    """Perspective camera for dramatic high-res T-pose / hero bust previews."""
    old = bpy.data.objects.get("PreviewCam")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.type = 'PERSP'
    cam_data.lens = lens
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    scene.render.resolution_percentage = 100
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
                      roughness=0.68, metallic=0.0, specular=0.42,
                      scale=(1.0, 1.0, 1.0), bump_strength=0.22,
                      emission_color=None, emission_strength=0.0,
                      ao_strength=0.38, ao_distance=0.45,
                      rim_boost=0.0, use_uv=False, clearcoat=0.0):
    """
    Create a painterly Blizzard / King's Bounty / Frazetta Cycles PBR material with:
    - Hand-painted Wacom brushstroke texture (Box or UV mapped)
    - Baked cavity Ambient Occlusion darkening for illustrated depth
    - Optional subtle Fresnel rim-sheen for metallic/oiled-skin heroic highlights
    - Crisp micro-bump from texture luminance
    """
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
    if "Clearcoat" in bsdf.inputs and clearcoat > 0.0:
        bsdf.inputs["Clearcoat"].default_value = clearcoat
        bsdf.inputs["Clearcoat Roughness"].default_value = 0.22

    color_socket = None
    if tex_file:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = scale
        if use_uv:
            links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
        else:
            links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.image = load_image_cached(tex_file)
        if not use_uv:
            tex_node.projection = 'BOX'
            tex_node.projection_blend = 0.25
        links.new(mapping.outputs["Vector"], tex_node.inputs["Vector"])

        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Fac"].default_value = 1.0
        mix.inputs["Color2"].default_value = tint
        links.new(tex_node.outputs["Color"], mix.inputs["Color1"])
        color_socket = mix.outputs["Color"]

        if bump_strength > 0.0:
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.045
            links.new(tex_node.outputs["Color"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        rgb = nodes.new("ShaderNodeRGB")
        rgb.outputs["Color"].default_value = tint
        color_socket = rgb.outputs["Color"]

    # Painterly cavity Ambient Occlusion glaze (darkens crevices like Wacom ink-wash!)
    if ao_strength > 0.0:
        ao = nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = ao_distance
        ao_ramp = nodes.new("ShaderNodeValToRGB")
        ao_ramp.color_ramp.elements[0].position = 0.12
        ao_ramp.color_ramp.elements[0].color = (0.28, 0.22, 0.34, 1.0)  # deep painterly indigo-umber shadow
        ao_ramp.color_ramp.elements[1].position = 0.92
        ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

        ao_mix = nodes.new("ShaderNodeMixRGB")
        ao_mix.blend_type = 'MULTIPLY'
        ao_mix.inputs["Fac"].default_value = ao_strength
        links.new(color_socket, ao_mix.inputs["Color1"])
        links.new(ao_ramp.outputs["Color"], ao_mix.inputs["Color2"])
        color_socket = ao_mix.outputs["Color"]

    # Optional heroic warm rim lift (oiled skin / burnished armor / velvet capes)
    if rim_boost > 0.0:
        lw = nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.38
        rim_mix = nodes.new("ShaderNodeMixRGB")
        rim_mix.blend_type = 'SCREEN'
        rim_mix.inputs["Fac"].default_value = rim_boost
        links.new(color_socket, rim_mix.inputs["Color1"])
        links.new(lw.outputs["Facing"], rim_mix.inputs["Fac"])
        rim_mix.inputs["Color2"].default_value = (0.95, 0.80, 0.56, 1.0)
        # Scale rim by rim_boost
        rim_scale = nodes.new("ShaderNodeMixRGB")
        rim_scale.blend_type = 'MIX'
        rim_scale.inputs["Fac"].default_value = rim_boost
        links.new(color_socket, rim_scale.inputs["Color1"])
        links.new(rim_mix.outputs["Color"], rim_scale.inputs["Color2"])
        color_socket = rim_scale.outputs["Color"]

    links.new(color_socket, bsdf.inputs["Base Color"])

    if emission_color is not None and emission_strength > 0.0:
        for _ek in ("Emission Color", "Emission"):   # Blender 4.x+ renamed the socket
            if _ek in bsdf.inputs:
                bsdf.inputs[_ek].default_value = (*emission_color[:3], 1.0)
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def make_leaf_card_mat(name, tex_file, tint=(1.0, 1.0, 1.0, 1.0),
                       translucency=0.28, roughness=0.58, bump_strength=0.14):
    """
    2D Sprite-Based Foliage Card Material for lush alpha-cutout trees!
    Combines hand-painted RGBA leaf cluster sprite + sunlit translucent leaf glow
    + clean alpha cutout so gnarled branches peek organically between leaf clusters.
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_node = nodes.new("ShaderNodeTexImage")
    tex_node.image = load_image_cached(tex_file)
    tex_node.extension = 'CLIP'
    links.new(tex_coord.outputs["UV"], tex_node.inputs["Vector"])

    # Slight per-card hue/brightness organic variation via Object Info Random!
    obj_info = nodes.new("ShaderNodeObjectInfo")
    hue_sat = nodes.new("ShaderNodeHueSaturation")
    hue_sat.inputs["Saturation"].default_value = 1.06
    # Map Random [0,1] -> Value [0.84, 1.16]
    val_map = nodes.new("ShaderNodeMapRange")
    val_map.inputs["From Min"].default_value = 0.0
    val_map.inputs["From Max"].default_value = 1.0
    val_map.inputs["To Min"].default_value = 0.84
    val_map.inputs["To Max"].default_value = 1.18
    links.new(obj_info.outputs["Random"], val_map.inputs["Value"])
    links.new(val_map.outputs["Result"], hue_sat.inputs["Value"])

    tint_mix = nodes.new("ShaderNodeMixRGB")
    tint_mix.blend_type = 'MULTIPLY'
    tint_mix.inputs["Fac"].default_value = 1.0
    tint_mix.inputs["Color2"].default_value = tint
    links.new(tex_node.outputs["Color"], tint_mix.inputs["Color1"])
    links.new(tint_mix.outputs["Color"], hue_sat.inputs["Color"])

    # Diffuse/Principled surface + warm sunlit Translucent leaf transmission
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.28
    links.new(hue_sat.outputs["Color"], bsdf.inputs["Base Color"])

    if bump_strength > 0.0:
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.03
        links.new(tex_node.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    transl = nodes.new("ShaderNodeBsdfTranslucent")
    # Sunlit warm lime-gold glow through backlit leaves
    sun_tint = nodes.new("ShaderNodeMixRGB")
    sun_tint.blend_type = 'MULTIPLY'
    sun_tint.inputs["Fac"].default_value = 1.0
    sun_tint.inputs["Color2"].default_value = (1.18, 1.15, 0.72, 1.0)
    links.new(hue_sat.outputs["Color"], sun_tint.inputs["Color1"])
    links.new(sun_tint.outputs["Color"], transl.inputs["Color"])

    leaf_mix = nodes.new("ShaderNodeMixShader")
    leaf_mix.inputs["Fac"].default_value = translucency
    links.new(bsdf.outputs["BSDF"], leaf_mix.inputs[1])
    links.new(transl.outputs["BSDF"], leaf_mix.inputs[2])

    # Crisp alpha-cutout transparency
    transp = nodes.new("ShaderNodeBsdfTransparent")
    alpha_mix = nodes.new("ShaderNodeMixShader")
    alpha_thresh = nodes.new("ShaderNodeMath")
    alpha_thresh.operation = 'GREATER_THAN'
    alpha_thresh.inputs[1].default_value = 0.32
    links.new(tex_node.outputs["Alpha"], alpha_thresh.inputs[0])
    links.new(alpha_thresh.outputs["Value"], alpha_mix.inputs["Fac"])
    links.new(transp.outputs["BSDF"], alpha_mix.inputs[1])
    links.new(leaf_mix.outputs["Shader"], alpha_mix.inputs[2])
    links.new(alpha_mix.outputs["Shader"], out.inputs["Surface"])

    mat.blend_method = 'CLIP'
    return mat


def postprocess_sprite(filepath, saturation=1.18, contrast=1.10, warmth=1.03,
                       sharpen_amount=0.45, shadow_crush=0.0):
    """
    Cinematic painterly 2D sprite finishing pass (HoMM3 / Diablo II / King's Bounty look):
    - Enhances color vibrancy, warm sunlit highlights & rich cool shadow separation
    - Applies crisp micro-detail sharpening ONLY on solid sprite pixels (keeping soft
      Cycles shadow-catcher ground shadows smooth and halo-free!)
    - Ensures crisp silhouette legibility at both 720p and 480p PS2-era display modes.
    """
    img = Image.open(filepath).convert("RGBA")
    arr = np.array(img, dtype=np.float32) / 255.0
    rgb = arr[..., :3]
    alpha = arr[..., 3]

    # Separate opaque object pixels from semi-transparent ground shadow pixels
    solid_mask = np.clip((alpha - 0.55) / 0.35, 0.0, 1.0)[..., None]

    # Subtle cinematic S-curve contrast on solid pixels
    graded = np.clip((rgb - 0.5) * contrast + 0.5, 0.0, 1.0)
    if shadow_crush > 0.0:
        graded = np.clip((graded - shadow_crush) / (1.0 - shadow_crush), 0.0, 1.0)

    # Rich fantasy saturation boost
    luma = (0.299 * graded[..., 0] + 0.587 * graded[..., 1] + 0.114 * graded[..., 2])[..., None]
    graded = np.clip(luma + (graded - luma) * saturation, 0.0, 1.0)

    # Golden sunlit highlights + subtle cool indigo shadow tint
    hi = np.clip((luma - 0.48) * 1.8, 0.0, 1.0)
    sh = np.clip((0.42 - luma) * 1.6, 0.0, 1.0)
    graded[..., 0] = np.clip(graded[..., 0] * (1.0 + (warmth - 1.0) * hi[..., 0] - 0.03 * sh[..., 0]), 0.0, 1.0)
    graded[..., 1] = np.clip(graded[..., 1] * (1.0 + (warmth - 1.0) * 0.45 * hi[..., 0]), 0.0, 1.0)
    graded[..., 2] = np.clip(graded[..., 2] * (1.0 - (warmth - 1.0) * 0.55 * hi[..., 0] + 0.06 * sh[..., 0]), 0.0, 1.0)

    # Crisp micro-detail unsharp mask restricted to solid sprite interiors
    if sharpen_amount > 0.0:
        pil_rgb = Image.fromarray((graded * 255.0).astype(np.uint8), "RGB")
        blur = np.array(pil_rgb.filter(ImageFilter.GaussianBlur(radius=0.85)), dtype=np.float32) / 255.0
        sharp = np.clip(graded + (graded - blur) * sharpen_amount, 0.0, 1.0)
        # Don't over-sharpen semi-transparent border pixels
        inner_mask = np.clip((alpha - 0.85) / 0.15, 0.0, 1.0)[..., None]
        graded = graded * (1.0 - inner_mask) + sharp * inner_mask

    # Blend graded solid sprite with clean untouched Cycles ground shadows
    out_rgb = rgb * (1.0 - solid_mask) + graded * solid_mask
    # Slightly tighten shadow catcher density for grounded cinematic weight
    out_a = alpha.copy()
    shadow_zone = (alpha > 0.02) & (alpha < 0.65)
    out_a[shadow_zone] = np.clip(out_a[shadow_zone] * 1.06, 0.0, 0.68)

    out = np.concatenate([
        np.clip(out_rgb * 255.0, 0, 255),
        np.clip(out_a[..., None] * 255.0, 0, 255)
    ], axis=-1).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(filepath, optimize=True)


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


def render_to(filepath, postprocess=True, **pp_kwargs):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    bpy.context.scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)
    if postprocess:
        postprocess_sprite(filepath, **pp_kwargs)
    print(f"Rendered: {filepath}")
