"""
Sunscorch Desert world assets (v0.03) — canyon strata mountains, palms, dunes, sandstone rocks,
oasis, step ziggurat, crystal-orb obelisk tower, nomad manor, columned sun temple with fountain,
and four new artifact pickups (Plate Cuirass, Archmage Robe, Four-Leaf Clover, Lion Crest Shield).
Source models archived to assets_src/models/desert_world.blend.
"""
import os
import sys
import math
import random
import bpy
import bmesh
from mathutils import Vector, Euler
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desert_common import *  # noqa

NATURE_DIR = os.path.join(SPRITES_DIR, "nature")
STRUCT_DIR = os.path.join(SPRITES_DIR, "structures")
PICK_DIR = os.path.join(SPRITES_DIR, "pickups")


# ---------------------------------------------------------------- painted shield emblem
def make_shield_texture():
    S = 512
    im = Image.new("RGB", (S, S), (150, 18, 22))
    d = ImageDraw.Draw(im)
    # field gradient + gold border
    for y in range(S):
        k = y / S
        d.line([(0, y), (S, y)], fill=(int(176 - 56 * k), int(26 - 8 * k), int(24 - 6 * k)))
    d.rectangle([0, 0, S - 1, S - 1], outline=(236, 182, 56), width=26)
    d.rectangle([30, 30, S - 31, S - 31], outline=(120, 70, 12), width=4)
    gold, dk = (246, 196, 70), (150, 92, 20)
    # rampant lion (stylised silhouette, facing left)
    d.ellipse([196, 200, 330, 330], fill=gold, outline=dk, width=4)            # haunch/torso
    d.polygon([(250, 150), (330, 200), (300, 270), (230, 240)], fill=gold, outline=dk)  # chest
    d.ellipse([170, 120, 250, 190], fill=gold, outline=dk, width=4)            # head
    for a in range(0, 360, 24):                                                # mane
        x, y = 232 + 52 * math.cos(math.radians(a)), 160 + 52 * math.sin(math.radians(a))
        d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=(222, 160, 46), outline=dk)
    d.ellipse([186, 132, 238, 186], fill=gold, outline=dk, width=3)
    d.ellipse([196, 148, 208, 158], fill=(60, 20, 10))
    d.polygon([(176, 160), (150, 168), (172, 176)], fill=gold, outline=dk)     # snout
    d.line([(270, 220), (222, 250), (190, 240)], fill=gold, width=22)           # fore leg up
    d.line([(300, 230), (272, 270), (242, 276)], fill=gold, width=22)
    d.line([(262, 320), (236, 390), (196, 400)], fill=gold, width=26)           # hind legs
    d.line([(300, 322), (320, 392), (350, 404)], fill=gold, width=26)
    d.line([(322, 280), (390, 250), (396, 170), (360, 150)], fill=gold, width=14)  # tail
    d.ellipse([340, 130, 376, 168], fill=(222, 160, 46), outline=dk)
    im = im.filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(0.8))
    im.save(os.path.join(TEX_DIR, "shield_lion.png"), optimize=True)


# ---------------------------------------------------------------- NATURE
def build_palm(col, m, h=3.1, lean=(0.0, 0.0), n_fronds=11, off=(0.0, 0.0), sc=1.0, seed=1, name="Palm"):
    rng = random.Random(seed)
    pts = []
    N = 9
    for i in range(N):
        t = i / (N - 1)
        x = off[0] + lean[0] * t ** 1.8 * sc
        y = off[1] + lean[1] * t ** 1.8 * sc
        z = h * t * sc - (0.1 * lean[0] * t * t if False else 0.0)
        r = (0.17 - 0.10 * t + (0.07 * (1 - t) ** 4)) * sc
        pts.append(((x, y, z), r))
    trunk = build_branch_tube(f"{name}_Trunk", pts, col, m["bark"], sides=9)
    cx, cy, cz = pts[-1][0]
    for i in range(n_fronds):
        yaw = i * math.tau / n_fronds + rng.uniform(-0.2, 0.2)
        pitch = math.radians(rng.uniform(-6, 18) if i % 2 == 0 else rng.uniform(26, 52))
        w = rng.uniform(1.15, 1.4) * sc
        hh = rng.uniform(1.5, 1.85) * sc
        add_curved_leaf_card(f"{name}_Frond_{i}", (cx, cy, cz - 0.02), (pitch, 0.0, yaw), w, hh, col,
                             m["frond"] if i % 3 else m["frond2"], bend_z=0.55, arch_x=0.16, pivot_at_base=True)
    for k in range(3):
        a = k * 2.1
        add_prim('sphere', f"{name}_Coco_{k}", (cx + math.cos(a) * 0.1 * sc, cy + math.sin(a) * 0.1 * sc, cz - 0.1 * sc),
                 (0.07 * sc, 0.07 * sc, 0.07 * sc), col, m["bark"], seg=8, rings=6)


