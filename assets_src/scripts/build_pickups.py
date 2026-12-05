#!/usr/bin/env python3
"""
Builds all 3D interactive map pickups & resource piles in Blender,
saves assets_src/models/pickups.blend, and renders uniform-lit
isometric sprites & animated spritesheets into assets/sprites/pickups/.
"""
import os
import sys
import math
import json
import random
import bpy
from mathutils import Vector, Euler
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, make_textured_mat, set_smooth, save_blend,
    SPRITES_DIR
)

PICKUP_DIR = os.path.join(SPRITES_DIR, "pickups")
os.makedirs(PICKUP_DIR, exist_ok=True)


def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_mats():
    m = {}
    m["wood"] = make_textured_mat("Pk_Wood", "wood_planks.png", (0.94, 0.80, 0.62, 1.0), roughness=0.76, scale=(1.8, 1.8, 1.8), bump_strength=0.22)
    m["bark"] = make_textured_mat("Pk_Bark", "tree_bark.png", (0.86, 0.74, 0.58, 1.0), roughness=0.85, scale=(2.0, 2.0, 2.0), bump_strength=0.28)
    m["wood_cut"] = make_textured_mat("Pk_WoodCut", "thatch_roof.png", (1.0, 0.90, 0.66, 1.0), roughness=0.72, scale=(3.0, 3.0, 3.0), bump_strength=0.10)
    m["charred"] = make_textured_mat("Pk_Charred", "tree_bark.png", (0.20, 0.14, 0.10, 1.0), roughness=0.92, scale=(2.5, 2.5, 2.5))
    m["iron"] = make_textured_mat("Pk_Iron", "mountain_rock.png", (0.20, 0.21, 0.24, 1.0), roughness=0.40, metallic=0.82, scale=(2.5, 2.5, 2.5))
    m["gold"] = make_textured_mat("Pk_Gold", "gold_metal.png", (1.0, 0.90, 0.36, 1.0), roughness=0.20, metallic=0.92, scale=(2.5, 2.5, 2.5), emission_color=(0.35, 0.24, 0.02), emission_strength=0.22)
    m["armor_gold"] = make_textured_mat("Pk_ArmorGold", "gold_metal.png", (1.0, 0.88, 0.38, 1.0), roughness=0.18, metallic=0.94, scale=(2.2, 2.2, 2.2), emission_color=(0.40, 0.28, 0.04), emission_strength=0.18)
    m["sulfur"] = make_textured_mat("Pk_Sulfur", "mountain_rock.png", (1.0, 0.96, 0.04, 1.0), roughness=0.42, metallic=0.04, scale=(3.0, 3.0, 3.0), bump_strength=0.32, emission_color=(0.95, 0.88, 0.02), emission_strength=0.55)
    m["fire_outer"] = make_textured_mat("Pk_FireOut", None, (1.0, 0.32, 0.02, 1.0), roughness=0.2, emission_color=(1.0, 0.36, 0.02), emission_strength=3.6)
    m["fire_inner"] = make_textured_mat("Pk_FireIn", None, (1.0, 0.86, 0.14, 1.0), roughness=0.2, emission_color=(1.0, 0.88, 0.22), emission_strength=4.8)
    m["brew"] = make_textured_mat("Pk_Brew", "water_azure.png", (0.86, 0.94, 0.96, 1.0), roughness=0.18, scale=(2.5, 2.5, 2.5), emission_color=(0.68, 0.88, 0.92), emission_strength=1.2)
    m["gem_red"] = make_textured_mat("Pk_Ruby", None, (0.98, 0.08, 0.22, 1.0), roughness=0.08, metallic=0.15, emission_color=(0.85, 0.06, 0.18), emission_strength=0.75)
    m["gem_blue"] = make_textured_mat("Pk_Sapph", None, (0.12, 0.44, 1.0, 1.0), roughness=0.08, metallic=0.15, emission_color=(0.10, 0.38, 0.95), emission_strength=0.75)
    m["gem_green"] = make_textured_mat("Pk_Emer", None, (0.10, 0.92, 0.36, 1.0), roughness=0.08, metallic=0.15, emission_color=(0.08, 0.82, 0.30), emission_strength=0.75)
    m["gem_violet"] = make_textured_mat("Pk_Ameth", None, (0.80, 0.22, 0.98, 1.0), roughness=0.08, metallic=0.15, emission_color=(0.72, 0.18, 0.95), emission_strength=0.80)
    m["crys_pink"] = make_textured_mat("Pk_CrysPink", None, (0.90, 0.38, 0.95, 1.0), roughness=0.12, metallic=0.12, emission_color=(0.78, 0.28, 0.90), emission_strength=0.85)
    m["crys_blue"] = make_textured_mat("Pk_CrysBlue", None, (0.38, 0.68, 1.0, 1.0), roughness=0.12, metallic=0.12, emission_color=(0.25, 0.56, 1.0), emission_strength=0.85)
    return m


