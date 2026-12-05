"""
Faction Castles & New HoMM-style Adventure Objects for Champions of Honor (v0.03).

  castle_fairy      Glimmerwood Sanctum  - living pearl-white tree-keep, moon-gate, petal-domed spires
  castle_succubus   Citadel of Nox       - hellstone ziggurat, horned crown, fanged gate, ember spires
  sawmill           Sawmill              - spinning saw blade (12 frames)            +2 Wood / day
  alchemist_lab     Alchemist's Laboratory - bubbling flasks & smoke (12 frames)     +1 Sulfur / day
  crystal_cavern    Crystal Cavern       - pulsing crystal veins (12 frames)         +1 Crystal / day
  stables           Stables              - paddock & hay barn                         +movement (weekly)
  tree_of_knowledge Tree of Knowledge    - rune-glowing ancient tree (12 frames)      free level-up
  obelisk           Obelisk of Revelation- pulsing runes, spinning crystal (12 frames) +XP
  witch_hut         Witch's Hut          - stilted hut with glowing window            +1 Knowledge
  idol_fortune      Idol of Fortune      - golden idol                                +Luck

Source meshes are archived in assets_src/models/castles_objects.blend.
Usage: python build_castles_objects_v3.py [castles|objects|all]
"""
import os
import sys
import math
import json
import bpy
from mathutils import Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    make_textured_mat, save_blend, SPRITES_DIR,
)
import build_structures as S

STRUCT_DIR = S.STRUCT_DIR
D = math.radians


def glow(name, color, strength):
    return make_textured_mat(name, None, tint=(*color, 1.0), roughness=0.3, emission_color=color,
                             emission_strength=strength, ao_strength=0.0)


def mats():
    m = {}
    T = make_textured_mat
    m["pearl"] = T("V3_Pearl", "pearl_birch.png", tint=(1.0, 0.98, 0.96, 1.0), roughness=0.6, scale=(1.2, 1.2, 1.2), bump_strength=0.3, ao_strength=0.5)
    m["pearl_dk"] = T("V3_PearlShade", "pearl_birch.png", tint=(0.84, 0.78, 0.82, 1.0), roughness=0.62, scale=(1.5, 1.5, 1.5), bump_strength=0.3, ao_strength=0.55)
    m["petal"] = T("V3_PetalRoof", "petal_silk.png", tint=(1.0, 0.92, 1.0, 1.0), roughness=0.5, scale=(1.6, 1.6, 1.6), bump_strength=0.2, ao_strength=0.4, rim_boost=0.15)
    m["petal2"] = T("V3_PetalLilac", "petal_silk.png", tint=(0.76, 0.66, 1.15, 1.0), roughness=0.5, scale=(1.8, 1.8, 1.8), bump_strength=0.2, ao_strength=0.4)
    m["lawn"] = T("V3_Lawn", "grass_meadow.png", tint=(0.85, 1.1, 0.75, 1.0), roughness=0.85, scale=(1.4, 1.4, 1.4), bump_strength=0.2, ao_strength=0.3)
    m["canopy"] = T("V3_Canopy", "foliage_oak.png", tint=(0.72, 1.12, 0.7, 1.0), roughness=0.55, scale=(1.8, 1.8, 1.8), bump_strength=0.2, ao_strength=0.5)
    m["canopy2"] = T("V3_CanopyMint", "foliage_oak.png", tint=(0.55, 1.15, 0.95, 1.0), roughness=0.55, scale=(1.8, 1.8, 1.8), bump_strength=0.2, ao_strength=0.5)
    m["blossom"] = T("V3_Blossom", "petal_silk.png", tint=(1.1, 0.85, 1.0, 1.0), roughness=0.5, scale=(3, 3, 3), ao_strength=0.3)
    m["gold"] = T("V3_Gold", "gold_metal.png", tint=(1.0, 0.86, 0.58, 1.0), roughness=0.24, metallic=0.9, specular=0.7, scale=(2.0, 2.0, 2.0), bump_strength=0.12, ao_strength=0.3)
    m["hell"] = T("V3_Hellstone", "hellstone.png", tint=(1.2, 1.1, 1.2, 1.0), roughness=0.5, scale=(1.1, 1.1, 1.1), bump_strength=0.3, ao_strength=0.5)
    m["hell_dk"] = T("V3_HellstoneDark", "hellstone.png", tint=(0.75, 0.7, 0.85, 1.0), roughness=0.5, scale=(1.5, 1.5, 1.5), bump_strength=0.3, ao_strength=0.55)
    m["steel"] = T("V3_Hellsteel", "dark_iron_armor.png", tint=(0.7, 0.6, 0.85, 1.0), roughness=0.28, metallic=0.9, specular=0.7, scale=(2.2, 2.2, 2.2), bump_strength=0.2, ao_strength=0.5)
    m["silk"] = T("V3_CrimsonBanner", "crimson_cloak.png", tint=(1.0, 0.45, 0.6, 1.0), roughness=0.5, scale=(1.6, 1.6, 1.6), bump_strength=0.1, ao_strength=0.3)
    m["horn"] = T("V3_Horn", "hellstone.png", tint=(1.7, 1.4, 1.5, 1.0), roughness=0.3, specular=0.7, scale=(1.2, 1.2, 1.2), ao_strength=0.4, clearcoat=0.3)
    m["rock"] = T("V3_Rock", "mountain_rock.png", tint=(0.95, 0.88, 0.9, 1.0), roughness=0.85, scale=(1.0, 1.0, 1.0), bump_strength=0.4, ao_strength=0.55)
    m["stone"] = T("V3_Stone", "castle_stone.png", tint=(0.95, 0.9, 0.85, 1.0), roughness=0.8, scale=(1.2, 1.2, 1.2), bump_strength=0.35, ao_strength=0.5)
    m["rune"] = T("V3_RuneStone", "rune_stone.png", tint=(1.0, 1.0, 1.0, 1.0), roughness=0.75, scale=(1.0, 1.0, 1.0), bump_strength=0.3, ao_strength=0.5)
    m["wood"] = T("V3_Wood", "wood_planks.png", tint=(0.95, 0.85, 0.75, 1.0), roughness=0.78, scale=(1.5, 1.5, 1.5), bump_strength=0.3, ao_strength=0.5)
    m["wood_dk"] = T("V3_WoodDark", "wood_planks.png", tint=(0.62, 0.5, 0.42, 1.0), roughness=0.8, scale=(1.6, 1.6, 1.6), bump_strength=0.3, ao_strength=0.55)
    m["bark"] = T("V3_Bark", "tree_bark.png", tint=(1.0, 0.9, 0.85, 1.0), roughness=0.9, scale=(1.4, 1.4, 1.4), bump_strength=0.45, ao_strength=0.55)
    m["thatch"] = T("V3_Thatch", "thatch_roof.png", tint=(1.0, 0.92, 0.8, 1.0), roughness=0.85, scale=(1.5, 1.5, 1.5), bump_strength=0.35, ao_strength=0.45)
    m["slate"] = T("V3_Slate", "roof_slate_tiles.png", tint=(0.9, 0.95, 1.05, 1.0), roughness=0.65, scale=(1.5, 1.5, 1.5), bump_strength=0.3, ao_strength=0.45)
    m["iron"] = T("V3_Iron", "dark_iron_armor.png", tint=(0.55, 0.55, 0.62, 1.0), roughness=0.4, metallic=0.85, scale=(2.4, 2.4, 2.4), bump_strength=0.2, ao_strength=0.45)
    m["copper"] = T("V3_Copper", "bronze_filigree.png", tint=(1.1, 0.7, 0.45, 1.0), roughness=0.3, metallic=0.9, specular=0.7, scale=(2.0, 2.0, 2.0), ao_strength=0.3)
    m["hay"] = T("V3_Hay", "thatch_roof.png", tint=(1.25, 1.1, 0.6, 1.0), roughness=0.9, scale=(2.5, 2.5, 2.5), bump_strength=0.4, ao_strength=0.4)
    m["sulfur"] = T("V3_Sulfur", None, tint=(0.95, 0.85, 0.12, 1.0), roughness=0.45, ao_strength=0.4, emission_color=(0.9, 0.7, 0.05), emission_strength=0.35)
    m["water"] = T("V3_Water", "water_azure.png", tint=(0.8, 1.0, 1.2, 1.0), roughness=0.1, scale=(1.5, 1.5, 1.5), ao_strength=0.0)
    m["white"] = T("V3_Smoke", None, tint=(0.85, 0.85, 0.9, 1.0), roughness=1.0, ao_strength=0.0)
    m["black"] = T("V3_Void", None, tint=(0.01, 0.005, 0.01, 1.0), roughness=1.0, ao_strength=0.0)
    m["mush"] = T("V3_MushRed", None, tint=(0.85, 0.12, 0.14, 1.0), roughness=0.4, ao_strength=0.4)
    m["spot"] = T("V3_MushSpot", None, tint=(1.0, 0.95, 0.85, 1.0), roughness=0.5, ao_strength=0.2)
    m["bone"] = T("V3_Bone", None, tint=(0.92, 0.88, 0.78, 1.0), roughness=0.6, ao_strength=0.4)
    m["fur"] = T("V3_OwlFeather", "wolf_fur_pelt.png", tint=(1.1, 0.9, 0.7, 1.0), roughness=0.9, scale=(3, 3, 3), ao_strength=0.4)
    m["blue"] = T("V3_BlueFlag", "royal_blue_cloth.png", tint=(1, 1, 1, 1), roughness=0.6, ao_strength=0.3)
    # glowing materials
    m["win"] = glow("V3_WinWarm", (1.0, 0.72, 0.28), 2.4)
    m["g_cyan"] = glow("V3_GlowCyan", (0.25, 0.95, 0.95), 2.2)
    m["g_pink"] = glow("V3_GlowPink", (1.0, 0.35, 0.85), 2.2)
    m["g_vio"] = glow("V3_GlowViolet", (0.6, 0.35, 1.0), 2.2)
    m["g_green"] = glow("V3_GlowGreen", (0.4, 1.0, 0.35), 2.0)
    m["g_gold"] = glow("V3_GlowGold", (1.0, 0.8, 0.25), 2.4)
    m["g_ember"] = glow("V3_GlowEmber", (1.0, 0.28, 0.04), 3.0)
    m["g_ruby"] = glow("V3_GlowRuby", (1.0, 0.05, 0.18), 2.2)
    m["g_rune"] = glow("V3_GlowRune", (0.35, 0.95, 1.0), 2.6)
    m["g_yel"] = glow("V3_GlowSulfurLiquid", (0.9, 1.0, 0.15), 2.2)
    return m


