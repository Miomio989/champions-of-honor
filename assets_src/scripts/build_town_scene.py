"""
Panoramic 3D town scene - Fortress of Valenhold (v0.11).

Models the fortress and all ten town buildings as real bevelled meshes with PBR/painterly materials,
lights the scene with a golden-hour rig under a Nishita sky, and renders it with Cycles as DEPTH-SORTABLE LAYERS:

    town/pano_base.png     sky, mountains, lake, ground, cobbled road, foundation plots, far forests
    town/keep.png          the walled fortress (own layer: front-row buildings overlap it)
    town/b_<id>.png        one transparent layer per building (shadow baked via shadow catcher)
    town/fg.png            foreground trees framing the picture
    town/layout.json       crop offsets + hit rectangles for the game

The scene is also saved as assets_src/models/town_valenhold.blend so it can be re-rendered later.

Usage:  python build_town_scene.py preview        (fast single-frame check -> visuals-preview)
        python build_town_scene.py layers         (final layered render)
        python build_town_scene.py layers keep b_mage_guild     (only the named layers)
"""
import json
import math
import os
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenery_lib as sl  # noqa: E402
from scenery_lib import Builder, px_to_world, F_PX  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, "assets", "sprites", "town")
PREV = os.path.join(REPO, "visuals-preview")
MODELS = os.path.join(REPO, "assets_src", "models")
os.makedirs(OUT, exist_ok=True)

# id -> (screen x, ground-contact screen y, screen width px, model width, row)   (mirrors game SLOTS)
SLOTS = {
    "hart_glade": (190, 286, 150, 6.4, 0), "mage_guild": (345, 290, 128, 6.2, 0),
    "capitol": (935, 290, 168, 6.6, 0), "town_hall": (1090, 286, 150, 6.4, 0),
    "barracks": (100, 336, 190, 6.8, 1), "archery_range": (260, 338, 176, 6.4, 1), "griffin_roost": (440, 342, 120, 6.0, 1),
    "village_hall": (860, 340, 182, 6.4, 1), "marketplace": (1020, 338, 190, 6.8, 1), "stables": (1180, 336, 184, 6.4, 1),
}
KEEP = (640, 254, 470, 17.0)
GROUPS = {}


def grp(name):
    GROUPS.setdefault(name, [])
    return GROUPS[name]


def pal(b):
    P = {}
    P["stone"] = b.mi("stone", "castle_stone.png", (0.88, 0.85, 0.82), tile=1.9, roughness=0.9)
    P["stone_d"] = b.mi("stone_d", "castle_stone.png", (0.62, 0.60, 0.62), tile=1.9, roughness=0.9)
    P["plaster"] = b.mi("plaster", "white_plaster.png", (0.98, 0.92, 0.80), tile=2.4)
    P["wood"] = b.mi("wood", "wood_planks.png", (0.68, 0.48, 0.32), tile=1.4)
    P["dwood"] = b.mi("dwood", "wood_planks.png", (0.30, 0.20, 0.13), tile=1.4)
    P["thatch"] = b.mi("thatch", "thatch_roof.png", (1.0, 0.84, 0.54), tile=1.7, bump_strength=0.6)
    P["slate"] = b.mi("slate", "roof_slate_tiles.png", (0.46, 0.52, 0.68), tile=1.5, bump_strength=0.6)
    P["tile_red"] = b.mi("tile_red", "roof_slate_tiles.png", (0.92, 0.40, 0.26), tile=1.5, bump_strength=0.6)
    P["tile_blue"] = b.mi("tile_blue", "roof_slate_tiles.png", (0.24, 0.40, 1.0), tile=1.5, bump_strength=0.6)
    P["tile_teal"] = b.mi("tile_teal", "roof_slate_tiles.png", (0.20, 0.72, 0.62), tile=1.5, bump_strength=0.6)
    P["marble"] = b.mi("marble", "marble_stone.png", (0.98, 0.97, 0.94), tile=2.4, roughness=0.38)
    P["gold"] = b.mi("gold", None, (1.0, 0.72, 0.26), roughness=0.28, metallic=1.0, ao_strength=0.2)
    P["glass"] = b.mi("glass", None, (1.0, 0.78, 0.40), emission_color=(1.0, 0.70, 0.28), emission_strength=7.0, ao_strength=0.0)
    P["dglass"] = b.mi("dglass", None, (0.07, 0.10, 0.16), roughness=0.1, ao_strength=0.0)
    P["cobble"] = b.mi("cobble", "cobblestone.png", (0.92, 0.87, 0.80), tile=1.6)
    P["red"] = b.mi("red", None, (0.72, 0.12, 0.10), roughness=0.85, ao_strength=0.1)
    P["blue"] = b.mi("blue", None, (0.10, 0.26, 0.80), roughness=0.85, ao_strength=0.1)
    P["white"] = b.mi("white", None, (0.95, 0.93, 0.88), roughness=0.85, ao_strength=0.1)
    P["hay"] = b.mi("hay", "thatch_roof.png", (1.0, 0.86, 0.40), tile=0.9, bump_strength=0.8)
    P["iron"] = b.mi("iron", None, (0.22, 0.22, 0.25), roughness=0.4, metallic=0.9, ao_strength=0.1)
    P["rock"] = b.mi("rock", "mountain_rock.png", (0.78, 0.74, 0.74), tile=2.4, roughness=0.95, bump_strength=0.8)
    P["birch"] = b.mi("birch", "pearl_birch.png", (1.0, 1.0, 0.98), tile=1.2)
    P["leaf"] = b.mi("leaf", "foliage_oak.png", (0.78, 0.95, 0.52), tile=1.0, roughness=0.7)
    P["crystal"] = b.mi("crystal", None, (0.35, 0.85, 1.0), emission_color=(0.30, 0.80, 1.0), emission_strength=9.0, ao_strength=0.0)
    P["ruby"] = b.mi("ruby", None, (1.0, 0.25, 0.25), emission_color=(1.0, 0.2, 0.15), emission_strength=4.0, ao_strength=0.0)
    return P


def mk(bid, key=None, bevel=0.025):
    px, by, wpx, mw, _row = SLOTS[bid] if key is None else key
    return Builder(bid, px, by, wpx, mw)


def lit_windows(b, P, xs, z, w, h, yface, shutter=None):
    for x in xs:
        b.window(x, yface, z, w, h, P["dwood"], P["glass"], shutter)


