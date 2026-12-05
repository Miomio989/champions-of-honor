"""
Shared helpers for the v0.03 Sunscorch Desert asset pipeline (materials, mesh toolkit,
isometric sprite / multi-frame sheet renderer, meta merging, T-pose preview renderer).
"""
import os
import sys
import math
import json
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher, setup_iso_camera,
    setup_preview_camera, make_textured_mat, make_leaf_card_mat, set_smooth, add_bevel,
    add_subsurf, save_blend, postprocess_sprite, SPRITES_DIR, PREVIEW_DIR, TEX_DIR,
)
from build_pickups import add_prim, link_to, create_loft
from build_nature import build_branch_tube, add_curved_leaf_card, create_craggy_peak
from build_structures import add_pitched_roof

ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


def wanted(key):
    return (not ONLY) or key in ONLY


def make_desert_mats():
    M = make_textured_mat
    m = {}
    m["sand"] = M("D_Sand", "sand_dune.png", tint=(1.0, 0.97, 0.90, 1), roughness=0.97, specular=0.08,
                  scale=(1.3, 1.3, 1.3), bump_strength=0.22, ao_strength=0.20)
    m["rock_sand"] = M("D_RockSand", "sand_dune.png", tint=(0.95, 0.80, 0.62, 1), roughness=0.92,
                       scale=(2.2, 2.2, 2.2), bump_strength=0.9, ao_strength=0.6)
    m["red"] = M("D_RedStrata", "sandstone_red.png", tint=(0.86, 0.74, 0.70, 1), roughness=0.92, specular=0.12,
                 scale=(0.48, 0.48, 0.48), bump_strength=0.55, ao_strength=0.6)
    m["tan"] = M("D_TanBlocks", "sandstone_tan.png", tint=(1.05, 1.0, 0.92, 1), roughness=0.85,
                 scale=(1.3, 1.3, 1.3), bump_strength=0.30, ao_strength=0.5)
    m["tan_light"] = M("D_TanLight", "sandstone_tan.png", tint=(1.25, 1.18, 1.05, 1), roughness=0.8,
                       scale=(1.8, 1.8, 1.8), bump_strength=0.25, ao_strength=0.45)
    m["grey"] = M("D_PyramidStone", "pyramid_stone.png", tint=(1.0, 1.0, 1.02, 1), roughness=0.88,
                  scale=(1.15, 1.15, 1.15), bump_strength=0.40, ao_strength=0.55)
    m["grey_light"] = M("D_PyramidStair", "pyramid_stone.png", tint=(1.45, 1.4, 1.35, 1), roughness=0.85,
                        scale=(1.15, 1.15, 1.15), bump_strength=0.30, ao_strength=0.45)
    m["dark"] = M("D_DarkDoor", None, tint=(0.04, 0.03, 0.03, 1), roughness=0.9, ao_strength=0.0)
    m["bark"] = M("D_PalmBark", "palm_bark.png", tint=(1.0, 0.92, 0.84, 1), roughness=0.9,
                  scale=(1.5, 1.5, 1.5), bump_strength=0.5, ao_strength=0.5)
    m["frond"] = make_leaf_card_mat("D_PalmFrond", "palm_frond.png", tint=(0.66, 0.80, 0.52, 1),
                                    translucency=0.30, roughness=0.5, bump_strength=0.12)
    m["frond2"] = make_leaf_card_mat("D_PalmFrond2", "palm_frond.png", tint=(0.58, 0.72, 0.46, 1),
                                     translucency=0.26, roughness=0.55, bump_strength=0.12)
    m["marble"] = M("D_Marble", "marble_stone.png", tint=(0.92, 0.88, 0.80, 1), roughness=0.6, specular=0.4,
                    scale=(1.5, 1.5, 1.5), bump_strength=0.12, ao_strength=0.45)
    m["thatch"] = M("D_GoldThatch", "thatch_roof.png", tint=(1.25, 0.98, 0.52, 1), roughness=0.8,
                    scale=(1.8, 1.8, 1.8), bump_strength=0.45, ao_strength=0.5)
    m["plank"] = M("D_Plank", "wood_planks.png", tint=(0.8, 0.58, 0.40, 1), roughness=0.75,
                   scale=(2.2, 2.2, 2.2), bump_strength=0.3, ao_strength=0.5)
    m["water"] = M("D_Oasis", "water_azure.png", tint=(0.16, 0.70, 0.80, 1), roughness=0.10, specular=0.7,
                   scale=(1.6, 1.6, 1.6), bump_strength=0.18, ao_strength=0.0,
                   emission_color=(0.05, 0.40, 0.50), emission_strength=0.10)
    m["grass"] = M("D_OasisGrass", "grass_meadow.png", tint=(0.55, 0.74, 0.36, 1), roughness=0.9,
                   scale=(2.0, 2.0, 2.0), bump_strength=0.3, ao_strength=0.4)
    m["bush"] = M("D_OasisBush", "foliage_oak.png", tint=(0.55, 0.78, 0.45, 1), roughness=0.8,
                  scale=(2.5, 2.5, 2.5), bump_strength=0.35, ao_strength=0.5)
    m["gold"] = M("D_Gold", "gold_metal.png", tint=(1.0, 0.76, 0.30, 1), roughness=0.32, metallic=0.85,
                  scale=(2.0, 2.0, 2.0), bump_strength=0.12, ao_strength=0.3)
    m["glow"] = M("D_Window", None, tint=(1.0, 0.82, 0.42, 1), roughness=0.5, ao_strength=0.0,
                  emission_color=(1.0, 0.68, 0.24), emission_strength=1.5)
    m["steel"] = M("D_Steel", "marble_stone.png", tint=(0.62, 0.64, 0.70, 1), roughness=0.42, metallic=0.75,
                   scale=(1.4, 1.4, 1.4), bump_strength=0.1, ao_strength=0.3)
    m["steel_dark"] = M("D_SteelDark", "dark_iron_armor.png", tint=(0.55, 0.58, 0.68, 1), roughness=0.35, metallic=0.9,
                        scale=(2.0, 2.0, 2.0), bump_strength=0.2, ao_strength=0.4)
    m["purple"] = M("D_PurpleCloth", "sail_canvas.png", tint=(0.62, 0.22, 0.98, 1), roughness=0.8,
                    scale=(2.0, 2.0, 2.0), bump_strength=0.3, ao_strength=0.4, rim_boost=0.2)
    m["purple_dark"] = M("D_PurpleDark", "sail_canvas.png", tint=(0.36, 0.12, 0.62, 1), roughness=0.85,
                         scale=(2.0, 2.0, 2.0), bump_strength=0.3, ao_strength=0.5)
    m["star"] = M("D_Star", None, tint=(1.0, 0.92, 0.5, 1), roughness=0.3, ao_strength=0.0,
                  emission_color=(1.0, 0.85, 0.35), emission_strength=2.2)
    m["clover"] = M("D_Clover", None, tint=(0.04, 0.46, 0.10, 1), roughness=0.4, specular=0.5, ao_strength=0.3,
                    emission_color=(0.05, 0.5, 0.1), emission_strength=0.04)
    m["clover_stem"] = M("D_CloverStem", None, tint=(0.10, 0.52, 0.14, 1), roughness=0.5, ao_strength=0.2)
    m["sparkle"] = M("D_Sparkle", None, tint=(1.0, 0.95, 0.6, 1), roughness=0.1, ao_strength=0.0,
                     emission_color=(1.0, 0.9, 0.45), emission_strength=5.0)
    m["shield"] = M("D_ShieldFace", "shield_lion.png", tint=(1.0, 1.0, 1.0, 1), roughness=0.4, metallic=0.25,
                    use_uv=True, bump_strength=0.15, ao_strength=0.3)
    return m


