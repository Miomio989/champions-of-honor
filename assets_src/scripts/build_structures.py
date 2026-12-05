#!/usr/bin/env python3
"""
Builds all 3D architectural & magical landmark structures in Blender,
saves assets_src/models/structures.blend, and pre-renders uniform-lit
isometric sprites & animated spritesheets into assets/sprites/structures/.
"""
import os
import sys
import math
import json
import random
import bpy
import bmesh
from mathutils import Vector, Euler
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, make_textured_mat, set_smooth, save_blend,
    SPRITES_DIR
)

STRUCT_DIR = os.path.join(SPRITES_DIR, "structures")
os.makedirs(STRUCT_DIR, exist_ok=True)


def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_mats():
    m = {}
    m["stone"] = make_textured_mat("Str_Stone", "castle_stone.png", (0.98, 0.94, 0.88, 1.0), roughness=0.80, scale=(0.8, 0.8, 0.8), bump_strength=0.25)
    m["stone_dark"] = make_textured_mat("Str_StoneDark", "castle_stone.png", (0.64, 0.62, 0.60, 1.0), roughness=0.84, scale=(1.0, 1.0, 1.0), bump_strength=0.28)
    m["marble"] = make_textured_mat("Str_Marble", "marble_stone.png", (0.94, 0.96, 1.0, 1.0), roughness=0.45, scale=(1.1, 1.1, 1.1), bump_strength=0.14)
    m["thatch"] = make_textured_mat("Str_Thatch", "thatch_roof.png", (1.0, 0.92, 0.78, 1.0), roughness=0.85, scale=(1.0, 1.0, 1.0), bump_strength=0.26)
    m["wood"] = make_textured_mat("Str_Wood", "wood_planks.png", (0.95, 0.84, 0.70, 1.0), roughness=0.76, scale=(1.2, 1.2, 1.2), bump_strength=0.22)
    m["wood_dark"] = make_textured_mat("Str_WoodDark", "wood_planks.png", (0.55, 0.42, 0.30, 1.0), roughness=0.80, scale=(1.4, 1.4, 1.4), bump_strength=0.22)
    m["iron"] = make_textured_mat("Str_Iron", None, (0.12, 0.13, 0.16, 1.0), roughness=0.38, metallic=0.85)
    m["gold"] = make_textured_mat("Str_Gold", "gold_metal.png", (1.0, 0.90, 0.42, 1.0), roughness=0.24, metallic=0.90, scale=(2.5, 2.5, 2.5))
    m["cobble"] = make_textured_mat("Str_Cobble", "cobblestone.png", (0.92, 0.90, 0.94, 1.0), roughness=0.88, scale=(1.0, 1.0, 1.0), bump_strength=0.18)
    m["grass"] = make_textured_mat("Str_Grass", "grass_meadow.png", (0.92, 0.98, 0.86, 1.0), roughness=0.92, scale=(0.8, 0.8, 0.8), bump_strength=0.12)
    m["rock"] = make_textured_mat("Str_Rock", "mountain_rock.png", (0.85, 0.88, 0.92, 1.0), roughness=0.85, scale=(1.2, 1.2, 1.2), bump_strength=0.30)
    m["sail_cloth"] = make_textured_mat("Str_SailCloth", None, (0.98, 0.94, 0.82, 1.0), roughness=0.72, emission_color=(0.35, 0.32, 0.25), emission_strength=0.25)
    m["window_glow"] = make_textured_mat("Str_WinGlow", None, (1.0, 0.80, 0.35, 1.0), roughness=0.2, emission_color=(1.0, 0.72, 0.25), emission_strength=2.2)
    m["water_glow"] = make_textured_mat("Str_WaterGlow", "water_azure.png", (0.55, 0.88, 1.0, 1.0), roughness=0.12, metallic=0.1, scale=(1.8, 1.8, 1.8), emission_color=(0.18, 0.58, 0.95), emission_strength=0.65)
    m["spray"] = make_textured_mat("Str_Spray", None, (0.88, 0.96, 1.0, 1.0), roughness=0.18, emission_color=(0.68, 0.90, 1.0), emission_strength=1.1)
    m["mush_magenta"] = make_textured_mat("Str_MushMag", None, (0.88, 0.16, 0.82, 1.0), roughness=0.40, emission_color=(0.68, 0.10, 0.62), emission_strength=0.45)
    m["mush_cyan"] = make_textured_mat("Str_MushCyan", None, (0.14, 0.68, 1.0, 1.0), roughness=0.36, emission_color=(0.10, 0.56, 0.95), emission_strength=0.55)
    m["mush_orange"] = make_textured_mat("Str_MushOrg", None, (1.0, 0.42, 0.08, 1.0), roughness=0.42, emission_color=(0.85, 0.28, 0.04), emission_strength=0.45)
    m["mush_gold"] = make_textured_mat("Str_MushGold", None, (1.0, 0.78, 0.16, 1.0), roughness=0.42, emission_color=(0.82, 0.56, 0.08), emission_strength=0.40)
    m["mush_stem"] = make_textured_mat("Str_MushStem", None, (0.94, 0.88, 0.76, 1.0), roughness=0.68)
    m["fairy_glow"] = make_textured_mat("Str_FairyGlow", None, (0.20, 0.98, 0.56, 1.0), roughness=0.15, emission_color=(0.18, 0.95, 0.52), emission_strength=1.9)
    m["emerald_orb"] = make_textured_mat("Str_EmeraldOrb", None, (0.18, 0.95, 0.42, 1.0), roughness=0.10, metallic=0.1, emission_color=(0.15, 0.95, 0.40), emission_strength=2.8)
    m["brick_red"] = make_textured_mat("Str_BrickRed", "castle_stone.png", (0.76, 0.42, 0.38, 1.0), roughness=0.78, scale=(2.0, 2.0, 2.0), bump_strength=0.22)
    m["royal_blue"] = make_textured_mat("Str_RoyalBlue", "royal_blue_cloth.png", (0.95, 0.98, 1.0, 1.0), roughness=0.62, scale=(2.0, 2.0, 2.0))
    return m