# ------------------------------------------------------------------------------------------------ buildings
def village_hall():
    b = mk("village_hall"); P = pal(b)
    b.box(0, 0, 0, 6.3, 4.5, 0.75, P["stone"])
    b.box(0, 0, 0.75, 6.0, 4.2, 2.3, P["plaster"])
    b.box(0, -0.12, 3.05, 6.4, 4.6, 2.0, P["plaster"])                                  # jettied upper storey
    b.timber_front(-3.1, 3.1, 3.05, 5.05, -2.43, P["dwood"], step=1.5)
    b.timber_front(-2.9, 2.9, 0.75, 3.05, -2.13, P["dwood"], step=1.5)
    b.gable_roof(0, 0, 5.05, 6.4, 4.6, 2.5, 0.35, 0.28, P["tile_red"], P["plaster"])
    b.door(0, -2.1, 1.0, 1.9, P["wood"], P["dwood"])
    lit_windows(b, P, (-2.1, 2.1), 1.35, 0.7, 0.9, -2.14, P["blue"])
    lit_windows(b, P, (-2.2, -0.75, 0.75, 2.2), 3.55, 0.6, 0.85, -2.45, P["blue"])
    b.sphere(0, -2.6, 6.6, 0.55, P["gold"], sub=3, sy=0.12)                              # clock face
    b.box(0, -2.66, 6.62, 0.05, 0.03, 0.4, P["iron"])
    b.box(0.1, -2.66, 6.6, 0.3, 0.03, 0.05, P["iron"])
    b.box(2.3, 0.5, 5.0, 0.7, 0.7, 2.6, P["stone"]); b.box(2.3, 0.5, 7.5, 0.9, 0.9, 0.15, P["stone_d"])
    b.flag(-3.05, -2.2, 5.0, 1.0, 0.6, P["blue"], P["dwood"], pole_h=1.9)
    b.box(-1.9, -2.7, 0.0, 1.2, 0.5, 0.45, P["stone_d"])                                  # steps
    b.box(1.9, -2.55, 0.0, 0.8, 0.5, 0.3, P["wood"])                                      # bench
    b.barrel(-3.5, -1.9, P["wood"], P["iron"])
    return b.finish("village_hall", None)


def town_hall():
    b = mk("town_hall"); P = pal(b)
    b.box(0, 0, 0, 6.4, 4.4, 0.6, P["stone_d"])
    b.box(0, 0, 0.6, 6.2, 4.2, 3.0, P["stone"])
    b.gable_roof(0, 0, 3.6, 4.2, 6.2, 1.9, 0.3, 0.26, P["slate"], P["stone"], rot=math.pi / 2)
    # bell tower over the entrance
    b.box(0, -1.45, 3.4, 2.4, 2.4, 3.2, P["stone"])
    b.box(0, -1.45, 6.6, 2.7, 2.7, 0.22, P["stone_d"])
    for sx in (-0.7, 0.7):
        b.box(sx, -2.7, 4.7, 0.55, 0.12, 1.4, P["dglass"]); b.box(sx, -2.72, 6.1, 0.6, 0.1, 0.12, P["stone_d"])
    b.hip_roof(0, -1.45, 6.82, 2.4, 2.4, 2.9, 0.35, P["tile_teal"])
    b.sphere(0, -1.45, 9.95, 0.17, P["gold"]); b.cyl(0, -1.45, 9.7, 0.04, 0.9, P["gold"], seg=8)
    b.sphere(0, -2.71, 3.9, 0.42, P["white"], sub=3, sy=0.12); b.box(0, -2.76, 3.92, 0.04, 0.03, 0.3, P["iron"])
    b.door(0, -2.15, 1.1, 1.9, P["wood"], P["stone_d"])
    lit_windows(b, P, (-2.4, -1.5, 1.5, 2.4), 1.7, 0.55, 1.2, -2.12, P["dwood"])
    for sx in (-2.0, 2.0):
        b.window(sx, -2.12, 2.9 * 0 + 1.7, 0.01, 0.01, P["dwood"], P["dglass"])
    b.box(0, -2.6, 0.0, 2.2, 1.1, 0.3, P["stone_d"]); b.box(0, -2.9, 0.0, 2.6, 0.6, 0.15, P["stone_d"])
    for sx in (-3.35, 3.35):
        b.flag(sx, -2.0, 3.6, 0.9, 0.55, P["red"], P["dwood"], pole_h=1.6)
    return b.finish("town_hall", None)


def capitol():
    b = mk("capitol"); P = pal(b)
    b.box(0, 0, 0, 6.6, 4.6, 0.3, P["marble"])
    for i in range(3):
        b.box(0, -2.45 - i * 0.25, 0, 3.4 + 0.4 * (2 - i) * 0 + 0.3 * (2 - i), 0.3, 0.1 * (3 - i), P["marble"])
    b.box(0, 0, 0.3, 5.8, 3.8, 3.2, P["marble"])
    b.box(0, -0.2, 3.5, 6.0, 4.0, 0.3, P["gold"])
    for i in range(6):
        x = -2.2 + i * 0.88
        b.cyl(x, -2.25, 0.3, 0.2, 3.0, P["marble"], seg=16)
        b.box(x, -2.25, 3.3, 0.55, 0.55, 0.18, P["marble"]); b.box(x, -2.25, 0.3, 0.5, 0.5, 0.12, P["marble"])
    b.box(0, -2.2, 3.48, 5.1, 0.7, 0.28, P["marble"])
    b.prism([(-2.7, 3.76), (0, 4.95), (2.7, 3.76)], -2.55, -1.9, P["marble"])
    b.prism([(-2.0, 3.84), (0, 4.62), (2.0, 3.84)], -2.6, -2.5, P["gold"])
    b.cyl(0, 0.2, 3.8, 1.55, 1.1, P["marble"], seg=28)
    for i in range(8):
        a = i / 8 * math.tau
        b.window(math.cos(a) * 1.57, math.sin(a) * 1.57, 4.1, 0.01, 0.01, P["gold"], P["glass"])
        b.box(math.cos(a) * 1.58, math.sin(a) * 1.58, 4.05, 0.32, 0.1, 0.62, P["glass"], rz=a + math.pi / 2)
    b.sphere(0, 0.2, 4.9, 1.6, P["gold"], sub=4, sz=0.95)
    b.cyl(0, 0.2, 6.35, 0.3, 0.45, P["marble"], seg=12); b.sphere(0, 0.2, 6.9, 0.28, P["gold"]); b.cyl(0, 0.2, 7.1, 0.03, 0.9, P["gold"], seg=8)
    b.door(0, -1.95, 1.3, 2.0, P["dwood"], P["gold"])
    for sx in (-3.25, 3.25):
        b.cyl(sx, -0.5, 0.3, 0.28, 3.6, P["marble"], seg=16); b.sphere(sx, -0.5, 4.05, 0.3, P["gold"])
        b.flag(sx, -0.5, 4.2, 1.1, 0.65, P["red"], P["gold"], pole_h=1.5)
    for sx in (-2.7, 2.7):
        b.window(sx, -1.95, 1.2, 0.6, 1.4, P["gold"], P["glass"])
    return b.finish("capitol", None)