def add_prim(col, name, kind, loc, scale=(1, 1, 1), rot=(0, 0, 0), mat=None, smooth=True, **kw):
    if kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kw.get("verts", 14), radius=1.0, depth=1.0, location=loc)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=kw.get("verts", 14), radius1=kw.get("r1", 1.0), radius2=kw.get("r2", 0.08), depth=1.0, location=loc)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=kw.get("seg", 14), ring_count=kw.get("rings", 10), radius=1.0, location=loc)
    elif kind == "ico":
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=kw.get("sub", 1), radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.rotation_euler = Euler(rot, 'XYZ')
    if mat:
        o.data.materials.append(mat)
    set_smooth(o, smooth)
    link_to_col(o, col)
    return o


# 1. TREASURE CHEST (Open oak chest overflowing with gold & scattered coins!)
def build_chest(col, m):
    add_prim(col, "Chest_Body", "cube", (0, 0, 0.22), (0.58, 0.78, 0.42), mat=m["wood"], smooth=False)
    # Iron/gold corner straps
    for sy in [-0.36, 0.0, 0.36]:
        add_prim(col, f"Chest_Band_{sy}", "cube", (0, sy, 0.22), (0.62, 0.06, 0.45), mat=m["iron"], smooth=False)
    add_prim(col, "Chest_Lock", "cube", (0.31, 0, 0.30), (0.05, 0.14, 0.14), mat=m["gold"], smooth=False)
    # Open hinged wooden lid tilted back
    add_prim(col, "Chest_Lid", "cyl", (-0.34, 0, 0.62), (0.26, 0.26, 0.78), rot=(math.radians(90), math.radians(-50), 0), mat=m["wood"], verts=12)
    add_prim(col, "Chest_LidBase", "cube", (-0.28, 0, 0.56), (0.48, 0.78, 0.08), rot=(0, math.radians(-62), 0), mat=m["wood"], smooth=False)
    # Overflowing mound of gold coins + gems inside & scattered on ground!
    rng = random.Random(12)
    for k in range(28):
        x = rng.uniform(-0.22, 0.26)
        y = rng.uniform(-0.30, 0.30)
        z = rng.uniform(0.36, 0.52)
        add_prim(col, f"Chest_Coin_{k}", "cyl", (x, y, z), (0.07, 0.07, 0.03), rot=(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0), mat=m["gold"], verts=10)
    # Scattered gold coins spilling in front of chest
    for k in range(14):
        ang = rng.uniform(-1.3, 1.3)
        rad = rng.uniform(0.35, 0.62)
        add_prim(col, f"Chest_Spill_{k}", "cyl", (rad * math.cos(ang), rad * math.sin(ang), 0.025), (0.065, 0.065, 0.025), mat=m["gold"], verts=10)
    add_prim(col, "Chest_Ruby", "ico", (0.06, 0.12, 0.52), (0.08, 0.08, 0.08), mat=m["gem_red"], smooth=False)
    add_prim(col, "Chest_Sapph", "ico", (-0.04, -0.14, 0.51), (0.07, 0.07, 0.07), mat=m["gem_blue"], smooth=False)


