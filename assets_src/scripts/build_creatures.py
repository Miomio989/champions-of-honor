"""
Neutral Desert Creatures (v0.03) — eight sculpted, textured creatures rendered as 12-frame idle
sheets (assets/sprites/creatures/) plus one preview render each in ./visuals-preview/.
Humanoids (Dunestalker Brute, Nomad Spearman, Sand Imp) get a T-pose preview; animals get a
neutral standing pose. NO flags (creatures are neutral) and no gameplay mechanics yet.
Source: assets_src/models/creatures.blend
"""
import os
import sys
import math
import random
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desert_common import *  # noqa

CRE_DIR = os.path.join(SPRITES_DIR, "creatures")
os.makedirs(CRE_DIR, exist_ok=True)
CTX = {}


def ell(name, loc, sc, mat, rot=(0, 0, 0), parent=None):
    return add_prim('sphere', name, loc, sc, CTX["col"], mat, parent or CTX["root"], rot=rot, seg=14, rings=10)


def limb(name, pts, mat, sides=8, pivot=None):
    """Tapered tube through [(xyz, radius)...]; optional pivot so it can swing around a joint."""
    pv = Vector(pivot) if pivot is not None else Vector((0, 0, 0))
    pr = [((Vector(p) - pv)[:], r) for p, r in pts]
    o = build_branch_tube(name, pr, CTX["col"], mat, sides=sides)
    o.location = pv
    o.parent = CTX["root"]
    return o


def pivot(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    link_to(e, CTX["col"], parent or CTX["root"])
    e.location = loc
    return e


def cone_between(name, a, b, r, mat, r2=0.0, verts=10, parent=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return add_prim('cone', name, tuple((a + b) / 2), (1, 1, d.length / 2), CTX["col"], mat, parent or CTX["root"],
                    rot=tuple(q.to_euler()), r1=r, r2=r2, depth=2.0, verts=verts)


def new_creature(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    root = bpy.data.objects.new(name + "_Root", None)
    link_to(root, col)
    CTX.update(col=col, root=root, wig=[])
    return col, root


def wig(obj, kind, axis, amp, off=0.0):
    base = obj.location[axis] if kind == "loc" else (obj.rotation_euler[axis] if kind == "rot" else obj.scale[axis])
    CTX["wig"].append((obj, kind, axis, base, amp, off))


def make_anim(root, wigs, bob=0.012):
    base_z = root.location.z

    def fn(p):
        root.location.z = base_z + bob * math.sin(p * math.tau)
        for obj, kind, axis, base, amp, off in wigs:
            v = base + amp * math.sin(p * math.tau + off)
            if kind == "loc":
                obj.location[axis] = v
            elif kind == "rot":
                obj.rotation_euler[axis] = v
            else:
                obj.scale[axis] = v
    return fn


def mats():
    M = make_textured_mat
    c = {}
    c["brute"] = M("C_BruteSkin", "hero_skin_oiled.png", tint=(0.30, 0.31, 0.38, 1), roughness=0.8, bump_strength=0.4, ao_strength=0.5, scale=(2, 2, 2))
    c["brute_cloth"] = M("C_BruteCloth", "wolf_fur_pelt.png", tint=(0.55, 0.40, 0.30, 1), roughness=0.9, bump_strength=0.4, ao_strength=0.5, scale=(2, 2, 2))
    c["bone"] = M("C_Bone", "marble_stone.png", tint=(1.0, 0.92, 0.75, 1), roughness=0.6, ao_strength=0.4)
    c["eye"] = M("C_EyeGlow", None, tint=(1.0, 0.8, 0.2, 1), roughness=0.3, ao_strength=0.0, emission_color=(1.0, 0.7, 0.1), emission_strength=5.0)
    c["eye_red"] = M("C_EyeRed", None, tint=(1.0, 0.1, 0.05, 1), roughness=0.3, ao_strength=0.0, emission_color=(1.0, 0.1, 0.05), emission_strength=5.0)
    c["wood"] = M("C_Wood", "wood_planks.png", tint=(0.7, 0.5, 0.34, 1), roughness=0.8, bump_strength=0.3, ao_strength=0.5, scale=(3, 3, 3))
    c["iron"] = M("C_Iron", "dark_iron_armor.png", tint=(0.55, 0.58, 0.68, 1), roughness=0.4, metallic=0.85, ao_strength=0.4, scale=(2, 2, 2))
    c["squid"] = M("C_Squid", "hero_skin_oiled.png", tint=(0.62, 0.56, 0.72, 1), roughness=0.4, specular=0.7, bump_strength=0.3, ao_strength=0.4, scale=(2, 2, 2))
    c["squid_dark"] = M("C_SquidDark", "hero_skin_oiled.png", tint=(0.34, 0.28, 0.46, 1), roughness=0.5, bump_strength=0.3, ao_strength=0.4, scale=(2, 2, 2))
    c["jackal"] = M("C_Jackal", "wolf_fur_pelt.png", tint=(0.78, 0.74, 0.70, 1), roughness=0.95, bump_strength=0.5, ao_strength=0.5, scale=(2.2, 2.2, 2.2))
    c["jackal_dark"] = M("C_JackalDark", "wolf_fur_pelt.png", tint=(0.38, 0.35, 0.34, 1), roughness=0.95, bump_strength=0.5, ao_strength=0.5, scale=(2.2, 2.2, 2.2))
    c["feather"] = M("C_Feathers", "feathers.png", tint=(0.9, 0.82, 0.74, 1), roughness=0.85, bump_strength=0.5, ao_strength=0.5, scale=(1.8, 1.8, 1.8))
    c["feather_dark"] = M("C_FeathersDark", "feathers.png", tint=(0.45, 0.38, 0.34, 1), roughness=0.85, bump_strength=0.5, ao_strength=0.5, scale=(1.8, 1.8, 1.8))
    c["bald"] = M("C_BaldSkin", "hero_skin_oiled.png", tint=(1.1, 0.55, 0.5, 1), roughness=0.7, bump_strength=0.4, ao_strength=0.4, scale=(3, 3, 3))
    c["beak"] = M("C_Beak", None, tint=(0.92, 0.72, 0.18, 1), roughness=0.4, ao_strength=0.3)
    c["white"] = M("C_UniWhite", "wolf_fur_pelt.png", tint=(1.5, 1.5, 1.6, 1), roughness=0.55, bump_strength=0.15, ao_strength=0.35, scale=(2, 2, 2), rim_boost=0.15)
    c["horn"] = M("C_UniHorn", "gold_metal.png", tint=(1.05, 0.85, 0.45, 1), roughness=0.25, metallic=0.8, ao_strength=0.3)
    c["hoof"] = M("C_Hoof", None, tint=(0.18, 0.15, 0.16, 1), roughness=0.4, ao_strength=0.3)
    rb = [(0.95, 0.12, 0.12), (1.0, 0.5, 0.1), (1.0, 0.9, 0.2), (0.2, 0.8, 0.3), (0.2, 0.55, 1.0), (0.6, 0.3, 0.95)]
    c["rainbow"] = [M(f"C_Rainbow{i}", None, tint=(*col, 1), roughness=0.5, ao_strength=0.2, emission_color=col, emission_strength=0.25) for i, col in enumerate(rb)]
    c["scales"] = M("C_Scales", "reptile_scales.png", tint=(0.8, 1.0, 0.7, 1), roughness=0.45, specular=0.6, bump_strength=0.6, ao_strength=0.4, scale=(3, 3, 3))
    c["belly"] = M("C_Belly", "sail_canvas.png", tint=(0.95, 0.85, 0.45, 1), roughness=0.6, bump_strength=0.2, ao_strength=0.3)
    c["human"] = M("C_NomadSkin", "hero_skin_oiled.png", tint=(0.95, 0.68, 0.5, 1), roughness=0.6, bump_strength=0.2, ao_strength=0.4, scale=(3, 3, 3))
    c["robe"] = M("C_NomadRobe", "sail_canvas.png", tint=(0.95, 0.8, 0.55, 1), roughness=0.85, bump_strength=0.4, ao_strength=0.5, scale=(2.5, 2.5, 2.5))
    c["turban"] = M("C_Turban", "crimson_cloak.png", tint=(1.1, 1.0, 1.0, 1), roughness=0.8, bump_strength=0.4, ao_strength=0.4, scale=(2.5, 2.5, 2.5))
    c["imp"] = M("C_ImpSkin", "hero_skin_oiled.png", tint=(1.25, 0.2, 0.14, 1), roughness=0.5, specular=0.5, bump_strength=0.3, ao_strength=0.4, scale=(3, 3, 3))
    c["imp_wing"] = M("C_ImpWing", "crimson_cloak.png", tint=(0.8, 0.3, 0.35, 1), roughness=0.6, ao_strength=0.4, scale=(2.5, 2.5, 2.5))
    c["gold"] = M("C_Gold", "gold_metal.png", tint=(1.0, 0.76, 0.3, 1), roughness=0.3, metallic=0.85, ao_strength=0.3)
    return c


def humanoid(c, s, wide, hunch, skin, head_r, arm_len, tpose, leg_t=1.0, name="H"):
    hz = 0.52 * s
    bx = hunch * s * 0.5
    ell(f"{name}_Pelvis", (0, 0, hz), (0.17 * s * wide, 0.2 * s * wide, 0.12 * s), skin)
    torso = ell(f"{name}_Torso", (bx * 0.5, 0, hz + 0.30 * s), (0.20 * s * wide, 0.27 * s * wide, 0.30 * s), skin, rot=(0, hunch * 0.9, 0))
    head = ell(f"{name}_Head", (bx + 0.07 * s, 0, hz + 0.70 * s + head_r * 0.4), (head_r * 1.1, head_r, head_r * 1.15), skin)
    arms, hands = [], {}
    for sy in (-1, 1):
        lw = sy * 0.12 * s * wide
        limb(f"{name}_Leg_{sy}", [((0, lw, hz), 0.085 * leg_t * s), ((0.03 * s, lw * 1.05, hz * 0.5), 0.07 * leg_t * s), ((0.0, lw * 1.05, 0.04 * s), 0.055 * leg_t * s)], skin)
        ell(f"{name}_Foot_{sy}", (0.07 * s, lw * 1.05, 0.03 * s), (0.12 * s, 0.065 * s, 0.045 * s), skin)
        sh = Vector((bx * 0.7, sy * 0.28 * s * wide, hz + 0.50 * s))
        if tpose:
            el = sh + Vector((0, sy * arm_len * 0.5 * s, 0))
            hd = sh + Vector((0, sy * arm_len * s, 0))
        else:
            el = sh + Vector((0.02 * s, sy * 0.06 * s, -0.22 * s))
            hd = sh + Vector((0.10 * s, sy * 0.02 * s, -0.42 * s * (arm_len / 0.55)))
        a = limb(f"{name}_Arm_{sy}", [(tuple(sh), 0.085 * s), (tuple(el), 0.075 * s), (tuple(hd), 0.062 * s)], skin, pivot=tuple(sh))
        ell(f"{name}_Hand_{sy}", tuple(hd), (0.075 * s,) * 3, skin)
        arms.append((a, sy))
        hands[sy] = hd
        wig(a, "rot", 1, 0.07 * sy, 0.0 if sy > 0 else math.pi)
    wig(head, "loc", 2, 0.012 * s, 0.7)
    wig(torso, "scale", 2, 0.015, 0.0)
    return dict(head=head, torso=torso, hands=hands, hz=hz, bx=bx)


# ------------------------------------------------------------------ the eight creatures
def c_brute(c, tpose):
    col, root = new_creature("DuneBrute" + ("_T" if tpose else ""))
    h = humanoid(c, 1.55, 1.35, 0.20, c["brute"], 0.15, 0.62, tpose, 1.25, "Brute")
    hz, bx = h["hz"], h["bx"]
    ell("Brute_Belly", (bx * 0.5 + 0.1, 0, hz + 0.14), (0.24, 0.30, 0.20), c["brute"])
    ell("Brute_Loin", (0.02, 0, hz - 0.12), (0.26, 0.31, 0.16), c["brute_cloth"])
    for sy in (-1, 1):
        cone_between(f"Brute_Tusk_{sy}", (bx + 0.2, sy * 0.06, hz + 1.24), (bx + 0.24, sy * 0.07, hz + 1.42), 0.025, c["bone"])
        ell(f"Brute_Eye_{sy}", (bx + 0.235, sy * 0.06, hz + 1.38), (0.022,) * 3, c["eye_red"])
        ell(f"Brute_Shoulder_{sy}", (bx * 0.7, sy * 0.42, hz + 0.78), (0.15, 0.14, 0.12), c["brute"])
    ell("Brute_Brow", (bx + 0.17, 0, hz + 1.43), (0.06, 0.13, 0.03), c["brute"])
    if not tpose:
        hd = h["hands"][-1]
        cone_between("Brute_ClubShaft", tuple(hd + Vector((-0.05, 0, -0.2))), tuple(hd + Vector((0.16, -0.05, 0.75))), 0.045, c["wood"], r2=0.11)
        for i in range(5):
            a = i * 1.26
            ell(f"Brute_Spike_{i}", tuple(hd + Vector((0.14 + math.cos(a) * 0.1, -0.05 + math.sin(a) * 0.1, 0.55 + 0.05 * (i % 2)))), (0.025,) * 3, c["iron"])
    return col, root, make_anim(root, CTX["wig"], 0.01), dict(dist=7.5, tz=1.05, rot=-90, tpose=True, rx=130, ry=150, tzs=0.75)


def c_squid(c, tpose):
    col, root = new_creature("SandSquid")
    ell("Squid_Mantle", (0, 0, 0.92), (0.30, 0.26, 0.40), c["squid"], rot=(0, 0.2, 0))
    ell("Squid_Head", (0.1, 0, 0.62), (0.26, 0.24, 0.20), c["squid"])
    ell("Squid_Ridge", (-0.04, 0, 1.12), (0.12, 0.08, 0.2), c["squid_dark"], rot=(0, 0.4, 0))
    for sy in (-1, 1):
        st = limb(f"Squid_Stalk_{sy}", [((0.15, sy * 0.12, 0.74), 0.035), ((0.2, sy * 0.2, 0.92), 0.03), ((0.22, sy * 0.24, 1.06), 0.026)], c["squid"], pivot=(0.15, sy * 0.12, 0.74))
        ell(f"Squid_Eye_{sy}", (0.22, sy * 0.24, 1.1), (0.055,) * 3, c["eye"])
        ell(f"Squid_Pupil_{sy}", (0.27, sy * 0.24, 1.1), (0.022,) * 3, c["squid_dark"])
        wig(st, "rot", 1, 0.12, sy)
    tents = []
    for i in range(8):
        a = i / 8 * math.tau
        dx, dy = math.cos(a), math.sin(a)
        pts = [((dx * 0.12, dy * 0.12, 0.5), 0.07), ((dx * 0.26, dy * 0.26, 0.32), 0.058), ((dx * 0.46, dy * 0.46, 0.12), 0.042),
               ((dx * 0.62 + dy * 0.1, dy * 0.62 - dx * 0.1, 0.04), 0.028), ((dx * 0.74 + dy * 0.2, dy * 0.74 - dx * 0.2, 0.06), 0.016)]
        t = limb(f"Squid_Tentacle_{i}", pts, c["squid"], pivot=(0, 0, 0.5))
        wig(t, "rot", 2, 0.10, i * 0.9)
        tents.append(t)
    return col, root, make_anim(root, CTX["wig"], 0.02), dict(dist=6.2, tz=0.7, rot=-60, tpose=False, rx=110, ry=110, tzs=0.5)


def c_jackal(c, tpose):
    col, root = new_creature("DuneJackal")
    ell("Jackal_Body", (0, 0, 0.5), (0.46, 0.2, 0.2), c["jackal"])
    ell("Jackal_Chest", (0.3, 0, 0.54), (0.22, 0.19, 0.22), c["jackal"])
    ell("Jackal_Rump", (-0.32, 0, 0.5), (0.2, 0.18, 0.2), c["jackal"])
    ell("Jackal_Back", (0, 0, 0.62), (0.44, 0.12, 0.08), c["jackal_dark"])
    neck = limb("Jackal_Neck", [((0.36, 0, 0.58), 0.1), ((0.5, 0, 0.7), 0.085), ((0.58, 0, 0.78), 0.08)], c["jackal"], pivot=(0.36, 0, 0.58))
    head = pivot("Jackal_HeadPiv", (0.62, 0, 0.8))
    ell("Jackal_Skull", (0, 0, 0), (0.11, 0.085, 0.085), c["jackal"], parent=head)
    ell("Jackal_Snout", (0.12, 0, -0.025), (0.12, 0.05, 0.045), c["jackal_dark"], parent=head)
    ell("Jackal_Nose", (0.235, 0, -0.01), (0.022,) * 3, c["hoof"], parent=head)
    for sy in (-1, 1):
        cone_between(f"Jackal_Ear_{sy}", (-0.02, sy * 0.05, 0.06), (-0.07, sy * 0.08, 0.26), 0.05, c["jackal"], parent=head)
        ell(f"Jackal_Eye_{sy}", (0.07, sy * 0.062, 0.025), (0.016,) * 3, c["eye"], parent=head)
    wig(head, "rot", 1, 0.10, 0.5)
    for fx, sy in [(0.3, -1), (0.3, 1), (-0.32, -1), (-0.32, 1)]:
        limb(f"Jackal_Leg_{fx}_{sy}", [((fx, sy * 0.11, 0.5), 0.07), ((fx + 0.02, sy * 0.11, 0.26), 0.045), ((fx + 0.04, sy * 0.11, 0.03), 0.04)], c["jackal"])
        ell(f"Jackal_Paw_{fx}_{sy}", (fx + 0.07, sy * 0.11, 0.03), (0.07, 0.05, 0.035), c["jackal_dark"])
    tail = limb("Jackal_Tail", [((-0.46, 0, 0.55), 0.06), ((-0.62, 0, 0.5), 0.07), ((-0.76, 0, 0.36), 0.06), ((-0.8, 0, 0.22), 0.03)], c["jackal_dark"], pivot=(-0.46, 0, 0.55))
    wig(tail, "rot", 2, 0.28, 0.0)
    return col, root, make_anim(root, CTX["wig"], 0.008), dict(dist=5.4, tz=0.5, rot=-55, tpose=False, rx=120, ry=104, tzs=0.5)


def c_vulture(c, tpose):
    col, root = new_creature("CarrionVulture")
    ell("Vul_Body", (0, 0, 0.55), (0.30, 0.2, 0.28), c["feather"], rot=(0, -0.5, 0))
    ell("Vul_Breast", (0.14, 0, 0.5), (0.2, 0.18, 0.2), c["feather"])
    neck = limb("Vul_Neck", [((0.2, 0, 0.7), 0.07), ((0.3, 0, 0.88), 0.05), ((0.34, 0, 1.0), 0.045)], c["bald"], pivot=(0.2, 0, 0.7))
    ell("Vul_Ruff", (0.2, 0, 0.72), (0.13, 0.15, 0.08), c["feather"])
    head = pivot("Vul_HeadPiv", (0.35, 0, 1.03))
    ell("Vul_Head", (0, 0, 0), (0.075, 0.06, 0.065), c["bald"], parent=head)
    cone_between("Vul_Beak", (0.05, 0, -0.005), (0.2, 0, -0.05), 0.04, c["beak"], r2=0.005, parent=head)
    for sy in (-1, 1):
        ell(f"Vul_Eye_{sy}", (0.035, sy * 0.045, 0.02), (0.014,) * 3, c["eye"], parent=head)
    wig(head, "rot", 1, 0.12, 0.4)
    for sy in (-1, 1):
        pv = pivot(f"Vul_WingPiv_{sy}", (0.02, sy * 0.16, 0.7))
        pv.rotation_euler = (sy * -0.35, 0, 0)
        limb(f"Vul_WingBone_{sy}", [((0, 0, 0), 0.05), ((0, sy * 0.4, -0.02), 0.04), ((-0.04, sy * 0.75, -0.06), 0.03)], c["feather_dark"], pivot=(0, 0, 0)).parent = pv
        for i in range(7):
            f = ell(f"Vul_Pinion_{sy}_{i}", (-0.1 - 0.02 * i, sy * (0.12 + 0.12 * i), -0.04 - 0.03 * i), (0.2 - 0.01 * i, 0.07, 0.022), c["feather_dark"] if i % 2 else c["feather"], rot=(0, 0, sy * 0.25), parent=pv)
        wig(pv, "rot", 0, 0.12 * sy, 0.0)
    for i in range(5):
        ell(f"Vul_Tail_{i}", (-0.34 - 0.08 * math.cos((i - 2) * 0.3), (i - 2) * 0.07, 0.42), (0.18, 0.04, 0.02), c["feather_dark"], rot=(0, 0.2, (i - 2) * 0.22))
    for sy in (-1, 1):
        limb(f"Vul_Leg_{sy}", [((0, sy * 0.08, 0.4), 0.04), ((0.02, sy * 0.08, 0.2), 0.03), ((0.04, sy * 0.08, 0.03), 0.028)], c["beak"])
        ell(f"Vul_Talon_{sy}", (0.1, sy * 0.08, 0.03), (0.1, 0.04, 0.02), c["beak"])
    return col, root, make_anim(root, CTX["wig"], 0.008), dict(dist=6.2, tz=0.62, rot=-55, tpose=False, rx=130, ry=120, tzs=0.6)


def c_unicorn(c, tpose):
    col, root = new_creature("PrismUnicorn")
    ell("Uni_Barrel", (0, 0, 0.82), (0.55, 0.26, 0.28), c["white"])
    ell("Uni_Chest", (0.38, 0, 0.88), (0.26, 0.24, 0.3), c["white"])
    ell("Uni_Croup", (-0.4, 0, 0.86), (0.28, 0.25, 0.28), c["white"])
    limb("Uni_Neck", [((0.45, 0, 0.95), 0.17), ((0.58, 0, 1.2), 0.13), ((0.66, 0, 1.4), 0.1)], c["white"])
    head = pivot("Uni_HeadPiv", (0.7, 0, 1.45))
    ell("Uni_Skull", (0, 0, 0), (0.15, 0.1, 0.11), c["white"], rot=(0, -0.5, 0), parent=head)
    ell("Uni_Muzzle", (0.15, 0, -0.1), (0.12, 0.075, 0.075), c["white"], rot=(0, -0.5, 0), parent=head)
    cone_between("Uni_Horn", (0.05, 0, 0.1), (0.24, 0, 0.5), 0.032, c["horn"], parent=head)
    for sy in (-1, 1):
        cone_between(f"Uni_Ear_{sy}", (-0.06, sy * 0.06, 0.1), (-0.1, sy * 0.09, 0.28), 0.035, c["white"], parent=head)
        ell(f"Uni_Eye_{sy}", (0.07, sy * 0.085, 0.03), (0.02,) * 3, c["hoof"], parent=head)
    wig(head, "rot", 1, 0.07, 0.6)
    for i, mt in enumerate(c["rainbow"]):
        t = i / 5.0
        ell(f"Uni_Mane_{i}", (0.5 + 0.17 * t - 0.02, 0, 1.38 - 0.4 * t + 0.05), (0.07, 0.05, 0.14), mt, rot=(0, -0.5 + 0.3 * t, 0))
        ell(f"Uni_Fore_{i}", (0.74, 0, 1.52 - 0.02 * i), (0.05, 0.04, 0.05), mt)
    for fx, sy in [(0.4, -1), (0.4, 1), (-0.4, -1), (-0.4, 1)]:
        limb(f"Uni_Leg_{fx}_{sy}", [((fx, sy * 0.15, 0.78), 0.1), ((fx + 0.02, sy * 0.15, 0.4), 0.06), ((fx + 0.03, sy * 0.15, 0.1), 0.05)], c["white"])
        ell(f"Uni_Hoof_{fx}_{sy}", (fx + 0.05, sy * 0.15, 0.04), (0.08, 0.06, 0.05), c["hoof"])
    for i, mt in enumerate(c["rainbow"]):
        a = (i - 2.5) * 0.09
        tl = limb(f"Uni_Tail_{i}", [((-0.6, a * 0.5, 0.95), 0.04), ((-0.78, a, 0.8), 0.045), ((-0.86, a * 1.8, 0.5), 0.04), ((-0.82, a * 2.2, 0.25), 0.02)], mt, pivot=(-0.6, a * 0.5, 0.95))
        wig(tl, "rot", 2, 0.2, i * 0.5)
    return col, root, make_anim(root, CTX["wig"], 0.01), dict(dist=7.4, tz=0.85, rot=-55, tpose=False, rx=170, ry=150, tzs=0.8)


def c_basilisk(c, tpose):
    col, root = new_creature("EmeraldBasilisk")
    body = limb("Bas_Body", [((-0.45, 0, 0.2), 0.12), ((-0.2, 0.05, 0.3), 0.2), ((0.15, 0, 0.34), 0.22), ((0.4, -0.04, 0.42), 0.17)], c["scales"])
    neck = limb("Bas_Neck", [((0.4, -0.04, 0.42), 0.15), ((0.55, 0, 0.62), 0.12), ((0.56, 0.04, 0.84), 0.1), ((0.62, 0.04, 0.98), 0.09)], c["scales"], pivot=(0.4, -0.04, 0.42))
    ell("Bas_Belly", (0.1, 0.0, 0.2), (0.4, 0.15, 0.1), c["belly"])
    head = pivot("Bas_HeadPiv", (0.68, 0.04, 1.0))
    ell("Bas_Skull", (0, 0, 0), (0.15, 0.1, 0.09), c["scales"], parent=head)
    ell("Bas_Jaw", (0.1, 0, -0.06), (0.14, 0.07, 0.04), c["belly"], parent=head)
    for sy in (-1, 1):
        ell(f"Bas_Eye_{sy}", (0.06, sy * 0.085, 0.04), (0.026,) * 3, c["eye_red"], parent=head)
        cone_between(f"Bas_Horn_{sy}", (-0.05, sy * 0.06, 0.05), (-0.22, sy * 0.1, 0.16), 0.035, c["bone"], parent=head)
    for i in range(6):
        cone_between(f"Bas_Crest_{i}", (0.55 - i * 0.12, 0.0, 0.62 + 0.06 * i if i < 3 else 0.72 - 0.1 * i), (0.53 - i * 0.12, 0, 0.8 + 0.04 * (i < 3) - 0.05 * i + 0.0), 0.03, c["eye"] if False else c["belly"])
    wig(head, "rot", 2, 0.12, 0.3)
    wig(neck, "rot", 2, 0.06, 0.0)
    for fx, sy in [(0.25, -1), (0.25, 1), (-0.3, -1), (-0.3, 1)]:
        limb(f"Bas_Leg_{fx}_{sy}", [((fx, sy * 0.17, 0.3), 0.075), ((fx + 0.04, sy * 0.3, 0.14), 0.05), ((fx + 0.1, sy * 0.33, 0.03), 0.04)], c["scales"])
        for k in range(3):
            cone_between(f"Bas_Claw_{fx}_{sy}_{k}", (fx + 0.1, sy * 0.33 + (k - 1) * 0.04, 0.03), (fx + 0.2, sy * 0.33 + (k - 1) * 0.06, 0.01), 0.02, c["bone"])
    tail = limb("Bas_Tail", [((-0.45, 0, 0.2), 0.12), ((-0.7, 0.18, 0.12), 0.1), ((-0.95, 0.35, 0.08), 0.07), ((-1.15, 0.25, 0.1), 0.04), ((-1.25, 0.1, 0.16), 0.015)], c["scales"], pivot=(-0.45, 0, 0.2))
    wig(tail, "rot", 2, 0.2, 0.0)
    return col, root, make_anim(root, CTX["wig"], 0.008), dict(dist=7.0, tz=0.55, rot=-55, tpose=False, rx=140, ry=120, tzs=0.5)


def c_nomad(c, tpose):
    col, root = new_creature("NomadSpearman" + ("_T" if tpose else ""))
    h = humanoid(c, 1.28, 0.9, 0.04, c["human"], 0.115, 0.55, tpose, 0.8, "Nomad")
    hz = h["hz"]
    cone_between("Nomad_Robe", (0, 0, 0.04), (0.0, 0, hz + 0.45), 0.34, c["robe"], r2=0.2, verts=16)
    ell("Nomad_Sash", (0.0, 0, hz + 0.05), (0.2, 0.26, 0.07), c["turban"])
    ell("Nomad_Turban", (h["bx"] + 0.06, 0, hz + 0.70 * 1.28 + 0.095), (0.17, 0.16, 0.12), c["turban"])
    add_prim('torus', "Nomad_TurbanBand", (h["bx"] + 0.06, 0, hz + 0.9), (1, 1, 1), CTX["col"], c["turban"], CTX["root"], maj=0.15, min=0.035)
    for sy in (-1, 1):
        ell(f"Nomad_Shoulder_{sy}", (0.0, sy * 0.26 * 0.9 * 1.28, hz + 0.62), (0.1, 0.1, 0.09), c["robe"])
    if not tpose:
        hd = h["hands"][-1]
        limb("Nomad_Spear", [(tuple(hd + Vector((-0.1, 0, -0.5))), 0.022), (tuple(hd + Vector((0.0, -0.02, 0.5))), 0.02), (tuple(hd + Vector((0.08, -0.03, 1.2))), 0.02)], c["wood"])
        cone_between("Nomad_SpearTip", tuple(hd + Vector((0.08, -0.03, 1.2))), tuple(hd + Vector((0.11, -0.035, 1.5))), 0.05, c["iron"], verts=6)
        hl = h["hands"][1]
        add_prim('cyl', "Nomad_Buckler", (hl.x + 0.1, hl.y + 0.06, hl.z + 0.12), (0.17, 0.17, 0.02), CTX["col"], c["gold"], CTX["root"], rot=(math.pi / 2, 0, 0.3), verts=18)
    return col, root, make_anim(root, CTX["wig"], 0.008), dict(dist=6.6, tz=0.9, rot=-90, tpose=True, rx=110, ry=140, tzs=0.65)


def c_imp(c, tpose):
    col, root = new_creature("SandImp" + ("_T" if tpose else ""))
    h = humanoid(c, 0.95, 0.85, 0.12, c["imp"], 0.13, 0.5, tpose, 0.8, "Imp")
    hz, bx = h["hz"], h["bx"]
    ell("Imp_Belly", (bx * 0.4 + 0.07, 0, hz + 0.08), (0.14, 0.18, 0.13), c["imp"])
    for sy in (-1, 1):
        cone_between(f"Imp_Horn_{sy}", (bx + 0.05, sy * 0.07, hz + 0.78), (bx - 0.02, sy * 0.16, hz + 1.02), 0.035, c["bone"])
        cone_between(f"Imp_Ear_{sy}", (bx + 0.04, sy * 0.12, hz + 0.68), (bx - 0.05, sy * 0.27, hz + 0.76), 0.035, c["imp"])
        ell(f"Imp_Eye_{sy}", (bx + 0.16, sy * 0.055, hz + 0.72), (0.022,) * 3, c["eye"])
    cone_between("Imp_Chin", (bx + 0.14, 0, hz + 0.58), (bx + 0.2, 0, hz + 0.5), 0.025, c["imp"])
    for sy in (-1, 1):
        wp = pivot(f"Imp_WingPiv_{sy}", (bx * 0.5 - 0.1, sy * 0.1, hz + 0.45))
        wp.rotation_euler = (sy * -0.5, 0, 0)
        for i in range(4):
            ell(f"Imp_Wing_{sy}_{i}", (-0.08 - 0.03 * i, sy * (0.12 + 0.1 * i), 0.0 + 0.05 * i), (0.09, 0.14 - 0.01 * i, 0.012), c["imp_wing"], rot=(0, 0, sy * 0.3), parent=wp)
        wig(wp, "rot", 0, 0.14 * sy, 0.0)
    tail = limb("Imp_Tail", [((-0.1, 0, hz - 0.05), 0.04), ((-0.3, 0, hz - 0.15), 0.035), ((-0.45, 0, hz + 0.05), 0.03), ((-0.42, 0, hz + 0.3), 0.025)], c["imp"], pivot=(-0.1, 0, hz - 0.05))
    cone_between("Imp_TailTip", (-0.42, 0, hz + 0.3), (-0.38, 0, hz + 0.45), 0.05, c["imp"], verts=4)
    wig(tail, "rot", 2, 0.25, 0.0)
    if not tpose:
        hd = h["hands"][-1]
        limb("Imp_Trident", [(tuple(hd + Vector((0.0, 0, -0.35))), 0.015), (tuple(hd + Vector((0.04, -0.03, 0.7))), 0.015)], c["gold"], sides=6)
        top = hd + Vector((0.04, -0.03, 0.7))
        for k in (-1, 0, 1):
            cone_between(f"Imp_Prong_{k}", tuple(top + Vector((0, k * 0.07, 0))), tuple(top + Vector((0, k * 0.09, 0.22 + (0.06 if k == 0 else 0)))), 0.018, c["gold"], verts=6)
    return col, root, make_anim(root, CTX["wig"], 0.008), dict(dist=5.4, tz=0.65, rot=-90, tpose=True, rx=100, ry=116, tzs=0.58)


CREATURES = [
    ("dune_brute", c_brute), ("sand_squid", c_squid), ("dune_jackal", c_jackal), ("carrion_vulture", c_vulture),
    ("prism_unicorn", c_unicorn), ("emerald_basilisk", c_basilisk), ("nomad_spearman", c_nomad), ("sand_imp", c_imp),
]


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=22.0, z=0.0)
    scene.cycles.samples = 34
    c = mats()
    built = {}
    for key, fn in CREATURES:
        built[key] = fn(c, False)
        built[key][1].rotation_euler.z = math.radians(-25)
        built[key][0].hide_render = True
    prev = {}
    for key, fn in CREATURES:   # separate T-pose rigs for the humanoids
        if built[key][3]["tpose"]:
            prev[key] = fn(c, True)
            prev[key][1].rotation_euler.z = math.radians(-90)
            prev[key][0].hide_render = True
        else:
            prev[key] = built[key]
    save_blend("creatures.blend")
    meta = {}
    for key, fn in CREATURES:
        col, root, anim, cfg = built[key]
        meta[key] = render_sprite(scene, col, CRE_DIR, f"{key}_sheet.png", cfg["rx"], cfg["ry"], cfg["tzs"],
                                  nframes=12, fps=8.0, anim_fn=anim, sat=1.18, con=1.12, warm=1.04, sharp=0.5)
    merge_meta(os.path.join(CRE_DIR, "creatures_meta.json"), meta)
    for key, fn in CREATURES:
        col, root, anim, cfg = prev[key]
        if not cfg["tpose"]:
            root.rotation_euler.z = math.radians(cfg["rot"])
        anim(0.0)
        d, tz = cfg["dist"], cfg["tz"]
        render_preview(scene, col, os.path.join(PREVIEW_DIR, f"creature_{key}{'_tpose' if cfg['tpose'] else ''}.png"),
                       size=768, cam_loc=(0.0, -d, tz + 0.5), cam_target=(0.0, 0.0, tz), lens=60.0)
    print("CREATURES COMPLETE")


if __name__ == "__main__":
    main()
