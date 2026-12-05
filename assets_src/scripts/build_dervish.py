"""
The Dervish — Arabian-Nights Champion of the Sands
3D sculpt, rig, T-pose showcase, portrait & 12-frame 8-direction isometric spritesheets
for Champions of Honor (v0.03).

Inspired by 1001 Nights folklore and classical Islamic culture: a whirling-dervish wanderer-mage
in a layered tanoura skirt, embroidered vest, saffron sash, wrapped silk turban with gem brooch and
heron-feather aigrette, a damascus-steel scimitar and a genie's oil lamp that breathes enchanted smoke,
gliding across the dunes on a rippling flying Persian carpet with gold tassels.

Outputs:
  assets_src/models/hero_dervish.blend           (standing T-pose + flying-carpet animated rig)
  visuals-preview/hero_dervish_tpose.png         (1024x1024 textured T-pose render)
  assets/sprites/dervish/dervish_portrait.png    (128x128)
  assets/sprites/dervish/dervish_idle_sheet.png  (8 dirs x 12 frames, 128x128)
  assets/sprites/dervish/dervish_move_sheet.png  (8 dirs x 12 frames, 128x128)
  assets/sprites/dervish/dervish_meta.json

Run:  python build_dervish.py [--quick]   (quick = low-sample smoke render for iteration)
"""
import os
import sys
import math
import json
import bpy
import numpy as np
from mathutils import Vector, Euler, Quaternion
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (  # noqa: E402
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, setup_preview_camera, make_textured_mat,
    set_smooth, save_blend, render_to, postprocess_sprite,
    SPRITES_DIR, PREVIEW_DIR,
)
from build_hero import link_to, create_loft_mesh, add_prim, DIR_YAWS, DIRECTIONS  # noqa: E402

QUICK = "--quick" in sys.argv
OUT_DIR = os.path.join(SPRITES_DIR, "dervish")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

FRAME_W = FRAME_H = 128
IDLE_FRAMES = 12
MOVE_FRAMES = 12
TAU = math.tau


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def basis(axis):
    a = Vector(axis).normalized()
    if abs(a.z) > 0.95:
        return Vector((1, 0, 0)), Vector((0, 1, 0)) * (1 if a.z > 0 else -1)
    ref = Vector((0, 0, 1))
    u = a.cross(ref).normalized()
    v = a.cross(u).normalized()
    return u, v


def ring(center, axis, rx, ry=None, n=20, fn=None, off=(0.0, 0.0)):
    """Explicit vertex ring (list of Vectors) for create_loft_mesh."""
    ry = rx if ry is None else ry
    u, v = basis(axis)
    c = Vector(center)
    pts = []
    for i in range(n):
        ang = i / n * TAU
        k = fn(ang) if fn else 1.0
        pts.append(c + u * (math.cos(ang) * rx * k + off[0]) + v * (math.sin(ang) * ry * k + off[1]))
    return pts