# 2. GOLDEN CUIRASS ARTIFACT (Hovering ornate golden plate armor!)
def build_golden_armor(col, m):
    root = bpy.data.objects.new("Armor_Root", None)
    root.location = Vector((0, 0, 0.56))
    root.scale = Vector((1.14, 1.14, 1.14))
    col.objects.link(root)

    def part(name, kind, loc, scale, rot=(0, 0, 0), mat=m["armor_gold"], **kw):
        o = add_prim(col, name, kind, (loc[0], loc[1], loc[2] + 0.56), scale, rot, mat, **kw)
        o.parent = root
        o.matrix_parent_inverse = root.matrix_world.inverted()
        return o

    # Sculpted gleaming heroic breastplate & backplate
    part("Arm_Torso", "cone", (0, 0, 0.0), (0.28, 0.36, 0.68), mat=m["armor_gold"], r1=0.72, r2=1.08, verts=22)
    part("Arm_ChestL", "sphere", (0.12, 0.14, 0.14), (0.19, 0.18, 0.18), mat=m["armor_gold"])
    part("Arm_ChestR", "sphere", (0.12, -0.14, 0.14), (0.19, 0.18, 0.18), mat=m["armor_gold"])
    part("Arm_Abdom", "sphere", (0.14, 0, -0.14), (0.16, 0.22, 0.18), mat=m["armor_gold"])
    part("Arm_ShoulderL", "sphere", (0, 0.34, 0.24), (0.20, 0.14, 0.16), mat=m["armor_gold"])
    part("Arm_ShoulderR", "sphere", (0, -0.34, 0.24), (0.20, 0.14, 0.16), mat=m["armor_gold"])
    part("Arm_NeckHole", "cyl", (0, 0, 0.33), (0.16, 0.18, 0.08), mat=m["charred"], verts=18)
    part("Arm_Belt", "cyl", (0, 0, -0.26), (0.24, 0.30, 0.12), mat=m["iron"], verts=20)
    part("Arm_Buckle", "cube", (0.25, 0, -0.26), (0.06, 0.14, 0.14), mat=m["gold"], smooth=False)
    part("Arm_Gem", "ico", (0.28, 0, 0.12), (0.065, 0.065, 0.065), mat=m["gem_red"], smooth=False)
    # Centerline ridge & rivets
    for rz in [-0.12, 0.0, 0.12, 0.24]:
        part(f"Arm_Rivet_{rz}", "sphere", (0.27, 0.0, rz), (0.032, 0.032, 0.032), mat=m["iron"])
    return root


# 3. CAMPFIRE (Crossed logs + crackling animated layered flames!)
def build_campfire(col, m):
    # Crossed charred logs
    for idx in range(6):
        ang = idx * (math.pi / 3.0)
        add_prim(col, f"Fire_Log_{idx}", "cyl", (0.18 * math.cos(ang), 0.18 * math.sin(ang), 0.09),
                 (0.08, 0.08, 0.72), rot=(math.radians(78), 0, ang), mat=m["charred"], verts=10)
    # Stone ring pebbles
    for idx in range(8):
        ang = idx * (2 * math.pi / 8.0) + 0.2
        add_prim(col, f"Fire_Stone_{idx}", "ico", (0.42 * math.cos(ang), 0.42 * math.sin(ang), 0.06),
                 (0.11, 0.09, 0.07), mat=m["iron"], smooth=False)
    # Animated flame tongues
    flames = []
    specs = [
        (0.0, 0.0, 0.36, 0.22, 0.56, m["fire_outer"]),
        (0.10, 0.06, 0.30, 0.15, 0.42, m["fire_outer"]),
        (-0.10, -0.08, 0.28, 0.16, 0.40, m["fire_outer"]),
        (0.02, -0.04, 0.28, 0.14, 0.38, m["fire_inner"]),
        (-0.05, 0.06, 0.25, 0.11, 0.30, m["fire_inner"]),
    ]
    for i, (fx, fy, fz, r, h, fm) in enumerate(specs):
        fl = add_prim(col, f"Fire_Flame_{i}", "cone", (fx, fy, fz), (r, r, h), mat=fm, verts=12, r1=1.0, r2=0.05)
        flames.append((fl, fx, fy, fz, r, h))
    return flames