def build_red_mountain(col, m, variant):
    specs = {
        1: [((0.0, 0.0), 1.0, 0.85, 1.55, 11), ((-0.8, -0.3), 0.7, 0.6, 1.1, 12), ((0.75, 0.2), 0.7, 0.6, 1.25, 13), ((0.1, -0.7), 0.55, 0.5, 0.8, 14)],
        2: [((-0.2, 0.1), 0.95, 0.8, 1.75, 21), ((0.7, -0.2), 0.75, 0.65, 1.3, 22), ((-0.85, -0.35), 0.55, 0.5, 0.9, 23), ((0.3, 0.6), 0.6, 0.5, 1.0, 24), ((1.0, 0.4), 0.45, 0.4, 0.7, 25)],
        3: [((0.0, 0.0), 0.8, 0.7, 1.2, 31), ((-0.55, -0.2), 0.5, 0.45, 0.8, 32), ((0.5, 0.2), 0.5, 0.45, 0.75, 33)],
    }[variant]
    for i, (c, rx, ry, h, sd) in enumerate(specs):
        create_craggy_peak(f"RedMtn{variant}_{i}", col, m["red"], c, rx, ry, h, seed=sd)


def build_dune(col, m, variant):
    specs = {
        1: [(0.0, 0.0, 0.55, 0.9, 0.55), (0.55, -0.25, 0.30, 0.45, 0.35)],
        2: [(-0.3, 0.0, 0.50, 0.7, 0.5), (0.45, 0.15, 0.36, 0.5, 0.4), (0.0, -0.6, 0.2, 0.4, 0.3)],
        3: [(0.0, 0.0, 0.40, 1.1, 0.35), (-0.5, 0.35, 0.22, 0.4, 0.3)],
    }[variant]
    R = 1.35
    mesh = bpy.data.meshes.new(f"Dune{variant}_Mesh")
    obj = bpy.data.objects.new(f"Dune{variant}", mesh)
    link_to(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=34, y_segments=34, size=R)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        z = 0.0
        for cx, cy, h, ax, ay in specs:
            z += h * math.exp(-(((x - cx) / ax) ** 2 + ((y - cy) / ay) ** 2) * 1.6)
        r = math.sqrt(x * x + y * y) / R
        fade = max(0.0, 1.0 - r * r) ** 1.2
        ridge = 1.0 + 0.06 * math.sin(x * 9 + y * 4)
        v.co.z = max(0.0, z * fade * ridge - 0.01)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(fade_material(m["sand"], f"D_DuneFade{variant}", 0.004, 0.05))
    set_smooth(obj, True)


def build_sandrock(col, m, variant):
    if variant == 1:
        create_craggy_peak("SRock1a", col, m["rock_sand"], (0.0, 0.0), 0.55, 0.5, 0.55, seed=41)
        create_craggy_peak("SRock1b", col, m["rock_sand"], (0.4, 0.2), 0.3, 0.28, 0.3, seed=42)
    else:
        create_craggy_peak("SRock2a", col, m["rock_sand"], (0.0, 0.0), 0.4, 0.4, 0.42, seed=43)
        create_craggy_peak("SRock2b", col, m["rock_sand"], (-0.35, 0.15), 0.28, 0.26, 0.25, seed=44)
        create_craggy_peak("SRock2c", col, m["rock_sand"], (0.3, -0.25), 0.25, 0.22, 0.22, seed=45)


