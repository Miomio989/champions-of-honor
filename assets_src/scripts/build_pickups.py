"""
Complete Pickups, Artifact & Resource Piles 3D Redesign & Smooth Multi-Frame
Animation Pipeline for Champions of Honor (v0.02):
  - Golden Muscle-Cuirass Artifact (golden_armor_sheet.png — 16 SMOOTH FRAMES!)
  - Overflowing Iron-Bound Treasure Chest (treasure_chest.png)
  - Crackling Hearth Campfire (campfire_sheet.png — 12 SMOOTH FRAMES!)
  - Bubbling Witch's Cauldron (cauldron_sheet.png — 12 SMOOTH FRAMES!)
  - Strapped Lumber Logs & Axe (wood_pile.png)
  - Gleaming Gold Coins & Goblet (gold_pile.png)
  - Crystalline Volcanic Sulfur Mound (sulfur_pile.png)
  - Faceted Multicolor Gems Cluster (gems_pile.png)
  - Arcane Amethyst/Rose Crystal Spires (crystal_cluster.png)

Archives source models to assets_src/models/pickups.blend.
"""
import os
import sys
import math
import json
import random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, make_textured_mat, set_smooth, add_bevel, add_subsurf,
    save_blend, postprocess_sprite, SPRITES_DIR
)

PICK_DIR = os.path.join(SPRITES_DIR, "pickups")
os.makedirs(PICK_DIR, exist_ok=True)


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
        bpy.ops.mesh.primitive_cylinder_add(location=loc, vertices=kwargs.get('verts', 18))
    elif kind == 'cone':
        bpy.ops.mesh.primitive_cone_add(location=loc, vertices=kwargs.get('verts', 16),
                                        radius1=kwargs.get('r1', 1.0), radius2=kwargs.get('r2', 0.0),
                                        depth=kwargs.get('depth', 2.0))
    elif kind == 'sphere':
        bpy.ops.mesh.primitive_uv_sphere_add(location=loc, segments=kwargs.get('seg', 18),
                                             ring_count=kwargs.get('rings', 12))
    elif kind == 'ico':
        bpy.ops.mesh.primitive_ico_sphere_add(location=loc, subdivisions=kwargs.get('sub', 2))
    elif kind == 'torus':
        bpy.ops.mesh.primitive_torus_add(location=loc,
                                         major_radius=kwargs.get('maj', 1.0),
                                         minor_radius=kwargs.get('min', 0.14),
                                         major_segments=kwargs.get('mseg', 24),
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


def create_loft(name, rings, col, mat, parent=None, subsurf=1, smooth=True):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    bm_rings = []
    for center, rx, ry, n, shape_fn in rings:
        cx, cy, cz = center
        row = []
        for i in range(n):
            ang = (i / n) * math.tau
            lx = math.cos(ang) * rx
            ly = math.sin(ang) * ry
            if shape_fn:
                lx, ly = shape_fn(ang, lx, ly)
            row.append(bm.verts.new((cx + lx, cy + ly, cz)))
        bm_rings.append(row)
    n_per = len(bm_rings[0])
    for r in range(len(bm_rings) - 1):
        for i in range(n_per):
            ni = (i + 1) % n_per
            bm.faces.new((bm_rings[r][i], bm_rings[r][ni], bm_rings[r + 1][ni], bm_rings[r + 1][i]))
    bot_c = sum((v.co for v in bm_rings[0]), Vector()) / n_per
    top_c = sum((v.co for v in bm_rings[-1]), Vector()) / n_per
    vb = bm.verts.new(bot_c)
    vt = bm.verts.new(top_c)
    for i in range(n_per):
        ni = (i + 1) % n_per
        bm.faces.new((bm_rings[0][ni], bm_rings[0][i], vb))
        bm.faces.new((bm_rings[-1][i], bm_rings[-1][ni], vt))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    set_smooth(obj, smooth)
    if subsurf > 0:
        add_subsurf(obj, subsurf)
    return obj


def make_pickup_mats():
    m = {}
    m["gold"] = make_textured_mat(
        "P_Gold", "gold_metal.png",
        tint=(1.06, 0.94, 0.64, 1.0), roughness=0.20, metallic=0.95, specular=0.85,
        scale=(2.2, 2.2, 2.2), bump_strength=0.14, ao_strength=0.35
    )
    m["bronze"] = make_textured_mat(
        "P_Bronze", "bronze_filigree.png",
        tint=(0.94, 0.78, 0.56, 1.0), roughness=0.28, metallic=0.90, scale=(2.2, 2.2, 2.2),
        bump_strength=0.18, ao_strength=0.45
    )
    m["oak_chest"] = make_textured_mat(
        "P_ChestWood", "wood_planks.png",
        tint=(0.78, 0.54, 0.36, 1.0), roughness=0.72, scale=(2.4, 2.4, 2.4),
        bump_strength=0.34, ao_strength=0.52
    )
    m["bark"] = make_textured_mat(
        "P_LogBark", "tree_bark.png",
        tint=(0.82, 0.68, 0.56, 1.0), roughness=0.88, scale=(2.4, 2.4, 2.4),
        bump_strength=0.46, ao_strength=0.55
    )
    m["cut_wood"] = make_textured_mat(
        "P_CutWood", "sail_canvas.png",
        tint=(0.94, 0.80, 0.58, 1.0), roughness=0.78, scale=(2.0, 2.0, 2.0),
        bump_strength=0.18, ao_strength=0.38
    )
    m["iron"] = make_textured_mat(
        "P_CastIron", "dark_iron_armor.png",
        tint=(0.24, 0.25, 0.30, 1.0), roughness=0.40, metallic=0.88, scale=(2.5, 2.5, 2.5),
        bump_strength=0.24, ao_strength=0.55
    )
    m["steel"] = make_textured_mat(
        "P_AxeSteel", "marble_stone.png",
        tint=(0.86, 0.90, 0.96, 1.0), roughness=0.18, metallic=0.96, ao_strength=0.28
    )
    m["rock"] = make_textured_mat(
        "P_Rock", "mountain_rock.png",
        tint=(0.72, 0.72, 0.78, 1.0), roughness=0.86, scale=(2.0, 2.0, 2.0),
        bump_strength=0.44, ao_strength=0.58
    )
    m["charred"] = make_textured_mat(
        "P_CharredLog", "tree_bark.png",
        tint=(0.26, 0.16, 0.10, 1.0), roughness=0.92, scale=(2.6, 2.6, 2.6),
        bump_strength=0.45, ao_strength=0.58
    )
    m["coal"] = make_textured_mat(
        "P_GlowCoal", None, tint=(0.95, 0.22, 0.02, 1.0), roughness=0.6,
        emission_color=(1.0, 0.26, 0.02), emission_strength=3.6, ao_strength=0.0
    )
    m["flame_out"] = make_textured_mat(
        "P_FlameOuter", None, tint=(1.0, 0.36, 0.02, 1.0), roughness=0.3,
        emission_color=(1.0, 0.38, 0.04), emission_strength=4.2, ao_strength=0.0
    )
    m["flame_in"] = make_textured_mat(
        "P_FlameInner", None, tint=(1.0, 0.86, 0.18, 1.0), roughness=0.2,
        emission_color=(1.0, 0.88, 0.22), emission_strength=6.2, ao_strength=0.0
    )
    m["brew"] = make_textured_mat(
        "P_WitchBrew", "marble_stone.png",
        tint=(0.72, 0.92, 0.76, 1.0), roughness=0.18,
        emission_color=(0.32, 0.86, 0.44), emission_strength=1.15, ao_strength=0.12
    )
    m["steam"] = make_textured_mat(
        "P_SteamWisp", None, tint=(0.82, 0.96, 0.86, 1.0), roughness=0.5,
        emission_color=(0.45, 0.86, 0.56), emission_strength=0.95, ao_strength=0.0
    )
    m["sulfur"] = make_textured_mat(
        "P_Sulfur", "gold_metal.png",
        tint=(1.02, 0.96, 0.14, 1.0), roughness=0.48, metallic=0.06, specular=0.45,
        scale=(2.4, 2.4, 2.4), bump_strength=0.38, ao_strength=0.42,
        emission_color=(0.88, 0.78, 0.04), emission_strength=0.18
    )
    m["gem_ruby"] = make_textured_mat(
        "P_Ruby", None, tint=(0.88, 0.05, 0.12, 1.0), roughness=0.08, metallic=0.15, specular=0.98,
        emission_color=(0.82, 0.06, 0.10), emission_strength=0.18, ao_strength=0.12
    )
    m["gem_sapphire"] = make_textured_mat(
        "P_Sapphire", None, tint=(0.08, 0.34, 0.96, 1.0), roughness=0.08, metallic=0.15, specular=0.98,
        emission_color=(0.10, 0.38, 0.98), emission_strength=0.18, ao_strength=0.12
    )
    m["gem_emerald"] = make_textured_mat(
        "P_Emerald", None, tint=(0.06, 0.82, 0.28, 1.0), roughness=0.08, metallic=0.15, specular=0.98,
        emission_color=(0.08, 0.80, 0.26), emission_strength=0.18, ao_strength=0.12
    )
    m["gem_amethyst"] = make_textured_mat(
        "P_Amethyst", None, tint=(0.68, 0.16, 0.94, 1.0), roughness=0.08, metallic=0.15, specular=0.98,
        emission_color=(0.62, 0.18, 0.94), emission_strength=0.18, ao_strength=0.12
    )
    m["gem_diamond"] = make_textured_mat(
        "P_Diamond", None, tint=(0.86, 0.96, 1.0, 1.0), roughness=0.04, metallic=0.25, specular=1.0,
        emission_color=(0.74, 0.92, 1.0), emission_strength=0.80, ao_strength=0.08
    )
    m["crys_rose"] = make_textured_mat(
        "P_CrystalRose", None, tint=(0.94, 0.42, 0.82, 1.0), roughness=0.10, metallic=0.10, specular=0.96,
        emission_color=(0.88, 0.32, 0.78), emission_strength=0.22, ao_strength=0.18
    )
    m["crys_violet"] = make_textured_mat(
        "P_CrystalViolet", None, tint=(0.48, 0.28, 0.96, 1.0), roughness=0.10, metallic=0.10, specular=0.96,
        emission_color=(0.42, 0.26, 0.95), emission_strength=0.22, ao_strength=0.18
    )
    m["log_end"] = make_textured_mat(
        "P_LogEndGrain", "log_end.png",
        tint=(1.0, 0.92, 0.80, 1.0), roughness=0.80, use_uv=True, bump_strength=0.10, ao_strength=0.25
    )
    m["rope"] = make_textured_mat(
        "P_Rope", "thatch_roof.png",
        tint=(0.84, 0.70, 0.46, 1.0), roughness=0.95, scale=(3.0, 3.0, 3.0), bump_strength=0.30, ao_strength=0.3
    )
    m["coin_rim"] = make_textured_mat(
        "P_CoinRim", "gold_metal.png",
        tint=(1.0, 0.74, 0.28, 1.0), roughness=0.38, metallic=0.55, specular=0.5,
        scale=(2.2, 2.2, 2.2), bump_strength=0.10, ao_strength=0.22,
        emission_color=(1.0, 0.55, 0.12), emission_strength=0.07
    )
    m["coin_face"] = make_textured_mat(
        "P_CoinFace", "gold_metal.png",
        tint=(1.0, 0.80, 0.34, 1.0), roughness=0.40, metallic=0.55, specular=0.5,
        scale=(5.0, 5.0, 5.0), bump_strength=0.55, ao_strength=0.25,
        emission_color=(1.0, 0.58, 0.14), emission_strength=0.06
    )
    m["gold_bar"] = make_textured_mat(
        "P_GoldBar", "gold_metal.png",
        tint=(1.0, 0.70, 0.24, 1.0), roughness=0.26, metallic=1.0, specular=0.6,
        scale=(1.6, 1.6, 1.6), bump_strength=0.12, ao_strength=0.4
    )
    m["sparkle"] = make_textured_mat(
        "P_Sparkle", None, tint=(1.0, 0.94, 0.56, 1.0), roughness=0.1,
        emission_color=(1.0, 0.88, 0.38), emission_strength=5.0, ao_strength=0.0
    )
    return m


# ---------------------------------------------------------------------------
# 1. ICONIC GOLDEN MUSCLE-CUIRASS ARTIFACT (16 SMOOTH FRAMES! champions.jpg!)
# ---------------------------------------------------------------------------
def build_golden_armor(col, m):
    piv = bpy.data.objects.new("Artifact_CuirassPivot", None)
    piv.location = (0, 0, 0.56)
    # Face front toward SE isometric camera (+X, -Y)
    piv.rotation_euler = Euler((0, 0, math.radians(-135.0)))
    link_to(piv, col)

    def cuirass_prof(ang, lx, ly):
        s = math.sin(ang)
        c = math.cos(ang)
        if s > 0:
            # Sculpted heroic classical Roman/Paladin pectoral bulge!
            ly *= 1.0 + 0.18 * (math.sin(abs(c) * math.pi) ** 1.1)
        return lx, ly

    rings = [
        ((0, 0.00, -0.34), 0.26, 0.18, 20, None),
        ((0, 0.01, -0.18), 0.23, 0.17, 20, cuirass_prof),
        ((0, 0.02,  0.04), 0.30, 0.22, 20, cuirass_prof),
        ((0, 0.03,  0.24), 0.36, 0.24, 20, cuirass_prof),
        ((0, 0.01,  0.38), 0.32, 0.20, 20, None),
        ((0, 0.00,  0.44), 0.17, 0.14, 20, None),
    ]
    create_loft("Artifact_Breastplate", rings, col, m["gold"], piv, subsurf=2)

    # Sculpted Golden Shoulder Caps, Neck Collar Rim, Studs & Blood-Ruby Center Medallion!
    add_prim('torus', "Art_CollarRim", (0, 0, 0.43), (0.18, 0.15, 0.08), col, m["bronze"], piv, maj=1.0, min=0.22)
    add_prim('torus', "Art_WaistRim", (0, 0, -0.33), (0.27, 0.19, 0.08), col, m["bronze"], piv, maj=1.0, min=0.18)
    for sx in (-1, 1):
        add_prim('sphere', f"Art_Shoulder_{sx}", (sx * 0.34, 0.0, 0.32), (0.14, 0.19, 0.15), col, m["gold"], piv, subsurf=1)
        add_prim('torus', f"Art_ArmHole_{sx}", (sx * 0.35, 0.0, 0.22), (0.14, 0.16, 0.12), col, m["bronze"], piv,
                 rot=(0, sx * math.radians(78), 0), maj=1.0, min=0.18)
        # Riveted pectoral studs matching champions.jpg golden cuirass!
        for sz in (-0.16, 0.00, 0.16, 0.28):
            add_prim('sphere', f"Art_Stud_{sx}_{sz}", (sx * 0.12, 0.22, sz), (0.028, 0.022, 0.028), col, m["bronze"], piv)
    add_prim('cube', "Art_Spine", (0, 0.23, 0.04), (0.026, 0.024, 0.30), col, m["bronze"], piv, subsurf=1)
    add_prim('sphere', "Art_ChestRuby", (0, 0.25, 0.20), (0.055, 0.036, 0.068), col, m["gem_ruby"], piv)

    # Orbiting Golden Halo Sparkles
    sparks = []
    for i in range(6):
        ang = (i / 6.0) * math.tau
        sp = add_prim('ico', f"Art_Spark_{i}", (math.cos(ang) * 0.5, math.sin(ang) * 0.5, 0.6),
                      (0.042, 0.042, 0.055), col, m["sparkle"], smooth=False, sub=1)
        sparks.append((sp, ang, i))
    return {"piv": piv, "sparks": sparks}


def animate_golden_armor(rig, phase):
    th = phase * math.tau
    rig["piv"].location.z = 0.58 + 0.09 * math.sin(th)
    rig["piv"].rotation_euler = Euler((0, 0, math.radians(-135.0) + math.sin(th) * math.radians(16.0)))
    for sp, ang, i in rig["sparks"]:
        a = ang + th
        r = 0.46 + 0.06 * math.sin(th * 2.0 + i)
        z = 0.28 + ((phase + i / 6.0) % 1.0) * 0.72
        sp.location = (math.cos(a) * r, math.sin(a) * r, z)
        sc = 0.046 * math.sin(((phase + i / 6.0) % 1.0) * math.pi)
        sp.scale = (sc, sc, sc * 1.4)


# ---------------------------------------------------------------------------
# 2. OVERFLOWING IRON-BOUND TREASURE CHEST
# ---------------------------------------------------------------------------
def build_treasure_chest(col, m):
    rng = random.Random(108)
    root = bpy.data.objects.new("Chest_Root", None)
    root.rotation_euler = Euler((0, 0, math.radians(45.0)))
    link_to(root, col)

    # Heavy oak chest box & forged dark-iron corner bands
    add_prim('cube', "Chest_Base", (0, 0, 0.22), (0.42, 0.30, 0.22), col, m["oak_chest"], root, smooth=False, bevel=0.025)
    for bx in (-0.36, 0.0, 0.36):
        add_prim('cube', f"Chest_Band_{bx}", (bx, 0, 0.22), (0.045, 0.318, 0.232), col, m["iron"], root, smooth=False)
    add_prim('cube', "Chest_Lock", (0.0, -0.32, 0.30), (0.09, 0.03, 0.09), col, m["gold"], root, smooth=False, bevel=0.01)

    # Thrown-open curved vaulted wooden lid hinged at back (+Y)!
    lid_piv = bpy.data.objects.new("Chest_LidPiv", None)
    lid_piv.location = (0, 0.28, 0.44)
    lid_piv.rotation_euler = Euler((math.radians(-62.0), 0, 0))
    link_to(lid_piv, col, root)
    add_prim('cyl', "Chest_LidVault", (0, -0.26, 0.0), (0.28, 0.26, 0.42), col, m["oak_chest"], lid_piv,
             rot=(0, math.pi * 0.5, 0), verts=16)
    for bx in (-0.36, 0.36):
        add_prim('torus', f"Chest_LidBand_{bx}", (bx, -0.26, 0.0), (0.285, 0.27, 0.14), col, m["iron"], lid_piv,
                 rot=(0, math.pi * 0.5, 0), maj=1.0, min=0.14)

    # Overflowing Mound of Glittering Gold Coins & Jewels spilling onto the ground!
    add_prim('sphere', "Chest_GoldCore", (0, -0.02, 0.44), (0.36, 0.25, 0.16), col, m["gold"], root)
    gem_mats = [m["gem_ruby"], m["gem_sapphire"], m["gem_emerald"], m["gem_diamond"]]
    for i in range(28):
        if i < 18:
            gx, gy, gz = rng.uniform(-0.34, 0.34), rng.uniform(-0.22, 0.18), rng.uniform(0.45, 0.58)
        else:
            # Spilled gold coins around chest front!
            ang = rng.uniform(-2.6, -0.5)
            rad = rng.uniform(0.36, 0.62)
            gx, gy, gz = math.cos(ang) * rad, math.sin(ang) * rad, rng.uniform(0.03, 0.09)
        mat_p = gem_mats[i % 4] if i % 5 == 0 else m["gold"]
        sc = rng.uniform(0.055, 0.095)
        add_prim('ico', f"Chest_Loot_{i}", (gx, gy, gz), (sc, sc, sc * 0.72), col, mat_p, root, smooth=False, sub=1)


# ---------------------------------------------------------------------------
# 3. CRACKLING HEARTH CAMPFIRE (12 SMOOTH FRAMES!)
# ---------------------------------------------------------------------------
def build_campfire(col, m):
    rng = random.Random(205)
    # Ring of hearth stones
    for i in range(9):
        ang = (i / 9.0) * math.tau
        add_prim('ico', f"Fire_Stone_{i}", (math.cos(ang) * 0.48, math.sin(ang) * 0.48, 0.08),
                 (0.14, 0.12, 0.10), col, m["rock"], smooth=False, sub=1)
    # Crossed charred firewood logs
    for i in range(6):
        ang = (i / 6.0) * math.tau + 0.2
        add_prim('cyl', f"Fire_Log_{i}", (math.cos(ang) * 0.22, math.sin(ang) * 0.22, 0.14),
                 (0.075, 0.075, 0.40), col, m["charred"],
                 rot=(math.sin(ang) * 1.12, -math.cos(ang) * 1.12, 0), verts=10)
    # Glowing molten coal bed
    add_prim('sphere', "Fire_Coals", (0, 0, 0.12), (0.34, 0.34, 0.10), col, m["coal"])

    # Multi-layered licking flames & rising glowing ember sparks!
    flames = []
    for i in range(8):
        ang = (i / 8.0) * math.tau
        rad = 0.0 if i == 0 else (0.14 if i < 4 else 0.22)
        mat_f = m["flame_in"] if i < 3 else m["flame_out"]
        f = add_prim('cone', f"Fire_Tongue_{i}", (math.cos(ang) * rad, math.sin(ang) * rad, 0.36),
                     (0.14, 0.14, 0.38), col, mat_f, r1=1.0, r2=0.05, depth=2.0)
        flames.append((f, ang, rad, i))
    sparks = []
    for i in range(8):
        sp = add_prim('sphere', f"Fire_Ember_{i}", (0, 0, 0.5), (0.032, 0.032, 0.042), col, m["flame_in"], seg=8, rings=6)
        sparks.append((sp, i))
    return {"flames": flames, "sparks": sparks}


def animate_campfire(rig, phase):
    th = phase * math.tau
    for f, ang, rad, i in rig["flames"]:
        w = math.sin(th * (2.0 if i % 2 == 0 else 1.0) + i * 1.3)
        h = (0.44 if i == 0 else 0.32) + 0.12 * w
        r = (0.16 if i == 0 else 0.11) * (1.0 - 0.18 * w)
        f.scale = (r, r, h)
        f.location = (math.cos(ang) * rad + 0.03 * math.cos(th + i),
                      math.sin(ang) * rad + 0.03 * math.sin(th + i),
                      0.14 + h * 0.65)
        f.rotation_euler = Euler((0.20 * math.sin(th + i), 0.20 * math.cos(th + i * 1.4), ang))
    for sp, i in rig["sparks"]:
        t = (phase + i / 8.0) % 1.0
        a = i * 1.7 + t * 3.2
        r = 0.08 + t * 0.22
        sp.location = (math.cos(a) * r, math.sin(a) * r, 0.34 + t * 0.72)
        sc = 0.035 * (1.0 - t)
        sp.scale = (sc, sc, sc * 1.3)


# ---------------------------------------------------------------------------
# 4. BUBBLING WITCH'S CAULDRON (12 SMOOTH FRAMES!)
# ---------------------------------------------------------------------------
def build_cauldron(col, m):
    # Glowing hearth flames & logs beneath cast-iron pot
    add_prim('sphere', "Caul_Coals", (0, 0, 0.08), (0.36, 0.36, 0.08), col, m["coal"])
    for i in range(4):
        ang = i * math.pi * 0.5 + 0.4
        add_prim('cyl', f"Caul_Log_{i}", (math.cos(ang) * 0.28, math.sin(ang) * 0.28, 0.09),
                 (0.06, 0.06, 0.34), col, m["charred"], rot=(math.sin(ang) * 1.3, -math.cos(ang) * 1.3, 0))
    flames = []
    for i in range(6):
        ang = (i / 6.0) * math.tau
        fl = add_prim('cone', f"Caul_Flame_{i}", (math.cos(ang) * 0.30, math.sin(ang) * 0.30, 0.18),
                      (0.09, 0.09, 0.18), col, m["flame_out"] if i % 2 == 0 else m["flame_in"])
        flames.append((fl, ang, i))

    # Heavy riveted black cast-iron cauldron belly, flared rim, iron feet & side handles!
    add_prim('sphere', "Caul_Body", (0, 0, 0.44), (0.44, 0.44, 0.36), col, m["iron"], seg=24, rings=16)
    add_prim('torus', "Caul_Rim", (0, 0, 0.72), (0.34, 0.34, 0.26), col, m["iron"], maj=1.0, min=0.16, mseg=24)
    for sx in (-1, 1):
        add_prim('torus', f"Caul_Handle_{sx}", (sx * 0.44, 0, 0.54), (0.10, 0.10, 0.10), col, m["bronze"],
                 rot=(math.pi * 0.5, 0, 0), maj=1.0, min=0.22)
    # Bubbling luminous potion surface + animated popping bubbles & curling wisps!
    add_prim('cyl', "Caul_Brew", (0, 0, 0.72), (0.31, 0.31, 0.04), col, m["brew"], verts=20)
    bubbles = []
    for i in range(6):
        ang = (i / 6.0) * math.tau
        rad = 0.08 + (i % 2) * 0.12
        b = add_prim('sphere', f"Caul_Bubble_{i}", (math.cos(ang) * rad, math.sin(ang) * rad, 0.76),
                     (0.07, 0.07, 0.07), col, m["brew"], seg=12, rings=8)
        bubbles.append((b, ang, rad, i))
    wisps = []
    for i in range(5):
        w = add_prim('sphere', f"Caul_Steam_{i}", (0, 0, 0.9), (0.09, 0.09, 0.08), col, m["steam"], seg=10, rings=8)
        wisps.append((w, i))
    return {"flames": flames, "bubbles": bubbles, "wisps": wisps}


def animate_cauldron(rig, phase):
    th = phase * math.tau
    for fl, ang, i in rig["flames"]:
        h = 0.16 + 0.06 * math.sin(th * 2.0 + i * 1.4)
        fl.scale = (0.09, 0.09, h)
        fl.location.z = 0.08 + h * 0.6
    for b, ang, rad, i in rig["bubbles"]:
        t = (phase + i / 6.0) % 1.0
        sc = 0.03 + 0.075 * math.sin(t * math.pi)
        b.scale = (sc, sc, sc)
        b.location = (math.cos(ang) * rad, math.sin(ang) * rad, 0.74 + sc * 0.55)
    for w, i in rig["wisps"]:
        t = (phase + i / 5.0) % 1.0
        a = th + i * 1.3
        r = 0.06 + t * 0.16
        w.location = (math.cos(a) * r, math.sin(a) * r, 0.80 + t * 0.44)
        sc = 0.085 * math.sin(t * math.pi)
        w.scale = (sc * 1.2, sc * 1.2, sc)


# ---------------------------------------------------------------------------
# 5. FIVE ICONIC RESOURCE PILES (Wood+Axe, Gold, Sulfur, Gems, Crystal Spires)
# ---------------------------------------------------------------------------
def _assign_cap_materials(obj, side_idx=0, cap_idx=1, thresh=0.85):
    """Material slot per polygon: end-cap faces (normal along local Z) get the end-grain slot."""
    for poly in obj.data.polygons:
        poly.material_index = cap_idx if abs(poly.normal.z) > thresh else side_idx


def _make_log(name, loc, length, radius, rot, col, m, parent, seed):
    """One watertight log: a single mesh with bark sides + UV end-grain caps (no overlapping
    cap discs => no z-fighting / glitched yellow rings), slightly irregular and chamfered."""
    rng = random.Random(seed)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    sides, segs = 16, 5
    uv = bm.loops.layers.uv.new("UVMap")
    wob = [rng.uniform(-0.05, 0.05) for _ in range(segs + 1)]
    rings = []
    for s in range(segs + 1):
        t = s / segs
        z = (t - 0.5) * length
        # chamfered ends keep silhouettes crisp
        k = 0.90 if s in (0, segs) else 1.0
        row = []
        for i in range(sides):
            a = i / sides * math.tau
            r = radius * k * (1.0 + wob[s] + 0.03 * math.sin(a * 3 + seed))
            row.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(row)
    for s in range(segs):
        for i in range(sides):
            ni = (i + 1) % sides
            bm.faces.new((rings[s][i], rings[s][ni], rings[s + 1][ni], rings[s + 1][i]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        cz = ring[0].co.z
        c = bm.verts.new((0, 0, cz))
        for i in range(sides):
            ni = (i + 1) % sides
            f = bm.faces.new((ring[ni], ring[i], c) if flip else (ring[i], ring[ni], c))
            for lp in f.loops:
                p = lp.vert.co
                lp[uv].uv = (0.5 + p.x / (radius * 2.1), 0.5 + p.y / (radius * 2.1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m["bark"])
    obj.data.materials.append(m["log_end"])
    _assign_cap_materials(obj)
    set_smooth(obj, True)
    # keep cap faces flat-shaded so end grain stays crisp
    for poly in obj.data.polygons:
        if poly.material_index == 1:
            poly.use_smooth = False
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def build_wood_pile(col, m):
    """Neatly stacked felled lumber: 3-2-1 pyramid of barked logs with real end-grain rings,
    two rope lashings and a few snapped branch stubs. (Axe + detached cap discs removed.)"""
    root = bpy.data.objects.new("Wood_Root", None)
    root.rotation_euler = Euler((0, 0, math.radians(-35.0)))
    link_to(root, col)
    rng = random.Random(77)
    rows = [
        (0.115, [-0.27, 0.0, 0.27]),
        (0.335, [-0.135, 0.135]),
        (0.52, [0.0]),
    ]
    idx = 0
    for lz, ys in rows:
        for ly in ys:
            ln = rng.uniform(0.98, 1.10)
            _make_log(f"Log_{idx}", (rng.uniform(-0.03, 0.03), ly, lz), ln, 0.125,
                      (0, math.pi * 0.5, rng.uniform(-0.04, 0.04)), col, m, root, 500 + idx)
            idx += 1
    # Rope lashings around the stack (flattened torus rings)
    for rx in (-0.30, 0.30):
        add_prim('torus', f"Wood_Rope_{rx}", (rx, 0.0, 0.325), (0.78, 1.0, 1.0), col, m["rope"], root,
                 rot=(0, math.pi * 0.5, 0), maj=0.375, min=0.024, mseg=36, nseg=8)
    # Snapped branch stubs on the front tier
    for bi, (bx, by, bz) in enumerate([(-0.18, -0.40, 0.14), (0.22, 0.12, 0.64)]):
        add_prim('cyl', f"Wood_Stub_{bi}", (bx, by, bz), (0.028, 0.028, 0.06), col, m["bark"], root,
                 rot=(math.radians(70), 0, 0.3 * bi), verts=8)


def _coin_mesh(name, coins, col, m, parent=None):
    """Build many coins as ONE mesh. coins = [(center Vector, normal Vector, radius, thickness)].
    Rim/side faces use polished gold, flat faces use the embossed coin-face material."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    for centre, normal, rad, th in coins:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14,
                                    radius1=rad, radius2=rad, depth=th)
        q = Vector((0, 0, 1)).rotation_difference(normal)
        mat = Matrix.Translation(centre) @ q.to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m["coin_rim"])
    obj.data.materials.append(m["coin_face"])
    for poly in obj.data.polygons:
        poly.material_index = 1 if len(poly.vertices) > 4 else 0
        poly.use_smooth = False
    return obj


def build_gold_pile(col, m):
    """Heaped treasure hoard: ~260 individually modelled embossed coins tumbled into a mound,
    three neat coin stacks, stacked bullion bars and a few cut rubies. Warm, readable gold
    (no blown-out yellow blob)."""
    rng = random.Random(311)
    coins = []
    def height_at(x, y):
        r2 = (x * x / 0.50 + y * y / 0.42)
        return 0.46 * max(0.0, 1.0 - r2) ** 0.75
    for i in range(330):
        a = rng.uniform(0, math.tau)
        r = (rng.random() ** 0.70) * 0.54
        x, y = math.cos(a) * r, math.sin(a) * r * 0.86
        z = height_at(x, y) + 0.02 + rng.uniform(0, 0.05)
        # coins lean outward along the slope, with random tumble
        n = Vector((x * 0.9 + rng.uniform(-0.55, 0.55), y * 0.9 + rng.uniform(-0.55, 0.55), 0.8 + rng.uniform(0, 0.5)))
        n.normalize()
        coins.append((Vector((x, y, z)), n, rng.uniform(0.060, 0.082), 0.014))
    # three tidy coin stacks (front-right)
    for (sx, sy, cnt) in [(0.30, -0.30, 9), (0.42, -0.18, 6), (0.20, -0.42, 5)]:
        for k in range(cnt):
            coins.append((Vector((sx + rng.uniform(-0.006, 0.006), sy + rng.uniform(-0.006, 0.006), 0.03 + k * 0.0165)),
                          Vector((0, 0, 1)), 0.074, 0.015))
    # a spill of coins on the ground in front
    for i in range(14):
        a = rng.uniform(-1.4, 0.2)
        r = rng.uniform(0.50, 0.72)
        coins.append((Vector((math.cos(a) * r, math.sin(a) * r, 0.010 + 0.001 * i)),
                      Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 1)).normalized(), 0.07, 0.014))
    _coin_mesh("Gold_Coins", coins, col, m)
    # ground disc shadow-seat so the mound is not floating
    add_prim('cyl', "Gold_Seat", (0, 0, 0.012), (0.62, 0.52, 0.012), col, m["coin_rim"], verts=24)
    # bullion bars stacked at the back-left (trapezoid ingots)
    for bi, (bx, by, bz, rz) in enumerate([(-0.30, 0.18, 0.06, 0.55), (-0.18, 0.30, 0.06, 0.62), (-0.26, 0.24, 0.135, 0.58)]):
        add_prim('cube', f"Gold_Bar_{bi}", (bx, by, bz), (0.17, 0.075, 0.05), col, m["gold_bar"],
                 rot=(0, 0, rz), smooth=False, bevel=0.012)
    # cut rubies glinting in the pile
    for gi, (gx, gy, gz) in enumerate([(0.02, -0.12, 0.44), (-0.10, 0.02, 0.45), (0.14, 0.12, 0.38)]):
        add_prim('ico', f"Gold_Ruby_{gi}", (gx, gy, gz), (0.05, 0.05, 0.06), col, m["gem_ruby"],
                 rot=(0.4 * gi, 0.7, 0.2), smooth=False, sub=1)


def build_sulfur_pile(col, m):
    rng = random.Random(402)
    # Dark scorched mineral base + dramatic crystalline volcanic brimstone formations!
    add_prim('cone', "Sulf_Base", (0, 0, 0.18), (0.62, 0.56, 0.24), col, m["sulfur"], r1=1.0, r2=0.35, depth=2.0, verts=12, smooth=False)
    for i in range(26):
        ang = rng.uniform(0, math.tau)
        rad = rng.uniform(0.0, 0.50)
        h = rng.uniform(0.14, 0.36) * (1.0 - rad * 0.9)
        sc = rng.uniform(0.09, 0.18)
        add_prim('cone', f"Sulf_Crys_{i}", (math.cos(ang) * rad, math.sin(ang) * rad, h * 0.65),
                 (sc, sc * 0.85, h), col, m["sulfur"],
                 rot=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, math.tau)),
                 verts=6, r1=1.0, r2=0.12, depth=2.0, smooth=False)


def build_gems_pile(col, m):
    rng = random.Random(503)
    gmats = [m["gem_ruby"], m["gem_sapphire"], m["gem_emerald"], m["gem_amethyst"], m["gem_diamond"]]
    # Sparkling cluster of large faceted cut gemstones!
    for i in range(24):
        ang = (i / 24.0) * math.tau + rng.uniform(-0.2, 0.2)
        rad = 0.0 if i == 0 else rng.uniform(0.12, 0.52)
        sc = rng.uniform(0.10, 0.18) if i < 8 else rng.uniform(0.07, 0.12)
        z = sc * 0.72 + (0.08 if rad < 0.25 else 0.0)
        add_prim('ico', f"Gem_Cut_{i}", (math.cos(ang) * rad, math.sin(ang) * rad * 0.86, z),
                 (sc * 1.15, sc, sc * 0.88), col, gmats[i % len(gmats)],
                 rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                 smooth=False, sub=1)


def build_crystal_cluster(col, m):
    # Dramatic arcane jagged translucent amethyst & rose-quartz crystal spires (matching champions.jpg!)
    add_prim('ico', "Crys_BaseRock", (0, 0, 0.10), (0.48, 0.42, 0.14), col, m["rock"], smooth=False, sub=2)
    spire_specs = [
        (( 0.00,  0.00, 0.52), (0.16, 0.14, 0.56), ( 0.05,  0.04, 0.2), "crys_rose"),
        ((-0.24,  0.14, 0.40), (0.13, 0.12, 0.44), (-0.28, -0.22, 0.9), "crys_violet"),
        (( 0.26, -0.10, 0.44), (0.14, 0.12, 0.48), ( 0.24,  0.26, 1.4), "crys_rose"),
        (( 0.12,  0.26, 0.34), (0.11, 0.10, 0.38), (-0.34,  0.18, 2.1), "crys_violet"),
        ((-0.18, -0.22, 0.32), (0.12, 0.10, 0.36), ( 0.32, -0.24, 0.5), "crys_violet"),
        (( 0.34,  0.18, 0.26), (0.09, 0.08, 0.28), (-0.18,  0.42, 1.2), "crys_rose"),
        ((-0.34, -0.06, 0.24), (0.09, 0.08, 0.26), ( 0.14, -0.44, 2.6), "crys_rose"),
    ]
    for si, (loc, sc, rot, mk) in enumerate(spire_specs):
        add_prim('cone', f"Crys_Spire_{si}", loc, sc, col, m[mk], rot=rot,
                 verts=6, r1=1.0, r2=0.04, depth=2.0, smooth=False)


# ---------------------------------------------------------------------------
# RENDERING PIPELINE
# ---------------------------------------------------------------------------
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


def _skip(out_name):
    return bool(ONLY) and os.path.splitext(out_name)[0] not in ONLY


def render_static(scene, col, out_name, res_x, res_y, target_z):
    if _skip(out_name):
        return None
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    path = os.path.join(PICK_DIR, out_name)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    postprocess_sprite(path, saturation=1.24, contrast=1.14, warmth=1.05, sharpen_amount=0.52)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered static pickup: {out_name} ({res_x}x{res_y})")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def render_animated(scene, col, out_name, res_x, res_y, target_z, nframes, fps, anim_fn):
    if _skip(out_name):
        return None
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    sheet = Image.new("RGBA", (res_x * nframes, res_y), (0, 0, 0, 0))
    tmp = "/tmp/coh_pickup_frame.png"
    for fi in range(nframes):
        anim_fn(fi / float(nframes))
        bpy.context.view_layer.update()
        scene.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        postprocess_sprite(tmp, saturation=1.24, contrast=1.14, warmth=1.05, sharpen_amount=0.52)
        sheet.paste(Image.open(tmp).convert("RGBA"), (fi * res_x, 0))
    path = os.path.join(PICK_DIR, out_name)
    sheet.save(path, optimize=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered {nframes}-frame pickup sheet: {out_name} ({sheet.size[0]}x{sheet.size[1]} @ {fps}fps)")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": nframes, "fps": fps, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=10.0, z=0.0)
    scene.cycles.samples = 22
    m = make_pickup_mats()

    names = ["TreasureChest", "GoldenArmor", "Campfire", "Cauldron",
             "WoodPile", "GoldPile", "SulfurPile", "GemsPile", "CrystalCluster"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c

    build_treasure_chest(cols["TreasureChest"], m)
    arm_rig = build_golden_armor(cols["GoldenArmor"], m)
    fire_rig = build_campfire(cols["Campfire"], m)
    caul_rig = build_cauldron(cols["Cauldron"], m)
    build_wood_pile(cols["WoodPile"], m)
    build_gold_pile(cols["GoldPile"], m)
    build_sulfur_pile(cols["SulfurPile"], m)
    build_gems_pile(cols["GemsPile"], m)
    build_crystal_cluster(cols["CrystalCluster"], m)

    save_blend("pickups.blend")
    for c in cols.values():
        c.hide_render = True

    class _Meta(dict):
        def __setitem__(self, k, v):
            if v is not None:
                super().__setitem__(k, v)
    meta = _Meta()
    meta_path = os.path.join(PICK_DIR, "pickups_meta.json")
    if ONLY and os.path.exists(meta_path):
        with open(meta_path) as fp:
            meta.update(json.load(fp))
    meta["treasure_chest"] = render_static(scene, cols["TreasureChest"], "treasure_chest.png", 100, 100, 0.32)
    meta["golden_armor"] = render_animated(scene, cols["GoldenArmor"], "golden_armor_sheet.png", 100, 116, 0.56, 16, 12.0, lambda p: animate_golden_armor(arm_rig, p))
    meta["campfire"] = render_animated(scene, cols["Campfire"], "campfire_sheet.png", 100, 100, 0.34, 12, 14.0, lambda p: animate_campfire(fire_rig, p))
    meta["cauldron"] = render_animated(scene, cols["Cauldron"], "cauldron_sheet.png", 100, 108, 0.42, 12, 12.0, lambda p: animate_cauldron(caul_rig, p))
    meta["wood_pile"] = render_static(scene, cols["WoodPile"], "wood_pile.png", 100, 96, 0.26)
    meta["gold_pile"] = render_static(scene, cols["GoldPile"], "gold_pile.png", 96, 96, 0.22)
    meta["sulfur_pile"] = render_static(scene, cols["SulfurPile"], "sulfur_pile.png", 96, 96, 0.24)
    meta["gems_pile"] = render_static(scene, cols["GemsPile"], "gems_pile.png", 96, 88, 0.18)
    meta["crystal_cluster"] = render_static(scene, cols["CrystalCluster"], "crystal_cluster.png", 104, 108, 0.38)

    with open(os.path.join(PICK_DIR, "pickups_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)
    print("ALL REDESIGNED PICKUPS & MULTI-FRAME ANIMATIONS COMPLETE!")


if __name__ == "__main__":
    main()
