"""
Dervish Castle Types + Desert Nature for Champions of Honor (v0.03).

Two castle types for the Dervish faction (both share the 4.5x4.5-tile Fortress footprint so they are
drop-in replacements for the Valenhold fortress on the map):

  castle_dervish_palace  - "Sultan's Palace of Sapphire Domes": whitewashed marble-and-plaster citadel,
                           zellige-tiled onion domes, four slender minarets with balconies and gold crescents,
                           horseshoe-arched iwan portal, reflecting pool, fountain and date palms.
  castle_dervish_kasbah  - "Kasbah of the Wandering Winds": rugged adobe mudbrick fortress with battered
                           tapering towers, projecting palm-beam 'toron' ends, carved-cedar gate tower,
                           wind-catcher tower, whitewashed mosque dome, striped bazaar awnings, oasis well.

Desert nature (assets/sprites/nature): palm_1, palm_2 (2D alpha-cutout frond cards over curved ringed
trunks) and sandstone_boulder_1/2.

Sources are archived to assets_src/models/dervish_castles.blend.
"""
import os
import sys
import math
import json
import random
import bpy
import bmesh
from mathutils import Vector, Euler, noise
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (  # noqa: E402
    clear_scene, setup_uniform_lighting, create_shadow_catcher, setup_iso_camera,
    make_textured_mat, make_leaf_card_mat, set_smooth, save_blend, postprocess_sprite, SPRITES_DIR,
)
from build_structures import add_prim, link_to, add_pitched_roof, STRUCT_DIR  # noqa: E402
from build_hero import create_loft_mesh  # noqa: E402
from build_dervish import ring, empty  # noqa: E402

NATURE_DIR = os.path.join(SPRITES_DIR, "nature")
os.makedirs(NATURE_DIR, exist_ok=True)
TAU = math.tau


def make_mats():
    m = {}
    m["plaster"] = make_textured_mat("Dc_Plaster", "white_plaster.png", tint=(1.0, 0.97, 0.92, 1.0), roughness=0.82,
                                     scale=(1.3, 1.3, 1.3), bump_strength=0.22, ao_strength=0.5)
    m["sandstone"] = make_textured_mat("Dc_Sandstone", "sandstone_tan.png", tint=(1.0, 0.94, 0.84, 1.0), roughness=0.84,
                                       scale=(1.3, 1.3, 1.3), bump_strength=0.3, ao_strength=0.5)
    m["red_rock"] = make_textured_mat("Dc_RedRock", "sandstone_red.png", tint=(1.0, 0.92, 0.86, 1.0), roughness=0.9,
                                      scale=(1.0, 1.0, 1.0), bump_strength=0.4, ao_strength=0.55)
    m["mud"] = make_textured_mat("Dc_Mudbrick", "mudbrick.png", tint=(1.0, 0.93, 0.84, 1.0), roughness=0.9,
                                 scale=(1.1, 1.1, 1.1), bump_strength=0.38, ao_strength=0.55)
    m["blue"] = make_textured_mat("Dc_ZelligeBlue", "zellige_blue.png", tint=(1.0, 1.0, 1.0, 1.0), roughness=0.2,
                                  scale=(1.6, 1.6, 1.6), bump_strength=0.08, ao_strength=0.35, rim_boost=0.1)
    m["green"] = make_textured_mat("Dc_ZelligeGreen", "zellige_green.png", tint=(1.0, 1.0, 1.0, 1.0), roughness=0.2,
                                   scale=(1.8, 1.8, 1.8), bump_strength=0.08, ao_strength=0.35, rim_boost=0.1)
    m["gold"] = make_textured_mat("Dc_Gold", "gold_arabesque.png", tint=(1.0, 0.92, 0.7, 1.0), roughness=0.25,
                                  metallic=0.95, scale=(3.0, 3.0, 3.0), bump_strength=0.15, ao_strength=0.3)
    m["cedar"] = make_textured_mat("Dc_Cedar", "carved_cedar.png", tint=(1.0, 0.9, 0.8, 1.0), roughness=0.6,
                                   scale=(2.0, 2.0, 2.0), bump_strength=0.3, ao_strength=0.45)
    m["beam"] = make_textured_mat("Dc_PalmBeam", "palm_bark.png", tint=(0.8, 0.62, 0.48, 1.0), roughness=0.8,
                                  scale=(2.0, 2.0, 2.0), bump_strength=0.3, ao_strength=0.4)
    m["dark"] = make_textured_mat("Dc_ArchDark", None, tint=(0.07, 0.045, 0.04, 1.0), roughness=0.9, ao_strength=0.0)
    m["glow"] = make_textured_mat("Dc_WindowGlow", None, tint=(1.0, 0.7, 0.3, 1.0), roughness=0.6, ao_strength=0.0,
                                  emission_color=(1.0, 0.62, 0.2), emission_strength=5.0)
    m["water"] = make_textured_mat("Dc_Water", "water_azure.png", tint=(0.6, 0.95, 1.05, 1.0), roughness=0.05,
                                   scale=(1.0, 1.0, 1.0), bump_strength=0.05, ao_strength=0.0)
    m["saffron"] = make_textured_mat("Dc_Saffron", "silk_saffron.png", tint=(1, 1, 1, 1), roughness=0.5,
                                     scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.35)
    m["teal_silk"] = make_textured_mat("Dc_TealSilk", "silk_teal.png", tint=(1, 1, 1, 1), roughness=0.5,
                                       scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.35)
    m["ivory"] = make_textured_mat("Dc_IvorySilk", "silk_ivory.png", tint=(1, 1, 1, 1), roughness=0.5,
                                   scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.35)
    m["bark"] = make_textured_mat("Dc_PalmBark", "palm_bark.png", tint=(1.0, 0.95, 0.9, 1.0), roughness=0.85,
                                  scale=(2.5, 2.5, 2.5), bump_strength=0.4, ao_strength=0.5)
    m["frond"] = make_leaf_card_mat("Dc_PalmFrond", "palm_frond.png", tint=(1.0, 1.05, 0.95, 1.0))
    m["carpet"] = make_textured_mat("Dc_Carpet", "persian_carpet.png", use_uv=True, roughness=0.9, ao_strength=0.2,
                                    bump_strength=0.1)
    return m