def empty(name, loc, col, parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    link_to(e, col, parent)
    return e


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------
def make_mats():
    m = {}
    m["skin"] = make_textured_mat("Dv_Skin", "hero_skin_oiled.png", tint=(0.80, 0.58, 0.44, 1.0),
                                  roughness=0.42, scale=(2.2, 2.2, 2.2), bump_strength=0.04,
                                  ao_strength=0.42, rim_boost=0.18)
    m["ivory"] = make_textured_mat("Dv_Ivory_Silk", "silk_ivory.png", tint=(1.0, 0.98, 0.94, 1.0),
                                   roughness=0.52, scale=(2.6, 2.6, 2.6), bump_strength=0.10, ao_strength=0.45)
    m["teal"] = make_textured_mat("Dv_Teal_Silk", "silk_teal.png", tint=(1.0, 1.0, 1.0, 1.0),
                                  roughness=0.40, scale=(2.2, 2.2, 2.2), bump_strength=0.10, ao_strength=0.45,
                                  rim_boost=0.12)
    m["saffron"] = make_textured_mat("Dv_Saffron_Silk", "silk_saffron.png", tint=(1.0, 0.96, 0.9, 1.0),
                                     roughness=0.42, scale=(2.4, 2.4, 2.4), bump_strength=0.10, ao_strength=0.42)
    m["gold"] = make_textured_mat("Dv_Gold", "gold_arabesque.png", tint=(1.0, 0.92, 0.72, 1.0),
                                  roughness=0.22, metallic=0.95, scale=(3.0, 3.0, 3.0), bump_strength=0.16,
                                  ao_strength=0.34)
    m["steel"] = make_textured_mat("Dv_Damask_Steel", "damask_steel.png", tint=(1.0, 1.0, 1.0, 1.0),
                                   roughness=0.16, metallic=1.0, scale=(1.6, 1.6, 1.6), bump_strength=0.12,
                                   ao_strength=0.25)
    m["leather"] = make_textured_mat("Dv_Leather", "wood_planks.png", tint=(0.42, 0.22, 0.12, 1.0),
                                     roughness=0.5, scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.4)
    m["hair"] = make_textured_mat("Dv_Hair", None, tint=(0.05, 0.03, 0.025, 1.0), roughness=0.7, ao_strength=0.3)
    m["eye_white"] = make_textured_mat("Dv_EyeWhite", None, tint=(0.95, 0.93, 0.88, 1.0), roughness=0.25, ao_strength=0.0)
    m["iris"] = make_textured_mat("Dv_Iris", None, tint=(0.05, 0.03, 0.02, 1.0), roughness=0.12, ao_strength=0.0)
    m["ruby"] = make_textured_mat("Dv_Ruby", None, tint=(0.75, 0.02, 0.06, 1.0), roughness=0.06, ao_strength=0.0,
                                  emission_color=(1.0, 0.1, 0.12), emission_strength=1.2)
    m["emerald"] = make_textured_mat("Dv_Emerald", None, tint=(0.04, 0.6, 0.28, 1.0), roughness=0.06, ao_strength=0.0,
                                     emission_color=(0.1, 1.0, 0.45), emission_strength=0.9)
    m["feather"] = make_textured_mat("Dv_Feather", "feathers.png", tint=(0.95, 1.4, 1.3, 1.0), roughness=0.6,
                                     scale=(3.0, 3.0, 3.0), bump_strength=0.1, ao_strength=0.2)
    m["flame"] = make_textured_mat("Dv_Flame", None, tint=(1.0, 0.62, 0.15, 1.0), roughness=0.5, ao_strength=0.0,
                                   emission_color=(1.0, 0.55, 0.12), emission_strength=14.0)
    m["smoke"] = make_textured_mat("Dv_GenieSmoke", None, tint=(0.35, 0.85, 1.0, 1.0), roughness=0.5, ao_strength=0.0,
                                   emission_color=(0.25, 0.8, 1.0), emission_strength=1.1)
    m["carpet"] = make_textured_mat("Dv_FlyingCarpet", "persian_carpet.png", tint=(1.0, 1.0, 1.0, 1.0),
                                    roughness=0.88, use_uv=True, bump_strength=0.12, ao_strength=0.3)
    m["zellige"] = make_textured_mat("Dv_Zellige", "zellige_blue.png", tint=(1.0, 1.0, 1.0, 1.0),
                                     roughness=0.18, scale=(1.4, 1.4, 1.4), bump_strength=0.06, ao_strength=0.3)
    m["sandstone"] = make_textured_mat("Dv_Sandstone", "sandstone_tan.png", tint=(1.0, 0.95, 0.88, 1.0),
                                       roughness=0.8, scale=(1.4, 1.4, 1.4), bump_strength=0.2, ao_strength=0.4)
    return m


# ---------------------------------------------------------------------------
# props: scimitar and genie lamp
# ---------------------------------------------------------------------------
def blade_rings(length, width, thick, curve, t0=0.0, t1=1.0, grow=1.0, n=26):
    """Curved scimitar cross-sections (edge on the convex +Y side). Blade runs along +Z."""
    rings = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        y = -curve * t * t * length
        z = length * t
        dy, dz = -2.0 * curve * t * length, length
        L = math.hypot(dy, dz)
        T = Vector((0, dy / L, dz / L))
        N = Vector((0, T.z, -T.y))
        taper = min(1.0, (1.0 - t) / 0.13) ** 0.55 if t > 0.85 else 1.0
        w = width * (1.0 - 0.22 * t) * taper * grow
        th = thick * (1.0 - 0.5 * t) * max(0.25, taper) * grow
        p = Vector((0, y, z))
        X = Vector((1, 0, 0))
        rings.append([p + N * w * 0.58, p + X * th + N * w * 0.12, p - N * w * 0.46,
                      p - X * th + N * w * 0.12])
    return rings


def build_scimitar(col, m, parent, name, sheathed=False):
    """Hilt at local origin-ish (grip centre z=-0.06), blade/scabbard along +Z."""
    root = empty(name, (0, 0, 0), col, parent)
    L = 0.80
    if not sheathed:
        create_loft_mesh(name + "_Blade", blade_rings(L, 0.050, 0.0085, 0.16), col, m["steel"], root,
                         subsurf=0, smooth=False)
    else:
        create_loft_mesh(name + "_Scabbard", blade_rings(L, 0.050, 0.0085, 0.16, 0.0, 0.88, grow=1.5),
                         col, m["teal"], root, subsurf=1)
        # gold locket & chape
        for tt, h in ((0.04, 0.05), (0.84, 0.06)):
            y = -0.16 * tt * tt * L
            add_prim('cyl', f"{name}_Band_{tt}", (0, y, L * tt), (0.040, 0.020, h * 0.5), col, m["gold"], root,
                     verts=16, subsurf=1)
        add_prim('sphere', name + "_Chape", (0, -0.16 * 0.9 * 0.9 * L, L * 0.89), (0.016, 0.016, 0.03), col,
                 m["gold"], root)
    # grip, guard and pommel
    add_prim('cyl', name + "_Grip", (0, 0, -0.06), (0.0135, 0.0135, 0.062), col, m["saffron"], root, verts=14)
    for k in range(5):
        add_prim('torus', f"{name}_Wrap{k}", (0, 0, -0.105 + k * 0.024), (1, 1, 1), col, m["gold"], root,
                 maj=0.0145, min=0.0035, mseg=14, nseg=6)
    add_prim('cube', name + "_Guard", (0, 0, 0.004), (0.058, 0.011, 0.010), col, m["gold"], root, subsurf=1)
    add_prim('sphere', name + "_GuardL", (-0.062, 0.012, 0.016), (0.014, 0.012, 0.022), col, m["gold"], root)
    add_prim('sphere', name + "_GuardR", (0.062, -0.012, -0.008), (0.014, 0.012, 0.022), col, m["gold"], root)
    add_prim('sphere', name + "_Pommel", (0, 0, -0.14), (0.021, 0.021, 0.021), col, m["gold"], root)
    add_prim('sphere', name + "_PommelGem", (0, 0.013, -0.142), (0.009, 0.009, 0.009), col, m["ruby"], root)
    return root


def build_lamp(col, m, parent, name):
    """Genie oil lamp, Z up, spout toward +X. Returns (root, flame)."""
    root = empty(name, (0, 0, 0), col, parent)
    rings = [ring((0, 0, z), (0, 0, 1), r, n=22) for z, r in
             ((0.0, 0.010), (0.006, 0.030), (0.020, 0.052), (0.040, 0.058), (0.058, 0.044), (0.070, 0.024), (0.074, 0.010))]
    create_loft_mesh(name + "_Body", rings, col, m["gold"], root, subsurf=1)
    add_prim('cyl', name + "_Foot", (0, 0, 0.004), (0.026, 0.026, 0.006), col, m["gold"], root, verts=18)
    spout = [ring((0.040 + 0.024 * k / 4.0, 0, 0.040 + 0.030 * (k / 4.0) ** 1.4), (1, 0, 0.55), 0.020 - 0.0036 * k, n=12)
             for k in range(5)]
    create_loft_mesh(name + "_Spout", spout, col, m["gold"], root, subsurf=1)
    add_prim('torus', name + "_Handle", (-0.062, 0, 0.044), (1, 1, 1), col, m["gold"], root,
             rot=(math.pi / 2, 0, 0), maj=0.028, min=0.0065, mseg=18, nseg=8)
    add_prim('sphere', name + "_Lid", (0, 0, 0.079), (0.020, 0.020, 0.016), col, m["gold"], root)
    add_prim('sphere', name + "_Finial", (0, 0, 0.098), (0.007, 0.007, 0.011), col, m["ruby"], root)
    add_prim('torus', name + "_Belt", (0, 0, 0.034), (1, 1, 1), col, m["emerald"], root, maj=0.0585, min=0.0045,
             mseg=22, nseg=6)
    flame = add_prim('sphere', name + "_Flame", (0.073, 0, 0.082), (0.0075, 0.0075, 0.021), col, m["flame"], root)
    flame.visible_shadow = False
    return root, flame


# ---------------------------------------------------------------------------
# the Dervish champion
# ---------------------------------------------------------------------------
SHOULDER = (0.215, 0.0, 1.40)
UPPER_LEN = 0.30
FORE_LEN = 0.30


def build_arm(side, col, m, root, name):
    s = side
    ax = (s, 0, 0)
    sh = empty(f"{name}_Shoulder_{s}", (s * SHOULDER[0], 0, SHOULDER[2]), col, root)
    sh.rotation_mode = 'QUATERNION'
    up_rings = [ring((s * d, 0, 0), ax, r, n=16) for d, r in
                ((-0.035, 0.066), (0.04, 0.071), (0.16, 0.076), (0.302, 0.074))]
    create_loft_mesh(f"{name}_UpperSleeve_{s}", up_rings, col, m["ivory"], sh, subsurf=1)
    add_prim('sphere', f"{name}_ShoulderCap_{s}", (0, 0, 0), (0.082, 0.082, 0.082), col, m["teal"], sh)
    add_prim('torus', f"{name}_ArmBand_{s}", (s * 0.075, 0, 0), (1, 1, 1), col, m["gold"], sh,
             rot=(0, math.pi / 2, 0), maj=0.074, min=0.008, mseg=18, nseg=6)
    el = empty(f"{name}_Elbow_{s}", (s * UPPER_LEN, 0, 0), col, sh)
    el.rotation_mode = 'QUATERNION'
    fore_rings = [ring((s * d, 0, 0), ax, r, n=16) for d, r in
                  ((-0.025, 0.074), (0.07, 0.088), (0.17, 0.108), (0.25, 0.092), (0.288, 0.060))]
    create_loft_mesh(f"{name}_ForeSleeve_{s}", fore_rings, col, m["ivory"], el, subsurf=1)
    add_prim('torus', f"{name}_Cuff_{s}", (s * 0.286, 0, 0), (1, 1, 1), col, m["gold"], el,
             rot=(0, math.pi / 2, 0), maj=0.059, min=0.010, mseg=18, nseg=8)
    hand = empty(f"{name}_Hand_{s}", (s * FORE_LEN, 0, 0), col, el)
    add_prim('sphere', f"{name}_Palm_{s}", (s * 0.04, 0, 0), (0.058, 0.036, 0.046), col, m["skin"], hand)
    for k, y in enumerate((-0.024, -0.008, 0.008, 0.024)):
        ln = 0.036 if k in (0, 3) else 0.044
        add_prim('cyl', f"{name}_Finger{k}_{s}", (s * (0.085 + ln * 0.35), y, 0), (0.0105, 0.0105, ln * 0.7), col,
                 m["skin"], hand, rot=(0, math.pi / 2, 0), verts=8)
    add_prim('cyl', f"{name}_Thumb_{s}", (s * 0.05, 0.036, 0.004), (0.010, 0.010, 0.026), col, m["skin"], hand,
             rot=(math.pi / 2, 0, s * 0.4), verts=8)
    add_prim('torus', f"{name}_Ring_{s}", (s * 0.083, 0.008, 0), (1, 1, 1), col, m["gold"], hand,
             rot=(0, math.pi / 2, 0), maj=0.0095, min=0.0032, mseg=10, nseg=5)
    add_prim('sphere', f"{name}_RingGem_{s}", (s * 0.083, 0.008, 0.011), (0.0055, 0.0055, 0.0055), col,
             m["emerald"] if s > 0 else m["ruby"], hand)
    return sh, el, hand


def build_dervish(col, m, name="Dervish", mounted=False):
    root = empty(name, (0, 0, 0), col)
    rig = {"root": root}

    # --- slippers & legs
    for sx in (-1, 1):
        add_prim('cyl', f"{name}_Sirwal_{sx}", (sx * 0.095, 0.0, 0.17), (0.058, 0.058, 0.17), col, m["ivory"], root, verts=14)
        add_prim('torus', f"{name}_Anklet_{sx}", (sx * 0.095, 0, 0.075), (1, 1, 1), col, m["gold"], root,
                 maj=0.052, min=0.010, mseg=14, nseg=6)
        add_prim('sphere', f"{name}_Slipper_{sx}", (sx * 0.095, 0.045, 0.040), (0.062, 0.135, 0.040), col, m["saffron"], root)
        add_prim('cone', f"{name}_SlipperTip_{sx}", (sx * 0.095, 0.205, 0.075), (1, 1, 1), col, m["gold"], root,
                 rot=(math.radians(-150), 0, 0), r1=0.030, r2=0.0, depth=0.10, verts=12)

    # --- layered tanoura skirt (ivory under-skirt, teal over-skirt with gold hem band)
    def wave(a, amp=0.045, f=7):
        return 1.0 + amp * math.sin(a * f)

    skirt_rings = []
    for i in range(14):
        t = i / 13.0
        z = 1.02 - t * 0.84
        r = 0.168 + (t ** 1.55) * 0.40
        skirt_rings.append(ring((0, 0, z), (0, 0, 1), r, r * 0.96, n=44,
                                fn=lambda a, t=t: 1.0 + 0.055 * (t ** 2) * math.sin(a * 7.0)))
    skirt = create_loft_mesh(name + "_Tanoura", skirt_rings, col, m["ivory"], root, subsurf=1)
    hem = []
    for z, rr in ((0.205, 0.575), (0.178, 0.585)):
        hem.append(ring((0, 0, z), (0, 0, 1), rr, rr * 0.96, n=44, fn=lambda a: 1.0 + 0.055 * math.sin(a * 7.0)))
    create_loft_mesh(name + "_TanouraHem", hem, col, m["gold"], root, subsurf=1)
    over_rings = []
    for i in range(9):
        t = i / 8.0
        z = 1.04 - t * 0.46
        r = 0.176 + (t ** 1.4) * 0.215
        over_rings.append(ring((0, 0, z), (0, 0, 1), r, r * 0.97, n=44,
                               fn=lambda a, t=t: 1.0 + 0.05 * (t ** 2) * abs(math.sin(a * 4.5))))
    create_loft_mesh(name + "_Overskirt", over_rings, col, m["teal"], root, subsurf=1)
    band = [ring((0, 0, z), (0, 0, 1), 0.397 * rr, 0.385 * rr, n=44, fn=lambda a: 1.0 + 0.05 * abs(math.sin(a * 4.5)))
            for z, rr in ((0.585, 1.0), (0.558, 1.012))]
    create_loft_mesh(name + "_OverskirtTrim", band, col, m["gold"], root, subsurf=1)
    rig["skirt"] = skirt

    # --- torso: ivory shirt + teal embroidered vest
    prof = [(0.98, 0.150, 0.110), (1.10, 0.158, 0.115), (1.24, 0.190, 0.128), (1.36, 0.225, 0.135),
            (1.44, 0.205, 0.120), (1.50, 0.088, 0.088)]
    create_loft_mesh(name + "_Shirt", [ring((0, 0, z), (0, 0, 1), rx, ry, n=24) for z, rx, ry in prof],
                     col, m["ivory"], root, subsurf=2)
    vest = [(z, rx + 0.014, ry + 0.014) for z, rx, ry in prof[:5]]
    create_loft_mesh(name + "_Vest", [ring((0, 0, z), (0, 0, 1), rx, ry, n=24) for z, rx, ry in vest],
                     col, m["teal"], root, subsurf=2)
    add_prim('cube', name + "_ShirtPanel", (0, 0.133, 1.22), (0.050, 0.010, 0.215), col, m["ivory"], root,
             rot=(math.radians(-4), 0, 0), subsurf=1)
    for sx in (-1, 1):
        add_prim('cube', f"{name}_VestTrim_{sx}", (sx * 0.064, 0.140, 1.22), (0.011, 0.007, 0.215), col, m["gold"], root,
                 rot=(math.radians(-4), 0, 0), subsurf=1)
    for k in range(6):
        add_prim('sphere', f"{name}_Button_{k}", (0, 0.145, 1.07 + k * 0.058), (0.011, 0.011, 0.011), col, m["gold"], root)
    add_prim('torus', name + "_Collar", (0, 0, 1.475), (1, 1, 0.9), col, m["gold"], root, maj=0.080, min=0.016,
             mseg=22, nseg=8)
    add_prim('cyl', name + "_Neck", (0, 0, 1.53), (0.044, 0.044, 0.045), col, m["skin"], root, verts=14)

    # --- sash with knot and flowing ends
    create_loft_mesh(name + "_Sash", [ring((0, 0, z), (0, 0, 1), rx, ry, n=26) for z, rx, ry in
                                      ((0.965, 0.170, 0.128), (1.00, 0.176, 0.134), (1.06, 0.180, 0.136), (1.095, 0.174, 0.130))],
                     col, m["saffron"], root, subsurf=2)
    add_prim('sphere', name + "_SashKnot", (0.07, 0.148, 1.03), (0.044, 0.030, 0.040), col, m["saffron"], root)
    add_prim('sphere', name + "_SashBuckle", (-0.02, 0.150, 1.03), (0.040, 0.012, 0.036), col, m["gold"], root)
    add_prim('sphere', name + "_SashBuckleGem", (-0.02, 0.160, 1.03), (0.012, 0.007, 0.012), col, m["ruby"], root)
    sash_pivs = []
    for k, (px, ang) in enumerate(((0.075, 0.10), (0.095, -0.12))):
        pv = empty(f"{name}_SashEnd{k}", (px, 0.172, 1.02), col, root)
        add_prim('cube', f"{name}_SashEndCloth{k}", (0, 0.004, -0.17), (0.036, 0.006, 0.17), col, m["saffron"], pv,
                 rot=(0, 0, ang), subsurf=1)
        add_prim('cube', f"{name}_SashEndTrim{k}", (0, 0.004, -0.335), (0.040, 0.008, 0.012), col, m["gold"], pv,
                 rot=(0, 0, ang))
        sash_pivs.append(pv)
    rig["sash"] = sash_pivs

    # --- arms
    arm_r, fore_r, hand_r = build_arm(1, col, m, root, name)
    arm_l, fore_l, hand_l = build_arm(-1, col, m, root, name)
    rig.update(arm_r=arm_r, fore_r=fore_r, hand_r=hand_r, arm_l=arm_l, fore_l=fore_l, hand_l=hand_l)

    # --- head
    head = empty(name + "_Head", (0, 0, 1.64), col, root)
    rig["head"] = head
    add_prim('sphere', name + "_Skull", (0, 0, 0), (0.090, 0.098, 0.113), col, m["skin"], head, seg=26, rings=18)
    add_prim('sphere', name + "_Jaw", (0, 0.010, -0.050), (0.070, 0.074, 0.064), col, m["skin"], head)
    add_prim('cone', name + "_Nose", (0, 0.100, -0.010), (1, 1, 1), col, m["skin"], head,
             rot=(math.radians(-80), 0, 0), r1=0.017, r2=0.005, depth=0.048, verts=10)
    for sx in (-1, 1):
        add_prim('sphere', f"{name}_EyeW_{sx}", (sx * 0.038, 0.085, 0.020), (0.015, 0.008, 0.010), col, m["eye_white"], head)
        add_prim('sphere', f"{name}_Iris_{sx}", (sx * 0.038, 0.092, 0.020), (0.0075, 0.004, 0.0075), col, m["iris"], head)
        add_prim('cube', f"{name}_Brow_{sx}", (sx * 0.040, 0.088, 0.046), (0.024, 0.006, 0.0055), col, m["hair"], head,
                 rot=(0, sx * math.radians(-14), sx * math.radians(-10)), subsurf=1)
        add_prim('sphere', f"{name}_Ear_{sx}", (sx * 0.090, 0.0, -0.005), (0.013, 0.018, 0.030), col, m["skin"], head)
        add_prim('sphere', f"{name}_Stache_{sx}", (sx * 0.024, 0.097, -0.040), (0.032, 0.012, 0.011), col, m["hair"], head,
                 rot=(0, 0, sx * math.radians(-18)))
        add_prim('torus', f"{name}_Earring_{sx}", (sx * 0.094, 0.0, -0.040), (1, 1, 1), col, m["gold"], head,
                 rot=(0, math.pi / 2, 0), maj=0.011, min=0.0028, mseg=12, nseg=5)
    beard = [ring((0, 0.062 + 0.020 * k, -0.045 - k * 0.020), (0, 0, 1), 0.066 - 0.0075 * k, 0.040 - 0.0045 * k, n=16)
             for k in range(7)]
    create_loft_mesh(name + "_Beard", beard, col, m["hair"], head, subsurf=1)

    # --- turban
    for i in range(5):
        z = 0.095 + i * 0.034
        maj = 0.108 - i * 0.0075
        tilt = (0.16 if i % 2 == 0 else -0.16)
        mat = m["saffron"] if i == 2 else m["ivory"]
        add_prim('torus', f"{name}_Turban{i}", (0, 0, z), (1, 1.05, 0.95), col, mat, head,
                 rot=(tilt, 0.10 * (1 if i % 2 else -1), 0), maj=maj, min=0.040 - i * 0.0018, mseg=34, nseg=12, subsurf=0)
    add_prim('sphere', name + "_TurbanDome", (0, 0, 0.245), (0.098, 0.098, 0.062), col, m["ivory"], head)
    add_prim('cone', name + "_TurbanFinial", (0, 0, 0.300), (1, 1, 1), col, m["gold"], head, r1=0.018, r2=0.0,
             depth=0.045, verts=12)
    add_prim('cube', name + "_Brooch", (0, 0.113, 0.163), (0.026, 0.007, 0.032), col, m["gold"], head,
             rot=(0, 0, math.radians(45)), subsurf=1)
    add_prim('sphere', name + "_BroochGem", (0, 0.122, 0.163), (0.014, 0.008, 0.014), col, m["ruby"], head)
    plume = empty(name + "_Plume", (0, 0.108, 0.185), col, head)
    rig["plume"] = plume
    for k in range(5):
        spread = (k - 2) * 0.26
        add_prim('cone', f"{name}_Feather{k}", (math.sin(spread) * 0.075, -0.012 - abs(k - 2) * 0.004, 0.105 + math.cos(spread) * 0.025),
                 (1, 1.0, 1), col, m["feather"], plume, rot=(math.radians(-14), 0, -spread), r1=0.024, r2=0.0,
                 depth=0.23 - abs(k - 2) * 0.014, verts=10)
    tail = empty(name + "_TurbanTail", (0, -0.082, 0.14), col, head)
    rig["tail"] = tail
    add_prim('cube', name + "_TurbanTailCloth", (0, -0.020, -0.215), (0.052, 0.007, 0.215), col, m["teal"], tail, subsurf=1)
    add_prim('cube', name + "_TurbanTailTrim", (0, -0.020, -0.428), (0.056, 0.009, 0.010), col, m["gold"], tail)

    # --- props
    if mounted:
        rig["sword"] = build_scimitar(col, m, root, name + "_Scimitar", sheathed=False)
        rig["lamp"], rig["flame"] = build_lamp(col, m, root, name + "_Lamp")
        rig["lamp"].scale = (1.6, 1.6, 1.6)
        rig["puffs"] = []
        for k in range(7):
            pf = add_prim('sphere', f"{name}_Smoke{k}", (0, 0, 0), (0.03, 0.03, 0.03), col, m["smoke"], root, seg=12, rings=8)
            pf.visible_shadow = False
            rig["puffs"].append(pf)
    else:
        sh = build_scimitar(col, m, root, name + "_Scimitar", sheathed=True)
        sh.location = (-0.20, 0.05, 1.00)
        sh.rotation_euler = Euler((math.radians(172), math.radians(64), math.radians(0)), 'XYZ')
        lamp, flame = build_lamp(col, m, root, name + "_Lamp")
        lamp.location = (0.235, 0.060, 0.86)
        lamp.rotation_euler = Euler((0, math.radians(-4), math.radians(-28)))
        lamp.scale = (1.5, 1.5, 1.5)
        for sx_loc in (0.17, 0.215):
            pass
        add_prim('cyl', name + "_LampCord", (0.205, 0.100, 0.98), (0.004, 0.004, 0.055), col, m["gold"], root)
    return rig


# ---------------------------------------------------------------------------
# flying carpet
# ---------------------------------------------------------------------------
HW, HL = 0.60, 0.88
NU, NV = 22, 34


def carpet_z(u, v, phase, amp, curl):
    """u,v in [-1,1] across the carpet; returns z-lift (looping with phase in [0,1))."""
    w = amp * math.sin(TAU * (v * 1.25 - phase)) * (0.35 + 0.65 * abs(v))
    w += 0.45 * amp * math.sin(TAU * (u * 0.8 + phase)) * (0.3 + 0.7 * abs(u))
    w += curl * max(0.0, v - 0.45) ** 2 * 0.55          # prow curls upward
    w += 0.030 * u * u                                   # edges rise gently
    w -= 0.03 * max(0.0, -v - 0.6)                       # stern droops
    return w


def build_carpet(col, m, parent):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=NU, y_subdivisions=NV, size=2.0)
    obj = bpy.context.active_object
    obj.name = "FlyingCarpet"
    link_to(obj, col, parent)
    obj.data.materials.append(m["carpet"])
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    mx, my = max(map(abs, xs)), max(map(abs, ys))
    obj["uv"] = 1
    uv = [(v.co.x / mx, v.co.y / my) for v in obj.data.vertices]
    set_smooth(obj, True)
    sol = obj.modifiers.new("Thick", 'SOLIDIFY')
    sol.thickness = 0.026
    sol.offset = -1.0
    # fringe strands at prow and stern
    mesh = bpy.data.meshes.new("CarpetFringe_Mesh")
    fr = bpy.data.objects.new("CarpetFringe", mesh)
    link_to(fr, col, parent)
    fr.data.materials.append(m["ivory"])
    strands = 30
    verts, faces = [], []
    meta = []
    for end in (1, -1):
        for k in range(strands):
            u = -0.985 + 1.97 * k / (strands - 1)
            b = len(verts)
            du = 0.011 / HW
            for (uu, vv, ext) in ((u - du, 0, 0), (u + du, 0, 0), (u + du, 0, 1), (u - du, 0, 1)):
                verts.append((0, 0, 0))
                meta.append((uu, end, ext))
            faces.append((b, b + 1, b + 2, b + 3))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = False
    fr.modifiers.new("Thick", 'SOLIDIFY').thickness = 0.006
    # corner tassels
    tassels = []
    for su in (-1, 1):
        for sv in (-1, 1):
            ts = add_prim('sphere', f"Tassel_{su}_{sv}", (0, 0, 0), (0.040, 0.040, 0.046), col, m["gold"], parent)
            tc = add_prim('cone', f"TasselFringe_{su}_{sv}", (0, 0, 0), (1, 1, 1), col, m["saffron"], parent,
                          rot=(math.pi, 0, 0), r1=0.036, r2=0.004, depth=0.09, verts=14)
            tassels.append((su, sv, ts, tc))
    return {"obj": obj, "uv": uv, "fringe": fr, "fmeta": meta, "tassels": tassels}