def orb_material(name, color, strength):
    mat = make_textured_mat(name, None, tint=(*color, 1.0), roughness=0.08, specular=0.9, ao_strength=0.0,
                            emission_color=color, emission_strength=strength)
    return mat


def set_emission(mat, strength):
    b = mat.node_tree.nodes.get("Principled BSDF")
    if b and "Emission Strength" in b.inputs:
        b.inputs["Emission Strength"].default_value = strength


def merge_meta(path, new):
    meta = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    meta.update(new)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


def anchor_y_for(res_y, target_z):
    return int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))


def render_sprite(scene, col, out_dir, out_name, res_x, res_y, target_z, nframes=1, fps=8.0, anim_fn=None,
                  sat=1.24, con=1.14, warm=1.05, sharp=0.52):
    """Render one static sprite or an N-frame horizontal sheet with the shared iso camera."""
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    path = os.path.join(out_dir, out_name)
    tmp = "/tmp/coh_desert_frame.png"
    if nframes == 1:
        if anim_fn:
            anim_fn(0.0)
            bpy.context.view_layer.update()
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        postprocess_sprite(path, saturation=sat, contrast=con, warmth=warm, sharpen_amount=sharp)
    else:
        sheet = Image.new("RGBA", (res_x * nframes, res_y), (0, 0, 0, 0))
        for fi in range(nframes):
            anim_fn(fi / float(nframes))
            bpy.context.view_layer.update()
            scene.render.filepath = tmp
            bpy.ops.render.render(write_still=True)
            postprocess_sprite(tmp, saturation=sat, contrast=con, warmth=warm, sharpen_amount=sharp)
            sheet.paste(Image.open(tmp).convert("RGBA"), (fi * res_x, 0))
        sheet.save(path, optimize=True)
    col.hide_render = True
    info = {"file": out_name, "w": res_x, "h": res_y, "frames": nframes,
            "anchor_x": res_x // 2, "anchor_y": anchor_y_for(res_y, target_z)}
    if nframes > 1:
        info["fps"] = fps
    print(f"Rendered {out_name} ({res_x}x{res_y} x{nframes})")
    return info


def render_preview(scene, col, out_path, size=768, cam_loc=(0.0, -6.2, 1.5), cam_target=(0.0, 0.0, 0.95), lens=62.0):
    """Perspective preview render of a collection on a soft graded backdrop (textured, as in-game)."""
    col.hide_render = False
    scene.render.film_transparent = True
    setup_preview_camera(scene, size, size, cam_loc, cam_target, lens=lens)
    tmp = "/tmp/coh_preview_tmp.png"
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    postprocess_sprite(tmp, saturation=1.18, contrast=1.10, warmth=1.03, sharpen_amount=0.3)
    fg = Image.open(tmp).convert("RGBA")
    bg = Image.new("RGBA", fg.size)
    px = bg.load()
    for y in range(fg.size[1]):
        t = y / float(fg.size[1])
        c = (int(62 + 70 * t), int(56 + 52 * t), int(66 + 24 * t), 255)
        for x in range(fg.size[0]):
            px[x, y] = c
    bg.alpha_composite(fg)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bg.convert("RGB").save(out_path, optimize=True)
    col.hide_render = True
    print("Preview:", out_path)


def fade_material(src, name, z0, z1):
    """Copy a material and fade it to transparent below object-space height z0..z1 (soft dune edges)."""
    mat = src.copy()
    mat.name = name
    nt = mat.node_tree
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    link = out.inputs["Surface"].links[0]
    orig = link.from_socket
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = z0
    rng.inputs["From Max"].default_value = z1
    rng.clamp = True
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(rng.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(orig, mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat
