"""
Badass Frank Frazetta (Death Dealer / Conan) & Boris Vallejo Inspired Warlord Champion
and Armored War-Stallion — 3D Sculpt, Rig, T-Pose Showcase, Portrait & 12-Frame 8-Dir
Isometric Spritesheets for Champions of Honor (v0.02).

Outputs:
  - assets_src/models/hero_knight.blend (standing T-pose + mounted animated rig)
  - visuals-preview/hero_tpose.png (1024x1024 dramatic textured T-pose render)
  - assets/sprites/hero/hero_portrait.png (128x128 cinematic portrait bust)
  - assets/sprites/hero/hero_idle_sheet.png (8 dirs x 12 frames, 128x128)
  - assets/sprites/hero/hero_move_sheet.png (8 dirs x 12 frames, 128x128)
  - assets/sprites/hero/hero_meta.json
"""
import os
import sys
import math
import json
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, setup_preview_camera, make_textured_mat,
    set_smooth, add_subsurf, save_blend, render_to,
    postprocess_sprite, SPRITES_DIR, PREVIEW_DIR
)

HERO_DIR = os.path.join(SPRITES_DIR, "hero")
os.makedirs(HERO_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

FRAME_W = 128
FRAME_H = 128
IDLE_FRAMES = 12
MOVE_FRAMES = 12
DIRECTIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

DIR_YAWS = {
    "N":  math.radians(45.0),
    "NE": math.radians(0.0),
    "E":  math.radians(-45.0),
    "SE": math.radians(-90.0),
    "S":  math.radians(-135.0),
    "SW": math.radians(180.0),
    "W":  math.radians(135.0),
    "NW": math.radians(90.0),
}


def link_to(obj, col, parent=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def create_loft_mesh(name, rings, col, mat, parent=None, close_caps=True, subsurf=1, smooth=True):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)

    bm = bmesh.new()
    bm_rings = []
    for ring in rings:
        if isinstance(ring, list):
            pts = ring
        else:
            center, rx, ry, n, rot, shape_fn = ring
            cx, cy, cz = center
            rmat = rot.to_matrix() if rot is not None else Matrix.Identity(3)
            pts = []
            for i in range(n):
                ang = (i / n) * math.tau
                lx = math.cos(ang) * rx
                ly = math.sin(ang) * ry
                if shape_fn is not None:
                    lx, ly = shape_fn(ang, lx, ly)
                v = rmat @ Vector((lx, ly, 0.0)) + Vector((cx, cy, cz))
                pts.append(v)
        bm_rings.append([bm.verts.new(p) for p in pts])

    n_per = len(bm_rings[0])
    for r in range(len(bm_rings) - 1):
        r0 = bm_rings[r]
        r1 = bm_rings[r + 1]
        for i in range(n_per):
            ni = (i + 1) % n_per
            try:
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            except ValueError:
                pass

    if close_caps:
        bot_c = sum((v.co for v in bm_rings[0]), Vector()) / n_per
        top_c = sum((v.co for v in bm_rings[-1]), Vector()) / n_per
        vb = bm.verts.new(bot_c)
        vt = bm.verts.new(top_c)
        for i in range(n_per):
            ni = (i + 1) % n_per
            try:
                bm.faces.new((bm_rings[0][ni], bm_rings[0][i], vb))
                bm.faces.new((bm_rings[-1][i], bm_rings[-1][ni], vt))
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    if mat:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj, True)
    if subsurf > 0:
        add_subsurf(obj, subsurf)
    return obj


def add_prim(kind, name, loc, scale, col, mat, parent=None, rot=(0, 0, 0),
             subsurf=0, smooth=True, **kwargs):
    if kind == 'sphere':
        bpy.ops.mesh.primitive_uv_sphere_add(location=loc, segments=kwargs.get('seg', 20),
                                             ring_count=kwargs.get('rings', 14))
    elif kind == 'cyl':
        bpy.ops.mesh.primitive_cylinder_add(location=loc, vertices=kwargs.get('verts', 20))
    elif kind == 'cone':
        bpy.ops.mesh.primitive_cone_add(location=loc, vertices=kwargs.get('verts', 16),
                                        radius1=kwargs.get('r1', 1.0), radius2=kwargs.get('r2', 0.0),
                                        depth=kwargs.get('depth', 2.0))
    elif kind == 'cube':
        bpy.ops.mesh.primitive_cube_add(location=loc)
    elif kind == 'torus':
        bpy.ops.mesh.primitive_torus_add(location=loc,
                                         major_radius=kwargs.get('maj', 1.0),
                                         minor_radius=kwargs.get('min', 0.16),
                                         major_segments=kwargs.get('mseg', 28),
                                         minor_segments=kwargs.get('nseg', 12))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj, True)
    if subsurf > 0:
        add_subsurf(obj, subsurf)
    return link_to(obj, col, parent)


def make_hero_mats():
    m = {}
    # Oiled sun-bronzed Boris Vallejo / Frazetta warrior skin
    m["skin"] = make_textured_mat(
        "Hero_Skin_Oiled", "hero_skin_oiled.png",
        tint=(0.95, 0.84, 0.75, 1.0), roughness=0.34, specular=0.68,
        scale=(2.2, 2.2, 2.2), bump_strength=0.05, ao_strength=0.46, rim_boost=0.22, clearcoat=0.24
    )
    # Hammered blackened obsidian/gunmetal iron armor (Frank Frazetta Death Dealer steel!)
    m["dark_steel"] = make_textured_mat(
        "Hero_Dark_Steel", "dark_iron_armor.png",
        tint=(0.68, 0.72, 0.82, 1.0), roughness=0.26, metallic=0.90, specular=0.72,
        scale=(2.6, 2.6, 2.6), bump_strength=0.18, ao_strength=0.52, rim_boost=0.14
    )
    # Burnished antique bronze-gold filigree
    m["gold"] = make_textured_mat(
        "Hero_Burnished_Gold", "gold_metal.png",
        tint=(0.98, 0.84, 0.56, 1.0), roughness=0.24, metallic=0.92, specular=0.76,
        scale=(2.2, 2.2, 2.2), bump_strength=0.14, ao_strength=0.38
    )
    m["bronze"] = make_textured_mat(
        "Hero_Bronze_Filigree", "bronze_filigree.png",
        tint=(0.92, 0.78, 0.62, 1.0), roughness=0.32, metallic=0.88, specular=0.66,
        scale=(2.4, 2.4, 2.4), bump_strength=0.18, ao_strength=0.45
    )
    # Bright gleaming forged Damascus steel sword blade (NO blue tint!)
    m["blade"] = make_textured_mat(
        "Hero_Sword_Blade", "marble_stone.png",
        tint=(0.96, 0.98, 1.02, 1.0), roughness=0.14, metallic=0.98, specular=0.90,
        scale=(1.6, 1.6, 1.6), bump_strength=0.05, ao_strength=0.18
    )
    # Savage dark wolf-fur pelt mantle
    m["wolf_fur"] = make_textured_mat(
        "Hero_Wolf_Fur", "wolf_fur_pelt.png",
        tint=(0.76, 0.70, 0.65, 1.0), roughness=0.88, specular=0.18,
        scale=(3.2, 3.2, 3.2), bump_strength=0.42, ao_strength=0.54
    )
    # Royal cobalt battle cloak & barding
    m["royal_blue"] = make_textured_mat(
        "Hero_Royal_Blue", "royal_blue_cloth.png",
        tint=(0.96, 0.98, 1.12, 1.0), roughness=0.66, specular=0.22,
        scale=(1.8, 1.8, 1.8), bump_strength=0.16, ao_strength=0.48, rim_boost=0.15
    )
    # Deep arterial crimson lining & battle sash
    m["crimson"] = make_textured_mat(
        "Hero_Crimson_Cloth", "crimson_cloak.png",
        tint=(0.96, 0.84, 0.82, 1.0), roughness=0.62, specular=0.24,
        scale=(1.8, 1.8, 1.8), bump_strength=0.16, ao_strength=0.48, rim_boost=0.14
    )
    # Rich dark saddle/boot leather
    m["leather"] = make_textured_mat(
        "Hero_Dark_Leather", "tree_bark.png",
        tint=(0.36, 0.22, 0.13, 1.0), roughness=0.54, specular=0.38,
        scale=(3.0, 3.0, 3.0), bump_strength=0.18, ao_strength=0.50
    )
    # Weathered ancient bone-to-ebony curved horns
    m["horn"] = make_textured_mat(
        "Hero_Bull_Horn", "marble_stone.png",
        tint=(0.82, 0.70, 0.50, 1.0), roughness=0.36, specular=0.52,
        scale=(2.4, 2.4, 2.4), bump_strength=0.26, ao_strength=0.50
    )
    # Dark obsidian warrior locks & warhorse mane
    m["hair"] = make_textured_mat(
        "Hero_Dark_Mane", "wolf_fur_pelt.png",
        tint=(0.16, 0.12, 0.11, 1.0), roughness=0.52, specular=0.44,
        scale=(3.0, 3.0, 3.0), bump_strength=0.26, ao_strength=0.48
    )
    # Menacing Death-Dealer glowing molten-amber eyes peering out of pitch-black visor!
    m["eye_glow"] = make_textured_mat(
        "Hero_Fierce_Eye", None,
        tint=(1.0, 0.42, 0.08, 1.0), roughness=0.10,
        emission_color=(1.0, 0.34, 0.05), emission_strength=6.5, ao_strength=0.0
    )
    # Deep blood-crimson ruby gem (NOT pale pink!)
    m["ruby"] = make_textured_mat(
        "Hero_Ruby_Gem", None,
        tint=(0.55, 0.02, 0.03, 1.0), roughness=0.08, metallic=0.15, specular=0.95,
        emission_color=(0.75, 0.04, 0.04), emission_strength=1.2, ao_strength=0.0
    )
    m["visor_void"] = make_textured_mat(
        "Hero_Visor_Shadow", None,
        tint=(0.015, 0.015, 0.02, 1.0), roughness=1.0, specular=0.0, ao_strength=0.0
    )
    # Muscular dark chestnut/black warhorse coat
    m["horse_coat"] = make_textured_mat(
        "Horse_Muscular_Coat", "hero_skin_oiled.png",
        tint=(0.38, 0.22, 0.13, 1.0), roughness=0.34, specular=0.60,
        scale=(2.0, 2.0, 2.0), bump_strength=0.07, ao_strength=0.46, rim_boost=0.20, clearcoat=0.22
    )
    m["hoof"] = make_textured_mat(
        "Horse_Iron_Hoof", "dark_iron_armor.png",
        tint=(0.24, 0.22, 0.24, 1.0), roughness=0.32, metallic=0.65, ao_strength=0.4
    )
    return m


# ---------------------------------------------------------------------------
# RUNED BARBARIAN GREATSWORD (BRIGHT FORGED STEEL + GOTHIC BRONZE GUARD)
# ---------------------------------------------------------------------------
def build_greatsword(name, col, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    root = bpy.data.objects.new(name, None)
    root.location = loc
    root.rotation_euler = rot
    root.scale = (scale, scale, scale)
    link_to(root, col, parent)

    add_prim('cyl', name + "_Grip", (0, 0, -0.14), (0.021, 0.025, 0.15), col, m["leather"], root)
    for gz in (-0.23, -0.15, -0.07):
        add_prim('torus', name + "_GripRing", (0, 0, gz), (0.025, 0.025, 0.020), col, m["bronze"], root, maj=1.0, min=0.24)
    add_prim('sphere', name + "_Pommel", (0, 0, -0.31), (0.044, 0.036, 0.048), col, m["gold"], root)
    add_prim('cone', name + "_PommelSpike", (0, 0, -0.365), (0.018, 0.018, 0.036), col, m["bronze"], root, rot=(math.pi, 0, 0))

    # Sweeping spiked gothic crossguard
    guard_rings = [
        ((-0.25, 0, 0.07), 0.008, 0.012, 8, Euler((0, math.radians(72), 0)), None),
        ((-0.14, 0, 0.01), 0.028, 0.030, 8, Euler((0, math.radians(82), 0)), None),
        (( 0.00, 0, 0.00), 0.042, 0.040, 8, Euler((0, math.radians(90), 0)), None),
        (( 0.14, 0, 0.01), 0.028, 0.030, 8, Euler((0, math.radians(98), 0)), None),
        (( 0.25, 0, 0.07), 0.008, 0.012, 8, Euler((0, math.radians(108), 0)), None),
    ]
    create_loft_mesh(name + "_Crossguard", guard_rings, col, m["bronze"], root, subsurf=1)
    add_prim('sphere', name + "_GuardRuby", (0, 0.032, 0.00), (0.024, 0.018, 0.028), col, m["ruby"], root)

    # Gleaming razor-edged broadsword blade
    def diamond_sec(ang, lx, ly):
        return lx, ly * (0.68 + 0.32 * abs(math.sin(ang)))

    blade_rings = [
        ((0, 0, 0.02), 0.058, 0.018, 8, None, diamond_sec),
        ((0, 0, 0.16), 0.068, 0.018, 8, None, diamond_sec),
        ((0, 0, 0.62), 0.056, 0.015, 8, None, diamond_sec),
        ((0, 0, 0.94), 0.044, 0.012, 8, None, diamond_sec),
        ((0, 0, 1.15), 0.004, 0.003, 8, None, None),
    ]
    create_loft_mesh(name + "_Blade", blade_rings, col, m["blade"], root, subsurf=0, smooth=False)
    add_prim('cube', name + "_Fuller", (0, 0, 0.44), (0.010, 0.015, 0.36), col, m["gold"], root)
    return root


# ---------------------------------------------------------------------------
# ICONIC FRANK FRAZETTA "DEATH DEALER" HORNED WARLORD HELM & VISAGE
# ---------------------------------------------------------------------------
def build_death_dealer_head(col, m, parent, z_neck):
    head_root = bpy.data.objects.new("Hero_HeadRoot", None)
    head_root.location = (0, 0, z_neck)
    link_to(head_root, col, parent)

    # Powerful thick warrior neck blending smoothly down into trapezius/gorget
    neck_rings = [
        ((0, -0.01, -0.04), 0.118, 0.106, 16, None, None),
        ((0, -0.005, 0.03), 0.088, 0.088, 16, None, None),
        ((0,  0.00, 0.10), 0.082, 0.088, 16, None, None),
    ]
    create_loft_mesh("Hero_Neck", neck_rings, col, m["skin"], head_root, subsurf=2)

    # Armored steel gorget collar ring
    add_prim('torus', "Hero_Gorget", (0, -0.005, -0.015), (0.132, 0.122, 0.062),
             col, m["dark_steel"], head_root, maj=1.0, min=0.22)
    add_prim('torus', "Hero_GorgetTrim", (0, -0.005, 0.015), (0.124, 0.116, 0.025),
             col, m["gold"], head_root, maj=1.0, min=0.14)

    # Rugged square warrior lower jaw & chin peeking beneath shadowed dark-iron helm
    jaw_rings = [
        ((0, 0.024, 0.095), 0.048, 0.054, 16, None, None),
        ((0, 0.022, 0.138), 0.078, 0.090, 16, None, None),
        ((0, 0.012, 0.185), 0.088, 0.100, 16, None, None),
        ((0, 0.002, 0.235), 0.088, 0.102, 16, None, None),
    ]
    create_loft_mesh("Hero_LowerFace", jaw_rings, col, m["skin"], head_root, subsurf=2)

    # Pitch-black shadowed helm interior under brow visor (Classic Frazetta Death Dealer mystery!)
    add_prim('sphere', "Hero_VisorVoid", (0, 0.022, 0.205), (0.096, 0.104, 0.068),
             col, m["visor_void"], head_root, subsurf=1)
    # Two fierce narrow slanted molten-amber warrior eyes glaring out of the dark shadow!
    for sx in (-1, 1):
        add_prim('cube', f"Hero_EyeSlit_{sx}", (sx * 0.036, 0.118, 0.212), (0.022, 0.007, 0.005),
                 col, m["eye_glow"], head_root,
                 rot=(0, sx * math.radians(16), sx * math.radians(-18)), subsurf=1)

    # Fierce Gothic Swept-Brow Dark-Iron Warlord Helm (Death Dealer silhouette!)
    def warhelm_shape(ang, lx, ly):
        # Sharp aggressive V-peak visor overhanging brow in front (+Y) & flared neck guard in back (-Y)
        s = math.sin(ang)
        if s > 0.3:
            ly *= 1.18
            lx *= 0.94
        elif s < -0.3:
            ly *= 1.10
        return lx, ly

    helm_rings = [
        ((0, -0.002, 0.222), 0.116, 0.132, 24, None, warhelm_shape),
        ((0, -0.004, 0.268), 0.118, 0.134, 24, None, warhelm_shape),
        ((0, -0.008, 0.322), 0.104, 0.118, 24, None, None),
        ((0, -0.010, 0.368), 0.060, 0.072, 24, None, None),
        ((0, -0.012, 0.398), 0.010, 0.012, 24, None, None),
    ]
    create_loft_mesh("Hero_WarHelm", helm_rings, col, m["dark_steel"], head_root, subsurf=1)

    # Swept V-shaped bronze brow guard + razor steel nasal bar + spiked helmet crest!
    for sx in (-1, 1):
        add_prim('cube', f"Hero_BrowPlate_{sx}", (sx * 0.056, 0.126, 0.232), (0.058, 0.018, 0.018),
                 col, m["bronze"], head_root,
                 rot=(math.radians(-10), sx * math.radians(14), sx * math.radians(-24)), subsurf=1)
        # Jagged angular gothic cheek-mandible guards framing the dark face
        ck_rings = [
            ((sx * 0.104, 0.018, 0.225), 0.016, 0.058, 10, None, None),
            ((sx * 0.098, 0.044, 0.165), 0.014, 0.052, 10, None, None),
            ((sx * 0.072, 0.076, 0.112), 0.010, 0.026, 10, None, None),
        ]
        create_loft_mesh(f"Hero_CheekGuard_{sx}", ck_rings, col, m["dark_steel"], head_root, subsurf=1)

    # Nasal spike & serrated helm crown fin
    add_prim('cube', "Hero_NasalGuard", (0, 0.144, 0.195), (0.012, 0.014, 0.052),
             col, m["bronze"], head_root, rot=(math.radians(-10), 0, 0))
    add_prim('cube', "Hero_HelmFin", (0, -0.010, 0.365), (0.012, 0.115, 0.058),
             col, m["bronze"], head_root, rot=(math.radians(-12), 0, 0), subsurf=1)
    add_prim('cone', "Hero_HelmSpike", (0, -0.012, 0.425), (0.020, 0.020, 0.055),
             col, m["gold"], head_root)

    # MASSIVE SWEEPING CURVED DEATH-DEALER HORNS (Thick sculpted tapered forward-sweeping bull horns!)
    for sx in (-1, 1):
        add_prim('torus', f"Hero_HornCollar_{sx}", (sx * 0.108, 0.008, 0.278), (0.042, 0.042, 0.042),
                 col, m["bronze"], head_root, rot=(0, sx * math.radians(76), 0), maj=1.0, min=0.28)
        horn_pts = [
            (sx * 0.104,  0.006, 0.278, 0.040, (0.00, sx * 1.48, 0.0)),
            (sx * 0.185,  0.032, 0.282, 0.036, (0.12, sx * 1.24, sx * 0.22)),
            (sx * 0.258,  0.075, 0.320, 0.028, (0.28, sx * 0.78, sx * 0.38)),
            (sx * 0.296,  0.122, 0.392, 0.020, (0.38, sx * 0.28, sx * 0.32)),
            (sx * 0.282,  0.158, 0.472, 0.012, (0.36, sx * -0.18, sx * 0.22)),
            (sx * 0.238,  0.182, 0.538, 0.003, (0.28, sx * -0.52, sx * 0.12)),
        ]
        hrings = [((hx, hy, hz), r, r * 0.92, 12, Euler(rot), None) for hx, hy, hz, r, rot in horn_pts]
        create_loft_mesh(f"Hero_Horn_{sx}", hrings, col, m["horn"], head_root, subsurf=1)

    # Wild dark warrior hair streaming out from under rear helmet skirt
    for i in range(9):
        ang = math.radians(-148 + i * 14.5)
        hx = math.cos(ang) * 0.105
        hy = math.sin(ang) * 0.105 - 0.02
        strand_rings = [
            ((hx * 0.9, hy * 0.9, 0.22), 0.024, 0.020, 8, None, None),
            ((hx * 1.15, hy * 1.15 - 0.03, 0.10), 0.028, 0.020, 8, None, None),
            ((hx * 1.32, hy * 1.32 - 0.06, -0.02), 0.016, 0.012, 8, None, None),
            ((hx * 1.44, hy * 1.40 - 0.08, -0.11), 0.004, 0.004, 8, None, None),
        ]
        create_loft_mesh(f"Hero_Hair_{i}", strand_rings, col, m["hair"], head_root, subsurf=1)

    return head_root


# ---------------------------------------------------------------------------
# SEAMLESS MUSCULAR BORIS VALLEJO ARMS + SPIKED PAULDRONS + GAUNTLETS
# ---------------------------------------------------------------------------
def build_muscular_arm(side, col, m, parent, shoulder_loc):
    sx = -1 if side == "L" else 1
    arm_root = bpy.data.objects.new(f"Hero_Arm_{side}", None)
    arm_root.location = shoulder_loc
    link_to(arm_root, col, parent)

    # 1. Massive Layered Gothic Spiked Pauldrons (Overlapping obsidian-steel lames + bronze spikes!)
    for li, (off_x, off_z, sc_r, tilt) in enumerate([
        (0.035, 0.068, 0.132, 30),
        (0.088, 0.025, 0.138, 52),
        (0.132, -0.028, 0.116, 68),
    ]):
        lame_rings = [
            ((sx * (off_x - 0.03), 0.0, off_z + 0.035), sc_r * 0.72, sc_r * 0.85, 16, Euler((0, sx * math.radians(tilt - 14), 0)), None),
            ((sx * off_x, 0.0, off_z), sc_r, sc_r * 1.08, 16, Euler((0, sx * math.radians(tilt), 0)), None),
            ((sx * (off_x + 0.028), 0.0, off_z - 0.032), sc_r * 0.88, sc_r * 0.96, 16, Euler((0, sx * math.radians(tilt + 12), 0)), None),
        ]
        create_loft_mesh(f"Hero_PauldronLame_{side}_{li}", lame_rings, col,
                         m["dark_steel"] if li != 1 else m["bronze"], arm_root, subsurf=1)

    # Three savage outward-curving iron & bronze war-spikes!
    for idx, (sloc, srot, slen) in enumerate([
        ((sx * 0.075, 0.00, 0.135), (0, sx * math.radians(26), 0), 0.105),
        ((sx * 0.145, 0.048, 0.078), (math.radians(-22), sx * math.radians(58), 0), 0.088),
        ((sx * 0.145, -0.048, 0.078), (math.radians(22), sx * math.radians(58), 0), 0.088),
    ]):
        add_prim('cone', f"Hero_PauldronSpike_{side}_{idx}", sloc, (0.022, 0.022, slen),
                 col, m["gold"] if idx == 0 else m["bronze"], arm_root, rot=srot, r1=1.0, r2=0.04, depth=1.5)

    # 2. Seamless Muscular Bare Oiled Upper Arm (Deltoid -> Bulging Biceps/Triceps -> Elbow Overlap)
    def bicep_prof(ang, lx, ly):
        # Fuller upper biceps & rear triceps anatomical contour
        if math.cos(ang) > 0:
            lx *= 1.18
        return lx, ly

    u_rings = [
        ((sx * 0.02, 0.0, -0.015), 0.088, 0.094, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx * 0.11, 0.006, -0.018), 0.082, 0.086, 16, Euler((0, sx * math.pi * 0.5, 0)), bicep_prof),
        ((sx * 0.21, 0.010, -0.020), 0.076, 0.080, 16, Euler((0, sx * math.pi * 0.5, 0)), bicep_prof),
        ((sx * 0.30, 0.005, -0.022), 0.064, 0.068, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx * 0.36, 0.002, -0.022), 0.056, 0.060, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
    ]
    create_loft_mesh(f"Hero_UpperArm_{side}", u_rings, col, m["skin"], arm_root, subsurf=2)
    # Bronze-studded leather barbarian armlet biting into bicep
    add_prim('torus', f"Hero_Armlet_{side}", (sx * 0.18, 0.008, -0.020), (0.078, 0.082, 0.032),
             col, m["bronze"], arm_root, rot=(0, sx * math.pi * 0.5, 0), maj=1.0, min=0.14)

    # 3. Forearm Pivot overlapping elbow seamlessly (ZERO joint seam gap!)
    forearm_root = bpy.data.objects.new(f"Hero_Forearm_{side}", None)
    forearm_root.location = (sx * 0.33, 0.003, -0.022)
    link_to(forearm_root, col, arm_root)

    # Muscular brachioradialis forearm tapering seamlessly into flared obsidian-steel vambrace
    fa_rings = [
        ((sx * -0.02, 0.0, 0.0), 0.060, 0.064, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx *  0.05, 0.006, 0.003), 0.068, 0.070, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx *  0.14, 0.002, 0.0), 0.056, 0.058, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
    ]
    create_loft_mesh(f"Hero_ForearmSkin_{side}", fa_rings, col, m["skin"], forearm_root, subsurf=2)

    # Heavy Spiked Vambrace Bracer (extends seamlessly into wrist & armored gauntlet!)
    vamb_rings = [
        ((sx * 0.10, 0.0, 0.0), 0.064, 0.066, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx * 0.21, 0.0, 0.0), 0.055, 0.058, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
        ((sx * 0.30, 0.0, 0.0), 0.050, 0.052, 16, Euler((0, sx * math.pi * 0.5, 0)), None),
    ]
    create_loft_mesh(f"Hero_Vambrace_{side}", vamb_rings, col, m["dark_steel"], forearm_root, subsurf=1)
    add_prim('torus', f"Hero_VambRimA_{side}", (sx * 0.105, 0, 0), (0.066, 0.068, 0.032),
             col, m["gold"], forearm_root, rot=(0, sx * math.pi * 0.5, 0), maj=1.0, min=0.16)
    add_prim('torus', f"Hero_VambRimB_{side}", (sx * 0.295, 0, 0), (0.052, 0.054, 0.028),
             col, m["gold"], forearm_root, rot=(0, sx * math.pi * 0.5, 0), maj=1.0, min=0.16)

    # 4. Proportional Sculpted Armored Gauntlet Hand (connected seamlessly at wrist!)
    hand_root = bpy.data.objects.new(f"Hero_Hand_{side}", None)
    hand_root.location = (sx * 0.295, 0.0, 0.0)
    link_to(hand_root, col, forearm_root)
    add_prim('cube', f"Hero_Palm_{side}", (sx * 0.048, 0.0, -0.004), (0.056, 0.048, 0.028),
             col, m["dark_steel"], hand_root, subsurf=1)
    add_prim('cube', f"Hero_Knuckles_{side}", (sx * 0.090, 0.0, 0.010), (0.018, 0.052, 0.018),
             col, m["gold"], hand_root, subsurf=1)
    for fi, fy in enumerate((-0.034, -0.012, 0.011, 0.033)):
        flen = 0.044 if fi in (1, 2) else 0.036
        add_prim('cube', f"Hero_Finger_{side}_{fi}", (sx * (0.112 + flen * 0.28), fy, -0.008),
                 (flen, 0.010, 0.011), col, m["bronze"], hand_root,
                 rot=(0, sx * math.radians(18), 0), subsurf=1)
    add_prim('cube', f"Hero_Thumb_{side}", (sx * 0.052, 0.056, -0.014), (0.032, 0.012, 0.012),
             col, m["bronze"], hand_root, rot=(0, 0, sx * math.radians(36)), subsurf=1)

    return arm_root, forearm_root, hand_root


# ---------------------------------------------------------------------------
# POWERFUL HEROIC WARRIOR LEGS & ARMORED GREAVE WAR-BOOTS
# ---------------------------------------------------------------------------
def build_muscular_leg(side, col, m, parent, hip_loc):
    sx = -1 if side == "L" else 1
    leg_root = bpy.data.objects.new(f"Hero_Leg_{side}", None)
    leg_root.location = hip_loc
    link_to(leg_root, col, parent)

    # Athletic muscular armored thigh (broad quadriceps tapering to knee)
    thigh_rings = [
        ((0, 0,  0.04), 0.118, 0.122, 16, None, None),
        ((0, 0.014, -0.18), 0.110, 0.116, 16, None, None),
        ((0, 0.008, -0.36), 0.086, 0.090, 16, None, None),
        ((0, 0.000, -0.45), 0.074, 0.078, 16, None, None),
    ]
    create_loft_mesh(f"Hero_Thigh_{side}", thigh_rings, col, m["leather"], leg_root, subsurf=2)
    # Sculpted dark-steel armored cuisse thigh plate
    cuisse_rings = [
        ((sx * 0.01, 0.025, -0.06), 0.112, 0.095, 14, None, None),
        ((sx * 0.01, 0.032, -0.22), 0.105, 0.092, 14, None, None),
        ((sx * 0.01, 0.020, -0.38), 0.084, 0.076, 14, None, None),
    ]
    create_loft_mesh(f"Hero_Cuisse_{side}", cuisse_rings, col, m["dark_steel"], leg_root, subsurf=1)

    shin_root = bpy.data.objects.new(f"Hero_Shin_{side}", None)
    shin_root.location = (0, 0, -0.44)
    link_to(shin_root, col, leg_root)

    # Angular Gothic Bronze Knee Poleyn (NOT a round yellow tennis ball!)
    add_prim('cube', f"Hero_KneePoleyn_{side}", (0, 0.068, 0.01), (0.068, 0.042, 0.072),
             col, m["dark_steel"], shin_root, rot=(math.radians(-14), 0, 0), subsurf=1)
    add_prim('cube', f"Hero_KneeRidge_{side}", (0, 0.098, 0.012), (0.018, 0.024, 0.076),
             col, m["gold"], shin_root, rot=(math.radians(-14), 0, 0), subsurf=1)

    # Riveted Dark-Iron Greave & Flared War-Boot
    boot_rings = [
        ((0, 0.00,  0.00), 0.080, 0.084, 16, None, None),
        ((0, -0.014, -0.15), 0.088, 0.092, 16, None, None),
        ((0, -0.006, -0.32), 0.064, 0.068, 16, None, None),
        ((0, 0.014, -0.43), 0.072, 0.086, 16, None, None),
    ]
    create_loft_mesh(f"Hero_Greave_{side}", boot_rings, col, m["dark_steel"], shin_root, subsurf=1)
    add_prim('torus', f"Hero_BootRim_{side}", (0, 0, -0.03), (0.082, 0.086, 0.026),
             col, m["bronze"], shin_root, maj=1.0, min=0.14)
    # Armored Sabaton boot foot
    add_prim('cube', f"Hero_Foot_{side}", (0, 0.072, -0.445), (0.066, 0.135, 0.048),
             col, m["leather"], shin_root, subsurf=2)
    add_prim('cube', f"Hero_ToeCap_{side}", (0, 0.148, -0.450), (0.056, 0.056, 0.036),
             col, m["bronze"], shin_root, subsurf=1)

    return leg_root, shin_root


# ---------------------------------------------------------------------------
# COMPLETE WARLORD HERO ASSEMBLY (ANGULAR GOTHIC CUIRASS + DRAPED FUR CAPE)
# ---------------------------------------------------------------------------
def build_warlord_hero(col, m, name="Hero_Root", mounted=False):
    root = bpy.data.objects.new(name, None)
    link_to(root, col)

    pelvis_z = 0.94
    torso_root = bpy.data.objects.new(name + "_TorsoRoot", None)
    torso_root.location = (0, 0, pelvis_z)
    link_to(torso_root, col, root)

    # 1. HEROIC ANGULAR GOTHIC MUSCLE-CUIRASS (Broad Heroic V-Taper + Sharp Central Keel!)
    def gothic_cuirass_shape(ang, lx, ly):
        s = math.sin(ang)
        c = math.cos(ang)
        if s > 0.0:
            # Angular heroic gothic breastplate keel crest down center front (+Y)!
            keel = 1.0 + 0.22 * (max(0.0, s) ** 2.2) * (1.0 - 0.65 * abs(c))
            ly *= keel
        return lx, ly

    cuirass_rings = [
        ((0, 0.000, -0.02), 0.186, 0.144, 24, None, None),
        ((0, 0.008,  0.12), 0.172, 0.136, 24, None, gothic_cuirass_shape),
        ((0, 0.018,  0.27), 0.214, 0.160, 24, None, gothic_cuirass_shape),
        ((0, 0.024,  0.43), 0.276, 0.182, 24, None, gothic_cuirass_shape),
        ((0, 0.010,  0.54), 0.282, 0.164, 24, None, None),
        ((0, -0.005, 0.60), 0.146, 0.124, 24, None, None),
    ]
    create_loft_mesh(name + "_Cuirass", cuirass_rings, col, m["dark_steel"], torso_root, subsurf=2)

    # Sleek Angular V-Shaped Gilded Bronze Chest Ribbing & Gothic Sun-Sigil (NO round bra spheres!)
    add_prim('cube', name + "_KeelSpine", (0, 0.205, 0.34), (0.022, 0.022, 0.24),
             col, m["gold"], torso_root, rot=(math.radians(-6), 0, 0), subsurf=1)
    for sx in (-1, 1):
        # Sweeping V-chevron chest trim echoing Frazetta/Warcraft paladin armor
        add_prim('cube', f"{name}_ChestChevronTop_{sx}", (sx * 0.108, 0.182, 0.44), (0.118, 0.024, 0.022),
                 col, m["gold"], torso_root,
                 rot=(math.radians(-12), sx * math.radians(16), sx * math.radians(-22)), subsurf=1)
        add_prim('cube', f"{name}_ChestChevronMid_{sx}", (sx * 0.095, 0.184, 0.34), (0.105, 0.020, 0.016),
                 col, m["bronze"], torso_root,
                 rot=(math.radians(-8), sx * math.radians(18), sx * math.radians(-22)), subsurf=1)
        add_prim('cube', f"{name}_AbPlate_{sx}", (sx * 0.068, 0.164, 0.21), (0.072, 0.018, 0.020),
                 col, m["bronze"], torso_root,
                 rot=(math.radians(4), sx * math.radians(12), sx * math.radians(-18)), subsurf=1)
    # Blood-ruby diamond sigil set in the armored breastplate center
    add_prim('cube', name + "_SigilFrame", (0, 0.216, 0.415), (0.044, 0.018, 0.044),
             col, m["gold"], torso_root, rot=(0, math.radians(45), 0))
    add_prim('cube', name + "_SigilRuby", (0, 0.228, 0.415), (0.028, 0.014, 0.028),
             col, m["ruby"], torso_root, rot=(0, math.radians(45), 0))

    # 2. SCULPTED DRAPED SHAGGY WOLF-PELT MANTLE COLLAR (Single continuous curved pelt capelet!)
    mesh_fur = bpy.data.meshes.new(name + "_WolfPelt_Mesh")
    fur_obj = bpy.data.objects.new(name + "_WolfPelt", mesh_fur)
    link_to(fur_obj, col, torso_root)
    bm = bmesh.new()
    n_ang = 26
    n_rad = 5
    fgrid = []
    for ir in range(n_rad):
        tr = ir / (n_rad - 1)
        row = []
        for ia in range(n_ang):
            ang = (ia / n_ang) * math.tau
            # Deeper shaggy capelet down back (-Y) and over broad shoulders (±X), shallow collar in front (+Y)
            back_ext = 1.0 + 0.55 * max(0.0, -math.sin(ang))
            rad_x = 0.13 + tr * 0.21 * (0.95 + 0.18 * abs(math.cos(ang)))
            rad_y = 0.12 + tr * 0.15 * back_ext
            # Jagged organic fur-tuft hem along outer edge!
            tuft = (0.032 * math.sin(ia * 3.7) + 0.018 * math.cos(ia * 6.3)) * (tr ** 1.4)
            fx = math.cos(ang) * (rad_x + tuft)
            fy = math.sin(ang) * (rad_y + tuft) - 0.02
            fz = 0.60 - (tr ** 1.25) * (0.16 + 0.16 * max(0.0, -math.sin(ang))) + tuft * 0.4
            row.append(bm.verts.new((fx, fy, fz)))
        fgrid.append(row)
    for ir in range(n_rad - 1):
        for ia in range(n_ang):
            nia = (ia + 1) % n_ang
            bm.faces.new((fgrid[ir][ia], fgrid[ir][nia], fgrid[ir + 1][nia], fgrid[ir + 1][ia]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_fur)
    bm.free()
    fur_obj.data.materials.append(m["wolf_fur"])
    set_smooth(fur_obj, True)
    solid = fur_obj.modifiers.new("Solidify", 'SOLIDIFY')
    solid.thickness = 0.042
    solid.offset = 0.0
    add_subsurf(fur_obj, 1)

    # 3. Heavy Studded War-Belt, Bronze Lion/Skull Buckle, Layered Hip Tassets & Sleek Draped Battle Tabard
    add_prim('torus', name + "_WarBelt", (0, 0.008, 0.068), (0.190, 0.156, 0.062),
             col, m["leather"], torso_root, maj=1.0, min=0.20)
    add_prim('cube', name + "_BeltBuckle", (0, 0.175, 0.070), (0.068, 0.026, 0.056),
             col, m["gold"], torso_root, subsurf=1)
    add_prim('cube', name + "_BeltGem", (0, 0.202, 0.070), (0.024, 0.012, 0.024),
             col, m["ruby"], torso_root, rot=(0, math.radians(45), 0))

    # Layered overlapping obsidian-steel & bronze fauld tassets
    for sx in (-1, 1):
        for ty_i, (ang_z, off_y) in enumerate([(sx * 24, 0.105), (sx * 68, 0.005), (sx * 116, -0.09)]):
            add_prim('cube', f"{name}_Tasset_{sx}_{ty_i}",
                     (sx * (0.184 if ty_i == 1 else 0.148), off_y, -0.085),
                     (0.074, 0.020, 0.148), col, m["dark_steel"] if ty_i != 1 else m["bronze"],
                     torso_root, rot=(math.radians(-10), sx * math.radians(-14), math.radians(ang_z)), subsurf=1)

    # Sleek tapered royal-blue & gold-bordered battle loin-banner (flat draped cloth!)
    tab_mesh = bpy.data.meshes.new(name + "_TabardMesh")
    tab_obj = bpy.data.objects.new(name + "_Tabard", tab_mesh)
    link_to(tab_obj, col, torso_root)
    bm = bmesh.new()
    tw_rows = [(0.02, 0.082, 0.162), (-0.12, 0.078, 0.172), (-0.28, 0.074, 0.176), (-0.42, 0.054, 0.178), (-0.48, 0.005, 0.178)]
    tverts = [[bm.verts.new((-hw, ty, tz)), bm.verts.new((0, ty + 0.008, tz)), bm.verts.new((hw, ty, tz))] for tz, hw, ty in tw_rows]
    for r in range(len(tverts) - 1):
        for c in range(2):
            bm.faces.new((tverts[r][c], tverts[r][c + 1], tverts[r + 1][c + 1], tverts[r + 1][c]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(tab_mesh)
    bm.free()
    tab_obj.data.materials.append(m["royal_blue"])
    set_smooth(tab_obj, True)
    tsol = tab_obj.modifiers.new("Solidify", 'SOLIDIFY')
    tsol.thickness = 0.012

    # 4. BILLOWING HEROIC ROYAL-COBALT & CRIMSON-LINED WAR CLOAK
    cape_root = bpy.data.objects.new(name + "_CapeRoot", None)
    cape_root.location = (0, -0.155, 0.54)
    link_to(cape_root, col, torso_root)
    for layer_name, mat_k, y_off in [("Outer", "royal_blue", -0.012), ("Inner", "crimson", 0.008)]:
        mesh = bpy.data.meshes.new(f"{name}_Cape_{layer_name}_Mesh")
        cobj = bpy.data.objects.new(f"{name}_Cape_{layer_name}", mesh)
        link_to(cobj, col, cape_root)
        bm = bmesh.new()
        nx_c, nz_c = 11, 10
        grid = []
        for iz in range(nz_c):
            tz = iz / (nz_c - 1)
            row = []
            half_w = 0.27 + tz * 0.24
            cy_base = -0.02 - tz * (0.28 if not mounted else 0.50) - math.sin(tz * math.pi) * 0.08 + y_off
            cz_base = -tz * (1.28 if not mounted else 0.96)
            for ix in range(nx_c):
                tx = (ix / (nx_c - 1)) * 2.0 - 1.0
                fold = math.sin(tx * math.pi * 2.5) * 0.036 * (0.3 + 0.7 * tz)
                tatter = -0.065 * abs(math.sin(tx * 7.2)) if iz == nz_c - 1 else 0.0
                row.append(bm.verts.new((tx * half_w, cy_base + fold, cz_base + tatter)))
            grid.append(row)
        for iz in range(nz_c - 1):
            for ix in range(nx_c - 1):
                bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        cobj.data.materials.append(m[mat_k])
        set_smooth(cobj, True)
        add_subsurf(cobj, 1)

    # 5. Death Dealer Horned Warlord Head
    head_root = build_death_dealer_head(col, m, torso_root, 0.59)

    # 6. Seamless Muscular Arms + Layered Spiked Pauldrons + Gauntlets
    arm_l, forearm_l, hand_l = build_muscular_arm("L", col, m, torso_root, (-0.275, 0.0, 0.49))
    arm_r, forearm_r, hand_r = build_muscular_arm("R", col, m, torso_root, ( 0.275, 0.0, 0.49))

    # 7. Muscular Armored Legs & Boots
    leg_l, shin_l = build_muscular_leg("L", col, m, root, (-0.126, 0.0, pelvis_z - 0.02))
    leg_r, shin_r = build_muscular_leg("R", col, m, root, ( 0.126, 0.0, pelvis_z - 0.02))

    # 8. Massive Gleaming Steel Greatsword
    if not mounted:
        sword = build_greatsword(
            name + "_BackGreatsword", col, m, torso_root,
            loc=(0.14, -0.22, 0.04),
            rot=(math.radians(8), math.radians(-34), math.radians(180)),
            scale=1.10
        )
    else:
        sword = build_greatsword(
            name + "_HandGreatsword", col, m, hand_r,
            loc=(0.08, 0.02, 0.0),
            rot=(math.radians(-66), math.radians(-18), math.radians(-90)),
            scale=1.08
        )

    return {
        "root": root, "torso": torso_root, "head": head_root, "cape": cape_root,
        "arm_l": arm_l, "forearm_l": forearm_l, "hand_l": hand_l,
        "arm_r": arm_r, "forearm_r": forearm_r, "hand_r": hand_r,
        "leg_l": leg_l, "shin_l": shin_l, "leg_r": leg_r, "shin_r": shin_r,
        "sword": sword,
    }


# ---------------------------------------------------------------------------
# SLEEK MUSCULAR ARMORED WAR-STALLION (SINGLE DRAPED MEDIEVAL CAPARISON!)
# ---------------------------------------------------------------------------
def build_warhorse(col, m, parent):
    horse_root = bpy.data.objects.new("Warhorse_Root", None)
    link_to(horse_root, col, parent)

    body_root = bpy.data.objects.new("Warhorse_Body", None)
    body_root.location = (0, 0, 0.84)
    link_to(body_root, col, horse_root)

    # Sleek muscular sculpted stallion torso
    barrel_rings = [
        ((0, -0.60, 0.04), 0.14, 0.15, 18, Euler((math.pi * 0.5, 0, 0)), None),
        ((0, -0.42, 0.06), 0.24, 0.25, 18, Euler((math.pi * 0.5, 0, 0)), None),
        ((0, -0.02, 0.01), 0.23, 0.26, 18, Euler((math.pi * 0.5, 0, 0)), None),
        ((0,  0.34, 0.05), 0.25, 0.28, 18, Euler((math.pi * 0.5, 0, 0)), None),
        ((0,  0.56, 0.04), 0.16, 0.19, 18, Euler((math.pi * 0.5, 0, 0)), None),
    ]
    create_loft_mesh("Warhorse_Barrel", barrel_rings, col, m["horse_coat"], body_root, subsurf=2)

    # Single sculpted Royal-Blue & Gold Draped Medieval Saddlecloth / Rear Caparison (NO twin barrels!)
    cap_mesh = bpy.data.meshes.new("Warhorse_CaparisonMesh")
    cap_obj = bpy.data.objects.new("Warhorse_Caparison", cap_mesh)
    link_to(cap_obj, col, body_root)
    bm = bmesh.new()
    ny_c, na_c = 9, 13
    cgrid = []
    for iy in range(ny_c):
        ty = iy / (ny_c - 1)
        cy = -0.58 + ty * 1.12
        # Slightly narrower waist under saddle, sweeping gracefully over chest & rump
        half_w = 0.255 + 0.025 * math.sin(ty * math.pi * 2.0)
        drop = 0.28 + 0.10 * (abs(ty - 0.5) * 2.0)
        row = []
        for ia in range(na_c):
            ta = ia / (na_c - 1)  # 0 = left hem -> 0.5 = spine top -> 1.0 = right hem
            ang = (ta - 0.5) * math.pi * 1.18
            px = math.sin(ang) * half_w
            pz = 0.265 - (1.0 - math.cos(ang)) * drop * 0.62
            if ta < 0.22 or ta > 0.78:
                # Hang vertically below flanks with gentle cloth ripple
                pz = 0.04 - (abs(ta - 0.5) - 0.28) * drop * 1.25 + math.sin(ty * math.pi * 4.0) * 0.015
                px = math.copysign(half_w * 1.02, px)
            row.append(bm.verts.new((px, cy, pz)))
        cgrid.append(row)
    for iy in range(ny_c - 1):
        for ia in range(na_c - 1):
            bm.faces.new((cgrid[iy][ia], cgrid[iy][ia + 1], cgrid[iy + 1][ia + 1], cgrid[iy + 1][ia]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(cap_mesh)
    bm.free()
    cap_obj.data.materials.append(m["royal_blue"])
    set_smooth(cap_obj, True)
    csol = cap_obj.modifiers.new("Solidify", 'SOLIDIFY')
    csol.thickness = 0.018
    add_subsurf(cap_obj, 1)

    # Armored Obsidian-Steel & Gold Breastplate Peytral on Warhorse chest!
    add_prim('sphere', "Warhorse_Peytral", (0, 0.48, 0.06), (0.25, 0.15, 0.20), col, m["dark_steel"], body_root, subsurf=1)
    add_prim('sphere', "Warhorse_PeytralBoss", (0, 0.62, 0.07), (0.07, 0.04, 0.07), col, m["gold"], body_root)

    # Crimson saddlecloth + leather high-cantle war saddle
    add_prim('cube', "Warhorse_Saddle", (0, -0.02, 0.275), (0.20, 0.20, 0.055), col, m["leather"], body_root, subsurf=1)
    add_prim('cube', "Warhorse_SaddleCantle", (0, -0.22, 0.34), (0.19, 0.036, 0.095), col, m["gold"], body_root,
             rot=(math.radians(-18), 0, 0), subsurf=1)

    # Arched Muscular Warhorse Neck & Armored Horned Chamfron Head
    neck_root = bpy.data.objects.new("Warhorse_Neck", None)
    neck_root.location = (0, 0.44, 0.14)
    link_to(neck_root, col, body_root)

    neck_rings = [
        ((0, 0.00, 0.00), 0.17, 0.20, 14, Euler((math.radians(-26), 0, 0)), None),
        ((0, 0.14, 0.24), 0.13, 0.17, 14, Euler((math.radians(-22), 0, 0)), None),
        ((0, 0.24, 0.46), 0.10, 0.14, 14, Euler((math.radians(-14), 0, 0)), None),
    ]
    create_loft_mesh("Warhorse_NeckMesh", neck_rings, col, m["horse_coat"], neck_root, subsurf=2)
    head_rings = [
        ((0, 0.24, 0.50), 0.102, 0.12, 12, Euler((math.radians(52), 0, 0)), None),
        ((0, 0.42, 0.38), 0.078, 0.092, 12, Euler((math.radians(56), 0, 0)), None),
        ((0, 0.56, 0.26), 0.056, 0.066, 12, Euler((math.radians(60), 0, 0)), None),
    ]
    create_loft_mesh("Warhorse_Head", head_rings, col, m["horse_coat"], neck_root, subsurf=2)

    add_prim('cube', "Warhorse_Chamfron", (0, 0.43, 0.44), (0.066, 0.16, 0.034),
             col, m["dark_steel"], neck_root, rot=(math.radians(-38), 0, 0), subsurf=1)
    add_prim('cone', "Warhorse_ChamfronSpike", (0, 0.48, 0.49), (0.022, 0.022, 0.11),
             col, m["gold"], neck_root, rot=(math.radians(-48), 0, 0))
    for sx in (-1, 1):
        add_prim('cone', f"Warhorse_Ear_{sx}", (sx * 0.065, 0.23, 0.61), (0.025, 0.025, 0.095),
                 col, m["horse_coat"], neck_root, rot=(math.radians(-12), sx * math.radians(14), 0))
        add_prim('sphere', f"Warhorse_Eye_{sx}", (sx * 0.086, 0.36, 0.45), (0.016, 0.020, 0.014),
                 col, m["eye_glow"], neck_root)
    for mi in range(7):
        t = mi / 6.0
        add_prim('sphere', f"Warhorse_Mane_{mi}", (0, 0.02 + t * 0.20, 0.10 + t * 0.44),
                 (0.050, 0.082, 0.060), col, m["hair"], neck_root, rot=(math.radians(-32), 0, 0), subsurf=1)

    # Flowing sculpted Horse Tail
    tail_root = bpy.data.objects.new("Warhorse_Tail", None)
    tail_root.location = (0, -0.58, 0.08)
    link_to(tail_root, col, body_root)
    tail_rings = [
        ((0,  0.00,  0.00), 0.048, 0.048, 10, None, None),
        ((0, -0.14, -0.10), 0.072, 0.076, 10, None, None),
        ((0, -0.24, -0.34), 0.068, 0.070, 10, None, None),
        ((0, -0.32, -0.56), 0.024, 0.026, 10, None, None),
    ]
    create_loft_mesh("Warhorse_TailMesh", tail_rings, col, m["hair"], tail_root, subsurf=1)

    # 4 Muscular Articulated Warhorse Legs
    legs = {}
    for lname, lloc in {
        "FL": (-0.15,  0.34, -0.06),
        "FR": ( 0.15,  0.34, -0.06),
        "BL": (-0.16, -0.38, -0.04),
        "BR": ( 0.16, -0.38, -0.04),
    }.items():
        lroot = bpy.data.objects.new("Warhorse_Leg_" + lname, None)
        lroot.location = lloc
        link_to(lroot, col, body_root)
        u_rings = [
            ((0, 0,  0.04), 0.095, 0.115, 12, None, None),
            ((0, 0, -0.22), 0.068, 0.078, 12, None, None),
            ((0, 0, -0.38), 0.050, 0.056, 12, None, None),
        ]
        create_loft_mesh(f"Warhorse_UpperLeg_{lname}", u_rings, col, m["horse_coat"], lroot, subsurf=1)
        lower = bpy.data.objects.new("Warhorse_LowerLeg_" + lname, None)
        lower.location = (0, 0, -0.38)
        link_to(lower, col, lroot)
        lo_rings = [
            ((0, 0,  0.00), 0.048, 0.054, 10, None, None),
            ((0, 0, -0.24), 0.038, 0.044, 10, None, None),
            ((0, 0, -0.34), 0.050, 0.056, 10, None, None),
        ]
        create_loft_mesh(f"Warhorse_LowerMesh_{lname}", lo_rings, col, m["horse_coat"], lower, subsurf=1)
        add_prim('cyl', f"Warhorse_Hoof_{lname}", (0, 0.01, -0.38), (0.052, 0.060, 0.044), col, m["hoof"], lower)
        legs[lname] = (lroot, lower)

    # Royal-Blue Swallowtail War-Pennant Lance
    flag_pole = bpy.data.objects.new("Warhorse_FlagPole", None)
    flag_pole.location = (-0.17, -0.24, 0.24)
    link_to(flag_pole, col, body_root)
    add_prim('cyl', "Warhorse_PoleMesh", (0, 0, 0.56), (0.016, 0.016, 0.64), col, m["bronze"], flag_pole)
    add_prim('cone', "Warhorse_PoleFinial", (0, 0, 1.24), (0.034, 0.034, 0.09), col, m["gold"], flag_pole)

    flag_piv = bpy.data.objects.new("Warhorse_FlagCloth", None)
    flag_piv.location = (0, 0, 1.08)
    link_to(flag_piv, col, flag_pole)
    fmesh = bpy.data.meshes.new("Warhorse_PennantMesh")
    fobj = bpy.data.objects.new("Warhorse_Pennant", fmesh)
    link_to(fobj, col, flag_piv)
    bm = bmesh.new()
    segs = 7
    fgrid = []
    for i in range(segs):
        t = i / (segs - 1)
        fy = -t * 0.64
        fx = math.sin(t * math.pi * 1.8) * 0.055
        half_h = 0.135 * (1.0 - 0.35 * t)
        fgrid.append((bm.verts.new((fx, fy, half_h)),
                      bm.verts.new((fx * 1.1, fy + (0.11 if i == segs - 1 else 0.0), 0.0)),
                      bm.verts.new((fx, fy, -half_h))))
    for i in range(segs - 1):
        bm.faces.new((fgrid[i][0], fgrid[i + 1][0], fgrid[i + 1][1], fgrid[i][1]))
        bm.faces.new((fgrid[i][1], fgrid[i + 1][1], fgrid[i + 1][2], fgrid[i][2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(fmesh)
    bm.free()
    fobj.data.materials.append(m["royal_blue"])
    set_smooth(fobj, True)
    add_subsurf(fobj, 1)

    return {
        "root": horse_root, "body": body_root, "neck": neck_root,
        "tail": tail_root, "legs": legs, "flag_piv": flag_piv,
    }


def pose_mounted_hero(hero, horse, phase, mode="idle"):
    """Seat the badass horned warlord DEEP in the warhorse saddle & animate smooth 12-frame Idle/Gallop!"""
    th = phase * math.tau
    # CRITICAL: pelvis inside hero["root"] is at z=0.94; at scale=0.80, pelvis local z=0.752.
    # Saddle top inside horse["body"] is z=+0.28 -> hero["root"].z = 0.28 - 0.752 = -0.47!
    hero["root"].location = (0.0, -0.04, -0.47)
    hero["root"].scale = (0.80, 0.80, 0.80)

    # Legs straddling horse barrel cleanly in stirrups!
    hero["leg_l"].rotation_euler = Euler((math.radians(38), math.radians(30), math.radians(-12)))
    hero["leg_r"].rotation_euler = Euler((math.radians(38), math.radians(-30), math.radians(12)))
    hero["shin_l"].rotation_euler = Euler((math.radians(-48), 0, 0))
    hero["shin_r"].rotation_euler = Euler((math.radians(-48), 0, 0))

    if mode == "idle":
        bob = math.sin(th) * 0.016
        horse["body"].location = (0, 0, 0.84 + bob)
        horse["body"].rotation_euler = Euler((math.sin(th) * 0.016, 0, 0))
        horse["neck"].rotation_euler = Euler((math.sin(th - 0.5) * 0.075, 0, math.sin(th * 0.5) * 0.03))
        horse["tail"].rotation_euler = Euler((0.06 + math.sin(th) * 0.14, 0, math.cos(th) * 0.12))
        horse["flag_piv"].rotation_euler = Euler((0, math.sin(th) * 0.12, math.cos(th * 2.0) * 0.18))

        for lname, (upper, lower) in horse["legs"].items():
            off = 0.03 if lname in ("FL", "BR") else -0.03
            upper.rotation_euler = Euler((off + math.sin(th) * 0.02, 0, 0))
            lower.rotation_euler = Euler((-off * 0.5, 0, 0))

        hero["torso"].rotation_euler = Euler((math.radians(5) + math.sin(th) * 0.025, 0, 0))
        hero["head"].rotation_euler = Euler((math.sin(th + 0.4) * 0.035, 0, math.sin(th) * 0.05))
        hero["cape"].rotation_euler = Euler((math.radians(16) + math.sin(th) * 0.08, 0, 0))

        # Left hand holds reins near stallion's mane; Right arm raises gleaming greatsword heroically!
        hero["arm_l"].rotation_euler = Euler((math.radians(26), math.radians(-52), math.radians(26)))
        hero["forearm_l"].rotation_euler = Euler((0, math.radians(-16), math.radians(52)))
        hero["arm_r"].rotation_euler = Euler((math.radians(22), math.radians(38), math.radians(-24) + math.sin(th) * 0.04))
        hero["forearm_r"].rotation_euler = Euler((0, math.radians(26), math.radians(-42)))
    else:
        # Dynamic 12-frame War-Charger Gallop!
        bob = math.sin(th * 2.0) * 0.052 + 0.028
        pitch = math.cos(th) * 0.105
        horse["body"].location = (0, 0, 0.84 + bob)
        horse["body"].rotation_euler = Euler((pitch, 0, 0))
        horse["neck"].rotation_euler = Euler((-pitch * 0.85 + math.sin(th) * 0.12, 0, 0))
        horse["tail"].rotation_euler = Euler((0.48 + math.sin(th * 2.0) * 0.18, 0, 0))
        horse["flag_piv"].rotation_euler = Euler((0, math.sin(th * 2.0) * 0.16, math.sin(th * 2.0) * 0.26))

        phases = {"FL": 0.0, "FR": 0.18, "BL": 0.52, "BR": 0.70}
        for lname, (upper, lower) in horse["legs"].items():
            lp = (phase + phases[lname]) * math.tau
            u_ang = math.sin(lp) * 0.62 + (0.08 if lname[0] == "F" else -0.06)
            l_ang = -max(0.0, -math.cos(lp)) * 0.78 if lname[0] == "F" else max(0.0, math.cos(lp)) * 0.65
            upper.rotation_euler = Euler((u_ang, 0, 0))
            lower.rotation_euler = Euler((l_ang, 0, 0))

        hero["torso"].rotation_euler = Euler((math.radians(15) - pitch * 0.5, 0, math.sin(th) * 0.04))
        hero["head"].rotation_euler = Euler((math.radians(-8), 0, 0))
        hero["cape"].rotation_euler = Euler((math.radians(42) + math.sin(th * 2.0) * 0.18, 0, 0))

        hero["arm_l"].rotation_euler = Euler((math.radians(32), math.radians(-48), math.radians(32)))
        hero["forearm_l"].rotation_euler = Euler((0, math.radians(-14), math.radians(56)))
        hero["arm_r"].rotation_euler = Euler((math.radians(30), math.radians(14) + math.sin(th) * 0.08, math.radians(-26)))
        hero["forearm_r"].rotation_euler = Euler((0, math.radians(28), math.radians(-34)))


# ---------------------------------------------------------------------------
# DRAMATIC FRAZETTA / VALLEJO STUDIO RENDER FOR T-POSE & PORTRAIT
# ---------------------------------------------------------------------------
def render_dramatic_tpose_and_portrait(scene, tpose_col, m):
    studio_col = bpy.data.collections.new("Tpose_Studio")
    scene.collection.children.link(studio_col)

    # Dark carved obsidian-granite pedestal dais (FIX: mseg=32, maj=1.0 — NO 32-meter ring!)
    stone_mat = make_textured_mat("Studio_Dais_Stone", "cemetery_stone.png",
                                  tint=(0.65, 0.62, 0.64, 1.0), roughness=0.72, scale=(1.4, 1.4, 1.4), bump_strength=0.28)
    add_prim('cyl', "Studio_Pedestal", (0, 0, -0.095), (0.96, 0.96, 0.10), studio_col, stone_mat, verts=32)
    add_prim('torus', "Studio_PedestalRim", (0, 0, -0.005), (0.96, 0.96, 0.24),
             studio_col, m["bronze"], maj=1.0, min=0.045, mseg=36, nseg=12)

    # Dramatic chiaroscuro Frazetta/Vallejo studio lights!
    for lname, energy, col_rgb, loc, tgt, sz in [
        ("Studio_Key", 380.0, (1.0, 0.86, 0.64), (-2.1, 2.3, 2.7), (0, 0, 1.15), 1.5),
        ("Studio_FireRim", 520.0, (1.0, 0.46, 0.16), (2.0, -2.0, 2.3), (0, 0, 1.25), 1.7),
        ("Studio_CoolFill", 145.0, (0.42, 0.66, 1.0), (2.4, 2.0, 1.4), (0, 0, 1.05), 2.4),
    ]:
        ld = bpy.data.lights.new(lname, type='AREA')
        ld.energy = energy
        ld.color = col_rgb
        ld.size = sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        studio_col.objects.link(lo)

    scene.render.film_transparent = True
    scene.cycles.samples = 48
    setup_preview_camera(scene, 1024, 1024, location=(0.0, 3.45, 1.18), target=(0.0, 0.0, 1.04), lens=54.0)
    tmp_tpose = "/tmp/coh_hero_tpose_raw.png"
    render_to(tmp_tpose, postprocess=True, saturation=1.22, contrast=1.15, warmth=1.06, sharpen_amount=0.35)

    # Dramatic stormy crimson-gold-indigo Frank Frazetta painted canvas background!
    fg = Image.open(tmp_tpose).convert("RGBA")
    yy, xx = np.mgrid[0:1024, 0:1024].astype(np.float32) / 1024.0
    dist_hero = np.sqrt(((xx - 0.50) * 1.12) ** 2 + ((yy - 0.42) * 1.20) ** 2)
    halo = np.clip(1.0 - dist_hero * 1.30, 0.0, 1.0) ** 2.0
    cloud = 0.5 + 0.5 * np.sin(xx * 9.0 + np.cos(yy * 7.0) * 1.8) * np.cos(yy * 6.0 - xx * 4.0)
    horz = np.clip(1.0 - np.abs(yy - 0.72) * 2.5, 0.0, 1.0) ** 1.5
    r = 18 + 38 * cloud * (1.0 - yy * 0.4) + 150 * halo + 68 * horz
    g = 16 + 24 * cloud * (1.0 - yy * 0.4) + 58 * halo + 24 * horz
    b = 34 + 42 * cloud * (1.0 - yy * 0.3) + 26 * halo + 18 * horz
    vig = np.clip(1.0 - (np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 1.18) ** 2.2, 0.22, 1.0)
    bg_arr = np.stack([
        np.clip(r * vig, 0, 255),
        np.clip(g * vig, 0, 255),
        np.clip(b * vig, 0, 255),
        np.full((1024, 1024), 255.0)
    ], axis=-1).astype(np.uint8)
    comp = Image.alpha_composite(Image.fromarray(bg_arr, "RGBA"), fg)
    out_tpose = os.path.join(PREVIEW_DIR, "hero_tpose.png")
    comp.convert("RGB").save(out_tpose, optimize=True)
    print(f"Saved badass Frazetta/Vallejo T-Pose preview: {out_tpose}")

    # Close-up dramatic 3/4 Warlord Bust Portrait (128x128)
    scene.cycles.samples = 44
    setup_preview_camera(scene, 256, 256, location=(-0.38, 1.24, 1.74), target=(0.0, 0.0, 1.66), lens=62.0)
    tmp_port = "/tmp/coh_hero_port_raw.png"
    render_to(tmp_port, postprocess=True, saturation=1.24, contrast=1.18, warmth=1.06, sharpen_amount=0.45)

    pfg = Image.open(tmp_port).convert("RGBA")
    pbg_arr = Image.fromarray(bg_arr, "RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    pcomp = Image.alpha_composite(pbg_arr, pfg).resize((128, 128), Image.Resampling.LANCZOS)
    out_port = os.path.join(HERO_DIR, "hero_portrait.png")
    pcomp.convert("RGB").save(out_port, optimize=True)
    print(f"Saved badass hero portrait: {out_port}")

    studio_col.hide_render = True
    studio_col.hide_viewport = True


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    m = make_hero_mats()

    tpose_col = bpy.data.collections.new("Hero_TPose")
    scene.collection.children.link(tpose_col)
    build_warlord_hero(tpose_col, m, name="Hero_TPose", mounted=False)

    mounted_col = bpy.data.collections.new("Hero_Mounted")
    scene.collection.children.link(mounted_col)
    mount_pivot = bpy.data.objects.new("Hero_MountPivot", None)
    mounted_col.objects.link(mount_pivot)

    horse = build_warhorse(mounted_col, m, mount_pivot)
    hero = build_warlord_hero(mounted_col, m, name="Hero_Rider", mounted=True)
    hero["root"].parent = horse["body"]
    pose_mounted_hero(hero, horse, 0.0, mode="idle")

    tpose_col.hide_render = False
    mounted_col.hide_render = True
    save_blend("hero_knight.blend")

    render_dramatic_tpose_and_portrait(scene, tpose_col, m)

    # Render Uniform-Lighting Isometric 8-Dir 12-Frame Idle & Gallop Spritesheets!
    tpose_col.hide_render = True
    mounted_col.hide_render = False
    create_shadow_catcher(size=10.0, z=0.0)
    scene.render.film_transparent = True
    scene.cycles.samples = 18
    scene.cycles.adaptive_threshold = 0.035

    target_z = 0.96
    setup_iso_camera(scene, FRAME_W, FRAME_H, target=(0, 0, target_z), tile_px_w=64)
    anchor_y = int(round(FRAME_H / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))

    tmp_frame = "/tmp/coh_hero_frame.png"
    for anim_name, nframes, out_file in [
        ("idle", IDLE_FRAMES, "hero_idle_sheet.png"),
        ("move", MOVE_FRAMES, "hero_move_sheet.png"),
    ]:
        sheet = Image.new("RGBA", (FRAME_W * nframes, FRAME_H * len(DIRECTIONS)), (0, 0, 0, 0))
        for row, dname in enumerate(DIRECTIONS):
            mount_pivot.rotation_euler = Euler((0, 0, DIR_YAWS[dname]))
            for col_i in range(nframes):
                phase = col_i / float(nframes)
                pose_mounted_hero(hero, horse, phase, mode=anim_name)
                bpy.context.view_layer.update()
                scene.render.filepath = tmp_frame
                bpy.ops.render.render(write_still=True)
                postprocess_sprite(tmp_frame, saturation=1.24, contrast=1.14, warmth=1.05, sharpen_amount=0.52)
                fr = Image.open(tmp_frame).convert("RGBA")
                sheet.paste(fr, (col_i * FRAME_W, row * FRAME_H))
            print(f"  Rendered hero {anim_name} dir={dname} ({nframes} frames)")
        sheet_path = os.path.join(HERO_DIR, out_file)
        sheet.save(sheet_path, optimize=True)
        print(f"Saved spritesheet: {sheet_path} ({sheet.size[0]}x{sheet.size[1]})")

    meta = {
        "frame_w": FRAME_W,
        "frame_h": FRAME_H,
        "anchor_x": FRAME_W // 2,
        "anchor_y": anchor_y,
        "directions": DIRECTIONS,
        "animations": {
            "idle": {"frames": IDLE_FRAMES, "fps": 10.0, "sheet": "hero_idle_sheet.png"},
            "move": {"frames": MOVE_FRAMES, "fps": 16.0, "sheet": "hero_move_sheet.png"},
        },
    }
    with open(os.path.join(HERO_DIR, "hero_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)
    print("ALL BADASS HERO V2 ASSETS COMPLETE!")


if __name__ == "__main__":
    main()