def awning(b, x, y, z, w, d, mi, sag=0.12):
    n, m = 7, 4
    rows = []
    for j in range(m + 1):
        v = j / m
        row = []
        for i in range(n + 1):
            u = i / n
            row.append(b.bm.verts.new((x - w / 2 + u * w, y - d / 2 + v * d, z + (1 - v) * -0.5 + 0.55 * v - sag * math.sin(u * math.pi) * (0.4 + 0.6 * (1 - v)))))
        rows.append(row)
    for j in range(m):
        for i in range(n):
            f = b.bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i])); f.material_index = mi
    for i in range(n):                                   # scalloped valance
        a, c = rows[0][i], rows[0][i + 1]
        t = b.bm.verts.new(((a.co.x + c.co.x) / 2, a.co.y - 0.02, a.co.z - 0.26))
        f = b.bm.faces.new((a, t, c)); f.material_index = mi


def marketplace():
    b = mk("marketplace"); P = pal(b)
    b.box(0, 0.4, 0, 6.8, 4.6, 0.1, P["cobble"])
    cols = [((0.76, 0.14, 0.12), "stripeA"), ((0.12, 0.30, 0.78), "stripeB"), ((0.16, 0.55, 0.26), "stripeC")]
    goods = [(0.9, 0.15, 0.1), (1.0, 0.62, 0.12), (0.8, 0.9, 0.25)]
    for i, (c1, key) in enumerate(cols):
        x = -2.2 + i * 2.2
        smi = b.mat_obj(key, sl.mat_stripes("%s_%s" % (key, b.id), c1, (0.96, 0.93, 0.85), freq=2.4 / 1.0, axis="X"))
        for px_ in (-0.9, 0.9):
            b.box(x + px_, -1.3, 0.1, 0.1, 0.1, 1.9, P["dwood"]); b.box(x + px_, 0.3, 0.1, 0.1, 0.1, 2.3, P["dwood"])
        awning(b, x, -0.5, 2.15, 2.1, 1.9, smi)
        b.box(x, -1.15, 0.1, 1.9, 0.7, 0.8, P["wood"])
        b.box(x, -1.15, 0.9, 1.95, 0.75, 0.07, P["dwood"])
        for k in range(5):
            b.sphere(x - 0.7 + k * 0.35, -1.15 + (0.12 if k % 2 else -0.1), 1.07, 0.15, b.mi("good%d" % i, None, goods[i], roughness=0.5, ao_strength=0.1), sub=2)
        b.box(x + 0.75, -1.9, 0.1, 0.5, 0.5, 0.5, P["wood"])
    b.barrel(-3.2, -1.7, P["wood"], P["iron"]); b.barrel(3.2, -1.6, P["wood"], P["iron"], r=0.3, h=0.7)
    b.cyl(0, 1.4, 0.1, 0.7, 0.5, P["stone"], seg=18); b.cyl(0, 1.4, 0.6, 0.55, 0.05, b.mat_obj("wtr", sl.mat_water("mwater_%s" % b.id)), seg=18)
    b.flag(0, 1.4, 0.6, 0.9, 0.55, P["red"], P["dwood"], pole_h=2.4)
    return b.finish("marketplace", None)


def stables():
    b = mk("stables"); P = pal(b)
    b.box(0, 0, 0, 5.4, 3.3, 0.35, P["stone_d"])
    b.box(0, 0, 0.35, 5.2, 3.1, 1.9, P["wood"])
    b.gable_roof(0, 0, 2.25, 3.1, 5.2, 1.7, 0.4, 0.25, P["thatch"], P["wood"], rot=math.pi / 2, end_over=0.35)
    for sx in (-1.5, 0.0, 1.5):
        b.box(sx, -1.58, 0.35, 0.95, 0.07, 1.55, P["dwood"]); b.box(sx, -1.62, 1.55, 0.95, 0.07, 0.07, P["iron"])
        b.box(sx, -1.63, 0.35, 0.07, 0.05, 1.55, P["dwood"])
    b.box(2.3, -1.58, 1.3, 0.8, 0.07, 0.8, P["dglass"])
    b.box(0, -1.2, 2.25 + 0.0, 0.01, 0.01, 0.01, P["wood"])
    b.box(2.55, 0.0, 2.3, 0.2, 0.2, 1.6, P["dwood"]); b.sphere(2.55, 0.0, 4.0, 0.14, P["gold"])
    for x in (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0):                                  # paddock fence
        b.box(x, -3.4, 0.0, 0.14, 0.14, 1.0, P["dwood"])
    for z in (0.35, 0.75):
        b.box(0, -3.4, z, 6.2, 0.07, 0.1, P["wood"])
    for z in (0.35, 0.75):
        b.box(3.0, -2.3, z, 0.07, 2.2, 0.1, P["wood"])
    b.box(3.0, -2.5, 0.0, 0.14, 0.14, 1.0, P["dwood"])
    for i, (hx, hy) in enumerate(((-2.7, -2.2), (-2.1, -2.5), (-2.45, -2.0))):
        b.box(hx, hy, 0.0 + (0.4 if i == 2 else 0.0), 0.7, 0.45, 0.4, P["hay"])
    b.box(1.0, -2.6, 0.0, 1.2, 0.35, 0.35, P["dwood"])
    b.flag(-2.45, 1.0, 0.0, 0.0, 0.0, P["blue"], P["dwood"], pole_h=0.01) if False else None
    return b.finish("stables", None)