def pose_carpet(car, phase, amp, curl, hover):
    obj = car["obj"]
    verts = obj.data.vertices
    for i, (u, v) in enumerate(car["uv"]):
        verts[i].co = (u * HW, v * HL, carpet_z(u, v, phase, amp, curl))
    obj.data.update()
    fv = car["fringe"].data.vertices
    for i, (u, end, ext) in enumerate(car["fmeta"]):
        vedge = end * 1.0
        z0 = carpet_z(u, vedge, phase, amp, curl)
        y = vedge * HL + end * (0.115 * ext)
        z = z0 - 0.045 * ext - (0.02 * ext if end < 0 else 0.0)
        fv[i].co = (u * HW, y, z)
    car["fringe"].data.update()
    for su, sv, ts, tc in car["tassels"]:
        z = carpet_z(su, sv, phase, amp, curl)
        ts.location = (su * (HW + 0.005), sv * (HL + 0.01), z - 0.02)
        tc.location = (su * (HW + 0.005), sv * (HL + 0.01), z - 0.085)
    return carpet_z(0.0, 0.0, phase, amp, curl)


# ---------------------------------------------------------------------------
# posing
# ---------------------------------------------------------------------------
def aim_q(rest, target):
    return Vector(rest).normalized().rotation_difference(Vector(target).normalized())