def setglow(mat, value):
    b = mat.node_tree.nodes.get("Principled BSDF")
    if b is not None and "Emission Strength" in b.inputs:
        b.inputs["Emission Strength"].default_value = value


def mkP(col):
    def P(kind, name, loc, scale, mat, rot=(0, 0, 0), **kw):
        return S.add_prim(kind, name, loc, scale, col, mat, rot=rot, **kw)
    return P


def empty(name, col, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    S.link_to(e, col, parent)
    e.location = loc
    return e


def horn_chain(P, name, mat, start, dirx, steps=9, r0=0.13, length=1.0, curl=1.0, z_up=1.0):
    """Curved horn built from a chain of shrinking spheres along an arc."""
    for i in range(steps):
        t = i / (steps - 1.0)
        ang = t * D(150) * curl
        x = start[0] + dirx * (math.sin(ang) * length * 0.55 + t * 0.15)
        y = start[1]
        z = start[2] + (1 - math.cos(ang)) * length * 0.55 * z_up + t * length * 0.35
        r = r0 * (1.0 - 0.92 * t) + 0.012
        P('sphere', f"{name}_{i}", (x, y, z), (r, r, r), mat, seg=12, rings=8)


# ============================================================================
# CASTLES
# ============================================================================
def build_castle_fairy(col, m):
    P = mkP(col)
    P('cube', "Fy_Yard", (0, 0, 0.05), (2.25, 2.25, 0.06), m["lawn"], smooth=False)
    P('cube', "Fy_Path", (1.5, 0, 0.10), (0.9, 0.34, 0.012), m["pearl"], smooth=False)
    wl, wh, wt = 2.02, 0.62, 0.20
    specs = [("W_NW", (-wl, 0, wh / 2), (wt, wl, wh / 2)), ("W_NE", (0, wl, wh / 2), (wl, wt, wh / 2)),
             ("W_SW", (0, -wl, wh / 2), (wl, wt, wh / 2)),
             ("W_SE_L", (wl, -1.30, wh / 2), (wt, 0.70, wh / 2)), ("W_SE_R", (wl, 1.30, wh / 2), (wt, 0.70, wh / 2))]
    for n, loc, sc in specs:
        P('cube', "Fy_" + n, loc, sc, m["pearl"], bevel=0.04)
        P('cube', "Fy_" + n + "_Cap", (loc[0], loc[1], wh + 0.03), (sc[0] + 0.03, sc[1] + 0.03, 0.035), m["gold"], smooth=False)
    # petal-shaped merlons
    for i in range(-4, 5):
        pos = i * 0.42
        P('cone', f"Fy_MerNW{i}", (-wl, pos, wh + 0.15), (0.07, 0.07, 0.12), m["petal"], r1=1.0, r2=0.0, depth=2.0, verts=8)
        P('cone', f"Fy_MerNE{i}", (pos, wl, wh + 0.15), (0.07, 0.07, 0.12), m["petal"], r1=1.0, r2=0.0, depth=2.0, verts=8)
        P('cone', f"Fy_MerSW{i}", (pos, -wl, wh + 0.15), (0.07, 0.07, 0.12), m["petal2"], r1=1.0, r2=0.0, depth=2.0, verts=8)
        if abs(pos) > 0.7:
            P('cone', f"Fy_MerSE{i}", (wl, pos, wh + 0.15), (0.07, 0.07, 0.12), m["petal2"], r1=1.0, r2=0.0, depth=2.0, verts=8)
    # moon-gate with glowing veil
    P('torus', "Fy_MoonGate", (wl + 0.06, 0, 0.70), (0.62, 0.62, 0.62), m["pearl"], rot=(0, D(90), 0), maj=1.0, min=0.15, mseg=36, nseg=12)
    P('torus', "Fy_MoonGateGold", (wl + 0.16, 0, 0.70), (0.52, 0.52, 0.52), m["gold"], rot=(0, D(90), 0), maj=1.0, min=0.045, mseg=36, nseg=10)
    P('cyl', "Fy_GateVeil", (wl + 0.04, 0, 0.70), (0.50, 0.50, 0.012), m["g_cyan"], rot=(0, D(90), 0), verts=32)
    for sy in (-0.82, 0.82):
        P('cyl', f"Fy_GatePillar{sy}", (wl + 0.06, sy, 0.45), (0.10, 0.10, 0.45), m["pearl"], verts=14)
        P('ico', f"Fy_GateLamp{sy}", (wl + 0.06, sy, 0.98), (0.08, 0.08, 0.10), m["g_gold"], sub=2)
    # four petal-domed spires
    for i, (tx, ty) in enumerate([(-2.06, 2.06), (2.06, 2.06), (-2.06, -2.06), (2.06, -2.06)]):
        th = 1.62 if i == 0 else 1.28
        P('cone', f"Fy_TBase{i}", (tx, ty, 0.14), (0.46, 0.46, 0.14), m["pearl_dk"], r1=1.0, r2=0.8, depth=2.0, verts=18)
        P('cone', f"Fy_TBody{i}", (tx, ty, th / 2 + 0.08), (0.37, 0.37, th / 2), m["pearl"], r1=1.0, r2=0.68, depth=2.0, verts=18)
        P('torus', f"Fy_TBal{i}", (tx, ty, th * 0.80), (0.40, 0.40, 0.5), m["gold"], maj=1.0, min=0.06, mseg=24, nseg=8)
        P('sphere', f"Fy_TBulb{i}", (tx, ty, th + 0.20), (0.38, 0.38, 0.30), m["petal"] if i % 2 == 0 else m["petal2"], seg=20, rings=12)
        P('cone', f"Fy_TDome{i}", (tx, ty, th + 0.58), (0.30, 0.30, 0.34), m["petal"] if i % 2 == 0 else m["petal2"], r1=1.0, r2=0.0, depth=2.0, verts=18)
        P('cyl', f"Fy_TSpire{i}", (tx, ty, th + 1.0), (0.02, 0.02, 0.22), m["gold"], verts=8)
        P('ico', f"Fy_TCrystal{i}", (tx, ty, th + 1.30), (0.07, 0.07, 0.12), m["g_pink"] if i % 2 else m["g_cyan"], sub=2)
        for k in (-1, 1):  # glowing arched windows facing camera
            P('sphere', f"Fy_TWin{i}_{k}", (tx + 0.26 + 0.0 * k, ty - 0.26 + 0.0, th * 0.52), (0.045, 0.045, 0.12), m["win"])
            break
        if i == 0:
            P('cyl', "Fy_FlagPole", (tx, ty, th + 1.45), (0.015, 0.015, 0.3), m["gold"], verts=8)
            P('cube', "Fy_Banner", (tx + 0.25, ty, th + 1.62), (0.26, 0.012, 0.15), m["petal"], subsurf=1)
    # Great Hollow Tree-Keep
    P('cone', "Fy_Trunk", (0, 0, 1.15), (0.80, 0.80, 1.15), m["pearl"], r1=1.0, r2=0.58, depth=2.0, verts=24)
    for k in range(7):
        a = k / 7.0 * math.tau + 0.3
        P('cone', f"Fy_Root{k}", (math.cos(a) * 0.82, math.sin(a) * 0.82, 0.12), (0.30, 0.16, 0.34), m["pearl_dk"],
          rot=(0, D(70), a), r1=1.0, r2=0.1, depth=2.0, verts=8)
    P('torus', "Fy_KeepBal", (0, 0, 1.35), (0.74, 0.74, 0.5), m["gold"], maj=1.0, min=0.06, mseg=30, nseg=8)
    P('torus', "Fy_KeepBal2", (0, 0, 2.0), (0.62, 0.62, 0.5), m["gold"], maj=1.0, min=0.05, mseg=30, nseg=8)
    # glowing door, windows on the camera-facing sides
    P('sphere', "Fy_KeepDoor", (0.76, 0, 0.42), (0.07, 0.20, 0.34), m["win"])
    for z, ang in [(0.95, -30), (1.65, -35), (1.65, 30), (0.95, 40), (1.1, -75), (1.8, 70)]:
        a = D(ang)
        P('sphere', f"Fy_KeepWin{z}{ang}", (math.cos(a) * (0.70 - z * 0.1), math.sin(a) * (0.70 - z * 0.1), z), (0.05, 0.05, 0.13), m["win"])
    # canopy of blossoming leaf clouds
    blobs = [(0, 0, 2.95, 1.0), (0.7, 0.2, 2.65, 0.78), (-0.6, 0.5, 2.7, 0.8), (0.4, -0.75, 2.6, 0.75), (-0.5, -0.6, 2.62, 0.72),
             (0.1, 0.8, 2.55, 0.7), (-0.95, 0.0, 2.45, 0.6), (0.95, -0.35, 2.35, 0.55), (0.0, 0.0, 3.5, 0.62), (0.6, 0.55, 3.2, 0.55),
             (-0.55, -0.1, 3.25, 0.58)]
    for i, (x, y, z, r) in enumerate(blobs):
        P('sphere', f"Fy_Leaf{i}", (x, y, z), (r, r, r * 0.78), m["canopy"] if i % 3 else m["canopy2"], seg=22, rings=14)
    import random
    rnd = random.Random(7)
    for i in range(34):
        x, y, z, r = rnd.choice(blobs)
        a, b = rnd.uniform(0, math.tau), rnd.uniform(0.1, 1.2)
        P('sphere', f"Fy_Bloom{i}", (x + math.cos(a) * r * math.sin(b), y + math.sin(a) * r * math.sin(b), z + math.cos(b) * r * 0.78),
          (0.075, 0.075, 0.045), m["blossom"] if i % 2 else m["petal2"])
    # hanging lantern-crystals
    for i, (x, y, z) in enumerate([(0.95, -0.55, 2.0), (0.55, -0.95, 1.8), (-0.9, -0.6, 2.2), (0.9, 0.55, 2.1)]):
        P('cyl', f"Fy_LampStr{i}", (x, y, z + 0.18), (0.006, 0.006, 0.18), m["gold"], verts=6)
        P('ico', f"Fy_Lamp{i}", (x, y, z), (0.07, 0.07, 0.10), m["g_gold"] if i % 2 else m["g_pink"], sub=2)
    # floating guardian crystals
    for i, (x, y, z, mm) in enumerate([(1.45, -0.9, 1.0, "g_cyan"), (1.3, 1.0, 1.35, "g_pink"), (-1.2, -1.3, 1.5, "g_vio")]):
        P('ico', f"Fy_Float{i}", (x, y, z), (0.08, 0.08, 0.16), m[mm], sub=1)
    # blossom bushes in the yard
    for i, (x, y) in enumerate([(1.3, -1.45), (-1.4, 1.2), (0.6, 1.4), (-0.8, -1.3), (1.6, 1.3)]):
        P('sphere', f"Fy_Bush{i}", (x, y, 0.22), (0.26, 0.26, 0.2), m["canopy2"] if i % 2 else m["canopy"])
        P('sphere', f"Fy_BushFl{i}", (x + 0.06, y - 0.08, 0.36), (0.09, 0.09, 0.06), m["blossom"])


def build_castle_succubus(col, m):
    P = mkP(col)
    P('cube', "Su_Yard", (0, 0, 0.05), (2.25, 2.25, 0.06), m["hell"], smooth=False)
    P('cube', "Su_Path", (1.5, 0, 0.10), (0.9, 0.30, 0.012), m["g_ember"], smooth=False)
    wl, wh, wt = 2.02, 0.80, 0.22
    specs = [("W_NW", (-wl, 0, wh / 2), (wt, wl, wh / 2)), ("W_NE", (0, wl, wh / 2), (wl, wt, wh / 2)),
             ("W_SW", (0, -wl, wh / 2), (wl, wt, wh / 2)),
             ("W_SE_L", (wl, -1.30, wh / 2), (wt, 0.70, wh / 2)), ("W_SE_R", (wl, 1.30, wh / 2), (wt, 0.70, wh / 2))]
    for n, loc, sc in specs:
        P('cube', "Su_" + n, loc, sc, m["hell"], bevel=0.03, smooth=False)
        P('cube', "Su_" + n + "_Base", (loc[0], loc[1], 0.1), (sc[0] + 0.05, sc[1] + 0.05, 0.1), m["hell_dk"], smooth=False)
        P('cube', "Su_" + n + "_Lava", (loc[0] + (0.0 if sc[0] > sc[1] else 0.0), loc[1], 0.22), (sc[0] + 0.065 if sc[0] < sc[1] else sc[0], sc[1] + 0.065 if sc[1] < sc[0] else sc[1], 0.018),
          m["g_ember"], smooth=False)
        P('cube', "Su_" + n + "_Cap", (loc[0], loc[1], wh + 0.03), (sc[0] + 0.03, sc[1] + 0.03, 0.035), m["steel"], smooth=False)
    # spiked battlements
    for i in range(-4, 5):
        pos = i * 0.42
        for nm, loc in (("NW", (-wl, pos, wh + 0.2)), ("NE", (pos, wl, wh + 0.2)), ("SW", (pos, -wl, wh + 0.2))):
            P('cone', f"Su_Spk{nm}{i}", loc, (0.055, 0.055, 0.17), m["steel"], r1=1.0, r2=0.0, depth=2.0, verts=6)
        if abs(pos) > 0.7:
            P('cone', f"Su_SpkSE{i}", (wl, pos, wh + 0.2), (0.055, 0.055, 0.17), m["steel"], r1=1.0, r2=0.0, depth=2.0, verts=6)
    # fanged demon-maw gate
    P('cube', "Su_GateVoid", (wl + 0.02, 0, 0.42), (0.10, 0.50, 0.40), m["black"], smooth=False)
    P('cube', "Su_GateFire", (wl + 0.10, 0, 0.18), (0.02, 0.44, 0.10), m["g_ember"], smooth=False)
    P('cube', "Su_GateLintel", (wl + 0.1, 0, 0.92), (0.2, 0.70, 0.13), m["steel"], bevel=0.03, smooth=False)
    for sy in (-0.62, 0.62):
        P('cube', f"Su_GateJamb{sy}", (wl + 0.1, sy, 0.46), (0.18, 0.12, 0.46), m["steel"], bevel=0.03, smooth=False)
    for k in range(6):
        y = -0.38 + k * 0.152
        P('cone', f"Su_FangU{k}", (wl + 0.2, y, 0.78 - (0.0 if k % 2 else 0.05)), (0.045, 0.045, 0.12), m["bone"], rot=(D(180), 0, 0), r1=1.0, r2=0.0, depth=2.0, verts=8)
        P('cone', f"Su_FangD{k}", (wl + 0.2, y + 0.07, 0.10), (0.04, 0.04, 0.10), m["bone"], r1=1.0, r2=0.0, depth=2.0, verts=8)
    P('ico', "Su_GateEye", (wl + 0.30, 0, 0.98), (0.07, 0.10, 0.07), m["g_ruby"], sub=2)
    for sy in (-0.95, 0.95):  # braziers
        P('cyl', f"Su_BrStem{sy}", (wl + 0.35, sy, 0.22), (0.05, 0.05, 0.22), m["iron"], verts=10)
        P('cone', f"Su_BrBowl{sy}", (wl + 0.35, sy, 0.50), (0.14, 0.14, 0.08), m["steel"], r1=1.0, r2=0.6, depth=2.0, verts=12)
        P('cone', f"Su_BrFlame{sy}", (wl + 0.35, sy, 0.68), (0.09, 0.09, 0.18), m["g_ember"], r1=1.0, r2=0.0, depth=2.0, verts=8)
    # ember spires
    for i, (tx, ty) in enumerate([(-2.06, 2.06), (2.06, 2.06), (-2.06, -2.06), (2.06, -2.06)]):
        th = 2.05 if i == 0 else 1.55
        P('cone', f"Su_TBase{i}", (tx, ty, 0.2), (0.46, 0.46, 0.2), m["hell_dk"], r1=1.0, r2=0.8, depth=2.0, verts=12)
        P('cone', f"Su_TBody{i}", (tx, ty, th / 2 + 0.1), (0.34, 0.34, th / 2), m["hell"], r1=1.0, r2=0.60, depth=2.0, verts=12)
        P('torus', f"Su_TBand{i}", (tx, ty, th * 0.55), (0.34, 0.34, 0.5), m["gold"], maj=1.0, min=0.045, mseg=24, nseg=8)
        P('cone', f"Su_TCrown{i}", (tx, ty, th + 0.14), (0.40, 0.40, 0.10), m["steel"], r1=0.65, r2=1.0, depth=2.0, verts=12)
        for k in range(8):
            a = k / 8.0 * math.tau
            P('cone', f"Su_TSpike{i}_{k}", (tx + math.cos(a) * 0.38, ty + math.sin(a) * 0.38, th + 0.38), (0.045, 0.045, 0.24), m["steel"],
              rot=(math.sin(a) * D(-18), math.cos(a) * D(18), 0), r1=1.0, r2=0.0, depth=2.0, verts=6)
        P('cone', f"Su_TFlame{i}", (tx, ty, th + 0.34), (0.16, 0.16, 0.28), m["g_ember"], r1=1.0, r2=0.0, depth=2.0, verts=10)
        P('sphere', f"Su_TSlit{i}", (tx + 0.24, ty - 0.24, th * 0.40), (0.035, 0.035, 0.13), m["g_ember"])
        P('sphere', f"Su_TSlit2{i}", (tx + 0.21, ty - 0.21, th * 0.72), (0.03, 0.03, 0.10), m["g_ruby"])
        if i == 0:
            P('cyl', "Su_Pole", (tx, ty, th + 0.95), (0.016, 0.016, 0.45), m["gold"], verts=8)
            P('cube', "Su_Pennant", (tx + 0.30, ty, th + 1.2), (0.32, 0.012, 0.14), m["silk"], subsurf=1)
    # tiered ziggurat keep
    tiers = [(1.15, 0.55, 0.6), (0.92, 0.5, 1.48), (0.68, 0.5, 2.36)]
    for i, (hs, hh, zc) in enumerate(tiers):
        P('cube', f"Su_Tier{i}", (0, 0, zc), (hs, hs, hh), m["hell"], bevel=0.05, smooth=False)
        P('cube', f"Su_TierCap{i}", (0, 0, zc + hh + 0.025), (hs + 0.07, hs + 0.07, 0.03), m["steel"], smooth=False)
        for sgn in (-1, 1):  # slanted buttresses on camera-facing sides
            P('cube', f"Su_ButX{i}{sgn}", (hs + 0.03, sgn * hs * 0.62, zc - 0.05), (0.07, 0.08, hh * 0.9), m["steel"], rot=(0, D(-8), 0), bevel=0.02, smooth=False)
            P('cube', f"Su_ButY{i}{sgn}", (sgn * hs * 0.62, -hs - 0.03, zc - 0.05), (0.08, 0.07, hh * 0.9), m["steel"], rot=(D(8), 0, 0), bevel=0.02, smooth=False)
        for k in (-0.55, 0.0, 0.55):  # glowing gothic lancets
            P('sphere', f"Su_LancX{i}{k}", (hs + 0.015, k * hs * 0.85, zc + 0.02), (0.03, 0.065, 0.22), m["g_ember"] if k else m["g_ruby"])
            P('sphere', f"Su_LancY{i}{k}", (k * hs * 0.85, -hs - 0.015, zc + 0.02), (0.065, 0.03, 0.22), m["g_ember"] if k else m["g_ruby"])
    # great red rose window
    P('torus', "Su_RoseRing", (0.70, 0, 2.38), (0.30, 0.30, 0.30), m["gold"], rot=(0, D(90), 0), maj=1.0, min=0.045, mseg=30, nseg=8)
    P('cyl', "Su_RoseGlow", (0.69, 0, 2.38), (0.27, 0.27, 0.012), m["g_ruby"], rot=(0, D(90), 0), verts=24)
    # central spire, horned crown & heart-crystal
    P('cone', "Su_KeepSpire", (0, 0, 3.55), (0.34, 0.34, 0.75), m["steel"], r1=1.0, r2=0.0, depth=2.0, verts=8)
    horn_chain(P, "Su_HornL", m["horn"], (0, -0.35, 3.0), -1, steps=9, r0=0.15, length=1.1)
    horn_chain(P, "Su_HornR", m["horn"], (0, 0.35, 3.0), 1, steps=9, r0=0.15, length=1.1)
    # horns sweep sideways in screen space: place left/right along +-Y with outward X shift
    P('ico', "Su_Heart", (0, 0, 4.45), (0.14, 0.14, 0.26), m["g_ruby"], sub=2)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        P('cone', f"Su_HeartSpk{k}", (math.cos(a) * 0.22, math.sin(a) * 0.22, 4.28), (0.03, 0.03, 0.16), m["gold"],
          rot=(math.sin(a) * D(-30), math.cos(a) * D(30), 0), r1=1.0, r2=0.0, depth=2.0, verts=6)
    # lava braziers / pennants in yard
    for i, (x, y) in enumerate([(1.35, -1.4), (-1.4, 1.3), (0.5, -1.45)]):
        P('cone', f"Su_YardSpike{i}", (x, y, 0.3), (0.12, 0.12, 0.3), m["horn"], r1=1.0, r2=0.0, depth=2.0, verts=6)
        P('ico', f"Su_YardEmber{i}", (x, y, 0.62), (0.07, 0.07, 0.07), m["g_ember"], sub=1)


# ============================================================================
# ADVENTURE OBJECTS
# ============================================================================
def build_sawmill(col, m):
    P = mkP(col)
    P('cube', "Sw_Deck", (0, 0, 0.05), (1.0, 0.95, 0.05), m["wood_dk"], smooth=False, bevel=0.02)
    for sx in (-0.88, 0.88):
        for sy in (-0.7, 0.7):
            P('cyl', f"Sw_Post{sx}{sy}", (sx, sy, 0.45), (0.06, 0.06, 0.4), m["wood"], verts=10)
    S.add_pitched_roof("Sw_Roof", (0, 0, 0.84), 1.08, 0.92, 0.46, col, m["thatch"])
    P('cube', "Sw_Ridge", (0, 0, 1.31), (1.1, 0.04, 0.04), m["wood_dk"], smooth=False)
    P('cube', "Sw_BackWall", (-0.86, 0, 0.45), (0.04, 0.68, 0.38), m["wood"], smooth=False, bevel=0.01)
    P('cube', "Sw_Bench", (0.05, -0.15, 0.30), (0.78, 0.2, 0.12), m["wood_dk"], smooth=False, bevel=0.02)
    P('cyl', "Sw_Log", (-0.1, -0.15, 0.52), (0.15, 0.15, 0.60), m["bark"], rot=(0, D(90), 0), verts=14)
    P('cyl', "Sw_LogCut", (0.5, -0.15, 0.52), (0.15, 0.15, 0.02), m["wood"], rot=(0, D(90), 0), verts=14)
    tilt = empty("Sw_BladeTilt", col, None, (0.40, -0.52, 0.66))
    tilt.rotation_euler = Euler((D(90), 0, 0))
    spin = empty("Sw_BladeSpin", col, tilt)
    P('cyl', "Sw_Blade", (0, 0, 0), (0.40, 0.40, 0.012), m["steel"], parent=spin, verts=32)
    P('cyl', "Sw_Hub", (0, 0, 0), (0.07, 0.07, 0.03), m["gold"], parent=spin, verts=12)
    for k in range(8):
        a = k / 8.0 * math.tau
        P('cone', f"Sw_Tooth{k}", (math.cos(a) * 0.42, math.sin(a) * 0.42, 0), (0.07, 0.07, 0.06), m["iron"], parent=spin,
          rot=(0, D(90), a + D(90)), r1=1.0, r2=0.0, depth=2.0, verts=3)
    # log & plank piles
    for r in range(3):
        for k in range(3 - r):
            P('cyl', f"Sw_Pile{r}{k}", (0.55 + (k + r * 0.5) * 0.30, 0.78, 0.18 + r * 0.26), (0.13, 0.13, 0.55), m["bark"], rot=(D(90), 0, 0), verts=12)
    for k in range(5):
        P('cube', f"Sw_Plank{k}", (-0.45, 0.72, 0.12 + k * 0.05), (0.42, 0.11, 0.022), m["wood"], rot=(0, 0, D(k * 3 - 6)), smooth=False)
    for k in range(6):
        P('sphere', f"Sw_Dust{k}", (0.1 + k * 0.12, -0.52, 0.12), (0.10, 0.07, 0.03), m["hay"])
    return {"spin": spin}


def build_alchemist(col, m):
    P = mkP(col)
    P('cube', "Al_Plinth", (0, 0, 0.05), (1.0, 1.0, 0.05), m["stone"], smooth=False, bevel=0.02)
    P('cyl', "Al_Tower", (-0.35, 0.25, 0.80), (0.52, 0.52, 0.75), m["stone"], verts=18)
    P('torus', "Al_TowerBand", (-0.35, 0.25, 1.35), (0.54, 0.54, 0.4), m["copper"], maj=1.0, min=0.05, mseg=24, nseg=8)
    P('cone', "Al_Roof", (-0.35, 0.25, 1.78), (0.66, 0.66, 0.46), m["slate"], r1=1.0, r2=0.0, depth=2.0, verts=18)
    P('ico', "Al_RoofOrb", (-0.35, 0.25, 2.30), (0.07, 0.07, 0.07), m["g_green"], sub=2)
    P('sphere', "Al_Win", (-0.02, -0.12, 0.95), (0.06, 0.06, 0.16), m["g_yel"])
    P('sphere', "Al_Win2", (-0.50, -0.20, 1.1), (0.05, 0.05, 0.13), m["g_green"])
    # annex & chimney
    P('cube', "Al_Annex", (0.30, 0.45, 0.38), (0.55, 0.45, 0.33), m["wood"], smooth=False, bevel=0.02)
    S.add_pitched_roof("Al_AnnexRoof", (0.30, 0.45, 0.70), 0.62, 0.52, 0.30, col, m["thatch"], rot_z=D(90))
    P('cyl', "Al_Chimney", (0.55, 0.62, 1.05), (0.09, 0.09, 0.35), m["stone"], verts=10)
    # copper pipes
    P('cyl', "Al_Pipe1", (0.18, -0.05, 0.9), (0.032, 0.032, 0.46), m["copper"], rot=(0, D(14), 0), verts=8)
    P('cyl', "Al_Pipe2", (0.10, 0.1, 1.15), (0.032, 0.032, 0.5), m["copper"], rot=(D(90), 0, 0), verts=8)
    # worktable with flasks
    P('cube', "Al_Table", (0.55, -0.55, 0.32), (0.34, 0.5, 0.045), m["wood_dk"], smooth=False)
    for sx in (0.28, 0.82):
        for sy in (-0.95, -0.15):
            P('cyl', f"Al_TLeg{sx}{sy}", (sx, sy, 0.17), (0.03, 0.03, 0.17), m["wood_dk"], verts=8)
    flasks = []
    for i, (y, gm) in enumerate([(-0.85, "g_green"), (-0.55, "g_yel"), (-0.25, "g_vio")]):
        P('cyl', f"Al_FlNeck{i}", (0.55, y, 0.56), (0.03, 0.03, 0.10), m["white"], verts=8)
        fl = P('sphere', f"Al_Flask{i}", (0.55, y, 0.43), (0.11, 0.11, 0.11), m[gm])
        flasks.append(gm)
    P('torus', "Al_Alembic", (0.55, -0.55, 0.60), (0.12, 0.12, 0.1), m["copper"], maj=1.0, min=0.02, mseg=16, nseg=6)
    # sulfur crystal piles
    import random
    rnd = random.Random(3)
    for i in range(9):
        x, y = rnd.uniform(0.45, 1.0), rnd.uniform(0.35, 0.95)
        P('cone', f"Al_Sulfur{i}", (x, y, 0.12), (0.06, 0.06, rnd.uniform(0.09, 0.2)), m["sulfur"], rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), 0), r1=1.0, r2=0.0, depth=2.0, verts=5)
    puffs = []
    for i in range(4):
        p = P('sphere', f"Al_Smoke{i}", (0.55, 0.62, 1.5), (0.1, 0.1, 0.1), m["white"], seg=12, rings=8)
        puffs.append(p)
    return {"puffs": puffs, "mats": [m["g_green"], m["g_yel"], m["g_vio"]], "orb": m["g_green"]}