def mage_guild():
    b = mk("mage_guild"); P = pal(b)
    b.cyl(0, 0, 0, 2.15, 0.4, P["stone_d"], seg=8)
    b.cyl(0, 0, 0.4, 1.75, 2.0, P["stone"], seg=8)
    b.cyl(0, 0, 2.4, 1.3, 3.0, P["stone"], seg=8)
    for i in range(8):
        a = i / 8 * math.tau + math.pi / 8
        b.box(math.cos(a) * 1.76, math.sin(a) * 1.76, 0.4, 0.3, 0.3, 2.0, P["stone_d"], rz=a)
    b.cyl(0, 0, 5.4, 1.9, 0.2, P["dwood"], seg=8)
    for i in range(16):
        a = i / 16 * math.tau
        b.box(math.cos(a) * 1.85, math.sin(a) * 1.85, 5.6, 0.14, 0.14, 0.5, P["dwood"], rz=a)
    b.cyl(0, 0, 5.6, 1.45, 1.9, P["plaster"], seg=8)
    for i in range(8):
        a = i / 8 * math.tau + math.pi / 8
        b.box(math.cos(a) * 1.46, math.sin(a) * 1.46, 6.1, 0.36, 0.08, 0.85, P["glass"], rz=a + math.pi / 2)
    for i in range(8):
        a = i / 8 * math.tau + math.pi / 8
        b.box(math.cos(a) * 1.35, math.sin(a) * 1.35, 3.3, 0.3, 0.07, 0.9, P["glass"], rz=a + math.pi / 2)
    b.cone(0, 0, 7.5, 2.2, 3.3, P["tile_blue"], seg=24, flare=1.0)
    b.sphere(0, 0, 10.95, 0.2, P["gold"], sub=3); b.cyl(0, 0, 10.8, 0.04, 0.9, P["gold"], seg=8)
    for i in range(5):
        a = i / 5 * math.tau + 0.3
        b.box(math.cos(a) * 0.9, math.sin(a) * 0.9 - 0.0, 8.9 + 0.5 * math.sin(i), 0.12, 0.12, 0.12, P["gold"], rz=a)
    # annex
    b.box(-2.7, -0.9, 0, 2.0, 2.0, 1.7, P["plaster"]); b.gable_roof(-2.7, -0.9, 1.7, 2.0, 2.0, 1.0, 0.25, 0.2, P["tile_blue"], P["plaster"], rot=math.pi / 2)
    b.window(-2.7, -1.9, 0.7, 0.5, 0.65, P["dwood"], P["glass"], P["blue"])
    b.door(0.0, -2.0, 0.9, 1.5, P["dwood"], P["stone_d"], side=-1)
    # floating crystal
    b.sphere(2.9, -0.8, 3.7, 0.5, P["crystal"], sub=1, sz=1.9)
    for i in range(4):
        a = i / 4 * math.tau
        b.sphere(2.9 + math.cos(a) * 0.9, -0.8 + math.sin(a) * 0.35, 3.7 + 0.25 * math.sin(a * 2), 0.09, P["crystal"], sub=2)
    b.cyl(2.9, -0.8, 0.0, 0.5, 0.35, P["stone_d"], seg=8)
    return b.finish("mage_guild", None)


def barracks():
    b = mk("barracks"); P = pal(b)
    b.box(0, 1.3, 0, 6.5, 3.6, 0.1, P["cobble"])
    n = 24
    for i in range(n + 1):                                                           # palisade
        x = -3.25 + 6.5 * i / n
        if abs(x) < 0.7:
            continue
        h = 1.7 + 0.25 * math.sin(i * 2.3)
        b.box(x, -2.4, 0.0, 0.27, 0.27, h, P["dwood"]); b.cone(x, -2.4, h, 0.2, 0.4, P["dwood"], seg=4)
    for side in (-3.3, 3.3):
        for k in range(10):
            y = -2.4 + k * 0.62
            h = 1.7 + 0.22 * math.sin(k * 1.9 + side)
            b.box(side, y, 0.0, 0.27, 0.27, h, P["dwood"]); b.cone(side, y, h, 0.2, 0.4, P["dwood"], seg=4)
    b.box(0, 2.0, 0.0, 5.4, 2.0, 1.9, P["wood"])
    b.gable_roof(0, 2.0, 1.9, 2.0, 5.4, 1.3, 0.4, 0.22, P["thatch"], P["wood"], rot=math.pi / 2, end_over=0.4)
    b.door(0, 0.98, 0.9, 1.5, P["dwood"], P["dwood"])
    for sx in (-1.9, 1.9):
        b.window(sx, 0.98, 0.9, 0.55, 0.55, P["dwood"], P["glass"])
    b.box(-2.3, -0.5, 0.0, 0.1, 0.1, 1.5, P["dwood"]); b.box(-1.2, -0.5, 0.0, 0.1, 0.1, 1.5, P["dwood"]); b.box(-1.75, -0.5, 1.3, 1.2, 0.08, 0.08, P["dwood"])
    for k in range(5):
        x = -2.15 + k * 0.22
        b.cyl(x, -0.52, 0.2, 0.025, 1.9, P["dwood"], seg=6); b.cone(x, -0.52, 2.08, 0.06, 0.25, P["iron"], seg=6)
    b.cyl(1.7, -0.6, 0.0, 0.07, 1.4, P["dwood"], seg=8); b.box(1.7, -0.6, 0.85, 0.9, 0.08, 0.1, P["dwood"])    # dummy
    b.sphere(1.7, -0.6, 1.55, 0.2, P["hay"], sub=2); b.sphere(1.5, -0.7, 1.0, 0.28, P["red"], sub=2, sy=0.25)
    b.flag(-2.9, -2.4, 0.0, 1.1, 0.7, P["red"], P["dwood"], pole_h=3.4)
    b.flag(2.9, -2.4, 0.0, 1.1, 0.7, P["blue"], P["dwood"], pole_h=3.2, phase=1.5)
    return b.finish("barracks", None)


