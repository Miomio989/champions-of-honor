"""
Complete Structures 3D Redesign & 16-Frame Smooth Animation Pipeline
for Champions of Honor (v0.02):
  - Fortress of Valenhold (castle.png)
  - Post Windmill (windmill_sheet.png — 16 SMOOTH FRAMES!)
  - Fountain of Youth (fountain_sheet.png — 16 SMOOTH FRAMES!)
  - Silent Crypts Gothic Cemetery (cemetery.png)
  - Gold Mine Hoist Watchtower & Ore Chute (gold_mine.png)
  - Ring of the Fae Enchanted Mushroom Circle (fairy_ring_sheet.png — 16 SMOOTH FRAMES!)
  - Arcane Shrine / Horned Magic Well (magic_well_sheet.png — 16 SMOOTH FRAMES!)

Archives all source 3D meshes to assets_src/models/structures.blend.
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
    setup_iso_camera, make_textured_mat, set_smooth, add_bevel, add_subsurf,
    save_blend, postprocess_sprite, SPRITES_DIR
)

STRUCT_DIR = os.path.join(SPRITES_DIR, "structures")
os.makedirs(STRUCT_DIR, exist_ok=True)


def link_to(obj, col, parent=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def add_prim(kind, name, loc, scale, col, mat, parent=None, rot=(0, 0, 0),
             smooth=True, bevel=0.0, subsurf=0, **kwargs):
    if kind == 'cube':
        bpy.ops.mesh.primitive_cube_add(location=loc)
    elif kind == 'cyl':
        bpy.ops.mesh.primitive_cylinder_add(location=loc, vertices=kwargs.get('verts', 20))
    elif kind == 'cone':
        bpy.ops.mesh.primitive_cone_add(location=loc, vertices=kwargs.get('verts', 20),
                                        radius1=kwargs.get('r1', 1.0), radius2=kwargs.get('r2', 0.0),
                                        depth=kwargs.get('depth', 2.0))
    elif kind == 'sphere':
        bpy.ops.mesh.primitive_uv_sphere_add(location=loc, segments=kwargs.get('seg', 20),
                                             ring_count=kwargs.get('rings', 14))
    elif kind == 'ico':
        bpy.ops.mesh.primitive_ico_sphere_add(location=loc, subdivisions=kwargs.get('sub', 2))
    elif kind == 'torus':
        bpy.ops.mesh.primitive_torus_add(location=loc,
                                         major_radius=kwargs.get('maj', 1.0),
                                         minor_radius=kwargs.get('min', 0.12),
                                         major_segments=kwargs.get('mseg', 28),
                                         minor_segments=kwargs.get('nseg', 10))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    set_smooth(obj, smooth)
    if bevel > 0.0:
        add_bevel(obj, width=bevel, segments=2)
    if subsurf > 0:
        add_subsurf(obj, subsurf)
    return link_to(obj, col, parent)


def add_pitched_roof(name, loc, sx, sy, sz, col, mat, parent=None, rot_z=0.0):
    """Build a crisp triangular-prism pitched medieval roof."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    v0 = bm.verts.new((-sx, -sy, 0))
    v1 = bm.verts.new(( sx, -sy, 0))
    v2 = bm.verts.new(( sx,  sy, 0))
    v3 = bm.verts.new((-sx,  sy, 0))
    v4 = bm.verts.new((-sx, 0, sz))
    v5 = bm.verts.new(( sx, 0, sz))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v2, v3, v4, v5))
    bm.faces.new((v3, v0, v4))
    bm.faces.new((v1, v2, v5))
    bm.faces.new((v0, v3, v2, v1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.location = loc
    obj.rotation_euler = Euler((0, 0, rot_z))
    obj.data.materials.append(mat)
    set_smooth(obj, False)
    return obj


def make_struct_mats():
    m = {}
    m["castle_stone"] = make_textured_mat(
        "Str_CastleStone", "castle_stone.png",
        tint=(0.98, 0.94, 0.88, 1.0), roughness=0.80, scale=(1.1, 1.1, 1.1),
        bump_strength=0.35, ao_strength=0.52
    )
    m["castle_trim"] = make_textured_mat(
        "Str_CastleTrim", "castle_stone.png",
        tint=(0.76, 0.72, 0.68, 1.0), roughness=0.78, scale=(1.4, 1.4, 1.4),
        bump_strength=0.32, ao_strength=0.56
    )
    m["thatch"] = make_textured_mat(
        "Str_ThatchShingle", "thatch_roof.png",
        tint=(1.02, 0.94, 0.84, 1.0), roughness=0.84, scale=(1.5, 1.5, 1.5),
        bump_strength=0.36, ao_strength=0.48
    )
    m["slate_roof"] = make_textured_mat(
        "Str_SlateRoof", "roof_slate_tiles.png",
        tint=(0.96, 0.98, 1.08, 1.0), roughness=0.68, scale=(1.6, 1.6, 1.6),
        bump_strength=0.30, ao_strength=0.46
    )
    m["wood"] = make_textured_mat(
        "Str_WoodPlanks", "wood_planks.png",
        tint=(0.94, 0.86, 0.78, 1.0), roughness=0.76, scale=(1.5, 1.5, 1.5),
        bump_strength=0.34, ao_strength=0.52
    )
    m["dark_wood"] = make_textured_mat(
        "Str_DarkTimber", "wood_planks.png",
        tint=(0.56, 0.44, 0.36, 1.0), roughness=0.80, scale=(1.8, 1.8, 1.8),
        bump_strength=0.36, ao_strength=0.56
    )
    m["cobble"] = make_textured_mat(
        "Str_CourtyardCobble", "cobblestone.png",
        tint=(0.92, 0.90, 0.88, 1.0), roughness=0.84, scale=(1.2, 1.2, 1.2),
        bump_strength=0.30, ao_strength=0.45
    )
    m["sail"] = make_textured_mat(
        "Str_SailCanvas", "sail_canvas.png",
        tint=(1.04, 1.00, 0.92, 1.0), roughness=0.72, scale=(1.6, 1.6, 1.6),
        bump_strength=0.14, ao_strength=0.30
    )
    m["marble"] = make_textured_mat(
        "Str_Marble", "marble_stone.png",
        tint=(0.56, 0.59, 0.64, 1.0), roughness=0.52, specular=0.45, scale=(1.6, 1.6, 1.6),
        bump_strength=0.14, ao_strength=0.46
    )
    m["cemetery_stone"] = make_textured_mat(
        "Str_CemeteryStone", "cemetery_stone.png",
        tint=(0.94, 0.96, 1.02, 1.0), roughness=0.84, scale=(1.5, 1.5, 1.5),
        bump_strength=0.42, ao_strength=0.60
    )
    m["wrought_iron"] = make_textured_mat(
        "Str_WroughtIron", "dark_iron_armor.png",
        tint=(0.32, 0.34, 0.40, 1.0), roughness=0.42, metallic=0.88, scale=(2.0, 2.0, 2.0),
        bump_strength=0.18, ao_strength=0.48
    )
    m["gold"] = make_textured_mat(
        "Str_GoldOre", "gold_metal.png",
        tint=(1.08, 0.98, 0.72, 1.0), roughness=0.22, metallic=0.92, specular=0.80,
        scale=(2.0, 2.0, 2.0), bump_strength=0.24, ao_strength=0.32,
        emission_color=(1.0, 0.76, 0.18), emission_strength=0.28
    )
    m["bronze"] = make_textured_mat(
        "Str_Bronze", "bronze_filigree.png",
        tint=(0.96, 0.84, 0.68, 1.0), roughness=0.32, metallic=0.88, scale=(2.2, 2.2, 2.2),
        bump_strength=0.20, ao_strength=0.48
    )
    m["rock"] = make_textured_mat(
        "Str_MineRock", "mountain_rock.png",
        tint=(0.86, 0.86, 0.92, 1.0), roughness=0.84, scale=(1.6, 1.6, 1.6),
        bump_strength=0.42, ao_strength=0.58
    )
    m["royal_blue"] = make_textured_mat(
        "Str_RoyalBanner", "royal_blue_cloth.png",
        tint=(1.08, 1.08, 1.18, 1.0), roughness=0.62, scale=(2.0, 2.0, 2.0),
        bump_strength=0.14, ao_strength=0.36
    )
    m["window_glow"] = make_textured_mat(
        "Str_WarmGlow", None,
        tint=(1.0, 0.82, 0.38, 1.0), roughness=0.2,
        emission_color=(1.0, 0.74, 0.25), emission_strength=3.8, ao_strength=0.0
    )
    m["fountain_water"] = make_textured_mat(
        "Str_FountainWater", "water_azure.png",
        tint=(0.02, 0.24, 0.78, 1.0), roughness=0.32, specular=0.55,
        emission_color=(0.04, 0.34, 0.88), emission_strength=0.62, ao_strength=0.10
    )
    m["water_foam"] = make_textured_mat(
        "Str_WaterSpray", None,
        tint=(0.86, 0.98, 1.0, 1.0), roughness=0.15,
        emission_color=(0.45, 0.88, 1.0), emission_strength=0.65, ao_strength=0.0
    )
    m["arcane_emerald"] = make_textured_mat(
        "Str_ArcaneEmerald", None,
        tint=(0.04, 0.76, 0.28, 1.0), roughness=0.12, metallic=0.15,
        emission_color=(0.08, 0.88, 0.34), emission_strength=1.45, ao_strength=0.15
    )
    m["arcane_blue"] = make_textured_mat(
        "Str_ArcaneBlue", None,
        tint=(0.08, 0.38, 0.92, 1.0), roughness=0.12,
        emission_color=(0.10, 0.45, 0.95), emission_strength=1.15, ao_strength=0.10
    )
    m["fae_glow"] = make_textured_mat(
        "Str_FaeGlow", None,
        tint=(0.18, 0.88, 0.26, 1.0), roughness=0.35,
        emission_color=(0.28, 0.95, 0.32), emission_strength=1.45, ao_strength=0.0
    )
    m["fae_spark"] = make_textured_mat(
        "Str_FaeSpark", None,
        tint=(1.0, 0.94, 0.48, 1.0), roughness=0.1,
        emission_color=(1.0, 0.88, 0.36), emission_strength=6.0, ao_strength=0.0
    )
    m["moss"] = make_textured_mat(
        "Str_Moss", "grass_meadow.png",
        tint=(0.94, 1.04, 0.90, 1.0), roughness=0.88, scale=(2.0, 2.0, 2.0),
        bump_strength=0.28, ao_strength=0.42
    )
    # Storybook Fairy-Ring Toadstool Cap Materials!
    m["mush_stem"] = make_textured_mat("Mush_Stem", "marble_stone.png", tint=(0.94, 0.88, 0.76, 1.0), roughness=0.72, ao_strength=0.45)
    m["mush_magenta"] = make_textured_mat("Mush_Magenta", None, tint=(0.76, 0.06, 0.58, 1.0), roughness=0.32,
                                          emission_color=(0.60, 0.04, 0.52), emission_strength=0.08, ao_strength=0.30)
    m["mush_blue"] = make_textured_mat("Mush_Blue", None, tint=(0.06, 0.32, 0.88, 1.0), roughness=0.30,
                                       emission_color=(0.06, 0.32, 0.92), emission_strength=0.10, ao_strength=0.30)
    m["mush_orange"] = make_textured_mat("Mush_Orange", None, tint=(0.88, 0.24, 0.04, 1.0), roughness=0.34,
                                         emission_color=(0.82, 0.22, 0.02), emission_strength=0.08, ao_strength=0.30)
    m["mush_violet"] = make_textured_mat("Mush_Violet", None, tint=(0.40, 0.08, 0.78, 1.0), roughness=0.32,
                                         emission_color=(0.35, 0.06, 0.78), emission_strength=0.08, ao_strength=0.30)
    m["mush_gold"] = make_textured_mat("Mush_Gold", None, tint=(0.88, 0.52, 0.05, 1.0), roughness=0.34,
                                       emission_color=(0.82, 0.48, 0.04), emission_strength=0.06, ao_strength=0.30)
    m["mush_spot"] = make_textured_mat("Mush_Spot", None, tint=(0.98, 0.96, 0.88, 1.0), roughness=0.4,
                                       emission_color=(0.96, 0.92, 0.80), emission_strength=0.5, ao_strength=0.0)
    return m


# ---------------------------------------------------------------------------
# 1. FORTRESS OF VALENHOLD (GRAND MEDIEVAL FANTASY CITADEL!)
# ---------------------------------------------------------------------------
def build_castle(col, m):
    # Paved stone courtyard foundation plinth
    add_prim('cube', "Castle_Yard", (0, 0, 0.05), (2.25, 2.25, 0.06), col, m["cobble"], smooth=False)

    # Four battered fortress curtain walls with dark timber parapets & crenellated merlons
    wall_len = 2.02
    wall_h = 0.72
    wall_t = 0.22
    # Back NW (-X), Back NE (+Y), Front SW (-Y), Front SE (+X with gatehouse opening!)
    wall_specs = [
        ("Wall_NW", (-wall_len, 0, wall_h * 0.5), (wall_t, wall_len, wall_h * 0.5)),
        ("Wall_NE", (0, wall_len, wall_h * 0.5), (wall_len, wall_t, wall_h * 0.5)),
        ("Wall_SW", (0, -wall_len, wall_h * 0.5), (wall_len, wall_t, wall_h * 0.5)),
        # SE front wall split left & right around monumental gatehouse!
        ("Wall_SE_L", (wall_len, -1.26, wall_h * 0.5), (wall_t, 0.74, wall_h * 0.5)),
        ("Wall_SE_R", (wall_len,  1.26, wall_h * 0.5), (wall_t, 0.74, wall_h * 0.5)),
    ]
    for wname, wloc, wsc in wall_specs:
        add_prim('cube', wname, wloc, wsc, col, m["castle_stone"], smooth=False, bevel=0.03)
        # Sloped stone batter plinth at base of outer wall
        add_prim('cube', wname + "_Plinth", (wloc[0], wloc[1], 0.12),
                 (wsc[0] + 0.08, wsc[1] + 0.08, 0.14), col, m["castle_trim"], smooth=False, bevel=0.02)
        # Dark timber parapet catwalk along top of wall
        add_prim('cube', wname + "_Walk", (wloc[0], wloc[1], wall_h + 0.03),
                 (wsc[0] + 0.03, wsc[1] + 0.03, 0.04), col, m["dark_wood"], smooth=False)

    # Crenellated stone merlons lining every curtain wall
    for i in range(-4, 5):
        pos = i * 0.42
        add_prim('cube', f"Merlon_NW_{i}", (-wall_len - 0.14, pos, wall_h + 0.14), (0.09, 0.12, 0.11), col, m["castle_stone"], smooth=False)
        add_prim('cube', f"Merlon_NE_{i}", (pos, wall_len + 0.14, wall_h + 0.14), (0.12, 0.09, 0.11), col, m["castle_stone"], smooth=False)
        add_prim('cube', f"Merlon_SW_{i}", (pos, -wall_len - 0.14, wall_h + 0.14), (0.12, 0.09, 0.11), col, m["castle_stone"], smooth=False)
        if abs(pos) > 0.65:
            add_prim('cube', f"Merlon_SE_{i}", (wall_len + 0.14, pos, wall_h + 0.14), (0.09, 0.12, 0.11), col, m["castle_stone"], smooth=False)

    # Monumental Fortified SE Front Gatehouse with Raised Iron Portcullis & Glowing Wall-Torches!
    add_prim('cube', "Gate_Lintel", (wall_len + 0.04, 0, wall_h + 0.08), (0.28, 0.62, 0.24), col, m["castle_trim"], smooth=False, bevel=0.03)
    add_prim('cube', "Gate_ArchWood", (wall_len + 0.02, 0, 0.34), (0.16, 0.48, 0.34), col, m["dark_wood"], smooth=False)
    for bar_i in range(-3, 4):
        add_prim('cyl', f"Portcullis_{bar_i}", (wall_len + 0.20, bar_i * 0.12, 0.44), (0.016, 0.016, 0.22), col, m["wrought_iron"])
    for gy in (-0.54, 0.54):
        add_prim('cube', f"Gate_Buttress_{gy}", (wall_len + 0.18, gy, 0.44), (0.14, 0.14, 0.44), col, m["castle_trim"], smooth=False, bevel=0.02)
        add_prim('sphere', f"Gate_Torch_{gy}", (wall_len + 0.34, gy, 0.66), (0.06, 0.06, 0.09), col, m["window_glow"])

    # Four Tall Battered Corner Watchtowers with Timber Hoardings & Flag-Topped Parapets!
    for ti, (tx, ty) in enumerate([(-2.06, 2.06), (2.06, 2.06), (-2.06, -2.06), (2.06, -2.06)]):
        th = 1.48 if (tx < 0 and ty > 0) else 1.24
        add_prim('cone', f"Tower_Base_{ti}", (tx, ty, 0.22), (0.44, 0.44, 0.24), col, m["castle_trim"], r1=1.0, r2=0.82, depth=2.0, verts=16)
        add_prim('cyl', f"Tower_Body_{ti}", (tx, ty, th * 0.5 + 0.10), (0.36, 0.36, th * 0.5), col, m["castle_stone"], verts=16)
        add_prim('cyl', f"Tower_Corbel_{ti}", (tx, ty, th + 0.10), (0.43, 0.43, 0.12), col, m["castle_trim"], verts=16)
        add_prim('cyl', f"Tower_TopDark_{ti}", (tx, ty, th + 0.22), (0.34, 0.34, 0.03), col, m["dark_wood"], verts=16)
        # 8 crenelations around tower crown
        for ci in range(8):
            ca = (ci / 8.0) * math.tau
            add_prim('cube', f"Tower_Merl_{ti}_{ci}", (tx + math.cos(ca) * 0.39, ty + math.sin(ca) * 0.39, th + 0.26),
                     (0.08, 0.08, 0.09), col, m["castle_stone"], rot=(0, 0, ca), smooth=False)
        # Tallest northern tower flies the fluttering Royal Blue Fortress Banner!
        if ti == 0:
            add_prim('cyl', "Castle_FlagPole", (tx, ty, th + 0.62), (0.025, 0.025, 0.44), col, m["bronze"])
            add_prim('cube', "Castle_Banner", (tx + 0.24, ty, th + 0.88), (0.26, 0.02, 0.15), col, m["royal_blue"], smooth=True, subsurf=1)

    # RICH INTERIOR CITADEL BUILDINGS (closely echoing champions.jpg courtyard composition!)
    # A. Grand Round Citadel Keep (North-West inner courtyard)
    add_prim('cyl', "Keep_Main", (-0.75, 0.55, 0.72), (0.58, 0.58, 0.72), col, m["castle_stone"], verts=20)
    add_prim('cone', "Keep_Roof", (-0.75, 0.55, 1.72), (0.68, 0.68, 0.38), col, m["thatch"], r1=1.0, r2=0.06, depth=2.0, verts=20)
    add_prim('sphere', "Keep_Finial", (-0.75, 0.55, 2.12), (0.07, 0.07, 0.09), col, m["gold"])

    # B. Northern Great Hall Wing (L-shaped timber-and-stone barracks with weathered cedar roofs & glowing windows)
    halls = [
        ("Hall_North", (-0.10,  1.28, 0.46), (1.05, 0.42, 0.46), 0.0),
        ("Hall_West",  (-1.28, -0.32, 0.44), (0.42, 0.88, 0.44), math.pi * 0.5),
        ("Hall_East",  ( 1.05,  0.96, 0.46), (0.52, 0.42, 0.46), 0.0),
        ("Hall_South", (-0.52, -1.28, 0.42), (0.62, 0.36, 0.42), 0.0),
    ]
    for hname, hloc, hsc, r_ang in halls:
        add_prim('cube', hname, hloc, hsc, col, m["castle_stone"], smooth=False, bevel=0.02)
        if r_ang == 0.0:
            add_pitched_roof(hname + "_Roof", (hloc[0], hloc[1], hloc[2] * 2.0), hsc[0] + 0.06, hsc[1] + 0.08, 0.48, col, m["thatch"], rot_z=0.0)
            # Glowing arched windows
            for wx in (-hsc[0] * 0.45, 0.0, hsc[0] * 0.45):
                add_prim('cube', f"{hname}_Win_{wx:.1f}", (hloc[0] + wx, hloc[1] - hsc[1] - 0.01, hloc[2] + 0.08),
                         (0.08, 0.02, 0.13), col, m["window_glow"])
        else:
            add_pitched_roof(hname + "_Roof", (hloc[0], hloc[1], hloc[2] * 2.0), hsc[1] + 0.06, hsc[0] + 0.08, 0.46, col, m["thatch"], rot_z=r_ang)
            for wy in (-hsc[1] * 0.45, hsc[1] * 0.45):
                add_prim('cube', f"{hname}_Win_{wy:.1f}", (hloc[0] + hsc[0] + 0.01, hloc[1] + wy, hloc[2] + 0.08),
                         (0.02, 0.08, 0.13), col, m["window_glow"])

    # C. Iconic Central Courtyard Chapel / Bell Rotunda Tower (matches champions.jpg!)
    add_prim('cyl', "Rotunda_Base", (0.28, -0.30, 0.46), (0.42, 0.42, 0.46), col, m["castle_stone"], verts=18)
    add_prim('cyl', "Rotunda_Upper", (0.28, -0.30, 1.05), (0.30, 0.30, 0.28), col, m["castle_trim"], verts=18)
    add_prim('cone', "Rotunda_Spire", (0.28, -0.30, 1.56), (0.37, 0.37, 0.34), col, m["thatch"], r1=1.0, r2=0.05, depth=2.0, verts=18)
    add_prim('sphere', "Rotunda_Finial", (0.28, -0.30, 1.92), (0.06, 0.06, 0.08), col, m["gold"])
    add_prim('cube', "Rotunda_Door", (0.68, -0.30, 0.24), (0.04, 0.14, 0.24), col, m["dark_wood"])


# ---------------------------------------------------------------------------
# 2. POST WINDMILL (16 SMOOTH FRAMES OF BILLOWING CANVAS SAILS!)
# ---------------------------------------------------------------------------
def build_windmill(col, m):
    # Heavy stone plinth & timber cross-braced trestle base
    add_prim('cyl', "Mill_StoneBase", (0, 0, 0.10), (0.58, 0.58, 0.10), col, m["castle_trim"], verts=12)
    add_prim('cube', "Mill_Trestle", (0, 0, 0.34), (0.38, 0.38, 0.26), col, m["dark_wood"], smooth=False, bevel=0.02)
    for ang in (0, math.pi * 0.5, math.pi, math.pi * 1.5):
        add_prim('cube', f"Mill_Brace_{ang:.1f}", (math.cos(ang) * 0.36, math.sin(ang) * 0.36, 0.26),
                 (0.08, 0.08, 0.32), col, m["dark_wood"],
                 rot=(math.sin(ang) * 0.52, -math.cos(ang) * 0.52, 0), smooth=False)

    # Rustic timber-framed Millhouse body
    add_prim('cube', "Mill_Body", (0, 0, 0.96), (0.46, 0.44, 0.52), col, m["wood"], smooth=False, bevel=0.025)
    # Corner timber framing posts
    for sx in (-0.45, 0.45):
        for sy in (-0.43, 0.43):
            add_prim('cube', f"Mill_Post_{sx}_{sy}", (sx, sy, 0.96), (0.055, 0.055, 0.54), col, m["dark_wood"], smooth=False)

    # Steep thatched/shingled hipped roof with overhanging eaves
    add_pitched_roof("Mill_Roof", (0, 0, 1.46), 0.58, 0.56, 0.54, col, m["thatch"], rot_z=0.0)
    add_prim('cube', "Mill_RoofRidge", (0, 0, 2.00), (0.58, 0.05, 0.05), col, m["dark_wood"], smooth=False)

    # Warm glowing doorway, porch stairs, leaning spare millstone & flour sacks!
    add_prim('cube', "Mill_DoorFrame", (0.47, 0.0, 0.72), (0.04, 0.18, 0.26), col, m["dark_wood"])
    add_prim('cube', "Mill_DoorGlow", (0.48, 0.0, 0.72), (0.02, 0.13, 0.21), col, m["window_glow"])
    # Wooden entry stairs on SE front
    for si in range(5):
        add_prim('cube', f"Mill_Step_{si}", (0.54 + si * 0.09, 0.0, 0.44 - si * 0.09),
                 (0.06, 0.20, 0.03), col, m["wood"], smooth=False)
    # Leaning stone millwheel & grain sacks beside base (just like champions.jpg!)
    add_prim('cyl', "Mill_SpareStone", (-0.64, -0.58, 0.06), (0.18, 0.18, 0.06), col, m["castle_stone"], verts=18)
    add_prim('cyl', "Mill_StoneHole", (-0.64, -0.58, 0.07), (0.05, 0.05, 0.07), col, m["dark_wood"], verts=12)
    for si, sloc in enumerate([(-0.46, 0.44, 0.13), (-0.34, 0.54, 0.12)]):
        add_prim('sphere', f"Mill_Sack_{si}", sloc, (0.13, 0.11, 0.15), col, m["sail"], subsurf=1)

    # ANIMATED 4-BLADE LATTICE WINDMILL SAILS HUB (faces SE-front +X/-Y toward camera!)
    sail_hub = bpy.data.objects.new("Windmill_SailHub", None)
    sail_hub.location = (0.36, -0.34, 1.24)
    # Orient hub facing directly along (+1, -1) isometric front toward camera!
    sail_hub.rotation_euler = Euler((0, 0, math.radians(-45.0)))
    link_to(sail_hub, col)

    # Axle shaft & iron hub cap
    add_prim('cyl', "Mill_Axle", (0.10, 0, 0), (0.075, 0.075, 0.22), col, m["dark_wood"], sail_hub,
             rot=(0, math.pi * 0.5, 0))
    add_prim('sphere', "Mill_HubCap", (0.24, 0, 0), (0.09, 0.10, 0.10), col, m["wrought_iron"], sail_hub)

    # 4 ornate wooden lattice sails with pitched hand-painted canvas vanes!
    for bi in range(4):
        b_ang = bi * math.pi * 0.5
        arm_piv = bpy.data.objects.new(f"Mill_SailArm_{bi}", None)
        arm_piv.location = (0.22, 0, 0)
        arm_piv.rotation_euler = Euler((b_ang, 0, 0))
        link_to(arm_piv, col, sail_hub)
        # Main long oak spar
        add_prim('cube', f"Mill_Spar_{bi}", (0, 0, 0.56), (0.032, 0.036, 0.58), col, m["dark_wood"], arm_piv, smooth=False)
        # Cross wooden lattice ribs
        for ri in range(6):
            rz = 0.28 + ri * 0.165
            add_prim('cube', f"Mill_Rib_{bi}_{ri}", (0.015, 0.14, rz), (0.016, 0.16, 0.018), col, m["wood"], arm_piv,
                     rot=(0, 0, math.radians(-10)), smooth=False)
        # Pitched billowing stitched canvas sail panel
        add_prim('cube', f"Mill_Canvas_{bi}", (0.024, 0.15, 0.70), (0.012, 0.16, 0.44), col, m["sail"], arm_piv,
                 rot=(0, 0, math.radians(-10)), smooth=False)
        # Outer spar framing strip
        add_prim('cube', f"Mill_OuterBar_{bi}", (0.040, 0.29, 0.70), (0.014, 0.014, 0.44), col, m["dark_wood"], arm_piv, smooth=False)

    return {"hub": sail_hub}


# ---------------------------------------------------------------------------
# 3. FOUNTAIN OF YOUTH (16 SMOOTH FRAMES OF CASCADING WATER & SPARKLES!)
# ---------------------------------------------------------------------------
def build_fountain(col, m):
    # Stepped circular veined-marble base & lower pool basin
    add_prim('cyl', "Fnt_Step1", (0, 0, 0.06), (1.02, 1.02, 0.06), col, m["marble"], verts=28)
    add_prim('cyl', "Fnt_BasinWall", (0, 0, 0.22), (0.90, 0.90, 0.16), col, m["marble"], verts=28)
    add_prim('torus', "Fnt_BasinRim", (0, 0, 0.37), (0.90, 0.90, 0.45), col, m["marble"], maj=1.0, min=0.09, mseg=32)
    add_prim('torus', "Fnt_GoldBand", (0, 0, 0.22), (0.91, 0.91, 0.18), col, m["bronze"], maj=1.0, min=0.04, mseg=32)
    water_low = add_prim('cyl', "Fnt_WaterLow", (0, 0, 0.30), (0.83, 0.83, 0.04), col, m["fountain_water"], verts=28)

    # Central fluted pedestal & middle basin
    add_prim('cyl', "Fnt_Pedestal1", (0, 0, 0.48), (0.28, 0.28, 0.24), col, m["marble"], verts=20)
    add_prim('cone', "Fnt_BowlMid", (0, 0, 0.64), (0.56, 0.56, 0.14), col, m["marble"], r1=0.55, r2=1.0, depth=2.0, verts=24)
    add_prim('torus', "Fnt_BowlMidRim", (0, 0, 0.77), (0.56, 0.56, 0.28), col, m["bronze"], maj=1.0, min=0.07, mseg=28)
    water_mid = add_prim('cyl', "Fnt_WaterMid", (0, 0, 0.74), (0.50, 0.50, 0.03), col, m["fountain_water"], verts=24)

    # Upper bowl & gilded finial spout
    add_prim('cyl', "Fnt_Pedestal2", (0, 0, 0.92), (0.16, 0.16, 0.18), col, m["marble"], verts=16)
    add_prim('cone', "Fnt_BowlTop", (0, 0, 1.04), (0.30, 0.30, 0.09), col, m["marble"], r1=0.55, r2=1.0, depth=2.0, verts=20)
    add_prim('sphere', "Fnt_SpoutOrb", (0, 0, 1.14), (0.10, 0.10, 0.12), col, m["gold"])

    # Two Classical Fluted Ionic Columns flanking the Fountain (exact signature silhouette from champions.jpg!)
    for ci, (cx, cy) in enumerate([(-0.96, 0.76), (0.96, -0.76)]):
        add_prim('cube', f"Fnt_ColPlinth_{ci}", (cx, cy, 0.08), (0.22, 0.22, 0.08), col, m["marble"], smooth=False, bevel=0.02)
        add_prim('cyl', f"Fnt_ColShaft_{ci}", (cx, cy, 0.64), (0.13, 0.13, 0.52), col, m["marble"], verts=16)
        add_prim('torus', f"Fnt_ColCap_{ci}", (cx, cy, 1.16), (0.16, 0.16, 0.18), col, m["bronze"], maj=1.0, min=0.22)
        add_prim('sphere', f"Fnt_ColUrn_{ci}", (cx, cy, 1.28), (0.12, 0.12, 0.15), col, m["marble"])

    # Animated Water Plume, Cascading Droplet Ribbons & Sparkling Mist Pearls (16 smooth frames!)
    plume = add_prim('cone', "Fnt_Plume", (0, 0, 1.38), (0.14, 0.14, 0.26), col, m["water_foam"], r1=0.28, r2=1.0, depth=2.0, verts=16)
    drops = []
    for i in range(16):
        ang = (i / 16.0) * math.tau
        d = add_prim('sphere', f"Fnt_Drop_{i}", (math.cos(ang) * 0.4, math.sin(ang) * 0.4, 0.9),
                     (0.055, 0.055, 0.075), col, m["water_foam"], seg=10, rings=8)
        drops.append((d, ang, i % 2))
    ripples = [
        add_prim('torus', "Fnt_Ripple1", (0, 0, 0.34), (0.42, 0.42, 0.10), col, m["water_foam"], maj=1.0, min=0.05),
        add_prim('torus', "Fnt_Ripple2", (0, 0, 0.34), (0.68, 0.68, 0.10), col, m["water_foam"], maj=1.0, min=0.04),
    ]
    return {"plume": plume, "drops": drops, "ripples": ripples, "wlow": water_low, "wmid": water_mid}


def animate_fountain(rig, phase):
    th = phase * math.tau
    rig["plume"].scale = (0.14 + 0.03 * math.sin(th * 2.0), 0.14 + 0.03 * math.cos(th * 2.0), 0.25 + 0.05 * math.sin(th))
    rig["plume"].location.z = 1.36 + 0.04 * math.sin(th)
    for idx, (d, ang, tier) in enumerate(rig["drops"]):
        t = (phase + idx / 16.0) % 1.0
        if tier == 0:
            # Upper jet arching from crown spout to middle bowl
            r = 0.08 + t * 0.38
            z = 1.24 + math.sin(t * math.pi) * 0.34 - t * 0.50
        else:
            # Middle bowl cascading down into main pool
            r = 0.48 + t * 0.28
            z = 0.76 - (t ** 1.6) * 0.44
        d.location = (math.cos(ang) * r, math.sin(ang) * r, z)
        sc = 0.042 + 0.025 * math.sin(t * math.pi)
        d.scale = (sc, sc, sc * 1.4)
    # Expanding shimmering pool ripples
    for ri, rp in enumerate(rig["ripples"]):
        rt = (phase + ri * 0.5) % 1.0
        rr = 0.36 + rt * 0.42
        rp.scale = (rr, rr, 0.08 * (1.0 - rt * 0.7))


# ---------------------------------------------------------------------------
# 4. SILENT CRYPTS GOTHIC CEMETERY (HERETIC / HEXEN ATMOSPHERE!)
# ---------------------------------------------------------------------------
def build_cemetery(col, m):
    rng = random.Random(616)
    # Mossy earthen cemetery ground plinth
    add_prim('cube', "Cem_Ground", (0, 0, 0.04), (1.38, 1.38, 0.05), col, m["cemetery_stone"], smooth=False)

    # Perimeter low stone wall + 8 gothic corner/gate piers + wrought-iron spear fencing!
    L = 1.28
    # 4 wall sides (opening on SE +X side for double iron gates)
    walls = [
        ((-L, 0, 0.16), (0.10, L, 0.16)),
        (( 0, L, 0.16), (L, 0.10, 0.16)),
        (( 0,-L, 0.16), (L, 0.10, 0.16)),
        (( L,-0.80, 0.16), (0.10, 0.48, 0.16)),
        (( L, 0.80, 0.16), (0.10, 0.48, 0.16)),
    ]
    for wi, (wloc, wsc) in enumerate(walls):
        add_prim('cube', f"Cem_Wall_{wi}", wloc, wsc, col, m["cemetery_stone"], smooth=False, bevel=0.02)

    # Stone piers with carved stone finials
    piers = [(-L, -L), (-L, L), (L, -L), (L, L), (-L, 0), (0, L), (0, -L), (L, -0.34), (L, 0.34)]
    for pi, (px, py) in enumerate(piers):
        add_prim('cube', f"Cem_Pier_{pi}", (px, py, 0.34), (0.15, 0.15, 0.34), col, m["cemetery_stone"], smooth=False, bevel=0.02)
        add_prim('sphere', f"Cem_Finial_{pi}", (px, py, 0.74), (0.09, 0.09, 0.12), col, m["cemetery_stone"])

    # Wrought-iron spear-tip fence bars along all 4 perimeter walls
    for idx in range(-6, 7):
        pos = idx * 0.20
        if abs(pos) < 1.15:
            for fx, fy in [(-L, pos), (pos, L), (pos, -L)]:
                add_prim('cyl', f"Fence_{fx:.1f}_{fy:.1f}_{idx}", (fx, fy, 0.46), (0.015, 0.015, 0.24), col, m["wrought_iron"])
                add_prim('cone', f"Spear_{fx:.1f}_{fy:.1f}_{idx}", (fx, fy, 0.72), (0.026, 0.026, 0.06), col, m["wrought_iron"])
            if abs(pos) > 0.38:
                add_prim('cyl', f"FenceSE_{idx}", (L, pos, 0.46), (0.015, 0.015, 0.24), col, m["wrought_iron"])
                add_prim('cone', f"SpearSE_{idx}", (L, pos, 0.72), (0.026, 0.026, 0.06), col, m["wrought_iron"])
    # Horizontal iron fence rails + arched gothic SE entrance gate!
    for rloc, rsc in [((-L, 0, 0.62), (0.02, L, 0.02)), ((0, L, 0.62), (L, 0.02, 0.02)), ((0, -L, 0.62), (L, 0.02, 0.02))]:
        add_prim('cube', "Cem_Rail", rloc, rsc, col, m["wrought_iron"], smooth=False)
    add_prim('torus', "Cem_GateArch", (L, 0, 0.66), (0.34, 0.34, 0.16), col, m["wrought_iron"],
             rot=(0, math.pi * 0.5, 0), maj=1.0, min=0.07)
    for gi in (-0.22, -0.10, 0.10, 0.22):
        add_prim('cyl', f"Cem_GateBar_{gi}", (L, gi, 0.42), (0.018, 0.018, 0.36), col, m["wrought_iron"])

    # Central Domed Octagonal Gothic Crypt Mausoleum!
    add_prim('cyl', "Crypt_Step", (-0.08, 0.06, 0.12), (0.52, 0.52, 0.08), col, m["cemetery_stone"], verts=8, smooth=False)
    add_prim('cyl', "Crypt_Body", (-0.08, 0.06, 0.52), (0.42, 0.42, 0.36), col, m["cemetery_stone"], verts=8, smooth=False)
    add_prim('sphere', "Crypt_Dome", (-0.08, 0.06, 0.90), (0.40, 0.40, 0.28), col, m["cemetery_stone"], seg=12, rings=10, smooth=False)
    add_prim('cube', "Crypt_Portal", (0.32, 0.06, 0.38), (0.08, 0.16, 0.26), col, m["wrought_iron"], smooth=False)
    add_prim('cone', "Crypt_CrossTop", (-0.08, 0.06, 1.24), (0.04, 0.04, 0.14), col, m["wrought_iron"])

    # 16 Weathered Tilted Gothic Tombstones, Celtic Crosses & Sarcophagi!
    grave_spots = [
        (-0.85,  0.75), (-0.45,  0.85), ( 0.42,  0.80), ( 0.78,  0.72),
        (-0.88,  0.18), (-0.82, -0.42), (-0.75, -0.82), (-0.24, -0.84),
        ( 0.24, -0.82), ( 0.72, -0.78), ( 0.68, -0.34), ( 0.74,  0.34),
        (-0.42, -0.45), ( 0.32,  0.52),
    ]
    for gi, (gx, gy) in enumerate(grave_spots):
        tilt_x = math.radians(rng.uniform(-12, 12))
        tilt_y = math.radians(rng.uniform(-14, 14))
        gh = rng.uniform(0.20, 0.34)
        add_prim('cube', f"Grave_{gi}", (gx, gy, gh * 0.75), (0.045, 0.11, gh),
                 col, m["marble"] if gi % 3 == 0 else m["cemetery_stone"],
                 rot=(tilt_x, tilt_y, rng.uniform(-0.25, 0.25)), smooth=False, bevel=0.015)
        if gi % 4 == 0:
            # Celtic stone cross arm!
            add_prim('cube', f"GraveCross_{gi}", (gx, gy, gh * 1.15), (0.04, 0.16, 0.045),
                     col, m["cemetery_stone"], rot=(tilt_x, tilt_y, 0), smooth=False)


# ---------------------------------------------------------------------------
# 5. GOLD MINE WATCHTOWER & GLEAMING GOLD ORE CHUTE (champions.jpg!)
# ---------------------------------------------------------------------------
def build_gold_mine(col, m):
    rng = random.Random(79)
    # Dark excavated mine shaft pit ringed with craggy boulders
    add_prim('cyl', "Mine_Pit", (-0.10, 0.08, 0.03), (0.62, 0.56, 0.04), col, m["wrought_iron"], verts=16)
    for ri in range(8):
        ang = (ri / 8.0) * math.tau
        rx = -0.10 + math.cos(ang) * 0.64
        ry = 0.08 + math.sin(ang) * 0.58
        add_prim('ico', f"Mine_RimRock_{ri}", (rx, ry, 0.14),
                 (rng.uniform(0.18, 0.30), rng.uniform(0.16, 0.26), rng.uniform(0.14, 0.24)),
                 col, m["rock"], smooth=False)

    # Sturdy Elevated Timber Hoist Watchtower straddling the mine shaft
    post_locs = [(-0.56, -0.34), (0.36, -0.34), (-0.56, 0.50), (0.36, 0.50)]
    for pi, (px, py) in enumerate(post_locs):
        add_prim('cube', f"Mine_Post_{pi}", (px, py, 0.88), (0.065, 0.065, 0.90), col, m["dark_wood"], smooth=False)
    # Cross bracing beams
    add_prim('cube', "Mine_Brace1", (-0.10, -0.34, 0.62), (0.50, 0.045, 0.045), col, m["wood"], rot=(0, math.radians(34), 0), smooth=False)
    add_prim('cube', "Mine_Brace2", ( 0.36,  0.08, 0.62), (0.045, 0.46, 0.045), col, m["wood"], rot=(math.radians(-34), 0, 0), smooth=False)

    # Elevated guard/hoist deck & parapet railing
    add_prim('cube', "Mine_Deck", (-0.10, 0.08, 1.18), (0.56, 0.52, 0.06), col, m["wood"], smooth=False)
    for rloc, rsc in [
        ((-0.10, -0.40, 1.38), (0.56, 0.035, 0.04)),
        ((-0.10,  0.56, 1.38), (0.56, 0.035, 0.04)),
        ((-0.62,  0.08, 1.38), (0.035, 0.50, 0.04)),
        (( 0.42,  0.08, 1.38), (0.035, 0.50, 0.04)),
    ]:
        add_prim('cube', "Mine_Rail", rloc, rsc, col, m["dark_wood"], smooth=False)

    # Pitched weathered timber roof over tower + glowing warm miner's lantern!
    add_pitched_roof("Mine_Roof", (-0.10, 0.08, 1.78), 0.66, 0.62, 0.48, col, m["wood"], rot_z=0.0)
    add_prim('sphere', "Mine_Lantern", (0.34, -0.26, 1.56), (0.07, 0.07, 0.10), col, m["window_glow"])

    # Wooden Access Ladder leaning against front left post
    for side_x in (-0.36, -0.18):
        add_prim('cyl', f"Mine_LadRail_{side_x}", (side_x, -0.52, 0.58), (0.025, 0.025, 0.66), col, m["wood"],
                 rot=(math.radians(16), 0, 0))
    for rung_i in range(6):
        rz = 0.16 + rung_i * 0.19
        ry = -0.64 + rung_i * 0.055
        add_prim('cyl', f"Mine_Rung_{rung_i}", (-0.27, ry, rz), (0.018, 0.018, 0.10), col, m["wood"],
                 rot=(0, math.pi * 0.5, 0))

    # Angled Wooden Timber Ore Chute spilling Glittering Gold Ore Mound onto SE meadow!
    add_prim('cube', "Mine_ChuteFloor", (0.52, -0.26, 0.52), (0.48, 0.18, 0.035), col, m["wood"],
             rot=(0, math.radians(38), math.radians(-22)), smooth=False)
    for sy in (-0.16, 0.16):
        add_prim('cube', f"Mine_ChuteSide_{sy}", (0.52, -0.26 + sy, 0.58), (0.48, 0.025, 0.09), col, m["dark_wood"],
                 rot=(0, math.radians(38), math.radians(-22)), smooth=False)

    # Rich Glittering Heaped Mound of Sculpted Gold Nuggets & Ore spilling out of chute!
    for gi in range(28):
        ang = rng.uniform(0, math.tau)
        rad = rng.uniform(0.0, 0.44)
        gx = 0.78 + math.cos(ang) * rad
        gy = -0.44 + math.sin(ang) * rad * 0.85
        gz = 0.06 + max(0.0, 0.24 - rad * 0.45) + rng.uniform(0, 0.08)
        sc = rng.uniform(0.08, 0.16)
        add_prim('ico', f"Mine_GoldNug_{gi}", (gx, gy, gz), (sc * 1.1, sc, sc * 0.85), col, m["gold"], smooth=False, sub=1)


# ---------------------------------------------------------------------------
# 6. RING OF THE FAE / ENCHANTED MUSHROOM CIRCLE (16 SMOOTH FRAMES!)
# ---------------------------------------------------------------------------
def build_fairy_ring(col, m):
    rng = random.Random(404)
    # Lush circular mossy glade core with luminous central fairy glow!
    add_prim('cyl', "Fae_MossRing", (0, 0, 0.02), (0.98, 0.92, 0.02), col, m["moss"], verts=24)
    core_glow = add_prim('sphere', "Fae_CenterGlow", (0, 0, 0.10), (0.36, 0.34, 0.07), col, m["fae_glow"])

    # Sculpted vibrant fairytale toadstools arranged in an organic ring (matching champions.jpg!)
    cap_mats = [m["mush_magenta"], m["mush_blue"], m["mush_orange"], m["mush_violet"], m["mush_gold"]]
    mush_specs = [
        (-0.82,  0.34, 0.38, 0.34, 0, True),
        (-0.46,  0.74, 0.44, 0.26, 2, False),
        ( 0.12,  0.84, 0.42, 0.34, 1, True),
        ( 0.72,  0.56, 0.36, 0.36, 4, False),
        ( 0.96,  0.04, 0.32, 0.26, 2, True),
        ( 0.68, -0.58, 0.30, 0.24, 3, False),
        ( 0.10, -0.78, 0.38, 0.32, 3, True),
        (-0.48, -0.66, 0.42, 0.34, 1, False),
        (-0.92, -0.18, 0.34, 0.24, 4, True),
        # Companion baby toadstools
        (-0.62,  0.58, 0.20, 0.16, 4, False),
        ( 0.44,  0.68, 0.22, 0.16, 0, False),
        ( 0.84, -0.32, 0.20, 0.15, 1, False),
        (-0.22, -0.80, 0.18, 0.14, 0, False),
    ]
    for mi, (mx, my, mh, mr, cm_i, spotted) in enumerate(mush_specs):
        lean_x = rng.uniform(-0.18, 0.18)
        lean_y = rng.uniform(-0.18, 0.18)
        # Tapered curved toadstool stem
        add_prim('cone', f"Mush_Stem_{mi}", (mx, my, mh * 0.5), (mr * 0.34, mr * 0.34, mh * 0.52),
                 col, m["mush_stem"], r1=1.0, r2=0.65, depth=2.0, rot=(lean_x, lean_y, 0))
        # Domed colorful mushroom cap
        cap_z = mh * 0.98
        add_prim('sphere', f"Mush_Cap_{mi}", (mx, my, cap_z), (mr, mr, mr * 0.56),
                 col, cap_mats[cm_i], rot=(lean_x, lean_y, 0), subsurf=1)
        if spotted:
            for si in range(6):
                sa = (si / 6.0) * math.tau + mi
                sr = mr * 0.62
                add_prim('sphere', f"Mush_Spot_{mi}_{si}",
                         (mx + math.cos(sa) * sr, my + math.sin(sa) * sr, cap_z + mr * 0.34),
                         (mr * 0.14, mr * 0.14, mr * 0.08), col, m["mush_spot"])

    # 12 Orbiting Magical Golden & Emerald Fairy Fireflies (smoothly animated across 16 frames!)
    fireflies = []
    for fi in range(12):
        ang = (fi / 12.0) * math.tau
        rad = 0.24 + (fi % 3) * 0.26
        ff = add_prim('sphere', f"Fae_Firefly_{fi}", (math.cos(ang) * rad, math.sin(ang) * rad, 0.35),
                      (0.048, 0.048, 0.048), col, m["fae_spark"] if fi % 2 == 0 else m["fae_glow"], seg=10, rings=8)
        fireflies.append((ff, ang, rad, fi))
    return {"core": core_glow, "fireflies": fireflies}


def animate_fairy_ring(rig, phase):
    th = phase * math.tau
    pulse = 1.0 + 0.24 * math.sin(th)
    rig["core"].scale = (0.36 * pulse, 0.34 * pulse, 0.07 * pulse)
    for ff, base_ang, rad, fi in rig["fireflies"]:
        direction = 1.0 if fi % 2 == 0 else -1.0
        a = base_ang + direction * th
        z = 0.26 + 0.28 * (0.5 + 0.5 * math.sin(th * 2.0 + fi * 1.1))
        r = rad + 0.09 * math.sin(th + fi)
        ff.location = (math.cos(a) * r, math.sin(a) * r, z)
        sc = 0.036 + 0.024 * (0.5 + 0.5 * math.cos(th * 2.0 + fi * 1.7))
        ff.scale = (sc, sc, sc)


# ---------------------------------------------------------------------------
# 7. ARCANE SHRINE / HORNED MAGIC WELL (16 SMOOTH FRAMES! champions.jpg!)
# ---------------------------------------------------------------------------
def build_magic_well(col, m):
    # Circular carved runic stone well base with bronze trim bands
    add_prim('cyl', "Well_Step", (0, 0, 0.06), (0.64, 0.64, 0.06), col, m["castle_trim"], verts=20)
    add_prim('cyl', "Well_Wall", (0, 0, 0.30), (0.54, 0.54, 0.26), col, m["castle_stone"], verts=20)
    add_prim('torus', "Well_Rim", (0, 0, 0.56), (0.54, 0.54, 0.30), col, m["marble"], maj=1.0, min=0.11, mseg=24)
    add_prim('torus', "Well_BronzeRing", (0, 0, 0.32), (0.55, 0.55, 0.22), col, m["bronze"], maj=1.0, min=0.05, mseg=24)
    # Swirling luminous sapphire-cyan arcane water pool
    pool = add_prim('cyl', "Well_ArcaneWater", (0, 0, 0.48), (0.45, 0.45, 0.04), col, m["arcane_blue"], verts=20)

    # Ornate Carved Pillars & Dramatic Horned Gargoyle/Runic Bronze Arch (signature champions.jpg silhouette!)
    for sx in (-0.42, 0.42):
        add_prim('cyl', f"Well_Pillar_{sx}", (sx, 0, 0.86), (0.095, 0.095, 0.34), col, m["bronze"], verts=14)
        add_prim('torus', f"Well_PillarCap_{sx}", (sx, 0, 1.18), (0.12, 0.12, 0.14), col, m["gold"], maj=1.0, min=0.22)
        # Dramatic curved arcane bull-horns crowning the shrine!
        for hi, (hx, hz, hrad, rot_y) in enumerate([
            (sx * 1.18, 1.28, 0.075, sx * 0.45),
            (sx * 1.38, 1.46, 0.055, sx * 0.15),
            (sx * 1.24, 1.66, 0.032, sx * -0.45),
        ]):
            add_prim('cone', f"Well_Horn_{sx}_{hi}", (hx, 0, hz), (hrad, hrad, 0.16),
                     col, m["marble"], rot=(0, rot_y, 0), r1=1.0, r2=0.55, depth=2.0)

    # Cross arch crown cradling the floating emerald orb
    add_prim('torus', "Well_Arch", (0, 0, 1.18), (0.42, 0.42, 0.22), col, m["bronze"],
             rot=(math.pi * 0.5, 0, 0), maj=1.0, min=0.14)

    # Levitating, Rotating Faceted Radiant Emerald Arcane Crystal Orb + Orbiting Rune Motes!
    orb = add_prim('ico', "Well_EmeraldOrb", (0, 0, 1.18), (0.24, 0.24, 0.28), col, m["arcane_emerald"], smooth=False, sub=1)
    orb_ring = add_prim('torus', "Well_RuneHalo", (0, 0, 1.18), (0.34, 0.34, 0.14), col, m["gold"], maj=1.0, min=0.06)
    sparks = []
    for si in range(8):
        ang = (si / 8.0) * math.tau
        sp = add_prim('ico', f"Well_Spark_{si}", (math.cos(ang) * 0.32, math.sin(ang) * 0.32, 0.8),
                      (0.045, 0.045, 0.065), col, m["arcane_emerald"] if si % 2 == 0 else m["arcane_blue"], smooth=False, sub=1)
        sparks.append((sp, ang, si))
    return {"orb": orb, "halo": orb_ring, "pool": pool, "sparks": sparks}


def animate_magic_well(rig, phase):
    th = phase * math.tau
    rig["orb"].location.z = 1.18 + 0.08 * math.sin(th)
    rig["orb"].rotation_euler = Euler((0.25 * math.sin(th), 0.20 * math.cos(th), th))
    rig["halo"].location.z = 1.18 + 0.08 * math.sin(th)
    rig["halo"].rotation_euler = Euler((math.radians(24) * math.sin(th), math.radians(24) * math.cos(th), -th))
    rig["pool"].location.z = 0.48 + 0.025 * math.sin(th * 2.0)
    for sp, ang, si in rig["sparks"]:
        t = (phase + si / 8.0) % 1.0
        a = ang + th
        r = 0.34 * (1.0 - 0.35 * t)
        z = 0.56 + t * 0.92
        sp.location = (math.cos(a) * r, math.sin(a) * r, z)
        sc = 0.045 * math.sin(t * math.pi)
        sp.scale = (sc, sc, sc * 1.4)


# ---------------------------------------------------------------------------
# RENDERING & SPRITESHEET ASSEMBLY
# ---------------------------------------------------------------------------
def render_static(scene, col, out_name, res_x, res_y, target_z):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    path = os.path.join(STRUCT_DIR, out_name)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    postprocess_sprite(path, saturation=1.20, contrast=1.12, warmth=1.05, sharpen_amount=0.48)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered static structure: {out_name} ({res_x}x{res_y})")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def render_animated(scene, col, out_name, res_x, res_y, target_z, nframes, fps, anim_fn):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    sheet = Image.new("RGBA", (res_x * nframes, res_y), (0, 0, 0, 0))
    tmp = "/tmp/coh_struct_frame.png"
    for fi in range(nframes):
        phase = fi / float(nframes)
        anim_fn(phase)
        bpy.context.view_layer.update()
        scene.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        postprocess_sprite(tmp, saturation=1.22, contrast=1.12, warmth=1.05, sharpen_amount=0.48)
        fr = Image.open(tmp).convert("RGBA")
        sheet.paste(fr, (fi * res_x, 0))
    out_path = os.path.join(STRUCT_DIR, out_name)
    sheet.save(out_path, optimize=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered {nframes}-frame structure sheet: {out_name} ({sheet.size[0]}x{sheet.size[1]} @ {fps}fps)")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": nframes, "fps": fps, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=24.0, z=0.0)
    scene.cycles.samples = 22
    m = make_struct_mats()

    names = ["Castle", "Windmill", "Fountain", "Cemetery", "GoldMine", "FairyRing", "MagicWell"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c

    build_castle(cols["Castle"], m)
    mill_rig = build_windmill(cols["Windmill"], m)
    fnt_rig = build_fountain(cols["Fountain"], m)
    build_cemetery(cols["Cemetery"], m)
    build_gold_mine(cols["GoldMine"], m)
    fae_rig = build_fairy_ring(cols["FairyRing"], m)
    well_rig = build_magic_well(cols["MagicWell"], m)

    save_blend("structures.blend")

    for c in cols.values():
        c.hide_render = True

    meta = {}
    meta["castle"] = render_static(scene, cols["Castle"], "castle.png", 472, 344, 0.72)

    # 16 SMOOTH FRAMES for Windmill (exact 90-deg seamless 4-blade rotation!)
    def anim_mill(p):
        # Hub faces SE (+1,-1): rotate smoothly around local X axis by 90 deg over 16 frames!
        mill_rig["hub"].rotation_euler = Euler((p * math.pi * 0.5, 0.0, math.radians(-45.0)), 'XYZ')

    meta["windmill"] = render_animated(scene, cols["Windmill"], "windmill_sheet.png", 216, 208, 0.96, 16, 14.0, anim_mill)
    meta["fountain"] = render_animated(scene, cols["Fountain"], "fountain_sheet.png", 188, 164, 0.62, 16, 14.0, lambda p: animate_fountain(fnt_rig, p))
    meta["cemetery"] = render_static(scene, cols["Cemetery"], "cemetery.png", 260, 196, 0.44)
    meta["gold_mine"] = render_static(scene, cols["GoldMine"], "gold_mine.png", 224, 204, 0.88)
    meta["fairy_ring"] = render_animated(scene, cols["FairyRing"], "fairy_ring_sheet.png", 180, 140, 0.34, 16, 12.0, lambda p: animate_fairy_ring(fae_rig, p))
    meta["magic_well"] = render_animated(scene, cols["MagicWell"], "magic_well_sheet.png", 136, 164, 0.80, 16, 14.0, lambda p: animate_magic_well(well_rig, p))

    with open(os.path.join(STRUCT_DIR, "structures_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)

    print("ALL REDESIGNED STRUCTURES & 16-FRAME ANIMATIONS COMPLETE!")


if __name__ == "__main__":
    main()