# 4. WITCH'S CAULDRON (Iron pot over flames with animated bubbling pale arcane brew!)
def build_cauldron(col, m):
    # Logs & fire underneath cauldron
    for idx in range(5):
        ang = idx * (2 * math.pi / 5.0)
        add_prim(col, f"Caul_Log_{idx}", "cyl", (0.18 * math.cos(ang), 0.18 * math.sin(ang), 0.06),
                 (0.065, 0.065, 0.66), rot=(math.radians(82), 0, ang), mat=m["charred"], verts=8)
    cflames = []
    for i in range(4):
        ang = i * (math.pi / 2.0) + 0.4
        fl = add_prim(col, f"Caul_Fire_{i}", "cone", (0.24 * math.cos(ang), 0.24 * math.sin(ang), 0.18),
                      (0.11, 0.11, 0.28), mat=m["fire_outer"] if i % 2 == 0 else m["fire_inner"], verts=10)
        cflames.append((fl, ang))
    # Iron cauldron pot
    add_prim(col, "Caul_Pot", "sphere", (0, 0, 0.44), (0.44, 0.44, 0.36), mat=m["iron"], seg=20, rings=14)
    add_prim(col, "Caul_Rim", "cyl", (0, 0, 0.72), (0.37, 0.37, 0.09), mat=m["iron"], verts=20)
    # Glowing misty brew surface
    add_prim(col, "Caul_Brew", "cyl", (0, 0, 0.73), (0.33, 0.33, 0.05), mat=m["brew"], verts=20)
    # Rising animated bubbles
    bubbles = []
    for k in range(6):
        ang = k * (2 * math.pi / 6.0)
        r = 0.08 + (k % 3) * 0.07
        b = add_prim(col, f"Caul_Bub_{k}", "sphere", (r * math.cos(ang), r * math.sin(ang), 0.78), (0.06, 0.06, 0.06), mat=m["brew"], seg=10, rings=8)
        bubbles.append((b, ang, r))
    return cflames, bubbles


# 5. WOOD PILE (Stacked timber logs matching champions.jpg!)
def build_wood_pile(col, m):
    # Bottom row 4 logs, mid row 3, top row 2, peak 1 (aligned NE-SW!)
    rows = [(4, 0.09), (3, 0.23), (2, 0.37), (1, 0.50)]
    idx = 0
    for count, z in rows:
        for i in range(count):
            offset = (i - (count - 1) * 0.5) * 0.175
            # Logs lie along local Y (NE-SW) so cut ends face SE/NW clearly!
            add_prim(col, f"Log_{idx}", "cyl", (offset, 0, z), (0.088, 0.088, 0.88),
                     rot=(math.radians(90), 0, 0), mat=m["bark"], verts=12)
            # Bright cut end-grain caps on both ends
            add_prim(col, f"LogEndA_{idx}", "cyl", (offset, 0.44, z), (0.076, 0.076, 0.02),
                     rot=(math.radians(90), 0, 0), mat=m["wood_cut"], verts=12)
            add_prim(col, f"LogEndB_{idx}", "cyl", (offset, -0.44, z), (0.076, 0.076, 0.02),
                     rot=(math.radians(90), 0, 0), mat=m["wood_cut"], verts=12)
            idx += 1


# 6. GOLD PILE (Gleaming mound of gold coins & bullion!)
def build_gold_pile(col, m):
    add_prim(col, "Gold_Core", "cone", (0, 0, 0.22), (0.58, 0.52, 0.44), mat=m["gold"], verts=18, r1=1.0, r2=0.25)
    rng = random.Random(202)
    for k in range(36):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.0, 0.58)
        z = max(0.04, (0.58 - rad) * 0.65 + rng.uniform(-0.02, 0.08))
        sz = rng.uniform(0.08, 0.15)
        add_prim(col, f"Gold_Nug_{k}", "ico", (rad * math.cos(ang), rad * math.sin(ang), z),
                 (sz, sz * 0.9, sz * 0.55), rot=(rng.uniform(0, 3), rng.uniform(0, 3), 0), mat=m["gold"], smooth=False)