def archery_range():
    b = mk("archery_range"); P = pal(b)
    b.box(0, 0, 0, 3.6, 2.0, 0.25, P["wood"])
    for sx in (-1.6, 1.6):
        for sy in (-0.8, 0.8):
            b.box(sx, sy, 0.25, 0.18, 0.18, 2.1, P["dwood"])
    b.box(0, -0.8, 2.3, 3.7, 0.2, 0.2, P["dwood"]); b.box(0, 0.8, 2.3, 3.7, 0.2, 0.2, P["dwood"])
    b.gable_roof(0, 0, 2.4, 2.2, 3.8, 1.2, 0.3, 0.22, P["thatch"], None, rot=math.pi / 2, end_over=0.3)
    b.box(0, 0.78, 0.25, 3.1, 0.12, 1.0, P["wood"])
    b.box(-0.6, -0.2, 0.25, 1.4, 0.35, 0.5, P["dwood"])
    for k in range(4):
        b.cyl(1.0 + 0.12 * k, -0.4, 0.25, 0.06, 0.55, P["dwood"], seg=8)
    tmat = b.mat_obj("target", sl.mat_stripes("target_%s" % b.id, (0.85, 0.15, 0.12), (0.97, 0.94, 0.86), freq=3.2, axis="X"))
    for i, tx in enumerate((-2.9, -1.6, 2.6)):
        ty = -1.7 - 0.5 * (i % 2)
        b.box(tx - 0.45, ty, 0.0, 0.1, 0.1, 1.6, P["dwood"], ry=0.2); b.box(tx + 0.45, ty, 0.0, 0.1, 0.1, 1.6, P["dwood"], ry=-0.2)
        b.sphere(tx, ty - 0.1, 1.45, 0.62, tmat, sub=3, sy=0.14)
        b.sphere(tx, ty - 0.2, 1.45, 0.1, P["red"], sub=2, sy=0.3)
    for k in range(3):
        b.box(3.2, -0.2 + k * 0.5, 0.0, 0.75, 0.45, 0.4, P["hay"])
    b.flag(-2.0, 0.9, 0.0, 1.0, 0.6, P["blue"], P["dwood"], pole_h=3.6)
    return b.finish("archery_range", None)


def griffin_roost():
    b = mk("griffin_roost"); P = pal(b)
    rng = random.Random(11)
    rings, seg = 14, 18
    vr = []
    for r_i in range(rings + 1):
        k = r_i / rings
        R = 2.35 * (1 - k) ** 0.8 + 0.85 * (1 - (1 - k) ** 2) * 0.35 + 0.35
        if r_i >= rings - 2:
            R = 1.15 + 0.5 * (r_i - (rings - 2))              # flared nest shelf
        row = []
        for j in range(seg):
            a = j / seg * math.tau
            jit = 1 + 0.16 * math.sin(a * 3 + k * 9) + 0.08 * math.sin(a * 7 + k * 21) + rng.uniform(-0.05, 0.05)
            row.append(b.bm.verts.new((math.cos(a) * R * jit, math.sin(a) * R * jit, k * 4.6 + 0.18 * math.sin(a * 5 + k * 6))))
        vr.append(row)
    for r_i in range(rings):
        for j in range(seg):
            f = b.bm.faces.new((vr[r_i][j], vr[r_i][(j + 1) % seg], vr[r_i + 1][(j + 1) % seg], vr[r_i + 1][j])); f.material_index = P["rock"]
    cap = b.bm.faces.new(vr[-1][::-1]); cap.material_index = P["rock"]
    # nest
    top = 4.65
    for i in range(70):
        a = rng.random() * math.tau; rr = rng.uniform(0.2, 1.6)
        b.box(math.cos(a) * rr * 0.9, math.sin(a) * rr * 0.9, top + rng.uniform(0, 0.25), rng.uniform(1.0, 1.9), 0.06, 0.06, P["dwood"], rz=rng.random() * math.tau, ry=rng.uniform(-0.3, 0.3))
    for i in range(36):
        a = i / 36 * math.tau
        b.box(math.cos(a) * 1.55, math.sin(a) * 1.55, top + 0.2 + 0.1 * (i % 3), 0.6, 0.08, 0.08, P["wood"], rz=a + math.pi / 2)
    for i, (ex, ey) in enumerate(((0.2, -0.2), (-0.35, 0.2))):
        b.sphere(ex, ey, top + 0.45, 0.3, P["plaster"], sub=3, sz=1.25)
    # scaffolding platform + perch beams
    b.box(-2.3, -0.5, 2.2, 1.8, 1.4, 0.15, P["wood"])
    for sx in (-3.1, -1.6):
        b.box(sx, -1.1, 0.0, 0.14, 0.14, 2.2, P["dwood"])
    b.box(-2.35, -1.15, 2.8, 1.8, 0.07, 0.07, P["dwood"]); b.box(-2.35, -1.15, 3.2, 1.8, 0.07, 0.07, P["dwood"])
    b.box(1.6, -0.6, 3.4, 3.0, 0.2, 0.2, P["dwood"], rz=0.25); b.box(2.9, -0.8, 3.4, 0.16, 0.16, 1.2, P["dwood"])
    b.flag(0, 0, 4.8, 1.2, 0.7, P["blue"], P["dwood"], pole_h=2.2)
    b.box(-0.2, -2.2, 0.0, 0.1, 0.1, 0.1, P["rock"])
    return b.finish("griffin_roost", None, bevel=0.0)


def hart_glade():
    b = mk("hart_glade"); P = pal(b)
    rng = random.Random(4)
    b.cyl(0, 0.3, 0.0, 2.9, 0.12, b.mi("moss", "grass_meadow.png", (0.55, 0.85, 0.45), tile=2.0), seg=28)
    b.cyl(0, 0.3, 0.12, 1.25, 0.06, b.mat_obj("pool", sl.mat_water("pool_%s" % b.id, (0.12, 0.45, 0.55))), seg=24)
    for i in range(7):
        a = i / 7 * math.tau + 0.2
        x, y = math.cos(a) * 2.45, math.sin(a) * 1.6 + 0.3
        h = rng.uniform(4.4, 5.6)
        b.cyl(x, y, 0.0, 0.2, h, P["birch"], seg=10, r2=0.1)
        for k in range(4):
            c = b.sphere(x + rng.uniform(-0.5, 0.5), y + rng.uniform(-0.4, 0.4), h - 0.3 + rng.uniform(-0.2, 0.7), rng.uniform(0.7, 1.05), P["leaf"], sub=3, sz=0.8)
    for i, a in enumerate((0.4, 2.3, 4.3)):
        x, y = math.cos(a) * 0.85, math.sin(a) * 0.5 + 0.3
        b.box(x, y, 0.1, 0.5, 0.35, 1.5 + 0.3 * i, P["stone_d"], rz=a, ry=0.07 * (i - 1))
        b.box(x, y - 0.2, 0.55, 0.12, 0.05, 0.7, P["crystal"], rz=a)
    for k in range(14):
        a = rng.random() * math.tau; r = rng.uniform(0.3, 2.6)
        b.sphere(math.cos(a) * r, math.sin(a) * r * 0.7 + 0.3, rng.uniform(1.0, 3.8), 0.06, P["crystal"], sub=1)
    b.sphere(0, 0.3, 0.5, 0.35, P["stone_d"], sub=2, sz=0.8)
    return b.finish("hart_glade", None, bevel=0.0)