def pose_arms(rig, up_r, fo_r, up_l, fo_l):
    """Direction vectors in hero-local space (+Y forward, +Z up)."""
    for side, up_d, fo_d, a, e, h in ((1, up_r, fo_r, rig["arm_r"], rig["fore_r"], rig["hand_r"]),
                                      (-1, up_l, fo_l, rig["arm_l"], rig["fore_l"], rig["hand_l"])):
        qa = aim_q((side, 0, 0), up_d)
        qf_world = aim_q((side, 0, 0), fo_d)
        a.rotation_quaternion = qa
        e.rotation_quaternion = qa.inverted() @ qf_world
    # analytic wrist positions
    out = []
    for side, up_d, fo_d in ((1, up_r, fo_r), (-1, up_l, fo_l)):
        sh = Vector((side * SHOULDER[0], 0, SHOULDER[2]))
        el = sh + Vector(up_d).normalized() * UPPER_LEN
        wr = el + Vector(fo_d).normalized() * (FORE_LEN + 0.045)
        out.append(wr)
    return out


def pose_mounted(hero, car, phase, mode="idle"):
    th = phase * TAU
    root = hero["root"]
    s, c = math.sin(th), math.cos(th)
    if mode == "idle":
        hover = 0.30 + 0.034 * s
        amp, curl = 0.024, 0.10
        car["obj"].rotation_euler = Euler((0.018 * math.sin(th + 1.0) + 0.02, 0.022 * s, 0))
        lean = 0.02 * s
        sk_twist, sk_scale = 0.10 * s, 1.0 + 0.018 * math.sin(2 * th)
        tail_a, sash_a, plume_a = -0.10 + 0.10 * math.sin(th - 0.9), 0.06 * math.sin(th - 0.4), 0.07 * math.sin(th - 1.4)
        up_r = (0.72, 0.30 + 0.03 * s, 0.30)
        fo_r = (0.16, 0.66, 0.74 + 0.03 * c)
        up_l = (-0.55, 0.38, -0.46 + 0.02 * s)
        fo_l = (-0.12, 0.92, 0.16 + 0.03 * c)
    else:
        hover = 0.27 + 0.014 * math.sin(2 * th)
        amp, curl = 0.050, 0.16
        car["obj"].rotation_euler = Euler((0.075 + 0.012 * math.sin(2 * th), 0.03 * s, 0))
        lean = -0.20 + 0.015 * math.sin(2 * th)
        sk_twist, sk_scale = 0.18 * s, 1.0 + 0.032 * math.sin(2 * th)
        tail_a, sash_a, plume_a = -0.62 + 0.12 * math.sin(2 * th - 0.8), -0.36 + 0.10 * math.sin(2 * th), -0.55 + 0.10 * math.sin(2 * th - 1.2)
        up_r = (0.60, 0.46, 0.26)
        fo_r = (0.12, 0.78, 0.60 + 0.04 * s)
        up_l = (-0.50, 0.42, -0.30)
        fo_l = (-0.18, 0.92, 0.22 + 0.04 * c)

    car["obj"].location = (0, 0, hover)
    z0 = pose_carpet(car, phase, amp, curl, hover)
    for fo in (car["fringe"],):
        fo.location = car["obj"].location
        fo.rotation_euler = car["obj"].rotation_euler
    for su, sv, ts, tc in car["tassels"]:
        pass
    root.location = (0.0, -0.02, z0 + 0.016)
    root.rotation_euler = Euler((lean, 0, 0))
    root.scale = (0.84, 0.84, 0.84)

    hero["skirt"].rotation_euler = Euler((0, 0, sk_twist))
    hero["skirt"].scale = (sk_scale, sk_scale, 1.0)
    hero["tail"].rotation_euler = Euler((tail_a, 0, 0.05 * s))
    hero["plume"].rotation_euler = Euler((plume_a, 0.08 * s, 0))
    for k, pv in enumerate(hero["sash"]):
        pv.rotation_euler = Euler((sash_a * (1.0 + 0.4 * k), 0.05 * math.sin(th + k), 0))
    hero["head"].rotation_euler = Euler((0.04 * math.sin(th + 0.4) - lean * 0.6, 0, 0.05 * s))

    wr_r, wr_l = pose_arms(hero, up_r, fo_r, up_l, fo_l)
    # scimitar raised in right fist
    sdir = Vector((0.10, 0.50, 0.86)).normalized() if mode == "idle" else Vector((0.12, 0.72, 0.68)).normalized()
    q = aim_q((0, 0, 1), sdir)
    hero["sword"].rotation_mode = 'QUATERNION'
    hero["sword"].rotation_quaternion = q
    hero["sword"].location = wr_r + sdir * 0.06
    # genie lamp held in left palm
    lamp_pos = wr_l + Vector((0, 0, 0.012))
    hero["lamp"].location = lamp_pos
    hero["lamp"].rotation_euler = Euler((0, 0, math.radians(-90) + 0.1 * s))
    spout = lamp_pos + Vector((0.073 * 1.6 * 0, 0, 0))
    sp = lamp_pos + Vector((0, 0.118, 0.131))  # flame tip after the -90 deg yaw (spout faces +Y)
    flick = 1.0 + 0.22 * math.sin(th * 3.0)
    hero["flame"].scale = (0.0075 * flick, 0.0075 * flick, 0.021 * (1.0 + 0.3 * math.sin(th * 5.0)))
    for k, pf in enumerate(hero["puffs"]):
        t = (phase + k / len(hero["puffs"])) % 1.0
        sway = math.sin((t * 1.6 + k * 0.37) * TAU) * 0.05 * t
        pf.location = sp + Vector((sway, 0.02 * t + 0.03 * math.cos(t * TAU * 1.3), 0.02 + 0.44 * t))
        sc = 0.014 + 0.074 * math.sin(t * math.pi) ** 0.7
        pf.scale = (sc, sc, sc * 1.25)