# 7. SULFUR PILE (Bright lemon-yellow crystalline sulfur heap!)
def build_sulfur_pile(col, m):
    add_prim(col, "Sulf_Core", "cone", (0, 0, 0.26), (0.56, 0.54, 0.52), mat=m["sulfur"], verts=10, r1=1.0, r2=0.14, smooth=False)
    rng = random.Random(303)
    for k in range(24):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.05, 0.52)
        z = max(0.06, (0.55 - rad) * 0.72)
        sz = rng.uniform(0.09, 0.18)
        add_prim(col, f"Sulf_Chunk_{k}", "ico", (rad * math.cos(ang), rad * math.sin(ang), z),
                 (sz, sz * 0.85, sz * 0.75), rot=(rng.uniform(0, 3), rng.uniform(0, 3), 0), mat=m["sulfur"], smooth=False)


# 8. GEMS PILE (Colorful multi-colored sparkling gemstones!)
def build_gems_pile(col, m):
    gem_mats = [m["gem_red"], m["gem_blue"], m["gem_green"], m["gem_violet"], m["gold"]]
    rng = random.Random(404)
    for k in range(28):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.0, 0.44)
        z = max(0.05, (0.45 - rad) * 0.42 + rng.uniform(0.0, 0.06))
        sz = rng.uniform(0.075, 0.13)
        add_prim(col, f"Gem_{k}", "ico", (rad * math.cos(ang), rad * math.sin(ang), z),
                 (sz, sz * 0.85, sz * 0.75), rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                 mat=gem_mats[k % len(gem_mats)], smooth=False)


# 9. CRYSTAL CLUSTER (Jagged glowing violet-pink & sky-blue crystal spires!)
def build_crystal_cluster(col, m):
    spires = [
        # (x, y, h, r, tilt_x, tilt_y, mat)
        ( 0.05,  0.10, 0.92, 0.16, -0.18,  0.12, m["crys_pink"]),
        (-0.18, -0.08, 0.76, 0.14,  0.22, -0.18, m["crys_blue"]),
        ( 0.24, -0.12, 0.68, 0.13, -0.25, -0.22, m["crys_pink"]),
        (-0.32,  0.16, 0.62, 0.12,  0.30,  0.24, m["crys_pink"]),
        ( 0.02, -0.26, 0.54, 0.12,  0.12, -0.32, m["crys_blue"]),
        ( 0.32,  0.18, 0.50, 0.10, -0.34,  0.20, m["crys_blue"]),
        (-0.12,  0.28, 0.58, 0.11,  0.15,  0.34, m["crys_blue"]),
        ( 0.18,  0.00, 0.44, 0.09, -0.10,  0.05, m["crys_pink"]),
    ]
    for i, (x, y, h, r, tx, ty, cm) in enumerate(spires):
        add_prim(col, f"Crys_{i}", "cone", (x, y, h * 0.42), (r, r * 0.82, h),
                 rot=(tx, ty, i * 0.6), mat=cm, verts=6, r1=1.0, r2=0.04, smooth=False)