def build_oasis(col, m):
    rng = random.Random(9)
    add_prim('cyl', "Oasis_Soil", (0, 0, 0.02), (1.65, 1.35, 0.03), col, m["grass"], verts=40)
    add_prim('cyl', "Oasis_Bank", (0, 0, 0.05), (1.12, 0.84, 0.03), col, m["rock_sand"], verts=40)
    add_prim('cyl', "Oasis_Water", (0, 0, 0.075), (1.0, 0.74, 0.02), col, m["water"], verts=40)
    for i in range(16):
        a = i / 16 * math.tau
        add_prim('ico', f"Oasis_Stone_{i}", (math.cos(a) * 1.07, math.sin(a) * 0.80, 0.08),
                 (rng.uniform(0.09, 0.15),) * 2 + (0.07,), col, m["rock_sand"], smooth=False, sub=1,
                 rot=(0, 0, rng.uniform(0, 3)))
    for i in range(24):
        a = rng.uniform(math.pi * 0.2, math.pi * 1.2)
        r = rng.uniform(1.15, 1.45)
        add_prim('cone', f"Oasis_Tuft_{i}", (math.cos(a) * r, math.sin(a) * r * 0.82, 0.14),
                 (0.07, 0.07, 0.16), col, m["frond2"] if False else m["grass"], r1=1.0, r2=0.0, depth=2.0, verts=5)
    for i, (bx, by, s) in enumerate([(-1.05, 0.55, 0.36), (-0.55, 0.95, 0.30), (0.2, 1.0, 0.34), (-1.3, 0.0, 0.28), (0.8, 0.85, 0.26)]):
        add_prim('ico', f"Oasis_Bush_{i}", (bx, by, s * 0.7), (s * 1.2, s, s * 0.85), col, m["bush"], sub=2, smooth=True)
    build_palm(col, m, h=2.4, lean=(0.3, 0.2), n_fronds=9, off=(-0.95, 0.75), sc=0.82, seed=3, name="OPalmA")
    build_palm(col, m, h=1.7, lean=(-0.2, 0.4), n_fronds=8, off=(0.55, 1.0), sc=0.75, seed=4, name="OPalmB")
    build_palm(col, m, h=1.2, lean=(0.2, 0.1), n_fronds=7, off=(-1.35, 0.15), sc=0.7, seed=5, name="OPalmC")


# ---------------------------------------------------------------- STRUCTURES
def build_ziggurat(col, m):
    th, n = 0.44, 6
    halves = [1.95 - k * 0.20 for k in range(n + 1)]
    for k in range(n):
        add_prim('cube', f"Zig_Tier_{k}", (0, 0, (k + 0.5) * th), (halves[k], halves[k], th / 2), col, m["grey"],
                 smooth=False, bevel=0.018)
        # cornice lip catching the sunlight
        add_prim('cube', f"Zig_Lip_{k}", (0, 0, (k + 1) * th - 0.02), (halves[k] + 0.02, halves[k] + 0.02, 0.025), col,
                 m["grey_light"], smooth=False)
    # grand stair on the +X face (3 treads per tier)
    for k in range(n):
        xo, xi = halves[k] + 0.10, halves[k + 1]
        d = (xo - xi) / 3.0
        for i in range(3):
            xhi = xo - i * d
            add_prim('cube', f"Zig_Step_{k}_{i}", ((xi + xhi) / 2, 0, k * th + (i + 1) * th / 6),
                     ((xhi - xi) / 2, 0.30, (i + 1) * th / 6), col, m["grey_light"], smooth=False)
    zt = n * th
    add_prim('cube', "Zig_Shrine", (0, 0, zt + 0.22), (0.62, 0.62, 0.22), col, m["grey"], smooth=False, bevel=0.02)
    add_prim('cube', "Zig_ShrineRoof", (0, 0, zt + 0.47), (0.72, 0.72, 0.05), col, m["grey_light"], smooth=False)
    add_prim('cube', "Zig_Door", (0.62, 0, zt + 0.2), (0.02, 0.20, 0.17), col, m["dark"], smooth=False)


def build_obelisk_tower(col, m):
    """White crystal-orb watchtower. Returns the orb material + sparkle objects for animation."""
    stack = [(0.78, 0.35), (0.62, 1.15), (0.74, 0.10), (0.52, 1.05), (0.64, 0.10), (0.42, 0.95), (0.55, 0.12), (0.30, 0.45)]
    z = 0.0
    zs = []
    for i, (r, h) in enumerate(stack):
        add_prim('cyl', f"Tow_Tier_{i}", (0, 0, z + h / 2), (r, r, h / 2), col, m["tan_light"], verts=8, smooth=False,
                 rot=(0, 0, math.radians(22.5)), bevel=0.012)
        zs.append((z, h, r))
        z += h
    for i in (1, 3, 5):
        zb, h, r = zs[i]
        for k in range(2):
            zz = zb + h * (0.35 + 0.35 * k)
            add_prim('cube', f"Tow_WinX_{i}_{k}", (r * 0.93, 0, zz), (0.03, 0.07, 0.12), col, m["glow"], smooth=False)
            add_prim('cube', f"Tow_WinY_{i}_{k}", (0, -r * 0.93, zz), (0.07, 0.03, 0.12), col, m["glow"], smooth=False)
    for i in (2, 4, 6):  # balcony battlements
        zb, h, r = zs[i]
        for k in range(8):
            a = k / 8 * math.tau
            add_prim('cube', f"Tow_Merlon_{i}_{k}", (math.cos(a) * r * 0.9, math.sin(a) * r * 0.9, zb + h + 0.05),
                     (0.06, 0.06, 0.06), col, m["marble"], smooth=False, rot=(0, 0, a))
    orb_mat = orb_material("D_TowerOrb", (1.0, 0.72, 0.95), 2.2)
    add_prim('sphere', "Tow_Orb", (0, 0, z + 0.32), (0.34, 0.34, 0.34), col, orb_mat, seg=20, rings=14)
    add_prim('torus', "Tow_OrbRing", (0, 0, z + 0.02), (1, 1, 1), col, m["gold"], maj=0.33, min=0.03, mseg=24, nseg=8)
    add_prim('cone', "Tow_Spire", (0, 0, z + 0.88), (0.14, 0.14, 0.2), col, m["gold"], r1=1.0, r2=0.0, depth=2.0, verts=8)
    sparks = []
    for i in range(4):
        s = add_prim('sphere', f"Tow_Spark_{i}", (0, 0, z + 0.3), (0.04, 0.04, 0.04), col, m["sparkle"], seg=6, rings=4)
        sparks.append(s)
    return {"orb": orb_mat, "sparks": sparks, "zc": z + 0.32}


def animate_tower(rig, p):
    set_emission(rig["orb"], 1.6 + 1.6 * (0.5 + 0.5 * math.sin(p * math.tau)))
    for i, s in enumerate(rig["sparks"]):
        a = p * math.tau + i * math.pi / 2
        s.location = (math.cos(a) * 0.48, math.sin(a) * 0.48, rig["zc"] + 0.12 * math.sin(a * 2 + i))


def build_manor(col, m):
    add_prim('cube', "Man_Foundation", (0, 0, 0.08), (1.25, 1.0, 0.08), col, m["tan_light"], smooth=False)
    add_prim('cube', "Man_Ground", (0, 0, 0.62), (1.12, 0.88, 0.54), col, m["tan"], smooth=False, bevel=0.02)
    add_prim('cube', "Man_Upper", (-0.1, -0.02, 1.42), (0.92, 0.72, 0.30), col, m["tan_light"], smooth=False, bevel=0.02)
    add_prim('cube', "Man_Band", (0, 0, 1.16), (1.17, 0.93, 0.04), col, m["tan_light"], smooth=False)
    add_pitched_roof("Man_RoofMain", (-0.1, -0.02, 1.70), 1.12, 0.92, 0.62, col, m["thatch"])
    add_pitched_roof("Man_RoofWing", (0.55, 0.0, 1.16), 0.62, 0.95, 0.42, col, m["thatch"], rot_z=math.pi / 2)
    for k in range(3):
        zz = 0.72
        add_prim('cube', f"Man_WinX_{k}", (1.13, -0.55 + k * 0.55, zz), (0.02, 0.13, 0.20), col, m["glow"], smooth=False)
        add_prim('cube', f"Man_WinXF_{k}", (1.14, -0.55 + k * 0.55, zz), (0.02, 0.16, 0.03), col, m["plank"], smooth=False)
    for k in range(4):
        add_prim('cube', f"Man_WinY_{k}", (-0.8 + k * 0.5, -0.89, 0.72), (0.12, 0.02, 0.2), col, m["glow"], smooth=False)
    for k in range(2):
        add_prim('cube', f"Man_UpWinX_{k}", (0.83, -0.25 + k * 0.5, 1.44), (0.02, 0.12, 0.17), col, m["glow"], smooth=False)
        add_prim('cube', f"Man_UpWinY_{k}", (-0.45 + k * 0.7, -0.75, 1.44), (0.12, 0.02, 0.17), col, m["glow"], smooth=False)
    # entrance stairs + door + porch posts
    for i in range(4):
        add_prim('cube', f"Man_Step_{i}", (1.35 + (3 - i) * 0.12, 0.2, 0.05 + i * 0.07), (0.12, 0.34, 0.05 + i * 0.035), col, m["tan_light"], smooth=False)
    add_prim('cube', "Man_Door", (1.13, 0.2, 0.46), (0.02, 0.17, 0.32), col, m["dark"], smooth=False)
    add_prim('cube', "Man_Chimney", (-0.7, 0.4, 2.0), (0.12, 0.12, 0.3), col, m["tan"], smooth=False)


def build_sun_temple(col, m):
    add_prim('cube', "Tem_Base", (0, 0, 0.09), (2.45, 1.85, 0.09), col, m["tan_light"], smooth=False, bevel=0.015)
    add_prim('cube', "Tem_Base2", (0, 0, 0.23), (2.28, 1.68, 0.06), col, m["tan_light"], smooth=False)
    add_prim('cube', "Tem_Floor", (0, 0, 0.3), (2.1, 1.5, 0.02), col, m["marble"], smooth=False)
    ch = 1.15
    xs = [-1.9 + i * (3.8 / 7) for i in range(8)]
    ys = [-1.25 + i * (2.5 / 4) for i in range(5)]
    for x in xs:
        for y in (-1.3, 1.3):
            add_prim('cyl', f"Tem_Col_{x:.2f}_{y}", (x, y, 0.3 + ch / 2), (0.085, 0.085, ch / 2), col, m["tan_light"], verts=12)
            add_prim('cube', f"Tem_Cap_{x:.2f}_{y}", (x, y, 0.3 + ch + 0.03), (0.13, 0.13, 0.04), col, m["marble"], smooth=False)
    for y in ys[1:-1]:
        for x in (-1.95, 1.95):
            add_prim('cyl', f"Tem_ColS_{x}_{y:.2f}", (x, y, 0.3 + ch / 2), (0.085, 0.085, ch / 2), col, m["tan_light"], verts=12)
            add_prim('cube', f"Tem_CapS_{x}_{y:.2f}", (x, y, 0.3 + ch + 0.03), (0.13, 0.13, 0.04), col, m["marble"], smooth=False)
    # low back walls (NW / NE sides) so the interior reads
    add_prim('cube', "Tem_WallBack", (-1.95, 0, 0.62), (0.07, 1.3, 0.3), col, m["tan"], smooth=False)
    add_prim('cube', "Tem_WallBack2", (0, 1.3, 0.62), (1.95, 0.07, 0.3), col, m["tan"], smooth=False)
    # entablature + roofs
    ztop = 0.3 + ch + 0.08
    add_prim('cube', "Tem_EntabN", (0, 1.3, ztop + 0.07), (2.05, 0.17, 0.07), col, m["tan_light"], smooth=False)
    add_prim('cube', "Tem_EntabS", (0, -1.3, ztop + 0.07), (2.05, 0.17, 0.07), col, m["tan_light"], smooth=False)
    add_prim('cube', "Tem_EntabE", (1.95, 0, ztop + 0.07), (0.17, 1.3, 0.07), col, m["tan_light"], smooth=False)
    add_prim('cube', "Tem_EntabW", (-1.95, 0, ztop + 0.07), (0.17, 1.3, 0.07), col, m["tan_light"], smooth=False)
    add_pitched_roof("Tem_RoofS", (0, -1.3, ztop + 0.14), 2.15, 0.30, 0.34, col, m["tan"])
    add_pitched_roof("Tem_RoofN", (0, 1.3, ztop + 0.14), 2.15, 0.30, 0.34, col, m["tan"])
    add_pitched_roof("Tem_RoofE", (1.95, 0, ztop + 0.14), 1.45, 0.30, 0.34, col, m["tan"], rot_z=math.pi / 2)
    add_pitched_roof("Tem_RoofW", (-1.95, 0, ztop + 0.14), 1.45, 0.30, 0.34, col, m["tan"], rot_z=math.pi / 2)
    # central courtyard fountain with glowing glass orb
    add_prim('cyl', "Tem_Basin", (0, 0, 0.42), (0.66, 0.66, 0.12), col, m["marble"], verts=24)
    water_m = m["water"]
    add_prim('cyl', "Tem_BasinWater", (0, 0, 0.53), (0.58, 0.58, 0.02), col, water_m, verts=24)
    add_prim('cyl', "Tem_Pillar", (0, 0, 0.75), (0.09, 0.09, 0.28), col, m["marble"], verts=12)
    add_prim('cyl', "Tem_Bowl", (0, 0, 1.0), (0.26, 0.26, 0.05), col, m["marble"], verts=20)
    orb = orb_material("D_TempleOrb", (0.7, 0.95, 1.0), 1.4)
    add_prim('sphere', "Tem_Orb", (0, 0, 1.2), (0.17, 0.17, 0.17), col, orb, seg=16, rings=12)
    drops = [add_prim('sphere', f"Tem_Drop_{i}", (0, 0, 0.9), (0.04, 0.04, 0.05), col, water_m, seg=8, rings=6) for i in range(8)]
    return {"drops": drops, "orb": orb}


def animate_temple(rig, p):
    for i, d in enumerate(rig["drops"]):
        t = (p + i / len(rig["drops"])) % 1.0
        a = i * 0.785 + 0.3
        r = 0.05 + 0.40 * t
        d.location = (math.cos(a) * r, math.sin(a) * r, 1.0 + 0.30 * math.sin(math.pi * t) - 0.5 * t * t * 0.8)
    set_emission(rig["orb"], 1.0 + 0.7 * math.sin(p * math.tau))


# ---------------------------------------------------------------- ARTIFACTS
def build_cuirass(col, m):
    root = bpy.data.objects.new("Cuir_Root", None)
    link_to(root, col)
    def ring(z, rx, ry, n=22):
        return ((0, 0, z), rx, ry, n, None)
    rings = [ring(0.00, 0.27, 0.19), ring(0.12, 0.25, 0.17), ring(0.30, 0.31, 0.21), ring(0.48, 0.37, 0.23),
             ring(0.62, 0.36, 0.21), ring(0.70, 0.26, 0.16), ring(0.74, 0.14, 0.11)]
    create_loft("Cuir_Body", rings, col, m["steel"], root, subsurf=1)
    # raised centre ridge, pec plates, belt lames and gold trim
    add_prim('sphere', "Cuir_Ridge", (0.21, 0, 0.42), (0.05, 0.03, 0.26), col, m["steel_dark"], root, seg=10, rings=8)
    for s in (-1, 1):
        add_prim('sphere', f"Cuir_Pec_{s}", (0.17, s * 0.13, 0.5), (0.13, 0.14, 0.12), col, m["steel"], root)
        add_prim('sphere', f"Cuir_Pauldron_{s}", (0, s * 0.30, 0.62), (0.13, 0.11, 0.06), col, m["steel_dark"], root,
                 rot=(s * 0.5, 0, 0), seg=12, rings=8)
    for i in range(4):
        add_prim('torus', f"Cuir_Lame_{i}", (0, 0, 0.04 + i * 0.065), (1.0, 0.72, 1.0), col, m["steel_dark"], root,
                 maj=0.27 - 0.01 * i, min=0.014, mseg=28, nseg=6)
    add_prim('torus', "Cuir_Neck", (0, 0, 0.74), (1.0, 0.8, 1.0), col, m["gold"], root, maj=0.14, min=0.022, mseg=24, nseg=8)
    add_prim('torus', "Cuir_HemTrim", (0, 0, 0.02), (1.0, 0.72, 1.0), col, m["gold"], root, maj=0.27, min=0.018, mseg=28, nseg=8)
    for s in (-1, 1):
        add_prim('sphere', f"Cuir_Rivet_{s}", (0.2, s * 0.22, 0.34), (0.022, 0.022, 0.022), col, m["gold"], root, seg=8, rings=6)
    root.location = (0, 0, 0.3)
    root.scale = (1.7, 1.7, 1.7)
    root.rotation_euler = Euler((0, 0, math.radians(-30)))
    return root


def build_robe(col, m):
    root = bpy.data.objects.new("Robe_Root", None)
    link_to(root, col)
    def ring(z, rx, ry, n=20):
        return ((0, 0, z), rx, ry, n, None)
    rings = [ring(0.0, 0.44, 0.32), ring(0.12, 0.40, 0.29), ring(0.34, 0.31, 0.23), ring(0.52, 0.25, 0.18),
             ring(0.68, 0.30, 0.18), ring(0.76, 0.20, 0.13), ring(0.80, 0.10, 0.09)]
    create_loft("Robe_Body", rings, col, m["purple"], root, subsurf=1)
    for s in (-1, 1):
        build_branch_tube(f"Robe_Sleeve_{s}", [((0, s * 0.22, 0.70), 0.07), ((0.05, s * 0.40, 0.55), 0.10),
                                               ((0.12, s * 0.56, 0.36), 0.14), ((0.15, s * 0.62, 0.22), 0.17)],
                          col, m["purple"], sides=10).parent = root
    add_prim('torus', "Robe_Collar", (0, 0, 0.78), (1.0, 0.8, 1.0), col, m["gold"], root, maj=0.12, min=0.02)
    add_prim('torus', "Robe_Hem", (0, 0, 0.015), (1.0, 0.74, 1.0), col, m["gold"], root, maj=0.43, min=0.016, mseg=30)
    # glowing five-point star emblem on the chest
    mesh = bpy.data.meshes.new("Robe_Star_Mesh")
    star = bpy.data.objects.new("Robe_Star", mesh)
    link_to(star, col, root)
    bm = bmesh.new()
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = 0.095 if i % 2 == 0 else 0.04
        pts.append(bm.verts.new((0, math.cos(a) * r, math.sin(a) * r)))
    ctr = bm.verts.new((0.0, 0, 0))
    for i in range(10):
        bm.faces.new((ctr, pts[i], pts[(i + 1) % 10]))
    bm.to_mesh(mesh)
    bm.free()
    star.data.materials.append(m["star"])
    star.location = (0.215, 0, 0.50)
    star.rotation_euler = Euler((0, 0, 0))
    root.location = (0, 0, 0.3)
    root.scale = (1.6, 1.6, 1.6)
    root.rotation_euler = Euler((0, 0, math.radians(-30)))
    return root


def build_clover(col, m):
    root = bpy.data.objects.new("Clover_Root", None)
    link_to(root, col)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        dx, dy = math.cos(a), math.sin(a)
        for s in (-1, 1):  # each heart-shaped leaf = two lobes + a tip
            ox = -dy * s * 0.085
            oy = dx * s * 0.085
            add_prim('sphere', f"Clover_Lobe_{k}_{s}", (dx * 0.22 + ox, dy * 0.22 + oy, 0.0), (0.11, 0.11, 0.035), col,
                     m["clover"], root, seg=14, rings=8)
        add_prim('cone', f"Clover_Tip_{k}", (dx * 0.09, dy * 0.09, 0.0), (0.10, 0.07, 0.03), col, m["clover"], root,
                 rot=(0, 0, a - math.pi / 2), r1=1.0, r2=0.0, depth=2.0, verts=3 if False else 8)
        add_prim('cyl', f"Clover_Vein_{k}", (dx * 0.17, dy * 0.17, 0.034), (0.008, 0.11, 0.006), col, m["clover_stem"], root,
                 rot=(0, 0, a + math.pi / 2), verts=6)
    build_branch_tube("Clover_Stem", [((0.0, 0.0, -0.02), 0.03), ((0.05, 0.0, -0.20), 0.026), ((-0.03, 0.04, -0.38), 0.022),
                                     ((0.04, 0.0, -0.52), 0.02)], col, m["clover_stem"], sides=8).parent = root
    root.location = (0, 0, 0.78)
    root.rotation_euler = Euler((math.radians(50), 0, math.radians(45)))
    root.scale = (2.0, 2.0, 2.0)
    return root


def build_shield(col, m):
    root = bpy.data.objects.new("Shield_Root", None)
    link_to(root, col)
    W, H = 0.34, 0.52
    top = [(-W + i * (2 * W / 12), H) for i in range(12)]
    right = [(W, H)] + [(W, H - H * (i / 4.0)) for i in range(1, 5)]
    for k in range(1, 11):
        ph = k / 10.0 * math.pi / 2
        right.append((W * math.cos(ph) ** 0.85, -0.62 * math.sin(ph) ** 1.35))
    left = [(-x, y) for (x, y) in reversed(right[1:-1])]
    outl = top + right + left
    mesh = bpy.data.meshes.new("Shield_Mesh")
    obj = bpy.data.objects.new("Shield_Face", mesh)
    link_to(obj, col, root)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    front, back = [], []
    for (x, y) in outl:
        dome = 0.06 * max(0.0, 1.0 - (x * x / (W * W) + (y * y) / (H * H)) * 0.8)
        front.append(bm.verts.new((x, y, 0.045 + dome)))
        back.append(bm.verts.new((x * 0.96, y * 0.97, -0.045)))
    c_f = bm.verts.new((0, 0.0, 0.11))
    n = len(outl)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((c_f, front[i], front[j]))
        for lp in f.loops:
            p = lp.vert.co
            lp[uv].uv = (0.5 + p.x / 1.3, 0.5 + (p.y + 0.05) / 1.3)
        bm.faces.new((front[j], front[i], back[i], back[j]))
    c_b = bm.verts.new((0, 0, -0.045))
    for i in range(n):
        bm.faces.new((back[i], back[(i + 1) % n], c_b))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m["shield"])
    set_smooth(obj, True)
    # gold rim: thin torus-like tube following the outline
    rim = build_branch_tube("Shield_Rim", [((x, y, 0.06 + 0.0), 0.022) for (x, y) in outl + [outl[0], outl[1]]],
                            col, m["gold"], sides=6)
    rim.parent = root
    add_prim('sphere', "Shield_Boss", (0, 0.0, 0.13), (0.05, 0.05, 0.03), col, m["gold"], root, seg=12, rings=8)
    root.location = (0, 0, 0.78)
    root.rotation_euler = Euler((math.radians(82), 0, math.radians(45)))
    root.scale = (1.35, 1.35, 1.35)
    return root


def animate_hover(root, base_z):
    def fn(p):
        root.location.z = base_z + 0.05 * math.sin(p * math.tau)
        root.rotation_euler.z = math.radians(-30) + math.radians(10) * math.sin(p * math.tau + 1.0)
    return fn