# ---------------------------------------------------------------------------
# studio showcase
# ---------------------------------------------------------------------------
def arabian_night_bg(size=1024):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    dist = np.sqrt(((xx - 0.5) * 1.1) ** 2 + ((yy - 0.45) * 1.2) ** 2)
    halo = np.clip(1.0 - dist * 1.35, 0, 1) ** 2.0
    horizon = np.clip(1.0 - np.abs(yy - 0.80) * 3.0, 0, 1) ** 1.6
    sky = np.clip(1.0 - yy * 1.1, 0, 1)
    r = 14 + 26 * sky + 120 * halo + 150 * horizon
    g = 24 + 46 * sky + 78 * halo + 78 * horizon
    b = 58 + 104 * sky + 70 * halo + 20 * horizon
    # crescent moon
    cx, cy, R = 0.80, 0.16, 0.075
    d1 = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    d2 = np.sqrt((xx - cx - 0.035) ** 2 + (yy - cy + 0.012) ** 2)
    moon = np.clip((R - d1) * 120, 0, 1) * (1 - np.clip((R * 0.92 - d2) * 120, 0, 1))
    r += 230 * moon; g += 215 * moon; b += 170 * moon
    # stars
    rng = np.random.default_rng(9)
    for _ in range(190):
        sx, sy = rng.random(), rng.random() * 0.62
        br = rng.random() * 0.9 + 0.1
        dd = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
        st = np.clip(1.0 - dd * 700, 0, 1) * br
        r += 220 * st; g += 220 * st; b += 235 * st
    # faint arabesque lattice in the dusk glow
    lat = (0.5 + 0.5 * np.cos(xx * 62) * np.cos(yy * 62)) ** 6
    r += 26 * lat * halo; g += 18 * lat * halo; b += 8 * lat * halo
    # dune silhouettes
    dune = 0.84 + 0.04 * np.sin(xx * 5.0 + 0.8) + 0.022 * np.sin(xx * 11.0)
    dm = (yy > dune).astype(np.float32)
    r = r * (1 - dm) + (88 + 40 * (yy - 0.84) * 3) * dm
    g = g * (1 - dm) + (52 + 20 * (yy - 0.84) * 3) * dm
    b = b * (1 - dm) + (46) * dm
    vig = np.clip(1.15 - (np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 1.05), 0.35, 1.0)
    return np.stack([np.clip(r * vig, 0, 255), np.clip(g * vig, 0, 255), np.clip(b * vig, 0, 255),
                     np.full((size, size), 255.0)], axis=-1).astype(np.uint8)