def render_static(scene, col, out_name, res_x=96, res_y=96, target_z=0.35):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    scene.render.filepath = os.path.join(PICKUP_DIR, out_name)
    bpy.ops.render.render(write_still=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered pickup: {out_name}")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def render_animated(scene, col, out_name, res_x, res_y, target_z, frames, update_fn, fps=7.0):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    sheet = Image.new("RGBA", (res_x * frames, res_y), (0, 0, 0, 0))
    tmp = "/tmp/coh_pk_fr.png"
    for f in range(frames):
        update_fn(f, frames)
        bpy.context.view_layer.update()
        scene.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        sheet.paste(Image.open(tmp).convert("RGBA"), (f * res_x, 0))
    sheet.save(os.path.join(PICKUP_DIR, out_name), optimize=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered animated pickup: {out_name} (x{frames})")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": frames, "fps": fps, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=14.0, z=0.0)
    scene.cycles.samples = 22
    m = make_mats()

    names = ["Chest", "GoldenArmor", "Campfire", "Cauldron", "WoodPile", "GoldPile", "SulfurPile", "GemsPile", "CrystalCluster"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c

    build_chest(cols["Chest"], m)
    armor_root = build_golden_armor(cols["GoldenArmor"], m)
    fire_flames = build_campfire(cols["Campfire"], m)
    caul_flames, caul_bubbles = build_cauldron(cols["Cauldron"], m)
    build_wood_pile(cols["WoodPile"], m)
    build_gold_pile(cols["GoldPile"], m)
    build_sulfur_pile(cols["SulfurPile"], m)
    build_gems_pile(cols["GemsPile"], m)
    build_crystal_cluster(cols["CrystalCluster"], m)

    save_blend("pickups.blend")

    for c in cols.values():
        c.hide_render = True

    meta = {}
    meta["treasure_chest"] = render_static(scene, cols["Chest"], "treasure_chest.png", 96, 96, 0.35)

    def anim_armor(f, n):
        ph = 2 * math.pi * f / n
        armor_root.location = Vector((0, 0, 0.58 + 0.08 * math.sin(ph)))
        armor_root.rotation_euler = Euler((0, 0, math.radians(-42) + 0.12 * math.sin(ph)), 'XYZ')
    meta["golden_armor"] = render_animated(scene, cols["GoldenArmor"], "golden_armor_sheet.png", 96, 112, 0.50, 4, anim_armor, fps=5.0)

    def anim_fire(f, n):
        ph = 2 * math.pi * f / n
        for i, (fl, fx, fy, fz, r, h) in enumerate(fire_flames):
            sc_z = h * (0.85 + 0.25 * math.sin(ph + i * 1.4))
            fl.scale = Vector((r * (0.9 + 0.15 * math.cos(ph + i)), r * (0.9 + 0.15 * math.sin(ph + i)), sc_z))
            fl.location = Vector((fx + 0.03 * math.sin(ph + i), fy + 0.03 * math.cos(ph + i), sc_z * 0.55))
    meta["campfire"] = render_animated(scene, cols["Campfire"], "campfire_sheet.png", 96, 96, 0.35, 4, anim_fire, fps=8.0)

    def anim_caul(f, n):
        ph = 2 * math.pi * f / n
        for i, (fl, ang) in enumerate(caul_flames):
            fl.scale = Vector((0.11, 0.11, 0.22 + 0.10 * math.sin(ph + i * 1.6)))
        for idx, (b, ang, r) in enumerate(caul_bubbles):
            t = ((f / n) + idx * 0.23) % 1.0
            s = 0.025 + 0.055 * math.sin(t * math.pi)
            b.location = Vector((r * math.cos(ang), r * math.sin(ang), 0.74 + t * 0.22))
            b.scale = Vector((s, s, s))
    meta["cauldron"] = render_animated(scene, cols["Cauldron"], "cauldron_sheet.png", 96, 104, 0.42, 4, anim_caul, fps=7.0)

    meta["wood_pile"] = render_static(scene, cols["WoodPile"], "wood_pile.png", 96, 96, 0.30)
    meta["gold_pile"] = render_static(scene, cols["GoldPile"], "gold_pile.png", 96, 96, 0.28)
    meta["sulfur_pile"] = render_static(scene, cols["SulfurPile"], "sulfur_pile.png", 96, 96, 0.30)
    meta["gems_pile"] = render_static(scene, cols["GemsPile"], "gems_pile.png", 96, 88, 0.25)
    meta["crystal_cluster"] = render_static(scene, cols["CrystalCluster"], "crystal_cluster.png", 104, 104, 0.42)

    with open(os.path.join(PICKUP_DIR, "pickups_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)
    print("ALL 3D PICKUPS RENDERED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