# ---------------------------------------------------------------------------
# reusable architectural parts
# ---------------------------------------------------------------------------
def onion_dome(name, c, r, h, mat, col, tip_mat=None, m=None, n=28):
    ts = (0.0, 0.07, 0.18, 0.32, 0.47, 0.62, 0.75, 0.86, 0.94, 1.0)
    rs = (0.80, 0.97, 1.0, 0.93, 0.76, 0.54, 0.33, 0.17, 0.07, 0.012)
    rings = [ring((c[0], c[1], c[2] + t * h), (0, 0, 1), r * k, n=n) for t, k in zip(ts, rs)]
    create_loft_mesh(name, rings, col, mat, None, subsurf=1)
    if m:
        add_prim('sphere', name + "_Ball", (c[0], c[1], c[2] + h + 0.015), (0.035, 0.035, 0.035), col, m["gold"])
        add_prim('cyl', name + "_Spire", (c[0], c[1], c[2] + h + 0.10), (0.008, 0.008, 0.09), col, m["gold"])
        add_prim('torus', name + "_Crescent", (c[0], c[1], c[2] + h + 0.20), (1, 1, 1), col, m["gold"],
                 rot=(math.pi / 2, 0, math.radians(-45)), maj=0.045, min=0.011, mseg=18, nseg=6)


def minaret(name, x, y, h, r, col, m, cap):
    add_prim('cube', name + "_Foot", (x, y, 0.22), (r * 1.55, r * 1.55, 0.22), col, m["sandstone"], smooth=False, bevel=0.02)
    shaft = [ring((x, y, z), (0, 0, 1), rr, n=20) for z, rr in ((0.40, r * 1.12), (h * 0.5, r), (h * 0.74, r * 0.88))]
    create_loft_mesh(name + "_Shaft", shaft, col, m["plaster"], None, subsurf=0)
    for k, zz in enumerate((0.62, h * 0.38, h * 0.62)):
        add_prim('cyl', f"{name}_Band{k}", (x, y, zz), (r * 1.2, r * 1.2, 0.07), col, m["blue"], verts=20)
    zb = h * 0.76
    add_prim('cyl', name + "_Balcony", (x, y, zb), (r * 1.85, r * 1.85, 0.035), col, m["sandstone"], verts=20)
    add_prim('torus', name + "_Rail", (x, y, zb + 0.07), (1, 1, 1), col, m["gold"], maj=r * 1.8, min=0.012, mseg=22, nseg=6)
    for k in range(10):
        a = k / 10 * TAU
        add_prim('cyl', f"{name}_Bal{k}", (x + math.cos(a) * r * 1.75, y + math.sin(a) * r * 1.75, zb + 0.06),
                 (0.011, 0.011, 0.055), col, m["plaster"], verts=6)
    top = [ring((x, y, z), (0, 0, 1), rr, n=20) for z, rr in ((zb, r * 0.8), (h * 0.9, r * 0.74), (h * 0.9 + 0.01, r * 1.0))]
    create_loft_mesh(name + "_Lantern", top, col, m["plaster"], None, subsurf=0)
    add_prim('cyl', name + "_LanternGlow", (x, y, zb + 0.14), (r * 0.82, r * 0.82, 0.05), col, m["glow"], verts=14)
    onion_dome(name + "_Cap", (x, y, h * 0.9), r * 1.15, 0.42, cap, col, m=m)


def arch_opening(name, face, c, w, h, col, m, trim="gold", glow=False, depth=0.05):
    """Horseshoe/pointed arch opening on a wall facing +X ('x') or -Y ('y'), centred at c=(x,y,z_bottom)."""
    x, y, zb = c
    dark = m["glow"] if glow else m["dark"]
    if face == 'x':
        add_prim('cube', name + "_Rec", (x, y, zb + h * 0.35), (depth, w / 2, h * 0.35), col, dark, smooth=False)
        add_prim('cyl', name + "_Cap", (x, y, zb + h * 0.70), (w / 2, w / 2, depth), col, dark, rot=(0, math.pi / 2, 0), verts=20)
        add_prim('torus', name + "_Frame", (x + depth * 0.4, y, zb + h * 0.70), (1, 1, 1), col, m[trim],
                 rot=(0, math.pi / 2, 0), maj=w / 2 + 0.01, min=0.014, mseg=20, nseg=6)
        for sy in (-1, 1):
            add_prim('cube', f"{name}_Jamb{sy}", (x + depth * 0.4, y + sy * (w / 2 + 0.01), zb + h * 0.35), (0.018, 0.014, h * 0.35), col, m[trim], smooth=False)
    else:
        add_prim('cube', name + "_Rec", (x, y, zb + h * 0.35), (w / 2, depth, h * 0.35), col, dark, smooth=False)
        add_prim('cyl', name + "_Cap", (x, y, zb + h * 0.70), (w / 2, w / 2, depth), col, dark, rot=(math.pi / 2, 0, 0), verts=20)
        add_prim('torus', name + "_Frame", (x, y - depth * 0.4, zb + h * 0.70), (1, 1, 1), col, m[trim],
                 rot=(math.pi / 2, 0, 0), maj=w / 2 + 0.01, min=0.014, mseg=20, nseg=6)
        for sx in (-1, 1):
            add_prim('cube', f"{name}_Jamb{sx}", (x + sx * (w / 2 + 0.01), y - depth * 0.4, zb + h * 0.35), (0.014, 0.018, h * 0.35), col, m[trim], smooth=False)


def merlons(prefix, col, mat, wall_len, wall_h, pointed=True, skip_gate=0.55):
    for i in range(-5, 6):
        pos = i * 0.38
        for tag, loc in (("NW", (-wall_len - 0.08, pos)), ("NE", (pos, wall_len + 0.08)), ("SW", (pos, -wall_len - 0.08)),
                         ("SE", (wall_len + 0.08, pos))):
            if tag == "SE" and abs(pos) < skip_gate:
                continue
            if abs(loc[0]) > wall_len + 0.3 or abs(loc[1]) > wall_len + 0.3:
                continue
            if pointed:
                add_prim('cone', f"{prefix}_M{tag}{i}", (loc[0], loc[1], wall_h + 0.11), (1, 1, 1), col, mat,
                         r1=0.095, r2=0.0, depth=0.22, verts=4, rot=(0, 0, math.pi / 4), smooth=False)
            else:
                add_prim('cube', f"{prefix}_M{tag}{i}", (loc[0], loc[1], wall_h + 0.10), (0.09, 0.09, 0.09), col, mat, smooth=False)


# ---------------------------------------------------------------------------
# palms & rocks
# ---------------------------------------------------------------------------
def frond_mesh(name, col, mat, length, width, droop, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    rows, cols = 9, 3
    grid = []
    for i in range(rows):
        t = i / (rows - 1)
        x = length * t
        z = length * (0.52 * t - droop * t * t)
        w = width * (0.35 + 0.65 * math.sin(min(1.0, t * 1.15 + 0.1) * math.pi * 0.62 + 0.2))
        grid.append([bm.verts.new((x, w * (j / (cols - 1) - 0.5) * 2.0, z)) for j in range(cols)])
    uv = bm.loops.layers.uv.new("UVMap")
    for i in range(rows - 1):
        for j in range(cols - 1):
            f = bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
            for loop, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uv].uv = (jj / (cols - 1), 1.0 - ii / (rows - 1))
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    return obj


def build_palm(col, m, loc, height=2.3, lean=0.35, yaw=0.0, seed=1, scale=1.0, nfronds=10):
    rnd = random.Random(seed)
    root = empty(f"Palm_{seed}", loc, col)
    root.rotation_euler = Euler((0, 0, yaw))
    root.scale = (scale, scale, scale)
    rings = []
    N = 14
    prev = None
    for i in range(N + 1):
        t = i / N
        c = Vector((lean * t * t * height * 0.5, 0.0, height * t))
        d = Vector((lean * t * height, 0, height)).normalized()
        r = (0.085 - 0.032 * t) * (1.10 if i % 2 == 0 else 0.96)
        rings.append(ring(c, d, r, n=14))
    create_loft_mesh(f"Palm{seed}_Trunk", rings, col, m["bark"], root, subsurf=0)
    top = Vector((lean * height * 0.5, 0, height))
    add_prim('sphere', f"Palm{seed}_Crown", tuple(top), (0.075, 0.075, 0.06), col, m["bark"], root)
    for k in range(5):
        a = k / 5 * TAU
        add_prim('sphere', f"Palm{seed}_Date{k}", (top.x + math.cos(a) * 0.07, math.sin(a) * 0.07, top.z - 0.07),
                 (0.028, 0.028, 0.04), col, m["beam"], root)
    for k in range(nfronds):
        a = k / nfronds * TAU + rnd.uniform(-0.15, 0.15)
        pitch = rnd.uniform(0.15, 0.85) if k % 2 else rnd.uniform(0.55, 1.1)
        L = rnd.uniform(1.15, 1.45) * (0.8 if k % 3 == 0 else 1.0)
        fo = frond_mesh(f"Palm{seed}_Frond{k}", col, m["frond"], L, 0.42, rnd.uniform(0.62, 0.95), root)
        fo.location = (top.x, 0, top.z + 0.02)
        fo.rotation_euler = Euler((0, -pitch, a))
    return root


def build_boulder(col, m, loc, seed, size=0.55):
    rnd = random.Random(seed)
    root = empty(f"Boulder_{seed}", loc, col)
    for k, (dx, dy, s, hs) in enumerate(((0, 0, 1.0, 0.8), (0.42, 0.2, 0.62, 0.7), (-0.28, 0.36, 0.5, 0.9))):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, location=(dx * size * 1.3, dy * size * 1.3, size * s * hs * 0.55))
        o = bpy.context.active_object
        o.name = f"Boulder{seed}_{k}"
        for v in o.data.vertices:
            p = v.co
            n = noise.noise(Vector((p.x * 2.2 + seed * 3 + k, p.y * 2.2, p.z * 2.2)))
            v.co = Vector((p.x * (1 + 0.28 * n), p.y * (1 + 0.28 * n), p.z * (1 + 0.28 * n)))
            v.co.z = v.co.z if v.co.z > -0.55 else -0.55
        o.scale = (size * s * 1.15, size * s, size * s * hs)
        o.data.materials.append(m["red_rock"])
        set_smooth(o, True)
        link_to(o, col, root)
    return root