def keep():
    px, by, wpx, mw = KEEP
    b = Builder("keep", px, by, wpx, mw); P = pal(b)
    Wk, Dk, Hw, T = 14.0, 8.5, 3.2, 0.9
    gate = 1.7
    # curtain walls with a gate gap in the front
    for sx, w in ((-1, Wk / 2 - gate), (1, Wk / 2 - gate)):
        b.box(sx * (gate + (Wk / 2 - gate) / 2), -Dk / 2, 0, Wk / 2 - gate, T, Hw, P["stone"])
    b.box(0, -Dk / 2, 2.5, gate * 2 + 0.6, T, 1.4, P["stone"])
    b.box(0, -Dk / 2 + 0.1, 0.0, gate * 2 - 0.3, 0.4, 2.4, P["dglass"])
    for k in range(7):
        b.box(-gate + 0.3 + k * (gate * 2 - 0.6) / 6, -Dk / 2 - 0.05, 0.0, 0.07, 0.1, 2.4, P["iron"])
    b.box(0, -Dk / 2 - 0.05, 1.5, gate * 2 - 0.4, 0.1, 0.07, P["iron"]); b.box(0, -Dk / 2 - 0.05, 0.8, gate * 2 - 0.4, 0.1, 0.07, P["iron"])
    b.box(0, Dk / 2, 0, Wk, T, Hw, P["stone"])
    for sx in (-1, 1):
        b.box(sx * Wk / 2, 0, 0, T, Dk, Hw, P["stone"])
    # crenellations
    def merlons(x0, y0, x1, y1, z):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) / 0.75)
        for i in range(n):
            t = (i + 0.5) / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            horiz = abs(x1 - x0) > abs(y1 - y0)
            b.box(x, y, z, 0.42 if horiz else T, T if horiz else 0.42, 0.5, P["stone"])
    merlons(-Wk / 2, -Dk / 2, -gate - 0.4, -Dk / 2, Hw); merlons(gate + 0.4, -Dk / 2, Wk / 2, -Dk / 2, Hw)
    merlons(-Wk / 2, Dk / 2, Wk / 2, Dk / 2, Hw); merlons(-Wk / 2, -Dk / 2, -Wk / 2, Dk / 2, Hw); merlons(Wk / 2, -Dk / 2, Wk / 2, Dk / 2, Hw)
    # gatehouse towers
    for sx in (-1, 1):
        x = sx * (gate + 1.1)
        b.box(x, -Dk / 2 - 0.1, 0, 2.2, 2.2, 5.0, P["stone"]); b.box(x, -Dk / 2 - 0.1, 5.0, 2.5, 2.5, 0.25, P["stone_d"])
        b.hip_roof(x, -Dk / 2 - 0.1, 5.2, 2.3, 2.3, 1.9, 0.3, P["tile_red"])
        b.window(x, -Dk / 2 - 1.22, 3.3, 0.45, 0.8, P["stone_d"], P["glass"])
        b.flag(x, -Dk / 2 - 0.1, 7.0, 1.1, 0.7, P["blue"], P["dwood"], pole_h=1.5, phase=sx)
    # corner round towers
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * Wk / 2, sy * Dk / 2
            b.cyl(x, y, 0, 1.45, 4.8, P["stone"], seg=22)
            b.cyl(x, y, 4.8, 1.65, 0.3, P["stone_d"], seg=22)
            b.cone(x, y, 5.1, 1.75, 3.0, P["slate"] if sy > 0 else P["tile_red"], seg=22, flare=1.0)
            b.sphere(x, y, 8.15, 0.14, P["gold"])
            for k in range(3):
                a = (k - 1) * 0.5 + (math.pi * 1.5 if sy < 0 else math.pi / 2)
                b.box(x + math.cos(a) * 1.46, y + math.sin(a) * 1.46, 2.9, 0.3, 0.08, 0.8, P["glass"], rz=a + math.pi / 2)
    # inner buildings
    b.box(0, 1.2, 0, 5.2, 3.8, 4.8, P["stone"]); b.box(0, 1.2, 4.8, 5.5, 4.1, 0.25, P["stone_d"])
    b.hip_roof(0, 1.2, 5.0, 5.3, 3.9, 2.6, 0.4, P["tile_red"])
    for sx in (-2.0, 2.0):
        b.cyl(sx, -0.5, 0, 0.85, 5.6, P["stone"], seg=16); b.cone(sx, -0.5, 5.6, 1.05, 2.2, P["slate"], seg=16)
        b.window(sx, -1.34, 3.2, 0.01, 0.01, P["stone_d"], P["glass"])
    lit_windows(b, P, (-1.5, 0, 1.5), 2.8, 0.5, 0.9, -0.72)
    b.cyl(0, 1.2, 7.4, 0.04, 2.2, P["gold"], seg=8)
    b.flag(0, 1.2, 7.4, 1.6, 0.9, P["blue"], P["gold"], pole_h=1.8)
    for (hx, hy, hw, hd) in ((-4.3, 1.8, 2.6, 3.0), (4.3, 1.8, 2.6, 3.0)):
        b.box(hx, hy, 0, hw, hd, 2.0, P["plaster"]); b.gable_roof(hx, hy, 2.0, hw, hd, 1.4, 0.35, 0.22, P["thatch"], P["plaster"])
        b.timber_front(hx - hw / 2, hx + hw / 2, 0.2, 2.0, hy - hd / 2 - 0.02, P["dwood"], step=1.3)
    b.cyl(-3.0, -1.0, 0, 0.0001 + 0.8, 2.6, P["wood"], seg=12); b.cone(-3.0, -1.0, 2.6, 1.0, 1.4, P["thatch"], seg=12)
    b.box(3.0, -1.2, 0.0, 1.4, 1.1, 1.3, P["wood"]); b.box(3.0, -1.2, 1.3, 1.6, 1.3, 0.14, P["thatch"])
    return b.finish("keep", None, bevel=0.03)