def render_tpose_and_portrait(scene, tpose_col, m):
    studio = bpy.data.collections.new("Dervish_Studio")
    scene.collection.children.link(studio)
    add_prim('cyl', "Studio_Dais", (0, 0, -0.10), (1.0, 1.0, 0.10), studio, m["zellige"], verts=48)
    add_prim('torus', "Studio_DaisRim", (0, 0, -0.004), (1.0, 1.0, 0.26), studio, m["gold"], maj=1.0, min=0.05,
             mseg=48, nseg=12)
    add_prim('cyl', "Studio_DaisBase", (0, 0, -0.24), (1.08, 1.08, 0.07), studio, m["sandstone"], verts=48)
    for lname, energy, rgb, loc, tgt, sz in [
        ("Studio_Key", 420.0, (1.0, 0.88, 0.66), (-2.2, 2.6, 2.8), (0, 0, 1.2), 1.6),
        ("Studio_TealRim", 520.0, (0.35, 0.85, 1.0), (2.3, -2.0, 2.5), (0, 0, 1.3), 1.7),
        ("Studio_WarmFill", 150.0, (1.0, 0.62, 0.35), (2.5, 2.2, 1.2), (0, 0, 1.0), 2.4),
    ]:
        ld = bpy.data.lights.new(lname, type='AREA')
        ld.energy, ld.color, ld.size = energy, rgb, sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        studio.objects.link(lo)

    scene.render.film_transparent = True
    scene.cycles.samples = 16 if QUICK else 56
    res = 512 if QUICK else 1024
    setup_preview_camera(scene, res, res, location=(0.0, 3.85, 1.30), target=(0.0, 0.0, 1.06), lens=54.0)
    tmp = "/tmp/coh_dervish_tpose_raw.png"
    render_to(tmp, postprocess=True, saturation=1.2, contrast=1.14, warmth=1.05, sharpen_amount=0.35)
    bg = Image.fromarray(arabian_night_bg(1024), "RGBA").resize((res, res), Image.Resampling.LANCZOS)
    comp = Image.alpha_composite(bg, Image.open(tmp).convert("RGBA"))
    out = os.path.join(PREVIEW_DIR, "hero_dervish_tpose.png")
    comp.convert("RGB").save(out, optimize=True)
    print("Saved T-pose preview:", out)

    scene.cycles.samples = 20 if QUICK else 48
    setup_preview_camera(scene, 256, 256, location=(-0.40, 1.22, 1.80), target=(0.0, 0.0, 1.73), lens=62.0)
    tmp2 = "/tmp/coh_dervish_port_raw.png"
    render_to(tmp2, postprocess=True, saturation=1.22, contrast=1.16, warmth=1.05, sharpen_amount=0.45)
    pbg = Image.fromarray(arabian_night_bg(1024), "RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    pc = Image.alpha_composite(pbg, Image.open(tmp2).convert("RGBA")).resize((128, 128), Image.Resampling.LANCZOS)
    pc.convert("RGB").save(os.path.join(OUT_DIR, "dervish_portrait.png"), optimize=True)
    print("Saved portrait")
    studio.hide_render = True


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    m = make_mats()

    tcol = bpy.data.collections.new("Dervish_TPose")
    scene.collection.children.link(tcol)
    build_dervish(tcol, m, name="Dervish_TPose", mounted=False)

    mcol = bpy.data.collections.new("Dervish_Flying")
    scene.collection.children.link(mcol)
    pivot = empty("Dervish_MountPivot", (0, 0, 0), mcol)
    car = build_carpet(mcol, m, pivot)
    car["obj"].parent = pivot
    hero = build_dervish(mcol, m, name="Dervish_Rider", mounted=True)
    hero["root"].parent = car["obj"]
    pose_mounted(hero, car, 0.0, "idle")

    tcol.hide_render = False
    mcol.hide_render = True
    save_blend("hero_dervish.blend")

    if "--sprites-only" not in sys.argv:
        render_tpose_and_portrait(scene, tcol, m)

    tcol.hide_render = True
    mcol.hide_render = False
    create_shadow_catcher(size=10.0, z=0.0)
    scene.render.film_transparent = True
    scene.cycles.samples = 10 if QUICK else 20
    scene.cycles.adaptive_threshold = 0.035
    target_z = 0.96
    setup_iso_camera(scene, FRAME_W, FRAME_H, target=(0, 0, target_z), tile_px_w=64)
    anchor_y = int(round(FRAME_H / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))

    only = [a for a in sys.argv if a.startswith("--only=")]
    dirs = DIRECTIONS if not only else only[0].split("=")[1].split(",")
    tmp = "/tmp/coh_dervish_frame.png"
    for anim, nframes, fname in (("idle", IDLE_FRAMES, "dervish_idle_sheet.png"),
                                 ("move", MOVE_FRAMES, "dervish_move_sheet.png")):
        sheet = Image.new("RGBA", (FRAME_W * nframes, FRAME_H * len(dirs)), (0, 0, 0, 0))
        for row, dname in enumerate(dirs):
            pivot.rotation_euler = Euler((0, 0, DIR_YAWS[dname]))
            for ci in range(nframes):
                pose_mounted(hero, car, ci / float(nframes), anim)
                bpy.context.view_layer.update()
                scene.render.filepath = tmp
                bpy.ops.render.render(write_still=True)
                postprocess_sprite(tmp, saturation=1.24, contrast=1.14, warmth=1.05, sharpen_amount=0.5)
                sheet.paste(Image.open(tmp).convert("RGBA"), (ci * FRAME_W, row * FRAME_H))
            print(f"  Rendered dervish {anim} dir={dname}")
        path = os.path.join(OUT_DIR if not only else "/tmp", fname)
        sheet.save(path, optimize=True)
        print("Saved", path, sheet.size)

    if not only:
        meta = {
            "frame_w": FRAME_W, "frame_h": FRAME_H, "anchor_x": FRAME_W // 2, "anchor_y": anchor_y,
            "directions": DIRECTIONS,
            "animations": {
                "idle": {"frames": IDLE_FRAMES, "fps": 10.0, "sheet": "dervish_idle_sheet.png"},
                "move": {"frames": MOVE_FRAMES, "fps": 16.0, "sheet": "dervish_move_sheet.png"},
            },
        }
        with open(os.path.join(OUT_DIR, "dervish_meta.json"), "w") as fp:
            json.dump(meta, fp, indent=2)
    print("DERVISH HERO COMPLETE")


if __name__ == "__main__":
    main()