def build_crystal_cavern(col, m):
    P = mkP(col)
    P('sphere', "Cv_Mound", (-0.15, 0.15, 0.30), (1.25, 1.15, 0.85), m["rock"], seg=24, rings=14)
    P('sphere', "Cv_Mound2", (0.35, 0.65, 0.22), (0.7, 0.55, 0.45), m["rock"], seg=18, rings=10)
    P('sphere', "Cv_Mound3", (-0.7, -0.4, 0.28), (0.55, 0.6, 0.5), m["rock"], seg=18, rings=10)
    # timber-framed mine mouth
    P('sphere', "Cv_Mouth", (0.88, -0.05, 0.36), (0.14, 0.40, 0.40), m["black"], seg=18, rings=10)
    for sy in (-0.40, 0.30):
        P('cube', f"Cv_Post{sy}", (1.0, sy, 0.36), (0.05, 0.05, 0.40), m["wood"], smooth=False)
    P('cube', "Cv_Lintel", (1.0, -0.05, 0.78), (0.07, 0.48, 0.05), m["wood"], smooth=False)
    P('cube', "Cv_Rail1", (1.45, -0.2, 0.025), (0.55, 0.02, 0.015), m["iron"], smooth=False)
    P('cube', "Cv_Rail2", (1.45, 0.10, 0.025), (0.55, 0.02, 0.015), m["iron"], smooth=False)
    for k in range(5):
        P('cube', f"Cv_Sleeper{k}", (1.05 + k * 0.2, -0.05, 0.015), (0.03, 0.26, 0.015), m["wood_dk"], smooth=False)
    # mine cart full of crystals
    P('cube', "Cv_Cart", (1.35, -0.05, 0.17), (0.20, 0.14, 0.09), m["iron"], smooth=False, bevel=0.015)
    for sx in (-0.14, 0.14):
        for sy in (-0.22, 0.12):
            P('cyl', f"Cv_Wheel{sx}{sy}", (1.35 + sx, sy, 0.06), (0.05, 0.02, 0.05), m["steel"], rot=(D(90), 0, 0), verts=10)
    cr = []
    for i, (x, y, z, s, mm, tl) in enumerate([
        (0.0, 0.1, 0.95, 0.36, "g_vio", 0.0), (-0.35, 0.45, 0.80, 0.30, "g_cyan", 0.25), (0.35, 0.3, 0.70, 0.28, "g_pink", -0.3),
        (-0.55, -0.1, 0.78, 0.26, "g_cyan", -0.2), (0.15, -0.35, 0.60, 0.22, "g_vio", 0.3), (-0.2, 0.9, 0.35, 0.2, "g_pink", 0.2),
        (0.75, 0.75, 0.30, 0.18, "g_cyan", -0.1), (-0.95, -0.55, 0.5, 0.2, "g_vio", 0.25), (0.55, -0.7, 0.28, 0.18, "g_pink", 0.2),
        (1.28, -0.05, 0.30, 0.10, "g_cyan", 0.0), (1.40, 0.03, 0.30, 0.09, "g_pink", 0.2), (1.40, -0.12, 0.28, 0.08, "g_vio", -0.2)]):
        for j, (ox, oy, sc, tt) in enumerate([(0, 0, 1.0, tl), (0.1, 0.07, 0.62, tl * -1.5 + 0.3), (-0.08, 0.05, 0.5, tl + 0.4)]):
            c = P('cone', f"Cv_Cr{i}_{j}", (x + ox * s * 1.5, y + oy * s * 1.5, z + 0.0), (s * 0.24 * sc, s * 0.24 * sc, s * sc), m[mm],
                  rot=(tt, tt * 0.7, 0), r1=1.0, r2=0.0, depth=2.0, verts=6)
            c.location.z = z + s * sc * 0.55 - 0.1 * s
            cr.append(c)
    P('cyl', "Cv_Gravel", (1.2, 0.0, 0.01), (0.7, 0.7, 0.01), m["rock"], verts=16)
    return {"mats": [m["g_vio"], m["g_cyan"], m["g_pink"]]}