def plots():
    for bid, (px, by, wpx, mw, row) in SLOTS.items():
        b = Builder("plot_" + bid, px, by, wpx, mw); P = pal(b)
        b.box(0, 0, 0, mw * 0.98, mw * 0.78, 0.14, P["cobble"])
        b.box(0, -mw * 0.39 - 0.06, 0.0, mw * 1.02, 0.14, 0.2, P["stone_d"]); b.box(0, mw * 0.39 + 0.06, 0.0, mw * 1.02, 0.14, 0.2, P["stone_d"])
        for sx in (-1, 1):
            b.box(sx * (mw * 0.5), 0, 0.0, 0.14, mw * 0.78, 0.2, P["stone_d"])
            for sy in (-1, 1):
                x, y = sx * mw * 0.5, sy * mw * 0.39
                b.box(x, y, 0.0, 0.2, 0.2, 0.9, P["dwood"]); b.sphere(x, y, 0.95, 0.12, P["gold"], sub=2)
        o = b.finish("plot_" + bid, None, bevel=0.02)
        grp("plot_" + bid).append(o)


# ------------------------------------------------------------------------------------------------ landscape
def landscape(seed=7):
    sc = sl.scene()
    rng = random.Random(seed)
    sl.build_world(sun_az_deg=40.0, sun_el_deg=14.0)
    sl.make_camera()
    # ground
    gmat = sl.rc.make_textured_mat("ground", "grass_meadow.png", tint=(0.78, 0.92, 0.55, 1.0), scale=(0.16, 0.16, 0.16), roughness=0.95,
                                    bump_strength=0.35, ao_strength=0.0)
    g = sl.make_plane("ground", 900, 330, (0, 20, 0), gmat)
    GROUPS.setdefault("base", []).append(g)
    catcher = sl.make_plane("catcher", 400, 200, (0, -20, 0.0), sl.mat_simple("catch_mat", (0.3, 0.45, 0.2)))
    catcher.is_shadow_catcher = True
    GROUPS["catcher"] = [catcher]
    # mountains + lake
    tmat = sl.mat_terrain("terrain_far")

    def hfn(X, Y):
        r = sl._ridged(X, Y, 5, octaves=7, base_freq=0.0032)
        m = sl.smoothstep(110, 330, Y)
        far = sl.smoothstep(260, 900, Y)
        bay = np.exp(-(((X - 190) / 150.0) ** 2 + ((Y - 420) / 260.0) ** 2) * 1.0)
        z = m * (6 + 14 * r) + far * 52 * (r * r * 0.9 + 0.1) * (1.0 + 0.25 * np.sin(X * 0.004))
        z = z - bay * 62 * far - 5.0 * m * bay
        return z
    terrain = sl.make_terrain("terrain", -1100, 1100, 100, 1300, 620, 300, hfn, tmat, z_off=-0.05)
    GROUPS["base"].append(terrain)
    water = sl.make_plane("lake", 3000, 1400, (0, 800, -3.2), sl.mat_water("lake", (0.10, 0.34, 0.52)))
    GROUPS["base"].append(water)
    # road (polyline ribbon from the foreground to the fortress gate)
    rmat = sl.rc.make_textured_mat("road", "cobblestone.png", tint=(1.0, 0.95, 0.85, 1.0), scale=(0.35, 0.35, 0.35), roughness=0.9, bump_strength=0.8, ao_strength=0.0)
    ys0 = px_to_world(640, 360)[1]
    ys1 = px_to_world(640, 258)[1]
    pts = []
    n = 40
    for i in range(n + 1):
        t = i / n
        y = ys0 + (ys1 - ys0) * t
        cx = 5.0 * math.sin(t * 3.2) * (1 - t * 0.5) + 0.0
        wd = 2.5 + 0.35 * math.sin(t * 9)
        pts.append((cx - wd, y, cx + wd))
    verts, faces = [], []
    for i, (xa, y, xb) in enumerate(pts):
        verts += [(xa, y, 0.03), (xb, y, 0.03)]
    for i in range(n):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    me = bpy.data.meshes.new("road")
    me.from_pydata(verts, [], faces); me.update()
    ro = bpy.data.objects.new("road", me)
    sc.collection.objects.link(ro)
    ro.data.materials.append(rmat)
    GROUPS["base"].append(ro)
    # trees: shared meshes
    pine_mat = sl.rc.make_textured_mat("pine", "foliage_pine.png", tint=(0.34, 0.62, 0.34, 1.0), scale=(1.4, 1.4, 1.4), roughness=0.8, bump_strength=0.5, ao_strength=0.35, ao_distance=0.6)
    bark_mat = sl.rc.make_textured_mat("bark", "tree_bark.png", tint=(0.45, 0.35, 0.28, 1.0), scale=(2.0, 2.0, 2.0), ao_strength=0.2)
    oak_mat = sl.rc.make_textured_mat("oak", "foliage_oak.png", tint=(0.55, 0.85, 0.38, 1.0), scale=(1.6, 1.6, 1.6), roughness=0.75, bump_strength=0.5, ao_strength=0.35, ao_distance=0.6)
    pines = [sl.conifer_mesh("pine_%d" % i, 1.0, 0.30 + 0.03 * i, tiers=9 + i, seed=i + 2, mats=[bark_mat, pine_mat]) for i in range(3)]
    oaks = [sl.broadleaf_mesh("oak_%d" % i, 1.0, 0.36, seed=i + 3, mats=[bark_mat, oak_mat]) for i in range(2)]

    def forest(count, base_lo, base_hi, h_lo, h_hi, px_lo, px_hi, skip=None, mixoak=0.18, z=0.0, name="tree"):
        spots, meshes = [], []
        tries = 0
        while len(spots) < count and tries < count * 6:
            tries += 1
            px = rng.uniform(px_lo, px_hi)
            if skip and skip[0] < px < skip[1]:
                continue
            by_ = rng.uniform(base_lo, base_hi)
            wx, wy, d = px_to_world(px, by_)
            hh = rng.uniform(h_lo, h_hi) * d / F_PX
            spots.append((wx, wy, z, hh))
        objs = []
        for i, (wx, wy, zz, hh) in enumerate(spots):
            pool = oaks if rng.random() < mixoak else pines
            me = pool[rng.randrange(len(pool))]
            ob = bpy.data.objects.new("%s_%d" % (name, i), me)
            ob.location = (wx, wy, zz)
            ob.rotation_euler = (0, 0, rng.random() * math.tau)
            wide = rng.uniform(0.85, 1.25)
            ob.scale = (hh * wide, hh * wide, hh)
            sc.collection.objects.link(ob)
            objs.append(ob)
        return objs
    GROUPS["base"] += forest(150, 214, 232, 44, 82, -40, 1320, mixoak=0.1, name="far")
    GROUPS["base"] += forest(70, 238, 252, 70, 118, -40, 410, name="mid_l")
    GROUPS["base"] += forest(70, 238, 252, 70, 118, 870, 1320, name="mid_r")
    GROUPS["base"] += forest(10, 262, 284, 80, 120, 20, 60, mixoak=0.3, name="side_l")
    GROUPS["fg"] = []
    for (px, by_, hpx, w_) in ((-6, 372, 470, 0.85), (1286, 374, 480, 0.85)):
        wx, wy, d = px_to_world(px, by_)
        hh = hpx * d / F_PX
        me = pines[0] if px < 640 else pines[2]
        ob = bpy.data.objects.new("fg_%d" % px, me)
        ob.location = (wx, wy, 0)
        ob.scale = (hh * w_, hh * w_, hh)
        ob.rotation_euler = (0, 0, rng.random() * 6)
        sc.collection.objects.link(ob)
        GROUPS["fg"].append(ob)