def add_box(col, name, loc, size, rot=(0, 0, 0), mat=None, smooth=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = Euler(rot, 'XYZ')
    if mat:
        o.data.materials.append(mat)
    set_smooth(o, smooth)
    link_to_col(o, col)
    return o


def add_cyl(col, name, loc, r, h, verts=18, rot=(0, 0, 0), mat=None, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = Euler(rot, 'XYZ')
    if mat:
        o.data.materials.append(mat)
    set_smooth(o, smooth)
    link_to_col(o, col)
    return o


def add_cone(col, name, loc, r1, r2, h, verts=18, rot=(0, 0, 0), mat=None, smooth=True):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=h, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = Euler(rot, 'XYZ')
    if mat:
        o.data.materials.append(mat)
    set_smooth(o, smooth)
    link_to_col(o, col)
    return o


def add_sphere(col, name, loc, scale, mat=None, seg=16, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if mat:
        o.data.materials.append(mat)
    set_smooth(o, True)
    link_to_col(o, col)
    return o


def add_pitched_roof(col, name, loc, length_x, width_y, height_z, rot_z=0.0, mat=None):
    """Create a classic gable/pitched medieval roof prism centered at base loc."""
    bm = bmesh.new()
    hx, hy = length_x * 0.5, width_y * 0.5
    v0 = bm.verts.new((-hx, -hy, 0))
    v1 = bm.verts.new((hx, -hy, 0))
    v2 = bm.verts.new((hx, hy, 0))
    v3 = bm.verts.new((-hx, hy, 0))
    r0 = bm.verts.new((-hx * 0.92, 0, height_z))
    r1 = bm.verts.new((hx * 0.92, 0, height_z))
    bm.faces.new((v0, v1, r1, r0))
    bm.faces.new((v2, v3, r0, r1))
    bm.faces.new((v3, v0, r0))
    bm.faces.new((v1, v2, r1))
    bm.faces.new((v0, v3, v2, v1))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    o.location = Vector(loc)
    o.rotation_euler = Euler((0, 0, rot_z), 'XYZ')
    if mat:
        o.data.materials.append(mat)
    col.objects.link(o)
    return o


# ============================================================
# 1. VALENHOLD FORTRESS / CASTLE (5x5 tile footprint)
# ============================================================
def build_castle(col, m):
    # Inner courtyard ground pad
    add_box(col, "Castle_Courtyard", (0, 0, 0.03), (4.4, 4.4, 0.06), mat=m["grass"])
    add_box(col, "Castle_Path", (1.2, 0.0, 0.055), (2.2, 1.0, 0.04), mat=m["cobble"])

    # Outer Fortress Walls (spanning [-2.18, +2.18] -> 5x5 tile footprint!)
    W = 2.18
    wall_h = 0.85
    wall_t = 0.34
    # NW wall (x = -W)
    add_box(col, "Wall_NW", (-W, 0, wall_h * 0.5), (wall_t, W * 2, wall_h), mat=m["stone"])
    add_box(col, "Walk_NW", (-W + 0.14, 0, wall_h - 0.12), (0.28, W * 2 - 0.4, 0.08), mat=m["wood_dark"])
    # NE wall (y = +W)
    add_box(col, "Wall_NE", (0, W, wall_h * 0.5), (W * 2, wall_t, wall_h), mat=m["stone"])
    add_box(col, "Walk_NE", (0, W - 0.14, wall_h - 0.12), (W * 2 - 0.4, 0.28, 0.08), mat=m["wood_dark"])
    # SW wall (y = -W)
    add_box(col, "Wall_SW", (0, -W, wall_h * 0.5), (W * 2, wall_t, wall_h), mat=m["stone"])
    add_box(col, "Walk_SW", (0, -W + 0.14, wall_h - 0.12), (W * 2 - 0.4, 0.28, 0.08), mat=m["wood_dark"])
    # SE wall (x = +W) — split around grand wooden gatehouse!
    add_box(col, "Wall_SE_L", (W, 1.38, wall_h * 0.5), (wall_t, 1.60, wall_h), mat=m["stone"])
    add_box(col, "Wall_SE_R", (W, -1.38, wall_h * 0.5), (wall_t, 1.60, wall_h), mat=m["stone"])
    add_box(col, "Gate_Header", (W, 0.0, 0.82), (0.44, 1.36, 0.34), mat=m["stone"])
    add_box(col, "Gate_Door_L", (W - 0.02, 0.28, 0.34), (0.14, 0.54, 0.66), mat=m["wood_dark"])
    add_box(col, "Gate_Door_R", (W - 0.02, -0.28, 0.34), (0.14, 0.54, 0.66), mat=m["wood_dark"])
    add_box(col, "Gate_Arch_L", (W + 0.08, 0.64, 0.45), (0.42, 0.20, 0.90), mat=m["stone_dark"])
    add_box(col, "Gate_Arch_R", (W + 0.08, -0.64, 0.45), (0.42, 0.20, 0.90), mat=m["stone_dark"])

    # Crenellations / Merlons along all 4 outer wall tops
    for i in range(-6, 7):
        pos = i * 0.32
        add_box(col, f"M_NW_{i}", (-W - 0.08, pos, wall_h + 0.09), (0.14, 0.16, 0.18), mat=m["stone"])
        add_box(col, f"M_NE_{i}", (pos, W + 0.08, wall_h + 0.09), (0.16, 0.14, 0.18), mat=m["stone"])
        add_box(col, f"M_SW_{i}", (pos, -W - 0.08, wall_h + 0.09), (0.16, 0.14, 0.18), mat=m["stone"])
        if abs(pos) > 0.65:
            add_box(col, f"M_SE_{i}", (W + 0.08, pos, wall_h + 0.09), (0.14, 0.16, 0.18), mat=m["stone"])

    # 4 Cylindrical Corner Towers with flared battlements
    for idx, (tx, ty) in enumerate([(-W, -W), (W, -W), (-W, W), (W, W)]):
        add_cyl(col, f"Tower_{idx}", (tx, ty, 0.72), r=0.34, h=1.44, verts=20, mat=m["stone"])
        add_cone(col, f"TowerFlare_{idx}", (tx, ty, 1.38), r1=0.34, r2=0.41, h=0.20, verts=20, mat=m["stone_dark"])
        add_cyl(col, f"TowerTop_{idx}", (tx, ty, 1.46), r=0.36, h=0.06, verts=20, mat=m["wood_dark"])
        for k in range(8):
            a = k * (2 * math.pi / 8.0)
            add_box(col, f"TMerlon_{idx}_{k}", (tx + 0.36 * math.cos(a), ty + 0.36 * math.sin(a), 1.56), (0.11, 0.11, 0.16), rot=(0, 0, a), mat=m["stone"])

    # Inner Keep: Circular Citadel Tower (NW-center, matching champions.jpg!)
    add_cyl(col, "Keep_Round", (-0.85, 0.55, 0.65), r=0.58, h=1.30, verts=24, mat=m["stone"])
    add_cone(col, "Keep_Roof", (-0.85, 0.55, 1.56), r1=0.68, r2=0.06, h=0.62, verts=24, mat=m["thatch"])

    # Long Great Hall Barracks along NE interior wall
    add_box(col, "Hall_NE", (-0.15, 1.42, 0.42), (2.45, 0.92, 0.84), mat=m["stone"])
    add_pitched_roof(col, "Hall_NE_Roof", (-0.15, 1.42, 0.82), 2.58, 1.06, 0.54, rot_z=0.0, mat=m["thatch"])
    for wx in [-0.9, -0.3, 0.3, 0.8]:
        add_box(col, f"Win_NE_{wx}", (wx, 0.95, 0.42), (0.16, 0.06, 0.22), mat=m["window_glow"])

    # Manor Building along NW-SW interior wing
    add_box(col, "Hall_NW", (-1.35, -0.55, 0.38), (0.95, 1.85, 0.76), mat=m["stone"])
    add_pitched_roof(col, "Hall_NW_Roof", (-1.35, -0.55, 0.74), 1.98, 1.08, 0.50, rot_z=math.radians(90), mat=m["thatch"])
    for wy in [-1.05, -0.45]:
        add_box(col, f"Win_NW_{wy}", (-0.87, wy, 0.38), (0.06, 0.16, 0.22), mat=m["window_glow"])

    # Manor House in East corner (SE-NE corner)
    add_box(col, "Hall_E", (1.28, 1.25, 0.40), (1.05, 0.95, 0.80), mat=m["stone"])
    add_pitched_roof(col, "Hall_E_Roof", (1.28, 1.25, 0.78), 1.18, 1.08, 0.52, rot_z=0.0, mat=m["thatch"])
    add_box(col, "Win_E1", (1.28, 0.77, 0.42), (0.18, 0.06, 0.24), mat=m["window_glow"])

    # Inner Round Watch Tower + Chapel (center-SW courtyard, just like champions.jpg!)
    add_cyl(col, "InnerTower", (0.45, -0.25, 0.58), r=0.40, h=1.16, verts=20, mat=m["stone"])
    add_cone(col, "InnerTowerRoof", (0.45, -0.25, 1.40), r1=0.48, r2=0.05, h=0.52, verts=20, mat=m["thatch"])
    add_box(col, "InnerAnnex", (0.08, -0.65, 0.32), (0.72, 0.62, 0.64), mat=m["stone"])
    add_pitched_roof(col, "InnerAnnexRoof", (0.08, -0.65, 0.62), 0.82, 0.72, 0.38, rot_z=math.radians(90), mat=m["thatch"])

    # SW interior cottage
    add_box(col, "Cottage_SW", (0.65, -1.42, 0.34), (0.95, 0.78, 0.68), mat=m["stone"])
    add_pitched_roof(col, "Cottage_SW_Roof", (0.65, -1.42, 0.66), 1.06, 0.88, 0.42, rot_z=0.0, mat=m["thatch"])

    # Small royal blue banner flying atop the inner keep
    add_cyl(col, "KeepFlagPole", (-0.85, 0.55, 2.02), r=0.025, h=0.55, verts=8, mat=m["wood_dark"])
    add_box(col, "KeepFlag", (-0.85, 0.32, 2.18), (0.03, 0.44, 0.22), mat=m["royal_blue"])


# ============================================================
# 2. MEDIEVAL POST WINDMILL (Animated Sails!)
# ============================================================
def build_windmill(col, m):
    # Timber trestle support base
    add_box(col, "WM_BasePost", (0, 0, 0.32), (0.34, 0.34, 0.64), mat=m["wood_dark"])
    for a in [0, 90, 180, 270]:
        rad = math.radians(a)
        add_box(col, f"WM_Strut_{a}", (0.28 * math.cos(rad), 0.28 * math.sin(rad), 0.22), (0.58, 0.10, 0.10),
                rot=(0, math.radians(-42), rad), mat=m["wood_dark"])
        add_box(col, f"WM_Foot_{a}", (0.42 * math.cos(rad), 0.42 * math.sin(rad), 0.05), (0.38, 0.14, 0.10),
                rot=(0, 0, rad), mat=m["wood_dark"])

    # Main wooden mill house perched on post
    add_box(col, "WM_Body", (0, 0, 1.02), (0.82, 0.88, 1.15), mat=m["wood"])
    # Framing timbers on corners
    for sx in [-0.40, 0.40]:
        for sy in [-0.43, 0.43]:
            add_box(col, f"WM_Corner_{sx}_{sy}", (sx, sy, 1.02), (0.09, 0.09, 1.18), mat=m["wood_dark"])
    # Elevated wooden stairs on SE/South front
    add_box(col, "WM_StairSideL", (0.45, -0.34, 0.28), (0.68, 0.07, 0.09), rot=(0, math.radians(48), 0), mat=m["wood_dark"])
    add_box(col, "WM_StairSideR", (0.45, 0.12, 0.28), (0.68, 0.07, 0.09), rot=(0, math.radians(48), 0), mat=m["wood_dark"])
    for i in range(5):
        add_box(col, f"WM_Step_{i}", (0.28 + i * 0.10, -0.11, 0.48 - i * 0.10), (0.14, 0.46, 0.05), mat=m["wood"])
    # Door & warm window
    add_box(col, "WM_Door", (0.42, -0.11, 0.78), (0.06, 0.34, 0.48), mat=m["wood_dark"])
    add_box(col, "WM_Win", (0.42, 0.18, 1.24), (0.06, 0.22, 0.24), mat=m["window_glow"])

    # Warm golden thatched roof
    add_pitched_roof(col, "WM_Roof", (0, 0, 1.58), 1.02, 1.06, 0.56, rot_z=0.0, mat=m["thatch"])

    # Resting carved millstone on the left ground (matches champions.jpg!)
    add_cyl(col, "WM_Millstone", (-0.65, -0.58, 0.07), r=0.20, h=0.12, verts=20, mat=m["stone"])
    add_cyl(col, "WM_MillHole", (-0.65, -0.58, 0.08), r=0.05, h=0.14, verts=12, mat=m["stone_dark"])

    # Rotating Windmill Sails Hub (facing SE / +X toward camera!)
    hub = bpy.data.objects.new("WM_SailsHub", None)
    hub.location = Vector((0.49, 0.0, 1.28))
    col.objects.link(hub)
    hub_cyl = add_cyl(col, "WM_HubCyl", (0.49, 0.0, 1.28), r=0.11, h=0.22, verts=16, rot=(0, math.radians(90), 0), mat=m["wood_dark"])
    hub_cyl.parent = hub
    hub_cyl.matrix_parent_inverse = hub.matrix_world.inverted()

    for idx in range(4):
        ang = math.radians(idx * 90.0 + 20.0)
        dy = math.cos(ang)
        dz = math.sin(ang)
        # Main sail spar
        spar = add_box(col, f"WM_Spar_{idx}", (0.55, dy * 0.56, 1.28 + dz * 0.56), (0.05, 1.12, 0.06),
                       rot=(ang, 0, 0), mat=m["wood_dark"])
        spar.parent = hub
        spar.matrix_parent_inverse = hub.matrix_world.inverted()
        # Lattice canvas sail panel offset slightly to one side of spar
        py = -math.sin(ang)
        pz = math.cos(ang)
        sail = add_box(col, f"WM_Sail_{idx}", (0.57, dy * 0.64 + py * 0.14, 1.28 + dz * 0.64 + pz * 0.14),
                       (0.025, 0.86, 0.28), rot=(ang, 0, 0), mat=m["sail_cloth"])
        sail.parent = hub
        sail.matrix_parent_inverse = hub.matrix_world.inverted()
        # Lattice wooden ribs across sail
        for rib in [-0.30, -0.10, 0.10, 0.30]:
            r_obj = add_box(col, f"WM_Rib_{idx}_{rib}",
                            (0.585, dy * (0.64 + rib) + py * 0.14, 1.28 + dz * (0.64 + rib) + pz * 0.14),
                            (0.03, 0.03, 0.30), rot=(ang, 0, 0), mat=m["wood_dark"])
            r_obj.parent = hub
            r_obj.matrix_parent_inverse = hub.matrix_world.inverted()
    return hub


# ============================================================
# 3. FOUNTAIN OF YOUTH (Tiered stone basin + pillars + animated water!)
# ============================================================
def build_fountain(col, m):
    # Outer stepped circular base & wide basin
    add_cyl(col, "Fnt_Step1", (0, 0, 0.06), r=0.92, h=0.12, verts=32, mat=m["marble"])
    add_cyl(col, "Fnt_Rim1", (0, 0, 0.22), r=0.80, h=0.22, verts=32, mat=m["marble"])
    water1 = add_cyl(col, "Fnt_Water1", (0, 0, 0.31), r=0.72, h=0.06, verts=32, mat=m["water_glow"])

    # Middle tier pedestal & basin
    add_cyl(col, "Fnt_Ped1", (0, 0, 0.44), r=0.30, h=0.32, verts=24, mat=m["marble"])
    add_cone(col, "Fnt_Rim2", (0, 0, 0.64), r1=0.32, r2=0.52, h=0.18, verts=28, mat=m["marble"])
    water2 = add_cyl(col, "Fnt_Water2", (0, 0, 0.72), r=0.45, h=0.05, verts=28, mat=m["water_glow"])

    # Upper spire finial
    add_cyl(col, "Fnt_Ped2", (0, 0, 0.88), r=0.14, h=0.30, verts=20, mat=m["marble"])
    add_cone(col, "Fnt_Bowl3", (0, 0, 1.04), r1=0.14, r2=0.26, h=0.14, verts=20, mat=m["marble"])

    # Flanking classical stone pillars (matches champions.jpg!)
    for idx, (px, py) in enumerate([(-0.68, 0.68), (0.68, -0.68), (-0.68, -0.68), (0.68, 0.68)]):
        if idx in (0, 3):  # two tall corner columns behind fountain
            add_box(col, f"Fnt_PBase_{idx}", (px, py, 0.09), (0.28, 0.28, 0.18), mat=m["stone_dark"])
            add_cyl(col, f"Fnt_Col_{idx}", (px, py, 0.68), r=0.10, h=1.06, verts=16, mat=m["marble"])
            add_box(col, f"Fnt_Cap_{idx}", (px, py, 1.24), (0.26, 0.26, 0.12), mat=m["marble"])
        else:  # front low ornamental urns
            add_cyl(col, f"Fnt_UrnBase_{idx}", (px, py, 0.16), r=0.13, h=0.32, verts=16, mat=m["marble"])
            add_sphere(col, f"Fnt_UrnTop_{idx}", (px, py, 0.36), (0.14, 0.14, 0.12), mat=m["marble"])

    # Animated Water Jet & Droplets
    jet = add_cone(col, "Fnt_Jet", (0, 0, 1.32), r1=0.06, r2=0.12, h=0.52, verts=14, mat=m["spray"])
    drops = []
    for k in range(8):
        ang = k * (2 * math.pi / 8.0)
        d = add_sphere(col, f"Fnt_Drop_{k}", (0.26 * math.cos(ang), 0.26 * math.sin(ang), 1.12), (0.045, 0.045, 0.07), mat=m["spray"])
        drops.append((d, ang))
    return jet, drops, water1, water2


# ============================================================
# 4. CEMETERY / GRAVEYARD (3x3 tile footprint)
# ============================================================
def build_cemetery(col, m):
    S = 1.32
    # Ground earth inside yard
    add_box(col, "Cem_Ground", (0, 0, 0.03), (S * 2, S * 2, 0.06), mat=m["stone_dark"])
    # Low stone perimeter curb walls (gate opening on SE wall x = +S)
    add_box(col, "Cem_WallNW", (-S, 0, 0.14), (0.16, S * 2 + 0.1, 0.28), mat=m["stone"])
    add_box(col, "Cem_WallNE", (0, S, 0.14), (S * 2 + 0.1, 0.16, 0.28), mat=m["stone"])
    add_box(col, "Cem_WallSW", (0, -S, 0.14), (S * 2 + 0.1, 0.16, 0.28), mat=m["stone"])
    add_box(col, "Cem_WallSE_L", (S, 0.88, 0.14), (0.16, 0.90, 0.28), mat=m["stone"])
    add_box(col, "Cem_WallSE_R", (S, -0.88, 0.14), (0.16, 0.90, 0.28), mat=m["stone"])

    # Corner & Gate Stone Piers
    piers = [(-S, -S), (-S, S), (S, -S), (S, S), (S, 0.44), (S, -0.44), (-S, 0), (0, S), (0, -S)]
    for i, (px, py) in enumerate(piers):
        add_box(col, f"Cem_Pier_{i}", (px, py, 0.30), (0.22, 0.22, 0.60), mat=m["stone"])
        add_box(col, f"Cem_PierCap_{i}", (px, py, 0.63), (0.26, 0.26, 0.08), mat=m["stone_dark"])

    # Black Wrought-Iron Spiked Fence Rails & Picket Bars
    def iron_span(x0, y0, x1, y1, name):
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        add_box(col, f"{name}_Top", (mx, my, 0.54), (dist, 0.035, 0.035), rot=(0, 0, ang), mat=m["iron"])
        add_box(col, f"{name}_Mid", (mx, my, 0.34), (dist, 0.03, 0.03), rot=(0, 0, ang), mat=m["iron"])
        steps = max(3, int(dist / 0.14))
        for k in range(1, steps):
            t = k / float(steps)
            add_cyl(col, f"{name}_B{k}", (x0 + dx * t, y0 + dy * t, 0.44), r=0.014, h=0.34, verts=6, mat=m["iron"])

    iron_span(-S, -S, -S, S, "FenceNW")
    iron_span(-S, S, S, S, "FenceNE")
    iron_span(-S, -S, S, -S, "FenceSW")
    iron_span(S, 0.44, S, S, "FenceSE_L")
    iron_span(S, -S, S, -0.44, "FenceSE_R")
    # Tall ornate wrought-iron double entrance gate
    iron_span(S, -0.42, S, 0.42, "IronGate")
    add_box(col, "GateArchBar", (S, 0, 0.66), (0.04, 0.88, 0.05), mat=m["iron"])

    # Central Octagonal Stone Mausoleum / Crypt
    add_cyl(col, "Mausoleum_Base", (-0.12, 0.0, 0.12), r=0.52, h=0.24, verts=8, mat=m["stone_dark"])
    add_cyl(col, "Mausoleum_Body", (-0.12, 0.0, 0.56), r=0.44, h=0.72, verts=8, mat=m["marble"])
    add_cone(col, "Mausoleum_Roof", (-0.12, 0.0, 1.12), r1=0.50, r2=0.06, h=0.42, verts=8, mat=m["stone_dark"])
    add_box(col, "Mausoleum_Door", (0.28, 0.0, 0.42), (0.12, 0.28, 0.48), mat=m["iron"])

    # Atmospheric Rows of Tilted Gravestones, Slabs & Obelisks
    rng = random.Random(314)
    spots = [
        (-0.85, -0.82), (-0.88, -0.35), (-0.82, 0.42), (-0.85, 0.86),
        (-0.35, -0.86), (-0.30, 0.84), (0.22, -0.84), (0.30, 0.78),
        (0.76, -0.82), (0.78, -0.42), (0.74, 0.52), (0.78, 0.86),
        (0.55, 0.16), (-0.52, -0.52), (-0.48, 0.52), (0.42, -0.46),
    ]
    for i, (gx, gy) in enumerate(spots):
        tilt_x = rng.uniform(-0.14, 0.14)
        tilt_y = rng.uniform(-0.14, 0.14)
        h = rng.uniform(0.28, 0.48)
        if i % 4 == 0:
            # Tall spire / cross gravestone
            add_box(col, f"Grave_{i}", (gx, gy, h * 0.55), (0.09, 0.18, h * 1.15), rot=(tilt_x, tilt_y, rng.uniform(-0.2, 0.2)), mat=m["marble"])
            add_box(col, f"GraveBar_{i}", (gx, gy, h * 0.82), (0.08, 0.30, 0.07), rot=(tilt_x, tilt_y, 0), mat=m["marble"])
        else:
            add_box(col, f"Grave_{i}", (gx, gy, h * 0.5), (0.09, 0.24, h), rot=(tilt_x, tilt_y, rng.uniform(-0.25, 0.25)), mat=m["marble"])
            add_box(col, f"GraveSlab_{i}", (gx + 0.15, gy, 0.08), (0.28, 0.20, 0.08), mat=m["stone"])


# ============================================================
# 5. GOLD MINE / TIMBER WATCHTOWER WITH ORE CHUTE
# ============================================================
def build_gold_mine(col, m):
    # Dark mine pit entrance below tower
    add_cyl(col, "Mine_Pit", (-0.10, 0.10, 0.03), r=0.52, h=0.06, verts=18, mat=m["iron"])
    # 4 Sturdy Timber Corner Legs
    for sx in [-0.46, 0.26]:
        for sy in [-0.26, 0.46]:
            add_box(col, f"Mine_Post_{sx}_{sy}", (sx, sy, 0.72), (0.11, 0.11, 1.44), mat=m["wood_dark"])
    # Cross braces & upper deck platform
    add_box(col, "Mine_Platform", (-0.10, 0.10, 1.02), (0.92, 0.92, 0.10), mat=m["wood"])
    # Guard railings around platform
    add_box(col, "Mine_RailN", (-0.52, 0.10, 1.24), (0.06, 0.84, 0.06), mat=m["wood_dark"])
    add_box(col, "Mine_RailS", (0.32, 0.10, 1.24), (0.06, 0.84, 0.06), mat=m["wood_dark"])
    add_box(col, "Mine_RailE", (-0.10, 0.52, 1.24), (0.84, 0.06, 0.06), mat=m["wood_dark"])
    add_box(col, "Mine_RailW", (-0.10, -0.32, 1.24), (0.84, 0.06, 0.06), mat=m["wood_dark"])
    # Upper roof posts & gable shingled wooden roof
    for sx in [-0.46, 0.26]:
        for sy in [-0.26, 0.46]:
            add_box(col, f"Mine_TopPost_{sx}_{sy}", (sx, sy, 1.34), (0.08, 0.08, 0.62), mat=m["wood_dark"])
    add_pitched_roof(col, "Mine_Roof", (-0.10, 0.10, 1.62), 1.06, 1.06, 0.48, rot_z=0.0, mat=m["wood"])

    # Wooden Ladder leaning up SW/front side
    add_box(col, "Mine_LadL", (0.30, -0.18, 0.54), (0.05, 0.05, 1.12), rot=(0, -0.18, 0), mat=m["wood"])
    add_box(col, "Mine_LadR", (0.30, 0.12, 0.54), (0.05, 0.05, 1.12), rot=(0, -0.18, 0), mat=m["wood"])
    for r in range(6):
        add_box(col, f"Mine_Rung_{r}", (0.35 - r * 0.028, -0.03, 0.14 + r * 0.16), (0.04, 0.30, 0.04), mat=m["wood"])

    # Slanted Wooden Ore Chute pouring onto gleaming Gold Ore Pile (SE side!)
    add_box(col, "Mine_Chute", (0.48, -0.40, 0.44), (0.82, 0.34, 0.08), rot=(0.2, 0.52, -0.65), mat=m["wood"])
    add_box(col, "Mine_ChutePost", (0.68, -0.58, 0.24), (0.08, 0.08, 0.48), mat=m["wood_dark"])

    # Gleaming Gold Ore Heap poured beside chute
    rng = random.Random(55)
    for k in range(26):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.0, 0.38)
        z = max(0.06, (0.38 - rad) * 0.72 + rng.uniform(0.0, 0.08))
        sz = rng.uniform(0.07, 0.15)
        add_sphere(col, f"Mine_Gold_{k}", (0.68 + rad * math.cos(ang), -0.45 + rad * math.sin(ang), z),
                   (sz, sz * 0.9, sz * 0.78), mat=m["gold"], seg=10, rings=8)

    # Decorative Granite Boulders behind mine (matches champions.jpg!)
    add_sphere(col, "Mine_Rock1", (-0.82, 0.25, 0.18), (0.32, 0.28, 0.24), mat=m["rock"], seg=12, rings=8)
    add_sphere(col, "Mine_Rock2", (-0.60, -0.22, 0.12), (0.20, 0.18, 0.15), mat=m["rock"], seg=10, rings=8)


# ============================================================
# 6. FAIRY RING / MAGIC MUSHROOM CIRCLE (Animated Sparkles!)
# ============================================================
def build_fairy_ring(col, m):
    # Ring of colorful fairytale oversized mushrooms (matches champions.jpg!)
    mushrooms = [
        # (x, y, stem_h, cap_r, cap_h, mat_key, tilt)
        (-0.56, -0.20, 0.34, 0.24, 0.14, "mush_magenta", (0.12, -0.15, 0)),
        (-0.34,  0.48, 0.42, 0.20, 0.22, "mush_orange",  (-0.1, 0.10, 0)),
        ( 0.10,  0.56, 0.38, 0.25, 0.16, "mush_cyan",    (0.05, 0.08, 0)),
        ( 0.56,  0.22, 0.30, 0.26, 0.14, "mush_gold",    (-0.08, -0.12, 0)),
        ( 0.64, -0.24, 0.26, 0.20, 0.13, "mush_orange",  (0.10, 0.06, 0)),
        ( 0.22, -0.58, 0.22, 0.22, 0.14, "mush_magenta", (-0.12, 0.08, 0)),
        (-0.22, -0.56, 0.28, 0.25, 0.14, "mush_cyan",    (0.06, -0.10, 0)),
        (-0.68, -0.44, 0.18, 0.13, 0.12, "mush_gold",    (0.15, 0.10, 0)),
        ( 0.44, -0.44, 0.20, 0.12, 0.16, "mush_stem",    (-0.10, 0.05, 0)),
        (-0.10,  0.34, 0.24, 0.14, 0.18, "mush_magenta", (0.05, -0.12, 0)),
    ]
    for i, (mx, my, sh, cr, ch, mk, rot) in enumerate(mushrooms):
        add_cyl(col, f"MushStem_{i}", (mx, my, sh * 0.5), r=cr * 0.28, h=sh, verts=12, rot=rot, mat=m["mush_stem"])
        add_sphere(col, f"MushCap_{i}", (mx, my, sh), (cr, cr, ch), mat=m[mk], seg=16, rings=10)
        # Cute spotted cap dots on cyan/orange caps
        if mk in ("mush_cyan", "mush_orange"):
            for s in range(4):
                a = s * 1.57 + i
                add_sphere(col, f"MushSpot_{i}_{s}",
                           (mx + cr * 0.55 * math.cos(a), my + cr * 0.55 * math.sin(a), sh + ch * 0.65),
                           (0.035, 0.035, 0.025), mat=m["mush_stem"], seg=8, rings=6)

    # Center glowing enchanted emerald-cyan fairy glow & animated sparkles
    glow_disc = add_cyl(col, "Fairy_CoreGlow", (0, 0, 0.02), r=0.16, h=0.03, verts=20, mat=m["fairy_glow"])
    sparkles = []
    for k in range(8):
        ang = k * (2 * math.pi / 8.0)
        r = 0.16 + 0.14 * (k % 2)
        sp = add_sphere(col, f"Fairy_Spark_{k}", (r * math.cos(ang), r * math.sin(ang), 0.22 + 0.08 * (k % 3)),
                        (0.045, 0.045, 0.045), mat=m["fairy_glow"], seg=10, rings=8)
        sparkles.append((sp, ang, r))
    return glow_disc, sparkles


# ============================================================
# 7. MAGIC WELL / ARCANE SHRINE (Horned arch + glowing green orb!)
# ============================================================
def build_magic_well(col, m):
    # Ornate circular stone/red-brick stepped well
    add_cyl(col, "Well_Base", (0, 0, 0.08), r=0.46, h=0.16, verts=24, mat=m["stone"])
    add_cyl(col, "Well_Wall", (0, 0, 0.34), r=0.38, h=0.42, verts=24, mat=m["brick_red"])
    add_cyl(col, "Well_Rim", (0, 0, 0.56), r=0.43, h=0.10, verts=24, mat=m["marble"])
    # Glowing arcane blue swirling well water
    well_water = add_cyl(col, "Well_Water", (0, 0, 0.55), r=0.34, h=0.06, verts=24, mat=m["water_glow"])

    # Ornate iron & stone crane/arch rising above well
    for s in [-1.0, 1.0]:
        add_cyl(col, f"Well_Post_{s}", (0, s * 0.34, 0.92), r=0.06, h=0.72, verts=12, mat=m["stone_dark"])
    # Horned metallic crest / ring housing the emerald arcane crystal (matches champions.jpg!)
    add_box(col, "Well_Crossbar", (0, 0, 1.26), (0.14, 0.78, 0.10), mat=m["iron"])
    add_cone(col, "Well_HornL", (0, 0.38, 1.48), r1=0.08, r2=0.01, h=0.40, verts=12, rot=(0.28, 0, 0), mat=m["marble"])
    add_cone(col, "Well_HornR", (0, -0.38, 1.48), r1=0.08, r2=0.01, h=0.40, verts=12, rot=(-0.28, 0, 0), mat=m["marble"])
    add_cyl(col, "Well_CraneArm", (-0.28, 0, 0.96), r=0.045, h=0.56, verts=10, rot=(0, math.radians(65), 0), mat=m["wood"])
    # Glowing Emerald Arcane Orb suspended inside ring!
    orb = add_sphere(col, "Well_EmeraldOrb", (0, 0, 1.24), (0.20, 0.20, 0.22), mat=m["emerald_orb"], seg=18, rings=14)
    orb_ring = add_cyl(col, "Well_OrbRing", (0, 0, 1.24), r=0.25, h=0.06, verts=20, rot=(math.radians(90), 0, 0), mat=m["gold"])
    return orb, orb_ring, well_water


def render_static(scene, col, out_name, res_x, res_y, target_z):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    out_path = os.path.join(STRUCT_DIR, out_name)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered structure: {out_name} ({res_x}x{res_y}, anchor=({res_x//2},{anchor_y}))")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def render_animated(scene, col, out_name, res_x, res_y, target_z, frames, update_fn, fps=6.0):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    sheet = Image.new("RGBA", (res_x * frames, res_y), (0, 0, 0, 0))
    tmp = "/tmp/coh_struct_fr.png"
    for f in range(frames):
        update_fn(f, frames)
        bpy.context.view_layer.update()
        scene.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        fr = Image.open(tmp).convert("RGBA")
        sheet.paste(fr, (f * res_x, 0))
    out_path = os.path.join(STRUCT_DIR, out_name)
    sheet.save(out_path, optimize=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered animated structure: {out_name} ({res_x}x{res_y} x{frames}, anchor=({res_x//2},{anchor_y}))")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": frames, "fps": fps, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=24.0, z=0.0)
    scene.cycles.samples = 24
    m = make_mats()

    cols = {}
    for name in ["Castle", "Windmill", "Fountain", "Cemetery", "GoldMine", "FairyRing", "MagicWell"]:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        cols[name] = c

    build_castle(cols["Castle"], m)
    wm_hub = build_windmill(cols["Windmill"], m)
    fnt_jet, fnt_drops, fnt_w1, fnt_w2 = build_fountain(cols["Fountain"], m)
    build_cemetery(cols["Cemetery"], m)
    build_gold_mine(cols["GoldMine"], m)
    fairy_disc, fairy_sparks = build_fairy_ring(cols["FairyRing"], m)
    well_orb, well_ring, well_water = build_magic_well(cols["MagicWell"], m)

    # Save complete editable structures.blend before hiding/rendering!
    save_blend("structures.blend")

    for c in cols.values():
        c.hide_render = True

    meta = {}
    meta["castle"] = render_static(scene, cols["Castle"], "castle.png", 460, 336, target_z=0.55)

    def anim_windmill(f, n):
        wm_hub.rotation_euler = Euler((math.radians(f * (90.0 / n)), 0, 0), 'XYZ')
    meta["windmill"] = render_animated(scene, cols["Windmill"], "windmill_sheet.png", 208, 200, target_z=0.95, frames=4, update_fn=anim_windmill, fps=6.0)

    def anim_fountain(f, n):
        ph = 2 * math.pi * f / n
        fnt_jet.scale = Vector((1.0 + 0.12 * math.sin(ph), 1.0 + 0.12 * math.cos(ph), 0.92 + 0.18 * math.sin(ph)))
        for idx, (d, ang) in enumerate(fnt_drops):
            t = ((f / n) + (idx % 2) * 0.5) % 1.0
            r = 0.14 + t * 0.34
            z = 1.48 - 0.72 * (t * t)
            d.location = Vector((r * math.cos(ang), r * math.sin(ang), z))
    meta["fountain"] = render_animated(scene, cols["Fountain"], "fountain_sheet.png", 184, 160, target_z=0.60, frames=4, update_fn=anim_fountain, fps=7.0)

    meta["cemetery"] = render_static(scene, cols["Cemetery"], "cemetery.png", 256, 192, target_z=0.45)
    meta["gold_mine"] = render_static(scene, cols["GoldMine"], "gold_mine.png", 220, 196, target_z=0.78)

    def anim_fairy(f, n):
        ph = 2 * math.pi * f / n
        fairy_disc.scale = Vector((1.0 + 0.08 * math.sin(ph), 1.0 + 0.08 * math.sin(ph), 1.0))
        for idx, (sp, ang, r) in enumerate(fairy_sparks):
            a = ang + ph * 0.5
            z = 0.14 + 0.36 * (((f / n) + idx * 0.17) % 1.0)
            s = 0.032 + 0.025 * math.sin(ph + idx)
            sp.location = Vector((r * math.cos(a), r * math.sin(a), z))
            sp.scale = Vector((s, s, s))
    meta["fairy_ring"] = render_animated(scene, cols["FairyRing"], "fairy_ring_sheet.png", 176, 136, target_z=0.35, frames=4, update_fn=anim_fairy, fps=6.0)

    def anim_well(f, n):
        ph = 2 * math.pi * f / n
        well_orb.location = Vector((0, 0, 1.24 + 0.06 * math.sin(ph)))
        well_ring.rotation_euler = Euler((math.radians(90), 0, ph), 'XYZ')
    meta["magic_well"] = render_animated(scene, cols["MagicWell"], "magic_well_sheet.png", 128, 156, target_z=0.72, frames=4, update_fn=anim_well, fps=6.0)

    with open(os.path.join(STRUCT_DIR, "structures_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)
    print("ALL 3D STRUCTURES RENDERED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