def build_stables(col, m):
    P = mkP(col)
    P('cube', "St_Yard", (0, 0, 0.04), (1.0, 1.0, 0.04), m["lawn"], smooth=False)
    P('cube', "St_Barn", (-0.35, 0.35, 0.50), (0.62, 0.52, 0.42), m["wood"], smooth=False, bevel=0.02)
    S.add_pitched_roof("St_Roof", (-0.35, 0.35, 0.90), 0.72, 0.62, 0.50, col, m["slate"], rot_z=D(90))
    P('cube', "St_Door", (-0.35, -0.18, 0.40), (0.30, 0.03, 0.32), m["wood_dk"], smooth=False)
    P('cube', "St_DoorX", (-0.35, -0.2, 0.40), (0.30, 0.012, 0.025), m["wood"], rot=(0, D(40), 0), smooth=False)
    P('torus', "St_Horseshoe", (-0.35, -0.21, 0.80), (0.07, 0.07, 0.07), m["gold"], rot=(D(90), 0, 0), maj=1.0, min=0.2, mseg=14, nseg=6)
    P('sphere', "St_LoftWin", (-0.35, -0.19, 1.0), (0.09, 0.02, 0.1), m["win"])
    # paddock fence
    for i in range(6):
        t = i / 5.0
        for (x, y) in ((0.05 + t * 0.9, -0.9), (0.95, -0.9 + t * 0.9)):
            P('cyl', f"St_Post{i}_{x:.2f}", (x, y, 0.2), (0.025, 0.025, 0.2), m["wood_dk"], verts=8)
    P('cube', "St_Rail1", (0.5, -0.9, 0.28), (0.45, 0.012, 0.018), m["wood"], smooth=False)
    P('cube', "St_Rail2", (0.5, -0.9, 0.16), (0.45, 0.012, 0.018), m["wood"], smooth=False)
    P('cube', "St_Rail3", (0.95, -0.45, 0.28), (0.012, 0.45, 0.018), m["wood"], smooth=False)
    P('cube', "St_Rail4", (0.95, -0.45, 0.16), (0.012, 0.45, 0.018), m["wood"], smooth=False)
    # hay, trough
    P('sphere', "St_Haystack", (0.55, 0.65, 0.22), (0.30, 0.30, 0.26), m["hay"])
    P('cone', "St_HayTop", (0.55, 0.65, 0.42), (0.20, 0.20, 0.16), m["hay"], r1=1.0, r2=0.0, depth=2.0, verts=14)
    for i, (x, y) in enumerate([(0.15, -0.6), (0.3, -0.5), (0.18, -0.38)]):
        P('cube', f"St_Bale{i}", (x, y, 0.10 + (0.1 if i == 2 else 0)), (0.12, 0.08, 0.075), m["hay"], rot=(0, 0, D(i * 20)), smooth=False, bevel=0.01)
    P('cube', "St_Trough", (0.65, -0.35, 0.12), (0.22, 0.09, 0.07), m["wood_dk"], smooth=False)
    P('cube', "St_TroughW", (0.65, -0.35, 0.18), (0.20, 0.07, 0.005), m["water"], smooth=False)
    P('cyl', "St_FlagPole", (-0.9, 0.9, 1.3), (0.02, 0.02, 0.45), m["gold"], verts=8)
    P('cube', "St_Flag", (-0.7, 0.9, 1.52), (0.2, 0.01, 0.12), m["blue"], subsurf=1)


