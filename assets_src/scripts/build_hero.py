#!/usr/bin/env python3
"""
Builds and rigs the 3D Hero Knight (T-Pose & Mounted Warhorse) in Blender,
saves assets_src/models/hero_knight.blend, and renders:
  - visuals-preview/hero_tpose.png (textured T-Pose character preview)
  - assets/sprites/hero/hero_portrait.png (HUD portrait)
  - assets/sprites/hero/hero_idle_sheet.png (8 directions x 6 frames)
  - assets/sprites/hero/hero_move_sheet.png (8 directions x 8 frames)
  - assets/sprites/hero/hero_meta.json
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
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, setup_preview_camera, make_textured_mat,
    set_smooth, save_blend, render_to,
    SPRITES_DIR, PREVIEW_DIR
)

HERO_DIR = os.path.join(SPRITES_DIR, "hero")
os.makedirs(HERO_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

DIRECTIONS = [
    ("N",  135.0),
    ("NE",  90.0),
    ("E",   45.0),
    ("SE",   0.0),
    ("S",  -45.0),
    ("SW", -90.0),
    ("W", -135.0),
    ("NW", 180.0),
]


def make_materials():
    mats = {}
    mats["steel"] = make_textured_mat(
        "Knight_Steel", tex_file="marble_stone.png",
        tint=(0.78, 0.83, 0.92, 1.0), roughness=0.25, metallic=0.84,
        scale=(2.2, 2.2, 2.2), bump_strength=0.05
    )
    mats["dark_steel"] = make_textured_mat(
        "Knight_DarkSteel", tex_file="marble_stone.png",
        tint=(0.42, 0.46, 0.54, 1.0), roughness=0.32, metallic=0.80,
        scale=(2.5, 2.5, 2.5), bump_strength=0.06
    )
    mats["gold"] = make_textured_mat(
        "Knight_Gold", tex_file="gold_metal.png",
        tint=(1.0, 0.88, 0.42, 1.0), roughness=0.24, metallic=0.90,
        scale=(2.5, 2.5, 2.5), bump_strength=0.04
    )
    mats["royal_blue"] = make_textured_mat(
        "Knight_RoyalBlue", tex_file="royal_blue_cloth.png",
        tint=(0.95, 0.98, 1.0, 1.0), roughness=0.65, metallic=0.04,
        scale=(1.8, 1.8, 1.8), bump_strength=0.10
    )
    mats["tunic_white"] = make_textured_mat(
        "Knight_TunicWhite", tex_file="marble_stone.png",
        tint=(0.96, 0.94, 0.88, 1.0), roughness=0.76, metallic=0.0,
        scale=(3.0, 3.0, 3.0), bump_strength=0.05
    )
    mats["leather_dark"] = make_textured_mat(
        "Knight_LeatherDark", tex_file="tree_bark.png",
        tint=(0.46, 0.27, 0.15, 1.0), roughness=0.52, metallic=0.06,
        scale=(3.0, 3.0, 3.0), bump_strength=0.08
    )
    mats["pants"] = make_textured_mat(
        "Knight_Pants", tex_file="royal_blue_cloth.png",
        tint=(0.24, 0.25, 0.30, 1.0), roughness=0.78, metallic=0.0,
        scale=(2.5, 2.5, 2.5), bump_strength=0.06
    )
    mats["skin"] = make_textured_mat(
        "Knight_Skin", tex_file=None,
        tint=(0.94, 0.69, 0.52, 1.0), roughness=0.52, metallic=0.0, specular=0.22
    )

    mats["hair"] = make_textured_mat(
        "Knight_Hair", tex_file="tree_bark.png",
        tint=(0.28, 0.16, 0.09, 1.0), roughness=0.62, metallic=0.0,
        scale=(5.0, 5.0, 5.0), bump_strength=0.12
    )
    mats["eye"] = make_textured_mat(
        "Knight_Eye", tex_file=None,
        tint=(0.08, 0.12, 0.22, 1.0), roughness=0.15, metallic=0.0
    )
    mats["eye_white"] = make_textured_mat(
        "Knight_EyeWhite", tex_file=None,
        tint=(0.95, 0.94, 0.92, 1.0), roughness=0.25, metallic=0.0
    )
    mats["horse_coat"] = make_textured_mat(
        "Horse_Palomino", tex_file="thatch_roof.png",
        tint=(0.98, 0.86, 0.66, 1.0), roughness=0.52, metallic=0.0,
        scale=(1.4, 1.4, 1.4), bump_strength=0.03
    )
    mats["horse_mane"] = make_textured_mat(
        "Horse_Mane", tex_file="thatch_roof.png",
        tint=(1.0, 0.94, 0.78, 1.0), roughness=0.60, metallic=0.0,
        scale=(3.2, 3.2, 3.2), bump_strength=0.10
    )
    mats["hoof"] = make_textured_mat(
        "Horse_Hoof", tex_file=None,
        tint=(0.15, 0.11, 0.09, 1.0), roughness=0.40, metallic=0.05
    )
    mats["flag_blue"] = make_textured_mat(
        "Flag_RoyalBlue", tex_file="royal_blue_cloth.png",
        tint=(0.22, 0.48, 1.0, 1.0), roughness=0.52, metallic=0.0,
        scale=(2.0, 2.0, 2.0), bump_strength=0.06,
        emission_color=(0.08, 0.20, 0.65), emission_strength=0.35
    )
    return mats


def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def parent_to_bone_exact(obj, arm_obj, bone_name):
    """Exact Blender bone-parenting preserving world transform without rotation drift."""
    bpy.context.view_layer.update()
    b = arm_obj.pose.bones[bone_name]
    bone_world = arm_obj.matrix_world @ b.matrix @ Matrix.Translation((0.0, b.length, 0.0))
    obj.parent = arm_obj
    obj.parent_type = 'BONE'
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = bone_world.inverted()


def add_part(col, name, prim, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1),
             mat=None, arm_obj=None, bone=None, smooth=True, **kwargs):
    if prim == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=kwargs.get("seg", 20), ring_count=kwargs.get("rings", 14), radius=1.0, location=loc)
    elif prim == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kwargs.get("verts", 18), radius=1.0, depth=1.0, location=loc)
    elif prim == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=kwargs.get("verts", 18), radius1=kwargs.get("r1", 1.0), radius2=kwargs.get("r2", 0.35), depth=1.0, location=loc)
    elif prim == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    elif prim == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=kwargs.get("R", 1.0), minor_radius=kwargs.get("r", 0.14), major_segments=22, minor_segments=10, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_euler = Euler(rot, 'XYZ')
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj, smooth)
    link_to_col(obj, col)
    if arm_obj is not None and bone is not None:
        parent_to_bone_exact(obj, arm_obj, bone)
    return obj


def add_curved_cape(col, name, arm_obj, bone, scale_factor, top_z, bot_z, top_x, bot_x,
                    top_w, bot_w, mat, gold_mat=None):
    """Build a sculpted draped fabric cape mesh with soft vertical folds."""
    bm = bmesh.new()
    nx, nz = 10, 6
    verts_grid = []
    for iz in range(nz + 1):
        tz = iz / float(nz)
        z = top_z * (1.0 - tz) + bot_z * tz
        w = top_w * (1.0 - tz) + bot_w * tz
        cx = top_x * (1.0 - tz) + bot_x * tz - 0.03 * math.sin(tz * math.pi)
        row = []
        for ix in range(nx + 1):
            tx = (ix / float(nx)) * 2.0 - 1.0  # -1..+1
            y = tx * w * 0.5
            # Natural curved wrap around shoulders & pleated ripple near hem
            arch = 0.05 * (1.0 - tx * tx) * (1.0 - 0.4 * tz)
            pleat = 0.025 * tz * math.cos(tx * math.pi * 3.0)
            x = cx - arch + pleat
            p = arm_obj.matrix_world @ Vector((x, y, z))
            row.append(bm.verts.new(p))
        verts_grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((
                verts_grid[iz][ix],
                verts_grid[iz][ix + 1],
                verts_grid[iz + 1][ix + 1],
                verts_grid[iz + 1][ix],
            ))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    set_smooth(obj, True)
    solid = obj.modifiers.new("Solidify", 'SOLIDIFY')
    solid.thickness = 0.022 * scale_factor
    parent_to_bone_exact(obj, arm_obj, bone)
    return obj


def build_knight_rig(col, mats, prefix="Knight", root_loc=(0, 0, 0), scale_factor=1.0):
    """
    Build a stylized Hero Knight in clean anatomical T-Pose facing +X.
    Standing height ~ 1.80 units before scale_factor.
    """
    arm_data = bpy.data.armatures.new(f"{prefix}_Armature")
    arm_obj = bpy.data.objects.new(f"{prefix}_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.location = Vector(root_loc)
    arm_obj.scale = Vector((scale_factor, scale_factor, scale_factor))
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def mk_bone(name, head, tail, parent_name=None, connect=False, roll_vec=(0, 1, 0)):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.align_roll(Vector(roll_vec))
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connect
        return b

    # Spine & Head (local +Z aligned to +Y -> Z rotation pitches forward/back!)
    mk_bone("pelvis", (0, 0, 0.92), (0, 0, 1.06))
    mk_bone("spine",  (0, 0, 1.06), (0, 0, 1.24), "pelvis", True)
    mk_bone("chest",  (0, 0, 1.24), (0, 0, 1.48), "spine", True)
    mk_bone("neck",   (0, 0, 1.48), (0, 0, 1.56), "chest", True)
    mk_bone("head",   (0, 0, 1.56), (0, 0, 1.80), "neck", True)

    # Arms (strict T-Pose out along +Y left and -Y right; local +Z aligned to +Z up)
    for side, s in [("L", 1.0), ("R", -1.0)]:
        mk_bone(f"shoulder_{side}",  (0, s * 0.14, 1.42), (0, s * 0.25, 1.42), "chest", False, (0, 0, 1))
        mk_bone(f"upper_arm_{side}", (0, s * 0.25, 1.42), (0, s * 0.55, 1.42), f"shoulder_{side}", True, (0, 0, 1))
        mk_bone(f"forearm_{side}",   (0, s * 0.55, 1.42), (0, s * 0.82, 1.42), f"upper_arm_{side}", True, (0, 0, 1))
        mk_bone(f"hand_{side}",      (0, s * 0.82, 1.42), (0, s * 0.94, 1.42), f"forearm_{side}", True, (0, 0, 1))

    # Legs (local +Z aligned to +Y -> local Z rotation swings leg forward/back!)
    for side, s in [("L", 1.0), ("R", -1.0)]:
        mk_bone(f"thigh_{side}", (0, s * 0.125, 0.92), (0, s * 0.125, 0.49), "pelvis", False, (0, 1, 0))
        mk_bone(f"shin_{side}",  (0, s * 0.125, 0.49), (0, s * 0.125, 0.09), f"thigh_{side}", True, (0, 1, 0))
        mk_bone(f"foot_{side}",  (0, s * 0.125, 0.09), (0.16, s * 0.125, 0.03), f"shin_{side}", True, (0, 1, 0))

    # Royal Cape hanging behind -X
    mk_bone("cape_top", (-0.14, 0, 1.44), (-0.20, 0, 1.02), "chest", False, (0, 1, 0))
    mk_bone("cape_bot", (-0.20, 0, 1.02), (-0.26, 0, 0.52), "cape_top", True, (0, 1, 0))

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()

    def attach(name, prim, local_loc, rot=(0, 0, 0), scale=(1, 1, 1), mat=None, bone="pelvis", **kw):
        wloc = arm_obj.matrix_world @ Vector(local_loc)
        wscale = tuple(v * scale_factor for v in scale)
        return add_part(col, f"{prefix}_{name}", prim, loc=wloc, rot=rot, scale=wscale,
                        mat=mat, arm_obj=arm_obj, bone=bone, **kw)

    # Pelvis, armored belt, royal tabard & tassets
    attach("Pelvis", "sphere", (0, 0, 0.95), scale=(0.155, 0.205, 0.13), mat=mats["tunic_white"], bone="pelvis")
    attach("Belt", "cyl", (0, 0, 1.03), scale=(0.165, 0.215, 0.075), mat=mats["leather_dark"], bone="pelvis")
    attach("BeltBuckle", "cube", (0.165, 0, 1.03), scale=(0.035, 0.095, 0.085), mat=mats["gold"], bone="pelvis")
    attach("TabardFront", "cube", (0.135, 0, 0.80), rot=(0, -0.08, 0), scale=(0.035, 0.20, 0.36), mat=mats["royal_blue"], bone="pelvis")
    attach("TabardGoldTrim", "cube", (0.142, 0, 0.63), rot=(0, -0.08, 0), scale=(0.04, 0.21, 0.045), mat=mats["gold"], bone="pelvis")
    for s in [1.0, -1.0]:
        attach(f"Tasset_{'L' if s>0 else 'R'}", "cube", (0.04, s * 0.17, 0.86), rot=(s * 0.22, -0.08, 0), scale=(0.14, 0.045, 0.20), mat=mats["steel"], bone="pelvis")

    # Scabbarded Knight Longsword at left hip
    attach("SwordScabbard", "cyl", (-0.06, 0.22, 0.72), rot=(0.16, 0.68, 0.08), scale=(0.024, 0.038, 0.72), mat=mats["leather_dark"], bone="pelvis")
    attach("SwordChape", "cone", (-0.28, 0.27, 0.44), rot=(0.16, 0.68 + math.pi, 0.08), scale=(0.028, 0.038, 0.12), mat=mats["gold"], bone="pelvis")
    attach("SwordCrossguard", "cube", (0.15, 0.23, 0.99), rot=(0.16, 0.68, 0.08), scale=(0.035, 0.22, 0.035), mat=mats["gold"], bone="pelvis")
    attach("SwordGrip", "cyl", (0.21, 0.24, 1.06), rot=(0.16, 0.68, 0.08), scale=(0.022, 0.022, 0.16), mat=mats["leather_dark"], bone="pelvis")
    attach("SwordPommel", "sphere", (0.27, 0.25, 1.13), scale=(0.038, 0.038, 0.038), mat=mats["gold"], bone="pelvis")

    # Sculpted Heroic Torso & Steel Breastplate
    attach("Waist", "cone", (0, 0, 1.14), scale=(0.145, 0.185, 0.22), mat=mats["steel"], bone="spine", r1=0.92, r2=1.12)
    attach("Cuirass", "cone", (0.005, 0, 1.35), scale=(0.175, 0.235, 0.28), mat=mats["steel"], bone="chest", r1=0.86, r2=1.10)
    attach("ChestPec", "sphere", (0.04, 0, 1.37), scale=(0.155, 0.215, 0.145), mat=mats["steel"], bone="chest")
    attach("ChestEmblem", "cone", (0.175, 0, 1.36), rot=(0, math.radians(90), 0), scale=(0.095, 0.085, 0.06), mat=mats["gold"], bone="chest", r1=1.0, r2=0.15)
    attach("Gorget", "torus", (0.01, 0, 1.48), scale=(0.125, 0.145, 0.085), mat=mats["gold"], bone="chest", R=1.0, r=0.15)
    for s in [1.0, -1.0]:
        attach(f"CapeClasp_{'L' if s>0 else 'R'}", "sphere", (0.085, s * 0.155, 1.45), scale=(0.042, 0.042, 0.028), mat=mats["gold"], bone="chest")

    # Neck & Noble Bareheaded Knight Head (matches champions.jpg!)
    attach("Neck", "cyl", (0, 0, 1.52), scale=(0.064, 0.064, 0.12), mat=mats["skin"], bone="neck")
    attach("Head", "sphere", (0.01, 0, 1.665), scale=(0.115, 0.098, 0.135), mat=mats["skin"], bone="head")
    attach("Jaw", "sphere", (0.032, 0, 1.590), scale=(0.085, 0.074, 0.068), mat=mats["skin"], bone="head")
    attach("Nose", "cone", (0.118, 0, 1.652), rot=(0, math.radians(82), 0), scale=(0.022, 0.020, 0.045), mat=mats["skin"], bone="head")
    for side, s in [("L", 1.0), ("R", -1.0)]:
        attach(f"Ear_{side}", "sphere", (0.00, s * 0.098, 1.655), scale=(0.024, 0.016, 0.034), mat=mats["skin"], bone="head")
        attach(f"EyeWhite_{side}", "sphere", (0.096, s * 0.038, 1.678), scale=(0.016, 0.020, 0.014), mat=mats["eye_white"], bone="head")
        attach(f"EyePupil_{side}", "sphere", (0.108, s * 0.039, 1.678), scale=(0.009, 0.011, 0.010), mat=mats["eye"], bone="head")
        attach(f"Brow_{side}", "cube", (0.104, s * 0.038, 1.700), rot=(s * 0.14, 0, 0), scale=(0.020, 0.040, 0.010), mat=mats["hair"], bone="head")
    # Stylized noble swept dark-brown hair & neat trimmed beard
    attach("HairCrown", "sphere", (-0.015, 0, 1.715), scale=(0.126, 0.112, 0.105), mat=mats["hair"], bone="head")
    attach("HairFront", "sphere", (0.045, 0, 1.755), scale=(0.092, 0.096, 0.052), mat=mats["hair"], bone="head")
    attach("HairBack", "sphere", (-0.065, 0, 1.630), scale=(0.088, 0.102, 0.112), mat=mats["hair"], bone="head")
    for s in [1.0, -1.0]:
        attach(f"HairSide_{'L' if s>0 else 'R'}", "sphere", (-0.012, s * 0.088, 1.670), scale=(0.082, 0.042, 0.088), mat=mats["hair"], bone="head")
    attach("Beard", "sphere", (0.046, 0, 1.576), scale=(0.074, 0.066, 0.040), mat=mats["hair"], bone="head")
    attach("Mouth", "cube", (0.105, 0, 1.612), scale=(0.018, 0.042, 0.009), mat=mats["leather_dark"], bone="head")

    # Arms + Sculpted Layered Pauldrons + White Linen Sleeves + Steel Bracers & Gauntlets
    for side, s in [("L", 1.0), ("R", -1.0)]:
        attach(f"Pauldron_{side}", "sphere", (0, s * 0.25, 1.445), scale=(0.125, 0.125, 0.105), mat=mats["steel"], bone=f"shoulder_{side}")
        attach(f"PauldronTrim_{side}", "torus", (0, s * 0.28, 1.385), rot=(s * math.radians(-18), 0, 0), scale=(0.112, 0.112, 0.065), mat=mats["gold"], bone=f"shoulder_{side}", R=1.0, r=0.12)
        attach(f"UpperArm_{side}", "cyl", (0, s * 0.40, 1.42), rot=(math.radians(90), 0, 0), scale=(0.068, 0.068, 0.30), mat=mats["tunic_white"], bone=f"upper_arm_{side}")
        attach(f"Elbow_{side}", "sphere", (0, s * 0.55, 1.42), scale=(0.065, 0.065, 0.065), mat=mats["steel"], bone=f"forearm_{side}")
        attach(f"Forearm_{side}", "cone", (0, s * 0.685, 1.42), rot=(s * math.radians(-90), 0, 0), scale=(0.062, 0.062, 0.27), mat=mats["steel"], bone=f"forearm_{side}", r1=1.05, r2=0.78)
        attach(f"WristGold_{side}", "torus", (0, s * 0.80, 1.42), rot=(math.radians(90), 0, 0), scale=(0.055, 0.055, 0.05), mat=mats["gold"], bone=f"forearm_{side}", R=1.0, r=0.16)
        attach(f"Hand_{side}", "sphere", (0, s * 0.87, 1.42), scale=(0.052, 0.072, 0.040), mat=mats["leather_dark"], bone=f"hand_{side}")

    # Legs + Thighs + Steel Kneecops + Cuffed Riding Boots
    for side, s in [("L", 1.0), ("R", -1.0)]:
        attach(f"Thigh_{side}", "cone", (0, s * 0.125, 0.71), scale=(0.095, 0.095, 0.44), mat=mats["pants"], bone=f"thigh_{side}", r1=0.78, r2=1.12)
        attach(f"Knee_{side}", "sphere", (0.025, s * 0.125, 0.49), scale=(0.076, 0.074, 0.076), mat=mats["steel"], bone=f"shin_{side}")
        attach(f"Boot_{side}", "cone", (0, s * 0.125, 0.29), scale=(0.078, 0.078, 0.40), mat=mats["leather_dark"], bone=f"shin_{side}", r1=0.75, r2=1.08)
        attach(f"BootCuff_{side}", "torus", (0, s * 0.125, 0.46), scale=(0.084, 0.084, 0.07), mat=mats["gold"], bone=f"shin_{side}", R=1.0, r=0.14)
        attach(f"Foot_{side}", "sphere", (0.065, s * 0.125, 0.062), scale=(0.132, 0.068, 0.058), mat=mats["leather_dark"], bone=f"foot_{side}")

    # Sculpted Draped Royal Blue Cape (2-stage rigged cloak!)
    add_curved_cape(col, f"{prefix}_CapeUpper", arm_obj, "cape_top", scale_factor,
                    top_z=1.45, bot_z=1.00, top_x=-0.12, bot_x=-0.20,
                    top_w=0.42, bot_w=0.56, mat=mats["royal_blue"])
    add_curved_cape(col, f"{prefix}_CapeLower", arm_obj, "cape_bot", scale_factor,
                    top_z=1.02, bot_z=0.50, top_x=-0.20, bot_x=-0.28,
                    top_w=0.56, bot_w=0.70, mat=mats["royal_blue"])
    add_curved_cape(col, f"{prefix}_CapeHem", arm_obj, "cape_bot", scale_factor,
                    top_z=0.55, bot_z=0.49, top_x=-0.27, bot_x=-0.29,
                    top_w=0.69, bot_w=0.71, mat=mats["gold"])

    return arm_obj


def build_horse_rig(col, mats, prefix="Horse", scale_factor=1.0):
    """
    Build a fully rigged Palomino Warhorse facing +X with royal blue saddlecloth,
    saddle, bridle, and waving royal blue player pennant banner!
    """
    arm_data = bpy.data.armatures.new(f"{prefix}_Armature")
    arm_obj = bpy.data.objects.new(f"{prefix}_Rig", arm_data)
    col.objects.link(arm_obj)
    arm_obj.scale = Vector((scale_factor, scale_factor, scale_factor))
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def mk(name, head, tail, parent=None, connect=False, roll_vec=(0, 1, 0)):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.align_roll(Vector(roll_vec))
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    mk("body",   (-0.48, 0, 0.90), (0.48, 0, 0.92), None, False, (0, 1, 0))
    mk("neck",   (0.38, 0, 0.98),  (0.68, 0, 1.38), "body", False, (0, 1, 0))
    mk("head",   (0.68, 0, 1.38),  (0.98, 0, 1.22), "neck", True, (0, 1, 0))
    mk("tail_1", (-0.56, 0, 0.94), (-0.78, 0, 0.68), "body", False, (0, 1, 0))
    mk("tail_2", (-0.78, 0, 0.68), (-0.86, 0, 0.34), "tail_1", True, (0, 1, 0))

    legs = [
        ("FL",  0.34,  0.155),
        ("FR",  0.34, -0.155),
        ("BL", -0.38,  0.165),
        ("BR", -0.38, -0.165),
    ]
    for lname, lx, ly in legs:
        mk(f"{lname}_up", (lx, ly, 0.78), (lx, ly, 0.42), "body", False, (0, 1, 0))
        mk(f"{lname}_lo", (lx, ly, 0.42), (lx, ly, 0.04), f"{lname}_up", True, (0, 1, 0))

    # Iconic waving Royal Blue Pennant above Hero (local +Z up -> Z rotation waves flag side to side!)
    mk("flag_pole",    (-0.22, 0.0, 1.05), (-0.22, 0.0, 2.38), "body", False, (0, 1, 0))
    mk("flag_cloth_1", (-0.22, 0.0, 2.26), (-0.54, 0.0, 2.24), "flag_pole", False, (0, 0, 1))
    mk("flag_cloth_2", (-0.54, 0.0, 2.24), (-0.90, 0.0, 2.20), "flag_cloth_1", True, (0, 0, 1))

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()

    def attach(name, prim, local_loc, rot=(0, 0, 0), scale=(1, 1, 1), mat=None, bone="body", **kw):
        wloc = arm_obj.matrix_world @ Vector(local_loc)
        wscale = tuple(v * scale_factor for v in scale)
        return add_part(col, f"{prefix}_{name}", prim, loc=wloc, rot=rot, scale=wscale,
                        mat=mat, arm_obj=arm_obj, bone=bone, **kw)

    # Muscular Palomino Warhorse Body
    attach("Barrel", "sphere", (0.0, 0, 0.89), scale=(0.56, 0.255, 0.265), mat=mats["horse_coat"], bone="body")
    attach("Chest", "sphere", (0.35, 0, 0.90), scale=(0.28, 0.245, 0.265), mat=mats["horse_coat"], bone="body")
    attach("Haunches", "sphere", (-0.36, 0, 0.91), scale=(0.30, 0.255, 0.265), mat=mats["horse_coat"], bone="body")
    attach("Withers", "sphere", (0.28, 0, 1.08), scale=(0.18, 0.16, 0.12), mat=mats["horse_coat"], bone="body")

    # Royal Blue Caparison / Saddlecloth with Gold Trim
    attach("CaparisonRear", "sphere", (-0.26, 0, 0.91), scale=(0.38, 0.278, 0.275), mat=mats["royal_blue"], bone="body")
    attach("CaparisonTrim", "torus", (-0.26, 0, 0.72), scale=(0.37, 0.275, 0.06), mat=mats["gold"], bone="body", R=1.0, r=0.07)
    attach("SaddleBase", "sphere", (0.02, 0, 1.09), scale=(0.24, 0.23, 0.10), mat=mats["leather_dark"], bone="body")
    attach("SaddleCantle", "cube", (-0.15, 0, 1.18), rot=(0, 0.35, 0), scale=(0.07, 0.24, 0.13), mat=mats["leather_dark"], bone="body")
    attach("SaddlePommel", "cube", (0.19, 0, 1.16), rot=(0, -0.32, 0), scale=(0.065, 0.21, 0.11), mat=mats["gold"], bone="body")
    attach("GirthStrap", "torus", (0.04, 0, 0.89), rot=(0, math.radians(90), 0), scale=(0.27, 0.27, 0.06), mat=mats["leather_dark"], bone="body", R=1.0, r=0.08)

    # Arched Neck & Flowing Mane
    attach("Neck", "cone", (0.51, 0, 1.17), rot=(0, math.radians(34), 0), scale=(0.175, 0.14, 0.54), mat=mats["horse_coat"], bone="neck", r1=1.22, r2=0.70)
    attach("Mane1", "sphere", (0.41, 0, 1.26), rot=(0, math.radians(32), 0), scale=(0.085, 0.068, 0.28), mat=mats["horse_mane"], bone="neck")
    attach("Mane2", "sphere", (0.53, 0, 1.40), rot=(0, math.radians(24), 0), scale=(0.085, 0.065, 0.20), mat=mats["horse_mane"], bone="neck")

    # Horse Head, Muzzle, Ears, Bridle
    attach("Cranium", "sphere", (0.70, 0, 1.38), scale=(0.155, 0.115, 0.125), mat=mats["horse_coat"], bone="head")
    attach("Muzzle", "cone", (0.88, 0, 1.27), rot=(0, math.radians(118), 0), scale=(0.095, 0.082, 0.34), mat=mats["horse_coat"], bone="head", r1=1.08, r2=0.66)
    attach("NoseTip", "sphere", (1.00, 0, 1.21), scale=(0.072, 0.064, 0.060), mat=mats["leather_dark"], bone="head")
    for s in [1.0, -1.0]:
        attach(f"Ear_{'L' if s>0 else 'R'}", "cone", (0.67, s * 0.068, 1.51), rot=(s * 0.20, 0.15, 0), scale=(0.036, 0.025, 0.12), mat=mats["horse_coat"], bone="head", r1=1.0, r2=0.12)
        attach(f"HorseEye_{'L' if s>0 else 'R'}", "sphere", (0.76, s * 0.092, 1.38), scale=(0.021, 0.018, 0.021), mat=mats["eye"], bone="head")
    attach("BridleNose", "torus", (0.89, 0, 1.27), rot=(0, math.radians(118), 0), scale=(0.088, 0.082, 0.042), mat=mats["leather_dark"], bone="head", R=1.0, r=0.14)
    attach("BridleBrow", "torus", (0.72, 0, 1.39), rot=(0, math.radians(55), 0), scale=(0.115, 0.115, 0.042), mat=mats["gold"], bone="head", R=1.0, r=0.10)

    # Flowing Ivory Tail
    attach("Tail1", "cone", (-0.66, 0, 0.82), rot=(0, math.radians(38), 0), scale=(0.082, 0.082, 0.34), mat=mats["horse_mane"], bone="tail_1", r1=0.72, r2=1.18)
    attach("Tail2", "cone", (-0.82, 0, 0.51), rot=(0, math.radians(15), 0), scale=(0.092, 0.085, 0.38), mat=mats["horse_mane"], bone="tail_2", r1=1.02, r2=0.22)

    # 4 Articulated Legs with Joints & Hooves
    for lname, lx, ly in legs:
        attach(f"{lname}_Upper", "cone", (lx, ly, 0.60), scale=(0.086, 0.076, 0.38), mat=mats["horse_coat"], bone=f"{lname}_up", r1=0.68, r2=1.22)
        attach(f"{lname}_Knee", "sphere", (lx, ly, 0.42), scale=(0.062, 0.058, 0.062), mat=mats["horse_coat"], bone=f"{lname}_lo")
        attach(f"{lname}_Lower", "cyl", (lx, ly, 0.23), scale=(0.050, 0.048, 0.34), mat=mats["horse_coat"], bone=f"{lname}_lo")
        attach(f"{lname}_Hoof", "cone", (lx + 0.01, ly, 0.05), scale=(0.068, 0.062, 0.10), mat=mats["hoof"], bone=f"{lname}_lo", r1=1.12, r2=0.80)

    # Iconic HoMM Royal Blue Pennant Banner rising cleanly above Hero
    attach("FlagPole", "cyl", (-0.22, 0, 1.72), scale=(0.020, 0.020, 1.36), mat=mats["leather_dark"], bone="flag_pole")
    attach("FlagFinial", "sphere", (-0.22, 0, 2.41), scale=(0.048, 0.048, 0.058), mat=mats["gold"], bone="flag_pole")
    attach("FlagCloth1", "cube", (-0.38, 0, 2.25), scale=(0.34, 0.028, 0.24), mat=mats["flag_blue"], bone="flag_cloth_1")
    attach("FlagCloth2", "cone", (-0.72, 0, 2.22), rot=(0, math.radians(-90), 0), scale=(0.125, 0.024, 0.36), mat=mats["flag_blue"], bone="flag_cloth_2", r1=1.0, r2=0.08)

    return arm_obj


def pose_knight_mounted(knight_rig):
    """Put the Knight_Rig cleanly seated in the warhorse saddle gripping reins."""
    pb = knight_rig.pose.bones
    for b in pb:
        b.rotation_mode = 'XYZ'

    # Slight heroic forward lean (bone local +Z is world +Y -> negative Z rot leans forward!)
    pb["spine"].rotation_euler = Euler((0, 0, math.radians(-8)), 'XYZ')
    pb["chest"].rotation_euler = Euler((0, 0, math.radians(-5)), 'XYZ')

    # Legs straddling horse saddle (thigh points down -Z, local +Z = +Y, local +X = +X)
    for side, s in [("L", 1.0), ("R", -1.0)]:
        # Spread outward around local X (s * outward), swing forward around local Z
        pb[f"thigh_{side}"].rotation_euler = Euler((s * math.radians(-26), 0, math.radians(34)), 'XYZ')
        pb[f"shin_{side}"].rotation_euler = Euler((s * math.radians(16), 0, math.radians(-42)), 'XYZ')

        # Arms down & forward toward horse reins
        # Upper arm points along +Y (L) or -Y (R), local +Z = world +Z up
        # Local +Y is outward along arm, local +Z is world +Z up, so local +X is (-X for L, +X for R)
        # Rotate around local X to drop arms DOWN (negative for L, positive for R? Let us verify: R_x(-58) on L maps +Y toward -Z!)
        # Actually for L (+Y): X = Y x Z = (+Y) x (+Z) = +X! R_x(-58) moves +Y -> cos(-58)Y + sin(-58)Z = DOWN!
        # For R (-Y): X = Y_bone x Z = (-Y) x (+Z) = -X! R_x(-58) moves +Y_bone (-Y) -> cos(-58)(-Y) + sin(-58)(+Z) = DOWN!
        # Wait: earlier +58 moved BOTH arms UP! So -58 moves BOTH arms DOWN!
        pb[f"upper_arm_{side}"].rotation_euler = Euler((math.radians(-58), 0, s * math.radians(-42)), 'XYZ')
        pb[f"forearm_{side}"].rotation_euler = Euler((math.radians(18), 0, s * math.radians(-36)), 'XYZ')

    # Cape drapes back over horse's royal caparison
    pb["cape_top"].rotation_euler = Euler((0, 0, math.radians(24)), 'XYZ')
    pb["cape_bot"].rotation_euler = Euler((0, 0, math.radians(18)), 'XYZ')


def apply_anim_frame(horse_rig, knight_rig, anim_type, phase):
    """Animate Warhorse & Rider cleanly using aligned local bone axes."""
    hpb = horse_rig.pose.bones
    kpb = knight_rig.pose.bones
    for b in list(hpb) + list(kpb):
        b.rotation_mode = 'XYZ'

    if anim_type == "idle":
        hpb["body"].location = Vector((0, 0, 0.012 * math.sin(phase)))
        hpb["body"].rotation_euler = Euler((0, 0, 0.015 * math.sin(phase)), 'XYZ')
        hpb["neck"].rotation_euler = Euler((0, 0, 0.07 * math.sin(phase - 0.5)), 'XYZ')
        hpb["head"].rotation_euler = Euler((0, 0, 0.09 * math.sin(phase - 1.0)), 'XYZ')
        hpb["tail_1"].rotation_euler = Euler((0.10 * math.sin(phase), 0, 0.06 * math.cos(phase)), 'XYZ')
        hpb["tail_2"].rotation_euler = Euler((0.14 * math.sin(phase - 0.8), 0, 0), 'XYZ')
        for lname in ["FL", "FR", "BL", "BR"]:
            hpb[f"{lname}_up"].rotation_euler = Euler((0, 0, 0), 'XYZ')
            hpb[f"{lname}_lo"].rotation_euler = Euler((0, 0, 0), 'XYZ')
        # Wave pennant left/right (flag local Z is up)
        hpb["flag_cloth_1"].rotation_euler = Euler((0, 0, 0.18 * math.sin(phase)), 'XYZ')
        hpb["flag_cloth_2"].rotation_euler = Euler((0, 0, 0.26 * math.sin(phase - 1.2)), 'XYZ')
        kpb["pelvis"].location = Vector((0, 0, 0.014 * math.sin(phase)))
        kpb["cape_top"].rotation_euler = Euler((0, 0, math.radians(24) + 0.06 * math.sin(phase)), 'XYZ')
        kpb["cape_bot"].rotation_euler = Euler((0, 0, math.radians(18) + 0.10 * math.sin(phase - 0.8)), 'XYZ')

    elif anim_type == "move":
        bounce = 0.065 * math.sin(phase * 2.0)
        pitch = 0.08 * math.cos(phase)
        hpb["body"].location = Vector((0, 0, bounce))
        hpb["body"].rotation_euler = Euler((0, 0, pitch), 'XYZ')
        hpb["neck"].rotation_euler = Euler((0, 0, -0.14 * math.sin(phase) + 0.06), 'XYZ')
        hpb["head"].rotation_euler = Euler((0, 0, 0.15 * math.sin(phase - 0.6)), 'XYZ')
        hpb["tail_1"].rotation_euler = Euler((0.06 * math.sin(phase), 0, 0.34 + 0.14 * math.cos(phase)), 'XYZ')
        hpb["tail_2"].rotation_euler = Euler((0.10 * math.sin(phase - 0.8), 0, 0.18 + 0.18 * math.cos(phase - 0.5)), 'XYZ')

        leg_phases = {
            "FL": phase + 0.0,
            "FR": phase + 0.72,
            "BL": phase + math.pi + 0.15,
            "BR": phase + math.pi + 0.88,
        }
        for lname, lp in leg_phases.items():
            swing = 0.56 * math.sin(lp)
            # Front knees bend backward (-Z), back hocks bend forward (+Z)
            knee_bend = max(0.0, math.cos(lp)) * (-0.70 if lname.startswith("F") else 0.55)
            hpb[f"{lname}_up"].rotation_euler = Euler((0, 0, swing), 'XYZ')
            hpb[f"{lname}_lo"].rotation_euler = Euler((0, 0, knee_bend), 'XYZ')

        hpb["flag_cloth_1"].rotation_euler = Euler((0, 0, 0.25 * math.sin(phase * 2.0)), 'XYZ')
        hpb["flag_cloth_2"].rotation_euler = Euler((0, 0, 0.36 * math.sin(phase * 2.0 - 1.1)), 'XYZ')
        kpb["pelvis"].location = Vector((0, 0, bounce * 1.15))
        kpb["spine"].rotation_euler = Euler((0, 0, math.radians(-14) - 0.06 * math.sin(phase)), 'XYZ')
        kpb["cape_top"].rotation_euler = Euler((0, 0, math.radians(44) + 0.14 * math.sin(phase * 2.0)), 'XYZ')
        kpb["cape_bot"].rotation_euler = Euler((0, 0, math.radians(28) + 0.22 * math.sin(phase * 2.0 - 0.9)), 'XYZ')


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    mats = make_materials()

    col_tpose = bpy.data.collections.new("Hero_TPose")
    col_mounted = bpy.data.collections.new("Hero_Mounted")
    scene.collection.children.link(col_tpose)
    scene.collection.children.link(col_mounted)

    # 1. Build Standing T-Pose Knight
    tpose_rig = build_knight_rig(col_tpose, mats, prefix="HeroTPose", root_loc=(0, 0, 0), scale_factor=1.0)

    # 2. Build Mounted Knight + Palomino Warhorse
    hero_root = bpy.data.objects.new("Hero_Mounted_Root", None)
    col_mounted.objects.link(hero_root)

    mounted_scale = 0.70
    horse_rig = build_horse_rig(col_mounted, mats, prefix="Warhorse", scale_factor=mounted_scale)
    horse_rig.parent = hero_root

    rider_rig = build_knight_rig(col_mounted, mats, prefix="Rider", root_loc=(0.0, 0.0, 0.44 * mounted_scale), scale_factor=mounted_scale * 0.94)
    rider_rig.parent = hero_root
    pose_knight_mounted(rider_rig)

    # Save clean editable .blend with both side-by-side
    hero_root.location = Vector((2.6, 0, 0))
    save_blend("hero_knight.blend")

    # ==========================================================
    # RENDER 1: visuals-preview/hero_tpose.png
    # ==========================================================
    hero_root.location = Vector((0, 0, 0))
    col_mounted.hide_render = True
    col_tpose.hide_render = False

    shadow_plane = create_shadow_catcher(size=16.0, z=0.0)
    shadow_plane.hide_render = True

    scene.render.film_transparent = False
    scene.cycles.samples = 64
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.22, 0.28, 0.36, 1.0)
    bg.inputs["Strength"].default_value = 0.72

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.2, depth=0.06, location=(0, 0, -0.03))
    pedestal = bpy.context.active_object
    pedestal.name = "PreviewPedestal"
    pedestal.data.materials.append(make_textured_mat("PreviewGrass", "grass_meadow.png", (0.95, 0.98, 0.90, 1.0), roughness=0.92, scale=(1.2, 1.2, 1.2)))

    setup_preview_camera(scene, 768, 768, location=(3.10, -0.65, 1.15), target=(0.0, 0.0, 0.96), lens=48.0)
    render_to(os.path.join(PREVIEW_DIR, "hero_tpose.png"))

    # ==========================================================
    # RENDER 2: Hero HUD Portrait (128x128)
    # ==========================================================
    bg.inputs["Color"].default_value = (0.14, 0.20, 0.30, 1.0)
    setup_preview_camera(scene, 128, 128, location=(1.10, -0.32, 1.66), target=(0.02, 0.0, 1.56), lens=68.0)
    render_to(os.path.join(HERO_DIR, "hero_portrait.png"))

    # Clean up preview pedestal and restore uniform game lighting
    bpy.data.objects.remove(pedestal, do_unlink=True)
    shadow_plane.hide_render = False
    scene.render.film_transparent = True
    bg.inputs["Color"].default_value = (0.64, 0.76, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.58

    # ==========================================================
    # RENDER 3: 8-Direction Idle & Gallop Isometric Spritesheets
    # ==========================================================
    col_tpose.hide_render = True
    col_mounted.hide_render = False

    FRAME_W = 112
    FRAME_H = 112
    ANCHOR_X = FRAME_W // 2
    ANCHOR_Y = int(round(FRAME_H / 2.0 + 0.68 * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    setup_iso_camera(scene, FRAME_W, FRAME_H, target=(0.0, 0.0, 0.68), tile_px_w=64)
    scene.cycles.samples = 18

    tmp_frame = "/tmp/coh_hero_frame.png"
    anims = [
        ("idle", 6, 7.0),
        ("move", 8, 12.0),
    ]

    for anim_name, num_frames, fps in anims:
        sheet = Image.new("RGBA", (FRAME_W * num_frames, FRAME_H * len(DIRECTIONS)), (0, 0, 0, 0))
        for row_idx, (dname, angle_deg) in enumerate(DIRECTIONS):
            hero_root.rotation_euler = Euler((0, 0, math.radians(angle_deg)), 'XYZ')
            for f_idx in range(num_frames):
                phase = (2.0 * math.pi * f_idx) / float(num_frames)
                apply_anim_frame(horse_rig, rider_rig, anim_name, phase)
                bpy.context.view_layer.update()
                scene.render.filepath = tmp_frame
                bpy.ops.render.render(write_still=True)
                fr_img = Image.open(tmp_frame).convert("RGBA")
                sheet.paste(fr_img, (f_idx * FRAME_W, row_idx * FRAME_H))
        out_path = os.path.join(HERO_DIR, f"hero_{anim_name}_sheet.png")
        sheet.save(out_path, optimize=True)
        print(f"Saved spritesheet: {out_path} ({sheet.size[0]}x{sheet.size[1]})")

    meta = {
        "frame_w": FRAME_W,
        "frame_h": FRAME_H,
        "anchor_x": ANCHOR_X,
        "anchor_y": ANCHOR_Y,
        "directions": [d[0] for d in DIRECTIONS],
        "animations": {
            "idle": {"frames": 6, "fps": 7.0, "sheet": "hero_idle_sheet.png"},
            "move": {"frames": 8, "fps": 12.0, "sheet": "hero_move_sheet.png"},
        },
    }
    with open(os.path.join(HERO_DIR, "hero_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("Hero 3D model, T-Pose preview, portrait, and 8-dir spritesheets COMPLETE!")


if __name__ == "__main__":
    main()