# ---------------------------------------------------------------------------
# CASTLE TYPE I — Sultan's Palace of Sapphire Domes
# ---------------------------------------------------------------------------
def build_palace(col, m):
    add_prim('cube', "Palace_Yard", (0, 0, 0.05), (2.25, 2.25, 0.06), col, m["sandstone"], smooth=False)
    W, H, T = 2.02, 0.62, 0.20
    walls = [("NW", (-W, 0, H / 2), (T, W, H / 2)), ("NE", (0, W, H / 2), (W, T, H / 2)),
             ("SW", (0, -W, H / 2), (W, T, H / 2)),
             ("SEL", (W, -1.28, H / 2), (T, 0.74, H / 2)), ("SER", (W, 1.28, H / 2), (T, 0.74, H / 2))]
    for n, loc, sc in walls:
        add_prim('cube', "PW_" + n, loc, sc, col, m["plaster"], smooth=False, bevel=0.02)
        add_prim('cube', "PWBase_" + n, (loc[0], loc[1], 0.1), (sc[0] + 0.05, sc[1] + 0.05, 0.1), col, m["sandstone"], smooth=False)
        add_prim('cube', "PWBand_" + n, (loc[0] + (0.0 if n in ("NE", "SW") else 0.0), loc[1], H - 0.07),
                 (sc[0] + 0.012, sc[1] + 0.012, 0.045), col, m["blue"], smooth=False)
    merlons("PM", col, m["plaster"], W, H)
    # blind arches along the two visible outer walls
    for i, yy in enumerate((-1.7, -1.1, 1.1, 1.7)):
        arch_opening(f"PWinX{i}", 'x', (W + T + 0.01, yy, 0.12), 0.26, 0.40, col, m, glow=True, depth=0.015)
    for i, xx in enumerate((-1.4, -0.7, 0.0, 0.7, 1.4)):
        arch_opening(f"PWinY{i}", 'y', (xx, -W - T - 0.01, 0.12), 0.26, 0.40, col, m, glow=True, depth=0.015)

    # Gate: two piers, horseshoe arch, dome, golden doors
    for sy in (-1, 1):
        add_prim('cube', f"PGatePier{sy}", (W + 0.02, sy * 0.60, 0.50), (0.30, 0.20, 0.50), col, m["plaster"], smooth=False, bevel=0.02)
        add_prim('cube', f"PGateBand{sy}", (W + 0.02, sy * 0.60, 0.86), (0.31, 0.21, 0.04), col, m["blue"], smooth=False)
        onion_dome(f"PGateDome{sy}", (W + 0.02, sy * 0.60, 1.0), 0.19, 0.36, m["blue"], col, m=m)
    add_prim('cube', "PGateLintel", (W + 0.02, 0, 0.96), (0.30, 0.42, 0.10), col, m["plaster"], smooth=False)
    arch_opening("PGate", 'x', (W + 0.34, 0, 0.0), 0.62, 0.78, col, m, depth=0.06)
    add_prim('cube', "PGateDoorL", (W + 0.30, -0.18, 0.34), (0.02, 0.17, 0.34), col, m["cedar"], smooth=False)
    add_prim('cube', "PGateDoorR", (W + 0.30, 0.18, 0.34), (0.02, 0.17, 0.34), col, m["cedar"], smooth=False)

    # four minarets
    for i, (x, y, h) in enumerate(((-2.06, 2.06, 2.55), (2.06, 2.06, 2.0), (-2.06, -2.06, 2.0), (2.06, -2.06, 2.15))):
        minaret(f"Minaret{i}", x, y, h, 0.17, col, m, m["green"] if i % 2 else m["blue"])

    # main palace block with great blue dome & four corner cupolas
    px, py = -0.55, 0.20
    add_prim('cube', "Palace_Block", (px, py, 0.50), (0.82, 0.82, 0.50), col, m["plaster"], smooth=False, bevel=0.03)
    add_prim('cube', "Palace_BlockBase", (px, py, 0.10), (0.90, 0.90, 0.10), col, m["sandstone"], smooth=False)
    add_prim('cube', "Palace_BlockBand", (px, py, 0.98), (0.85, 0.85, 0.045), col, m["blue"], smooth=False)
    add_prim('cube', "Palace_BlockCrown", (px, py, 1.05), (0.87, 0.87, 0.03), col, m["gold"], smooth=False)
    add_prim('cyl', "Palace_Drum", (px, py, 1.20), (0.58, 0.58, 0.15), col, m["plaster"], verts=32)
    for k in range(12):
        a = k / 12 * TAU
        add_prim('cube', f"Palace_DrumWin{k}", (px + math.cos(a) * 0.585, py + math.sin(a) * 0.585, 1.22), (0.012, 0.045, 0.06),
                 col, m["glow"], rot=(0, 0, a), smooth=False)
    onion_dome("Palace_GreatDome", (px, py, 1.33), 0.60, 0.92, m["blue"], col, m=m, n=40)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = px + sx * 0.92, py + sy * 0.92
            add_prim('cube', f"Palace_Pav{sx}{sy}", (cx, cy, 0.34), (0.34, 0.34, 0.34), col, m["plaster"], smooth=False, bevel=0.02)
            add_prim('cube', f"Palace_PavBand{sx}{sy}", (cx, cy, 0.66), (0.355, 0.355, 0.03), col, m["green"], smooth=False)
            onion_dome(f"Palace_Cupola{sx}{sy}", (cx, cy, 0.70), 0.27, 0.46, m["green"] if (sx + sy) % 2 == 0 else m["blue"], col, m=m)
    # iwan portal (+X face) and arched facade (-Y face)
    add_prim('cube', "Palace_IwanFrame", (px + 0.835, py, 0.50), (0.02, 0.40, 0.46), col, m["blue"], smooth=False)
    arch_opening("Palace_Iwan", 'x', (px + 0.86, py, 0.06), 0.56, 0.78, col, m, glow=True, depth=0.03)
    for i, yy in enumerate((-0.58, 0.58)):
        arch_opening(f"Palace_SideX{i}", 'x', (px + 0.84, py + yy, 0.30), 0.20, 0.36, col, m, glow=True, depth=0.015)
    for i, xx in enumerate((-0.55, 0.0, 0.55)):
        arch_opening(f"Palace_FrontY{i}", 'y', (px + xx, py - 0.84, 0.18), 0.30, 0.56, col, m, glow=True, depth=0.02)

    # reflecting pool, fountain, carpet-lined path & date palms
    add_prim('cube', "Pool_Rim", (1.00, 0.0, 0.10), (0.52, 0.86, 0.06), col, m["sandstone"], smooth=False, bevel=0.02)
    add_prim('cube', "Pool_Water", (1.00, 0.0, 0.165), (0.44, 0.78, 0.02), col, m["water"], smooth=False)
    add_prim('cyl', "Fountain_Basin", (1.00, 0.0, 0.26), (0.16, 0.16, 0.07), col, m["blue"], verts=20)
    add_prim('cyl', "Fountain_Stem", (1.00, 0.0, 0.40), (0.035, 0.035, 0.12), col, m["gold"], verts=10)
    add_prim('sphere', "Fountain_Jet", (1.00, 0.0, 0.58), (0.06, 0.06, 0.12), col, m["water"])
    for i, yy in enumerate((-1.45, 1.45)):
        build_palm(col, m, (0.35 + i * 0.1, yy, 0.08), height=1.5, lean=0.25, yaw=i * 2.0, seed=10 + i, scale=0.8, nfronds=9)
    build_palm(col, m, (1.55, 1.5, 0.08), height=1.2, lean=-0.2, yaw=1.0, seed=12, scale=0.75, nfronds=8)