def build_tree_knowledge(col, m):
    P = mkP(col)
    P('cube', "Tk_Mound", (0, 0, 0.04), (1.0, 1.0, 0.04), m["lawn"], smooth=False)
    P('cone', "Tk_Trunk", (0, 0, 0.95), (0.55, 0.55, 0.95), m["bark"], r1=1.0, r2=0.55, depth=2.0, verts=18)
    for k in range(7):
        a = k / 7.0 * math.tau
        P('cone', f"Tk_Root{k}", (math.cos(a) * 0.55, math.sin(a) * 0.55, 0.1), (0.2, 0.12, 0.34), m["bark"], rot=(0, D(72), a), r1=1.0, r2=0.1, depth=2.0, verts=8)
    for k in range(5):
        a = k / 5.0 * math.tau + 0.5
        P('cone', f"Tk_Branch{k}", (math.cos(a) * 0.4, math.sin(a) * 0.4, 1.95), (0.17, 0.17, 0.62), m["bark"],
          rot=(math.sin(a) * D(-38), math.cos(a) * D(38), 0), r1=1.0, r2=0.3, depth=2.0, verts=8)
    blobs = [(0, 0, 3.0, 1.15), (0.85, 0.2, 2.55, 0.85), (-0.8, 0.4, 2.6, 0.85), (0.3, -0.9, 2.5, 0.8), (-0.45, -0.75, 2.5, 0.75),
             (0.2, 0.9, 2.45, 0.7), (0.1, 0.1, 3.7, 0.75)]
    for i, (x, y, z, r) in enumerate(blobs):
        P('sphere', f"Tk_Leaf{i}", (x, y, z), (r, r, r * 0.75), m["canopy"] if i % 2 else m["canopy2"], seg=22, rings=14)
    runes = []
    for i, (z, ang, w) in enumerate([(0.5, -35, .12), (0.8, 10, .08), (1.1, -50, .10), (1.35, -5, .07), (0.65, 40, .09), (1.05, 35, .08), (1.55, -25, .07), (0.35, 5, .1)]):
        a = D(ang)
        r = 0.55 - z * 0.15
        runes.append(P('cube', f"Tk_Rune{i}", (math.cos(a) * r, math.sin(a) * r, z), (0.012, w, 0.035), m["g_rune"], rot=(0, 0, a), smooth=False))
    fruits = []
    for i, (x, y, z) in enumerate([(0.75, -0.55, 2.3), (-0.2, -1.1, 2.3), (0.95, 0.5, 2.2), (-0.9, -0.2, 2.35), (0.3, -0.5, 2.2), (-0.5, 0.9, 2.2), (0.0, 0.9, 2.35)]):
        P('cyl', f"Tk_FStr{i}", (x, y, z + 0.14), (0.006, 0.006, 0.14), m["gold"], verts=6)
        fruits.append(P('ico', f"Tk_Fruit{i}", (x, y, z), (0.075, 0.075, 0.075), m["g_gold"], sub=2))
    # wise owl on a branch
    P('sphere', "Tk_Owl", (0.62, -0.38, 2.12), (0.09, 0.08, 0.13), m["fur"])
    for sx in (-1, 1):
        P('sphere', f"Tk_OwlEye{sx}", (0.64 + sx * 0.0, -0.45 + sx * 0.03, 2.2), (0.025, 0.012, 0.025), m["g_gold"])
    # stone benches with open tomes
    P('cube', "Tk_Bench", (0.9, -0.7, 0.14), (0.28, 0.1, 0.08), m["stone"], rot=(0, 0, D(-30)), smooth=False)
    P('cube', "Tk_Tome", (0.9, -0.7, 0.25), (0.11, 0.08, 0.02), m["bone"], rot=(0, 0, D(-30)), smooth=False)
    return {"mats": [m["g_rune"], m["g_gold"]]}