# ------------------------------------------------------------------------------------------------ render driver
def set_visible(names):
    show = set()
    for n in names:
        for o in GROUPS.get(n, []):
            show.add(o)
    for objs in GROUPS.values():
        for o in objs:
            o.hide_render = o not in show


def grade(img, sat=1.12, con=1.06, bright=1.0):
    rgb = img.convert("RGB")
    a = img.getchannel("A") if img.mode == "RGBA" else None
    rgb = ImageEnhance.Color(rgb).enhance(sat)
    rgb = ImageEnhance.Contrast(rgb).enhance(con)
    rgb = ImageEnhance.Brightness(rgb).enhance(bright)
    if a is not None:
        rgb.putalpha(a)
        return rgb
    return rgb.convert("RGBA")


def set_border(objs, ss):
    from bpy_extras.object_utils import world_to_camera_view
    sc, cam = sl.scene(), sl.scene().camera
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            co = world_to_camera_view(sc, cam, o.matrix_world @ Vector(c))
            xs.append(co.x); ys.append(co.y)
    r = sc.render
    r.use_border = True
    r.use_crop_to_border = False
    r.border_min_x, r.border_max_x = max(0.0, min(xs) - 0.11), min(1.0, max(xs) + 0.03)
    r.border_min_y, r.border_max_y = max(0.0, min(ys) - 0.06), min(1.0, max(ys) + 0.04)


def render_to_image(path, ss=2):
    sc = sl.scene()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = Image.open(path).convert("RGBA")
    return im.resize((sl.PANO_W, sl.PANO_H), Image.LANCZOS) if ss != 1 else im


def build_all(only=None):
    landscape()
    for fn in (village_hall, town_hall, capitol, marketplace, stables, mage_guild, barracks, archery_range, griffin_roost, hart_glade):
        o = fn()
        GROUPS.setdefault(fn.__name__, []).append(o)
    GROUPS["keep"] = [keep()]
    plots()
    GROUPS["base"] += [o for k, v in GROUPS.items() if k.startswith("plot_") for o in v]


def main():
    mode = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = mode or ["preview"]
    t0 = time.time()
    preview = mode[0] == "preview"
    ss = 1 if preview else 2
    w, h = sl.PANO_W * ss, sl.PANO_H * ss
    sl.setup_render(w, h, samples=18 if preview else 36, transparent=False)
    build_all()
    scn = sl.scene()
    tmp = os.path.join("/tmp", "town_tmp.png")
    if preview:
        set_visible([k for k in GROUPS if k != "catcher"])
        im = grade(render_to_image(tmp, 1))
        im.convert("RGB").save(os.path.join(PREV, "town_panorama_preview.png"))
        print("preview done %.1fs" % (time.time() - t0))
        return
    only = set(mode[1:])
    layout = {}
    lay_path = os.path.join(OUT, "layout.json")
    if os.path.exists(lay_path):
        layout = json.load(open(lay_path))
    names = ["base", "fg", "keep"] + list(SLOTS.keys())
    for name in names:
        lname = {"base": "pano_base", "fg": "fg", "keep": "keep"}.get(name, "b_" + name)
        if only and lname not in only:
            continue
        t1 = time.time()
        if name == "base":
            scn.render.film_transparent = False
            scn.render.use_border = False
            set_visible(["base"])
        else:
            scn.render.film_transparent = True
            set_visible(["fg"] if name == "fg" else [name, "catcher"])
            set_border(GROUPS[name], ss)
        im = grade(render_to_image(tmp), sat=1.10 if name != "base" else 1.14)
        if name == "base":
            im.convert("RGB").save(os.path.join(OUT, "pano_base.png"), optimize=True)
            layout["pano_base"] = {"file": "pano_base.png", "x": 0, "y": 0, "w": sl.PANO_W, "h": sl.PANO_H}
        else:
            a = im.getchannel("A").point(lambda v: 255 if v > 10 else 0)
            bb = a.getbbox()
            if bb is None:
                print("EMPTY layer", lname)
                continue
            pad = 4
            bb = (max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))
            crop = im.crop(bb)
            fn = lname + ".png"
            crop.save(os.path.join(OUT, fn), optimize=True)
            layout[lname] = {"file": fn, "x": bb[0], "y": bb[1], "w": crop.width, "h": crop.height}
        print("layer %s %.1fs" % (lname, time.time() - t1))
        json.dump(layout, open(lay_path, "w"), indent=1)
    # flattened preview
    try:
        comp = Image.open(os.path.join(OUT, "pano_base.png")).convert("RGBA")
        order = ["b_hart_glade", "b_mage_guild", "b_capitol", "b_town_hall", "keep", "b_barracks", "b_archery_range", "b_griffin_roost",
                 "b_village_hall", "b_marketplace", "b_stables", "fg"]
        for k in order:
            if k in layout:
                L = layout[k]
                comp.alpha_composite(Image.open(os.path.join(OUT, L["file"])).convert("RGBA"), (L["x"], L["y"]))
        comp.convert("RGB").save(os.path.join(PREV, "town_panorama_flat.png"), optimize=True)
    except Exception as e:
        print("composite failed", e)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODELS, "town_valenhold.blend"))
    print("TOTAL %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