# ---------------------------------------------------------------------------
# CASTLE TYPE II — Kasbah of the Wandering Winds
# ---------------------------------------------------------------------------
def tapered_tower(name, x, y, h, base, top, col, mat, trim, m, beams=True):
    add_prim('cone', name + "_Body", (x, y, h / 2 + 0.05), (1, 1, 1), col, mat, r1=base * 1.4142, r2=top * 1.4142,
             depth=h, verts=4, rot=(0, 0, math.pi / 4), smooth=False)
    add_prim('cube', name + "_Cap", (x, y, h + 0.10), (top + 0.07, top + 0.07, 0.05), col, trim, smooth=False)
    for dx in (-1, 1):
        for dy in (-1, 1):
            add_prim('cube', f"{name}_Cr{dx}{dy}", (x + dx * top, y + dy * top, h + 0.22), (0.07, 0.07, 0.08), col, mat, smooth=False)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        add_prim('cube', f"{name}_Cm{dx}{dy}", (x + dx * top, y + dy * top, h + 0.20), (0.06 if dx == 0 else 0.07, 0.07 if dx == 0 else 0.06, 0.06), col, mat, smooth=False)
    if beams:
        for zz in (h * 0.45, h * 0.8):
            for sgn in (-0.12, 0.12):
                # toron: palm-beam ends sticking out of the +X and -Y faces
                fx = base + (top - base) * (zz / h)
                add_prim('cyl', f"{name}_TX{zz:.2f}{sgn}", (x + fx + 0.05, y + sgn, zz), (0.022, 0.022, 0.09), col, m["beam"],
                         rot=(0, math.pi / 2, 0))
                add_prim('cyl', f"{name}_TY{zz:.2f}{sgn}", (x + sgn, y - fx - 0.05, zz), (0.022, 0.022, 0.09), col, m["beam"],
                         rot=(math.pi / 2, 0, 0))