def build_obelisk(col, m):
    P = mkP(col)
    P('cyl', "Ob_Step1", (0, 0, 0.07), (0.95, 0.95, 0.07), m["stone"], verts=8, bevel=0.02)
    P('cyl', "Ob_Step2", (0, 0, 0.20), (0.72, 0.72, 0.07), m["stone"], verts=8, bevel=0.02)
    P('cyl', "Ob_Step3", (0, 0, 0.32), (0.50, 0.50, 0.06), m["rune"], verts=8, bevel=0.02)
    P('cone', "Ob_Shaft", (0, 0, 1.40), (0.38, 0.38, 1.0), m["rune"], rot=(0, 0, D(45)), r1=1.0, r2=0.55, depth=2.0, verts=4, smooth=False)
    P('cone', "Ob_Cap", (0, 0, 2.58), (0.21, 0.21, 0.18), m["gold"], rot=(0, 0, D(45)), r1=1.0, r2=0.0, depth=2.0, verts=4, smooth=False)
    runes = []
    rows = [(0.65, 0.20), (0.95, 0.16), (1.25, 0.14), (1.55, 0.12), (1.85, 0.10), (2.15, 0.08)]
    for i, (z, w) in enumerate(rows):
        ap = (0.38 - (z - 0.4) * 0.45 / 2.0) * 0.7071 * 0.98
        ap = (0.38 + (0.38 * 0.55 - 0.38) * ((z - 0.4) / 2.0)) * 0.7071
        for k in (-1, 0, 1):
            ww = w * (0.35 if k else 0.6)
            runes.append(P('cube', f"Ob_RuneX{i}{k}", (ap + 0.004, k * w * 0.9, z), (0.008, ww * 0.5, 0.045), m["g_rune"], smooth=False))
            runes.append(P('cube', f"Ob_RuneY{i}{k}", (k * w * 0.9, -ap - 0.004, z), (ww * 0.5, 0.008, 0.045), m["g_rune"], smooth=False))
    spin = empty("Ob_Spin", col, None, (0, 0, 3.0))
    P('ico', "Ob_Crystal", (0, 0, 0), (0.12, 0.12, 0.26), m["g_rune"], parent=spin, sub=1)
    motes = []
    for k in range(4):
        a = k * math.pi / 2
        motes.append(P('ico', f"Ob_Mote{k}", (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.0), (0.04, 0.04, 0.04), m["g_gold"], parent=spin, sub=1))
    return {"spin": spin, "mats": [m["g_rune"]], "motes": motes}