# ---------------------------------------------------------------- MAIN
def main():
    make_shield_texture()
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=22.0, z=0.0)
    scene.cycles.samples = 30
    scene.cycles.transparent_max_bounces = 24
    m = make_desert_mats()

    names = ["RedMtn1", "RedMtn2", "RedMtn3", "Palm1", "Palm2", "Palm3", "Dune1", "Dune2", "Dune3",
             "SRock1", "SRock2", "Oasis", "Ziggurat", "Tower", "Manor", "Temple",
             "Cuirass", "Robe", "Clover", "Shield"]
    C = {}
    for n in names:
        C[n] = bpy.data.collections.new(n)
        scene.collection.children.link(C[n])

    for v in (1, 2, 3):
        build_red_mountain(C[f"RedMtn{v}"], m, v)
        build_dune(C[f"Dune{v}"], m, v)
    build_palm(C["Palm1"], m, h=3.3, lean=(0.15, 0.0), n_fronds=12, seed=11, name="P1")
    build_palm(C["Palm2"], m, h=3.0, lean=(1.35, -0.55), n_fronds=11, seed=12, name="P2")
    build_palm(C["Palm3"], m, h=2.0, lean=(-0.2, 0.3), n_fronds=10, seed=13, name="P3")
    build_sandrock(C["SRock1"], m, 1)
    build_sandrock(C["SRock2"], m, 2)
    build_oasis(C["Oasis"], m)
    build_ziggurat(C["Ziggurat"], m)
    tower_rig = build_obelisk_tower(C["Tower"], m)
    build_manor(C["Manor"], m)
    temple_rig = build_sun_temple(C["Temple"], m)
    cu = build_cuirass(C["Cuirass"], m)
    ro = build_robe(C["Robe"], m)
    cl = build_clover(C["Clover"], m)
    sh = build_shield(C["Shield"], m)

    save_blend("desert_world.blend")
    for c in C.values():
        c.hide_render = True

    nat, st, pk = {}, {}, {}
    for v, (rx, ry, tz) in {1: (200, 176, 0.75), 2: (216, 190, 0.8), 3: (170, 150, 0.6)}.items():
        if wanted(f"red_mountain_{v}"):
            nat[f"red_mountain_{v}"] = render_sprite(scene, C[f"RedMtn{v}"], NATURE_DIR, f"red_mountain_{v}.png", rx, ry, tz)
        if wanted(f"dune_{v}"):
            nat[f"dune_{v}"] = render_sprite(scene, C[f"Dune{v}"], NATURE_DIR, f"dune_{v}.png", 150, 80, 0.15)
    for v, (rx, ry, tz) in {1: (150, 230, 1.5), 2: (190, 220, 1.4), 3: (150, 170, 1.0)}.items():
        if wanted(f"palm_{v}"):
            nat[f"palm_{v}"] = render_sprite(scene, C[f"Palm{v}"], NATURE_DIR, f"palm_{v}.png", rx, ry, tz)
    for v in (1, 2):
        if wanted(f"sandrock_{v}"):
            nat[f"sandrock_{v}"] = render_sprite(scene, C[f"SRock{v}"], NATURE_DIR, f"sandrock_{v}.png", 96, 72, 0.2)
    if wanted("oasis"):
        nat["oasis"] = render_sprite(scene, C["Oasis"], NATURE_DIR, "oasis.png", 230, 200, 0.7)
    if wanted("ziggurat"):
        st["ziggurat"] = render_sprite(scene, C["Ziggurat"], STRUCT_DIR, "ziggurat.png", 330, 250, 1.3)
    if wanted("crystal_tower"):
        st["crystal_tower"] = render_sprite(scene, C["Tower"], STRUCT_DIR, "crystal_tower_sheet.png", 130, 270, 2.1,
                                            nframes=12, fps=9.0, anim_fn=lambda p: animate_tower(tower_rig, p))
    if wanted("nomad_manor"):
        st["nomad_manor"] = render_sprite(scene, C["Manor"], STRUCT_DIR, "nomad_manor.png", 230, 210, 1.0)
    if wanted("sun_temple"):
        st["sun_temple"] = render_sprite(scene, C["Temple"], STRUCT_DIR, "sun_temple_sheet.png", 350, 240, 0.8,
                                         nframes=12, fps=10.0, anim_fn=lambda p: animate_temple(temple_rig, p))
    for key, nm, root, bz, res in [("plate_cuirass", "Cuirass", cu, 0.3, (100, 110)), ("archmage_robe", "Robe", ro, 0.3, (110, 116)),
                                   ("clover_of_fortune", "Clover", cl, 0.78, (96, 104)), ("lion_shield", "Shield", sh, 0.78, (96, 112))]:
        if wanted(key):
            base = root.location.z
            def fn(p, root=root, base=base):
                root.location.z = base + 0.05 * math.sin(p * math.tau)
            pk[key] = render_sprite(scene, C[nm], PICK_DIR, f"{key}_sheet.png", res[0], res[1], 0.5 if key != "clover_of_fortune" else 0.6,
                                    nframes=12, fps=10.0, anim_fn=fn)
    merge_meta(os.path.join(NATURE_DIR, "nature_meta.json"), nat)
    merge_meta(os.path.join(STRUCT_DIR, "structures_meta.json"), st)
    merge_meta(os.path.join(PICK_DIR, "pickups_meta.json"), pk)
    print("DESERT WORLD ASSETS COMPLETE")


if __name__ == "__main__":
    main()