def build_kasbah(col, m):
    add_prim('cube', "Kasbah_Yard", (0, 0, 0.05), (2.25, 2.25, 0.06), col, m["sandstone"], smooth=False)
    W, H, T = 2.02, 0.80, 0.24
    walls = [("NW", (-W, 0, H / 2), (T, W, H / 2)), ("NE", (0, W, H / 2), (W, T, H / 2)), ("SW", (0, -W, H / 2), (W, T, H / 2)),
             ("SEL", (W, -1.30, H / 2), (T, 0.72, H / 2)), ("SER", (W, 1.30, H / 2), (T, 0.72, H / 2))]
    for n, loc, sc in walls:
        add_prim('cube', "KW_" + n, loc, sc, col, m["mud"], smooth=False, bevel=0.035)
        add_prim('cube', "KWBase_" + n, (loc[0], loc[1], 0.09), (sc[0] + 0.07, sc[1] + 0.07, 0.09), col, m["mud"], smooth=False)
    merlons("KM", col, m["mud"], W, H, pointed=False, skip_gate=0.6)
    # slit windows with glow
    for i, yy in enumerate((-1.7, -1.1, 1.1, 1.7)):
        add_prim('cube', f"KSlitX{i}", (W + T + 0.01, yy, 0.50), (0.012, 0.03, 0.10), col, m["glow"], smooth=False)
    for i, xx in enumerate((-1.4, -0.7, 0.0, 0.7, 1.4)):
        add_prim('cube', f"KSlitY{i}", (xx, -W - T - 0.01, 0.50), (0.03, 0.012, 0.10), col, m["glow"], smooth=False)
    # corner towers
    for i, (x, y, h) in enumerate(((-2.06, 2.06, 2.0), (2.06, 2.06, 1.45), (-2.06, -2.06, 1.45), (2.06, -2.06, 1.60))):
        tapered_tower(f"KTower{i}", x, y, h, 0.46, 0.38, col, m["mud"], m["sandstone"], m)
    # gate tower with cedar doors & banner
    add_prim('cube', "KGate_Block", (W + 0.02, 0, 0.78), (0.40, 0.66, 0.78), col, m["mud"], smooth=False, bevel=0.03)
    add_prim('cube', "KGate_Band", (W + 0.02, 0, 1.30), (0.42, 0.68, 0.045), col, m["blue"], smooth=False)
    add_prim('cube', "KGate_Cap", (W + 0.02, 0, 1.60), (0.43, 0.69, 0.04), col, m["sandstone"], smooth=False)
    for sy in (-0.56, -0.28, 0.0, 0.28, 0.56):
        add_prim('cube', f"KGate_Cr{sy}", (W + 0.02, sy, 1.70), (0.12, 0.07, 0.07), col, m["mud"], smooth=False)
    arch_opening("KGate", 'x', (W + 0.44, 0, 0.0), 0.66, 0.96, col, m, trim="gold", depth=0.05)
    for sy in (-1, 1):
        add_prim('cube', f"KGateDoor{sy}", (W + 0.40, sy * 0.17, 0.32), (0.02, 0.17, 0.32), col, m["cedar"], smooth=False)
    arch_opening("KGateWin", 'x', (W + 0.44, 0, 1.02), 0.20, 0.30, col, m, glow=True, depth=0.02)
    add_prim('cyl', "KGate_Pole", (W + 0.02, 0.55, 2.05), (0.02, 0.02, 0.38), col, m["gold"])
    add_prim('cube', "KGate_Banner", (W + 0.02, 0.55 - 0.02, 2.15), (0.015, 0.20, 0.13), col, m["saffron"], smooth=True, subsurf=1)
    # central keep, whitewashed upper storey, mosque dome and mud minaret
    kx, ky = -0.55, 0.30
    add_prim('cube', "Keep_Lower", (kx, ky, 0.55), (0.72, 0.72, 0.55), col, m["mud"], smooth=False, bevel=0.04)
    add_prim('cube', "Keep_Upper", (kx - 0.05, ky + 0.05, 1.38), (0.52, 0.52, 0.28), col, m["plaster"], smooth=False, bevel=0.03)
    add_prim('cube', "Keep_Crown", (kx - 0.05, ky + 0.05, 1.68), (0.55, 0.55, 0.03), col, m["sandstone"], smooth=False)
    onion_dome("Keep_Dome", (kx - 0.05, ky + 0.05, 1.70), 0.40, 0.62, m["plaster"], col, m=m)
    for i, yy in enumerate((-0.35, 0.0, 0.35)):
        arch_opening(f"Keep_WinX{i}", 'x', (kx + 0.725, ky + yy, 0.38), 0.18, 0.36, col, m, glow=True, depth=0.015)
        arch_opening(f"Keep_UpX{i}", 'x', (kx - 0.05 + 0.525, ky + 0.05 + yy * 0.8, 1.20), 0.14, 0.24, col, m, glow=True, depth=0.012)
    for i, xx in enumerate((-0.35, 0.0, 0.35)):
        arch_opening(f"Keep_WinY{i}", 'y', (kx + xx, ky - 0.725, 0.38), 0.18, 0.36, col, m, glow=True, depth=0.015)
    tapered_tower("KeepMinaret", kx + 0.55, ky - 0.60, 1.95, 0.20, 0.15, col, m["plaster"], m["sandstone"], m, beams=False)
    add_prim('cone', "KeepMinaretRoof", (kx + 0.55, ky - 0.60, 2.22), (1, 1, 1), col, m["green"], r1=0.26, r2=0.0, depth=0.40,
             verts=4, rot=(0, 0, math.pi / 4))
    add_prim('sphere', "KeepMinaretBall", (kx + 0.55, ky - 0.60, 2.44), (0.03, 0.03, 0.03), col, m["gold"])
    # wind-catcher (badgir)
    bx, by = -1.45, -0.95
    add_prim('cube', "Badgir_Shaft", (bx, by, 0.95), (0.20, 0.20, 0.90), col, m["mud"], smooth=False, bevel=0.02)
    add_prim('cube', "Badgir_Top", (bx, by, 1.92), (0.24, 0.24, 0.06), col, m["sandstone"], smooth=False)
    for k in range(4):
        add_prim('cube', f"Badgir_VentX{k}", (bx + 0.205, by - 0.12 + k * 0.08, 1.45), (0.01, 0.025, 0.28), col, m["dark"], smooth=False)
        add_prim('cube', f"Badgir_VentY{k}", (bx - 0.12 + k * 0.08, by - 0.205, 1.45), (0.025, 0.01, 0.28), col, m["dark"], smooth=False)
    add_prim('cone', "Badgir_Roof", (bx, by, 2.06), (1, 1, 1), col, m["mud"], r1=0.30, r2=0.02, depth=0.20, verts=4, rot=(0, 0, math.pi / 4))
    # bazaar awnings
    for i, (ax, ay, mat) in enumerate(((0.95, -1.15, m["saffron"]), (0.95, 1.20, m["teal_silk"]))):
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_prim('cyl', f"Awn{i}_Pole{sx}{sy}", (ax + sx * 0.38, ay + sy * 0.32, 0.30), (0.018, 0.018, 0.30), col, m["beam"])
        add_pitched_roof(f"Awn{i}_Roof", (ax, ay, 0.58), 0.46, 0.40, 0.20, col, mat, rot_z=0.0)
        add_prim('cube', f"Awn{i}_Rug", (ax, ay, 0.085), (0.34, 0.26, 0.012), col, m["ivory"], smooth=False)
    # oasis well and palms
    add_prim('cyl', "Well_Ring", (0.55, 0.0, 0.14), (0.19, 0.19, 0.09), col, m["sandstone"], verts=20)
    add_prim('cyl', "Well_Water", (0.55, 0.0, 0.215), (0.15, 0.15, 0.01), col, m["water"], verts=20)
    for sx in (-1, 1):
        add_prim('cyl', f"Well_Post{sx}", (0.55, sx * 0.17, 0.42), (0.016, 0.016, 0.28), col, m["beam"])
    add_prim('cyl', "Well_Beam", (0.55, 0, 0.70), (0.014, 0.17, 0.014), col, m["beam"], rot=(math.pi / 2, 0, 0))
    build_palm(col, m, (-1.6, 1.1, 0.08), height=1.7, lean=0.3, yaw=0.4, seed=21, scale=0.85, nfronds=9)
    build_palm(col, m, (0.2, -0.3, 0.08), height=1.35, lean=-0.3, yaw=2.4, seed=22, scale=0.8, nfronds=9)
    build_palm(col, m, (1.45, 0.15, 0.08), height=1.15, lean=0.25, yaw=3.7, seed=23, scale=0.7, nfronds=8)