def build_witch_hut(col, m):
    P = mkP(col)
    P('cube', "Wh_Ground", (0, 0, 0.03), (1.0, 1.0, 0.03), m["lawn"], smooth=False)
    for sx in (-0.5, 0.5):
        for sy in (-0.45, 0.45):
            P('cyl', f"Wh_Stilt{sx}{sy}", (sx, sy, 0.38), (0.07, 0.07, 0.38), m["wood_dk"], rot=(sy * 0.08, -sx * 0.08, 0), verts=8)
    P('cube', "Wh_Floor", (0, 0, 0.78), (0.68, 0.62, 0.04), m["wood_dk"], smooth=False)
    P('cube', "Wh_Cabin", (0, 0, 1.12), (0.58, 0.52, 0.32), m["wood"], rot=(0, 0, D(4)), smooth=False, bevel=0.02)
    S.add_pitched_roof("Wh_Roof", (0, 0, 1.42), 0.78, 0.66, 0.50, col, m["thatch"], rot_z=D(94))
    P('cone', "Wh_Hat", (-0.15, 0.1, 2.0), (0.22, 0.22, 0.45), m["petal2"], rot=(D(8), D(-14), 0), r1=1.0, r2=0.0, depth=2.0, verts=14)
    P('cyl', "Wh_Chimney", (-0.38, 0.30, 1.75), (0.08, 0.08, 0.25), m["stone"], verts=8)
    P('sphere', "Wh_Window", (0.59, 0.0, 1.12), (0.03, 0.15, 0.17), m["g_green"])
    P('sphere', "Wh_Window2", (0.05, -0.53, 1.14), (0.14, 0.03, 0.15), m["g_green"])
    P('cube', "Wh_Door", (0.60, -0.28, 1.0), (0.02, 0.12, 0.2), m["wood_dk"], smooth=False)
    # ladder
    for sy in (-0.12, 0.12):
        P('cube', f"Wh_LadRail{sy}", (0.85, -0.55 + sy, 0.40), (0.02, 0.02, 0.45), m["wood"], rot=(D(-18), 0, 0), smooth=False)
    for k in range(5):
        P('cube', f"Wh_Rung{k}", (0.85, -0.55 + 0.0 + k * 0.0, 0.1 + k * 0.17), (0.02, 0.14, 0.015), m["wood"], rot=(D(-18), 0, 0), smooth=False)
    # hanging herbs, skull pike, cauldron, mushrooms
    for i in range(4):
        P('cone', f"Wh_Herb{i}", (0.62, -0.38 + i * 0.22, 0.72), (0.04, 0.04, 0.10), m["canopy"], rot=(D(180), 0, 0), r1=1.0, r2=0.1, depth=2.0, verts=6)
    P('cyl', "Wh_Pike", (0.95, 0.6, 0.45), (0.018, 0.018, 0.45), m["wood_dk"], verts=6)
    P('sphere', "Wh_Skull", (0.95, 0.6, 0.95), (0.07, 0.08, 0.07), m["bone"])
    P('ico', "Wh_SkullEye", (1.0, 0.57, 0.97), (0.015, 0.015, 0.015), m["g_green"], sub=1)
    P('ico', "Wh_SkullEye2", (1.0, 0.63, 0.97), (0.015, 0.015, 0.015), m["g_green"], sub=1)
    P('sphere', "Wh_Cauldron", (0.75, 0.2, 0.17), (0.2, 0.2, 0.15), m["iron"])
    P('cyl', "Wh_Brew", (0.75, 0.2, 0.29), (0.15, 0.15, 0.01), m["g_green"], verts=14)
    for i, (x, y, s) in enumerate([(-0.7, -0.7, 0.1), (-0.55, -0.82, 0.07), (-0.85, -0.5, 0.06), (0.15, -0.9, 0.08)]):
        P('cyl', f"Wh_MushSt{i}", (x, y, s * 0.9), (s * 0.3, s * 0.3, s * 0.9), m["bone"], verts=8)
        P('sphere', f"Wh_MushCap{i}", (x, y, s * 1.9), (s, s, s * 0.6), m["mush"])
        P('sphere', f"Wh_MushSpot{i}", (x + s * 0.3, y - s * 0.3, s * 2.35), (s * 0.18, s * 0.18, s * 0.08), m["spot"])