# ---------------------------------------------------------------------------
def render_sprite(scene, col, out_dir, out_name, res_x, res_y, target_z, samples=None):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    path = os.path.join(out_dir, out_name)
    scene.render.filepath = path
    if samples:
        scene.cycles.samples = samples
    bpy.ops.render.render(write_still=True)
    postprocess_sprite(path, saturation=1.20, contrast=1.12, warmth=1.06, sharpen_amount=0.45)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print("Rendered", out_name)
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def update_meta(path, entries):
    data = json.load(open(path)) if os.path.exists(path) else {}
    data.update(entries)
    with open(path, "w") as fp:
        json.dump(data, fp, indent=2)


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=24.0, z=0.0)
    scene.cycles.samples = 14 if "--quick" in sys.argv else 24
    m = make_mats()
    names = ["Palace", "Kasbah", "Palm1", "Palm2", "Boulder1", "Boulder2"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c
    build_palace(cols["Palace"], m)
    build_kasbah(cols["Kasbah"], m)
    build_palm(cols["Palm1"], m, (0, 0, 0), height=2.3, lean=0.38, yaw=0.5, seed=31, nfronds=11)
    build_palm(cols["Palm2"], m, (0, 0, 0), height=1.9, lean=-0.30, yaw=2.2, seed=32, nfronds=10)
    build_boulder(cols["Boulder1"], m, (0, 0, 0), 5, 0.62)
    build_boulder(cols["Boulder2"], m, (0, 0, 0), 9, 0.50)
    save_blend("dervish_castles.blend")
    for c in cols.values():
        c.hide_render = True

    s_meta, n_meta = {}, {}
    s_meta["castle_dervish_palace"] = render_sprite(scene, cols["Palace"], STRUCT_DIR, "castle_dervish_palace.png", 472, 400, 0.95)
    s_meta["castle_dervish_kasbah"] = render_sprite(scene, cols["Kasbah"], STRUCT_DIR, "castle_dervish_kasbah.png", 472, 384, 0.85)
    n_meta["palm_1"] = render_sprite(scene, cols["Palm1"], NATURE_DIR, "palm_1.png", 200, 240, 1.2)
    n_meta["palm_2"] = render_sprite(scene, cols["Palm2"], NATURE_DIR, "palm_2.png", 200, 220, 1.0)
    n_meta["sandstone_1"] = render_sprite(scene, cols["Boulder1"], NATURE_DIR, "sandstone_1.png", 128, 96, 0.3)
    n_meta["sandstone_2"] = render_sprite(scene, cols["Boulder2"], NATURE_DIR, "sandstone_2.png", 112, 88, 0.25)
    if "--quick" not in sys.argv:
        update_meta(os.path.join(STRUCT_DIR, "structures_meta.json"), s_meta)
        update_meta(os.path.join(NATURE_DIR, "nature_meta.json"), n_meta)
    print("DERVISH CASTLES & DESERT NATURE COMPLETE")


if __name__ == "__main__":
    main()