def build_idol(col, m):
    P = mkP(col)
    P('cube', "Id_Step1", (0, 0, 0.06), (0.62, 0.62, 0.06), m["stone"], smooth=False, bevel=0.02)
    P('cube', "Id_Step2", (0, 0, 0.18), (0.46, 0.46, 0.06), m["stone"], smooth=False, bevel=0.02)
    P('cube', "Id_Plinth", (0, 0, 0.46), (0.30, 0.30, 0.22), m["rune"], smooth=False, bevel=0.03)
    P('sphere', "Id_Body", (0, 0, 0.93), (0.26, 0.22, 0.28), m["gold"], seg=22, rings=14)
    P('sphere', "Id_Belly", (0, 0.05, 0.80), (0.22, 0.18, 0.2), m["gold"])
    P('sphere', "Id_Head", (0, 0.02, 1.34), (0.17, 0.16, 0.18), m["gold"], seg=20, rings=12)
    for sx in (-1, 1):
        P('ico', f"Id_Eye{sx}", (sx * 0.065, 0.16, 1.37), (0.032, 0.02, 0.032), m["g_ruby"], sub=2)
        P('sphere', f"Id_Ear{sx}", (sx * 0.17, 0.0, 1.35), (0.04, 0.03, 0.08), m["gold"])
        P('sphere', f"Id_Arm{sx}", (sx * 0.30, 0.05, 0.92), (0.09, 0.09, 0.2), m["gold"], rot=(0, sx * D(-14), 0))
    for k in range(5):
        a = (k - 2) * D(26)
        P('cone', f"Id_Crown{k}", (math.sin(a) * 0.17, 0.02, 1.52 + math.cos(a) * 0.04), (0.04, 0.04, 0.12), m["gold"], rot=(0, a, 0), r1=1.0, r2=0.0, depth=2.0, verts=6)
    P('ico', "Id_Emerald", (0, 0.2, 1.0), (0.07, 0.05, 0.09), m["g_green"], sub=2)
    P('ico', "Id_CrownGem", (0, 0.02, 1.58), (0.04, 0.04, 0.05), m["g_ruby"], sub=1)
    for i, (x, y) in enumerate([(0.5, 0.2), (0.45, -0.4), (-0.4, -0.5), (0.2, 0.55)]):
        P('cyl', f"Id_Coin{i}", (x, y, 0.02), (0.05, 0.05, 0.012), m["gold"], rot=(D(i * 7), D(i * 11), 0), verts=12)


# ============================================================================
# RENDER DRIVER
# ============================================================================
def main():
    which = sys.argv[-1] if sys.argv[-1] in ("castles", "objects", "all") else "all"
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=24.0, z=0.0)
    scene.cycles.samples = 22
    m = mats()

    meta_path = os.path.join(STRUCT_DIR, "structures_meta.json")
    with open(meta_path) as f:
        meta = json.load(f)

    def newcol(n):
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        return c

    cols = {}
    rigs = {}
    jobs = []
    if which in ("castles", "all"):
        cols["castle_fairy"] = newcol("CastleFairy")
        build_castle_fairy(cols["castle_fairy"], m)
        cols["castle_succubus"] = newcol("CastleSuccubus")
        build_castle_succubus(cols["castle_succubus"], m)
    if which in ("objects", "all"):
        for key, fn in [("sawmill", build_sawmill), ("alchemist_lab", build_alchemist), ("crystal_cavern", build_crystal_cavern),
                        ("stables", build_stables), ("tree_of_knowledge", build_tree_knowledge), ("obelisk", build_obelisk),
                        ("witch_hut", build_witch_hut), ("idol_fortune", build_idol)]:
            cols[key] = newcol(key)
            rigs[key] = fn(cols[key], m)
    save_blend("castles_objects.blend" if which == "all" else "castles_objects_%s.blend" % which)
    if os.environ.get("COH_BUILD_ONLY"):
        print("BUILD ONLY OK", len(bpy.data.objects), "objects")
        return
    for c in cols.values():
        c.hide_render = True

    R = S.render_static
    A = S.render_animated
    if "castle_fairy" in cols:
        meta["castle_fairy"] = R(scene, cols["castle_fairy"], "castle_fairy.png", 472, 400, 0.95)
        meta["castle_succubus"] = R(scene, cols["castle_succubus"], "castle_succubus.png", 472, 420, 1.0)
    if "sawmill" in cols:
        sp = rigs["sawmill"]["spin"]
        meta["sawmill"] = A(scene, cols["sawmill"], "sawmill_sheet.png", 192, 176, 0.65, 12, 12.0,
                            lambda p: setattr(sp, "rotation_euler", Euler((0, 0, -p * D(45)))))
        al = rigs["alchemist_lab"]

        def anim_al(p):
            for i, pf in enumerate(al["puffs"]):
                q = (p + i / 4.0) % 1.0
                s = 0.06 + 0.16 * q
                pf.location = (0.55 + 0.16 * q + 0.03 * math.sin(q * 9 + i), 0.62 - 0.10 * q, 1.45 + q * 0.9)
                pf.scale = (s, s, s * (1.0 - 0.6 * max(0.0, q - 0.7) / 0.3))
            for i, mt in enumerate(al["mats"]):
                setglow(mt, 2.0 + 1.1 * math.sin(p * math.tau + i * 2.0))
        meta["alchemist_lab"] = A(scene, cols["alchemist_lab"], "alchemist_lab_sheet.png", 192, 200, 0.95, 12, 12.0, anim_al)
        cc = rigs["crystal_cavern"]

        def anim_cc(p):
            for i, mt in enumerate(cc["mats"]):
                setglow(mt, 2.4 + 1.6 * math.sin(p * math.tau + i * 2.1))
        meta["crystal_cavern"] = A(scene, cols["crystal_cavern"], "crystal_cavern_sheet.png", 192, 160, 0.5, 12, 10.0, anim_cc)
        meta["stables"] = R(scene, cols["stables"], "stables.png", 176, 176, 0.6)
        tk = rigs["tree_of_knowledge"]

        def anim_tk(p):
            setglow(tk["mats"][0], 2.6 + 1.8 * math.sin(p * math.tau))
            setglow(tk["mats"][1], 2.4 + 1.2 * math.sin(p * math.tau + 1.5))
        meta["tree_of_knowledge"] = A(scene, cols["tree_of_knowledge"], "tree_of_knowledge_sheet.png", 200, 224, 1.3, 12, 10.0, anim_tk)
        ob = rigs["obelisk"]

        def anim_ob(p):
            setglow(ob["mats"][0], 2.6 + 2.0 * math.sin(p * math.tau))
            ob["spin"].rotation_euler = Euler((0, 0, p * D(90)))
            ob["spin"].location = (0, 0, 3.0 + 0.06 * math.sin(p * math.tau))
        meta["obelisk"] = A(scene, cols["obelisk"], "obelisk_sheet.png", 144, 190, 1.35, 12, 10.0, anim_ob)
        meta["witch_hut"] = R(scene, cols["witch_hut"], "witch_hut.png", 176, 200, 0.95)
        meta["idol_fortune"] = R(scene, cols["idol_fortune"], "idol_fortune.png", 112, 128, 0.7)
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)
    print("CASTLES & OBJECTS COMPLETE")


if __name__ == "__main__":
    main()
