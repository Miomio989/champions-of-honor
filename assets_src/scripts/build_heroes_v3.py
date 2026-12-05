"""
Fairy & Succubus Hero Champions — 3D sculpt, rig, T-pose showcase, portrait and
12-frame 8-direction isometric spritesheets for Champions of Honor (v0.03).

Usage (bpy / Blender):   python build_heroes_v3.py fairy|succubus [--fast]

Outputs per faction F in {fairy, succubus}:
  assets_src/models/hero_F.blend
  visuals-preview/hero_F_tpose.png         (1024x1024 textured T-pose, as rendered in-game materials)
  assets/sprites/hero/F_portrait.png       (128x128)
  assets/sprites/hero/F_idle_sheet.png     (8 dirs x 12 frames, 128x128)
  assets/sprites/hero/F_move_sheet.png     (8 dirs x 12 frames, 128x128)
  assets/sprites/hero/F_meta.json

Both are airborne heroes: the Fairy hovers on dragonfly wings leaving a trail of
glittering motes; the Succubus beats huge bat wings with a barbed tail swaying behind.
The rigs share one female body builder (same stylised proportions as the Warlord).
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
    save_blend, render_to, postprocess_sprite, SPRITES_DIR, PREVIEW_DIR,
)
import build_hero as BH  # re-use link_to / create_loft_mesh / add_prim helpers

link_to = BH.link_to
create_loft_mesh = BH.create_loft_mesh


def add_prim(kind, name, loc, scale, col, mat, parent=None, rot=(0, 0, 0), subsurf=0, smooth=True, **kw):
    """Wrapper adding 'ico' (icosphere) support to the Warlord builder's primitive helper."""
    if kind != 'ico':
        return BH.add_prim(kind, name, loc, scale, col, mat, parent, rot, subsurf, smooth, **kw)
    bpy.ops.mesh.primitive_ico_sphere_add(location=loc, subdivisions=kw.get('sub', 2))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    BH.set_smooth(obj, smooth)
    return link_to(obj, col, parent)

HERO_DIR = os.path.join(SPRITES_DIR, "hero")
FRAME_W = FRAME_H = 128
NFR = 12
DIRECTIONS = BH.DIRECTIONS
DIR_YAWS = BH.DIR_YAWS
TAU = math.tau


# ---------------------------------------------------------------------------
# generic geometry helpers
# ---------------------------------------------------------------------------
def empty(name, col, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    link_to(e, col, parent)
    e.location = loc
    return e


def ring_pts(center, rx, ry, n=14, z_shift=0.0):
    cx, cy, cz = center
    return [Vector((cx + math.cos(i / n * TAU) * rx, cy + math.sin(i / n * TAU) * ry, cz)) for i in range(n)]


def limb(name, col, mat, parent, zs, rxs, rys=None, n=14, subsurf=1, cy=0.0):
    """Loft along -Z in local space: zs list (usually descending), radii lists."""
    rys = rys or rxs
    rings = [ring_pts((0, cy, z), rx, ry, n) for z, rx, ry in zip(zs, rxs, rys)]
    return create_loft_mesh(name, rings, col, mat, parent, subsurf=subsurf)


def tube(name, col, mat, parent, path, radii, n=8, subsurf=1, caps=True):
    """Tube lofted along a polyline of Vector points with per-point radius."""
    pts = [Vector(p) for p in path]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        a = t.cross(ref).normalized()
        b = t.cross(a).normalized()
        r = radii[i]
        rings.append([p + (a * math.cos(k / n * TAU) + b * math.sin(k / n * TAU)) * r for k in range(n)])
    return create_loft_mesh(name, rings, col, mat, parent, subsurf=subsurf, close_caps=caps)


def make_card(name, col, mat, parent, tex_wh, root_px, length, direction=1):
    """Flat 2D sprite card in the local XZ plane whose texture root pixel sits at the origin."""
    W, H = tex_wh
    Hh = length * H / W
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col, parent)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rx, ry = root_px
    corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
    verts = []
    for (u, v) in corners:
        x = (u - rx / W) * length * direction
        z = (v - (1.0 - ry / H)) * Hh
        verts.append(bm.verts.new((x, 0.0, z)))
    f = bm.faces.new(verts if direction > 0 else verts[::-1])
    for loop, (u, v) in zip(f.loops, corners if direction > 0 else corners[::-1]):
        loop[uvl].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    return obj


def make_wing_mat(name, tex, emit=0.9, tint=(1, 1, 1, 1), rough=0.45):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    coord = nodes.new("ShaderNodeTexCoord")
    img = nodes.new("ShaderNodeTexImage")
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textures", tex)
    img.image = bpy.data.images.load(path)
    img.extension = 'CLIP'
    links.new(coord.outputs["UV"], img.inputs["Vector"])
    tint_n = nodes.new("ShaderNodeMixRGB")
    tint_n.blend_type = 'MULTIPLY'
    tint_n.inputs["Fac"].default_value = 1.0
    tint_n.inputs["Color2"].default_value = tint
    links.new(img.outputs["Color"], tint_n.inputs["Color1"])
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    links.new(tint_n.outputs["Color"], bsdf.inputs["Base Color"])
    emi = nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = emit
    links.new(tint_n.outputs["Color"], emi.inputs["Color"])
    add = nodes.new("ShaderNodeAddShader")
    links.new(bsdf.outputs["BSDF"], add.inputs[0])
    links.new(emi.outputs["Emission"], add.inputs[1])
    transp = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(img.outputs["Alpha"], mix.inputs["Fac"])
    links.new(transp.outputs["BSDF"], mix.inputs[1])
    links.new(add.outputs["Shader"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def glow_mat(name, color, strength=4.0):
    return make_textured_mat(name, None, tint=(*color, 1.0), roughness=0.25, emission_color=color,
                             emission_strength=strength, ao_strength=0.0)


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------
def make_mats(kind):
    m = {}
    if kind == "fairy":
        m["skin"] = make_textured_mat("F_Skin", "hero_skin_oiled.png", tint=(1.0, 0.90, 0.86, 1.0), roughness=0.38,
                                      specular=0.6, scale=(2.2, 2.2, 2.2), bump_strength=0.04, ao_strength=0.4, rim_boost=0.22)
        m["petal"] = make_textured_mat("F_Petal", "petal_silk.png", tint=(1.0, 0.96, 1.0, 1.0), roughness=0.55,
                                       scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.3, rim_boost=0.18)
        m["petal2"] = make_textured_mat("F_PetalLilac", "petal_silk.png", tint=(0.78, 0.70, 1.15, 1.0), roughness=0.55,
                                        scale=(2.4, 2.4, 2.4), bump_strength=0.1, ao_strength=0.3, rim_boost=0.18)
        m["leaf"] = make_textured_mat("F_LeafGreen", "foliage_oak.png", tint=(0.62, 1.0, 0.58, 1.0), roughness=0.5,
                                      scale=(2.4, 2.4, 2.4), bump_strength=0.12, ao_strength=0.4)
        m["gold"] = make_textured_mat("F_Gold", "gold_metal.png", tint=(1.0, 0.88, 0.62, 1.0), roughness=0.24, metallic=0.9,
                                      specular=0.7, scale=(2.2, 2.2, 2.2), bump_strength=0.12, ao_strength=0.3)
        m["hair"] = make_textured_mat("F_Hair", "gold_metal.png", tint=(1.0, 0.52, 0.10, 1.0), roughness=0.34, metallic=0.25, specular=0.6,
                                      scale=(3.0, 3.0, 3.0), bump_strength=0.1, ao_strength=0.4, rim_boost=0.3)
        m["wood"] = make_textured_mat("F_LivingWood", "wood_planks.png", tint=(0.95, 0.80, 0.62, 1.0), roughness=0.6,
                                      scale=(2.0, 2.0, 2.0), bump_strength=0.2, ao_strength=0.4)
        m["crystal"] = glow_mat("F_Crystal", (0.20, 0.95, 0.70), 1.0)
        m["eye"] = glow_mat("F_Eye", (0.1, 0.85, 0.45), 1.6)
        m["spark"] = glow_mat("F_Spark", (1.0, 0.85, 0.35), 3.5)
        m["wing"] = make_wing_mat("F_Wing", "fairy_wing.png", emit=0.9)
    else:
        m["skin"] = make_textured_mat("S_Skin", "hero_skin_oiled.png", tint=(0.80, 0.60, 1.0, 1.0), roughness=0.34,
                                      specular=0.65, scale=(2.2, 2.2, 2.2), bump_strength=0.04, ao_strength=0.45, rim_boost=0.25)
        m["leather"] = make_textured_mat("S_Leather", "dark_iron_armor.png", tint=(0.42, 0.34, 0.5, 1.0), roughness=0.4,
                                         metallic=0.25, specular=0.6, scale=(2.6, 2.6, 2.6), bump_strength=0.2, ao_strength=0.5,
                                         rim_boost=0.2)
        m["steel"] = make_textured_mat("S_Hellsteel", "dark_iron_armor.png", tint=(0.62, 0.52, 0.72, 1.0), roughness=0.26,
                                       metallic=0.9, specular=0.72, scale=(2.6, 2.6, 2.6), bump_strength=0.18, ao_strength=0.5,
                                       rim_boost=0.18)
        m["gold"] = make_textured_mat("S_Gold", "gold_metal.png", tint=(1.0, 0.8, 0.5, 1.0), roughness=0.24, metallic=0.92,
                                      specular=0.76, scale=(2.2, 2.2, 2.2), bump_strength=0.12, ao_strength=0.3)
        m["silk"] = make_textured_mat("S_CrimsonSilk", "crimson_cloak.png", tint=(1.0, 0.45, 0.6, 1.0), roughness=0.5,
                                      scale=(2.0, 2.0, 2.0), bump_strength=0.1, ao_strength=0.3, rim_boost=0.2)
        m["hair"] = make_textured_mat("S_Hair", "marble_stone.png", tint=(0.95, 0.92, 1.1, 1.0), roughness=0.34, metallic=0.2, specular=0.6,
                                      scale=(3.0, 3.0, 3.0), bump_strength=0.08, ao_strength=0.4, rim_boost=0.35)
        m["horn"] = make_textured_mat("S_Horn", "hellstone.png", tint=(1.6, 1.3, 1.4, 1.0), roughness=0.3, specular=0.7,
                                      scale=(1.4, 1.4, 1.4), bump_strength=0.1, ao_strength=0.35, clearcoat=0.3)
        m["hell"] = make_textured_mat("S_Hellstone", "hellstone.png", tint=(1.1, 1.0, 1.1, 1.0), roughness=0.45,
                                      scale=(1.4, 1.4, 1.4), bump_strength=0.25, ao_strength=0.4)
        m["ember"] = glow_mat("S_Ember", (1.0, 0.16, 0.02), 2.0)
        m["ruby"] = glow_mat("S_Ruby", (0.95, 0.03, 0.14), 1.0)
        m["eye"] = glow_mat("S_Eye", (1.0, 0.08, 0.05), 2.4)
        m["wing"] = make_wing_mat("S_BatWing", "bat_wing.png", emit=0.12, tint=(0.78, 0.55, 0.72, 1.0), rough=0.55)
    return m


# ---------------------------------------------------------------------------
# the shared female body
# ---------------------------------------------------------------------------
def build_body(kind, col, m):
    R = {}
    root = empty("Hero_Root", col)
    R["root"] = root
    pelvis = empty("Pelvis", col, root, (0, 0, 0.92))
    R["pelvis"] = pelvis
    torso = empty("Torso", col, pelvis)
    R["torso"] = torso
    fairy = (kind == "fairy")

    # hips
    hip = [ring_pts((0, 0, z), rx, ry, 16) for z, rx, ry in
           [(-0.10, 0.12, 0.095), (-0.03, 0.15, 0.11), (0.05, 0.13, 0.10), (0.12, 0.10, 0.08)]]
    create_loft_mesh("Hips", hip, col, m["skin"], pelvis, subsurf=2)

    # hourglass torso with a sculpted bust
    def bust(ang, lx, ly):
        s = math.sin(ang)
        return lx, ly * (1.0 + 0.22 * max(0.0, s) ** 3)

    rings = [
        ((0, 0, 0.10), 0.100, 0.080, 18, None, None),
        ((0, 0.004, 0.20), 0.092, 0.074, 18, None, None),
        ((0, 0.006, 0.30), 0.118, 0.092, 18, None, bust),
        ((0, 0.008, 0.37), 0.138, 0.108, 18, None, bust),
        ((0, 0.000, 0.44), 0.150, 0.092, 18, None, None),
        ((0, -0.004, 0.50), 0.082, 0.066, 18, None, None),
    ]
    create_loft_mesh("Torso_Body", rings, col, m["skin"], torso, subsurf=2)

    # neck + head
    head = empty("Head", col, torso, (0, 0.005, 0.50))
    R["head"] = head
    limb("Neck", col, m["skin"], head, [-0.04, 0.0, 0.07], [0.036, 0.032, 0.03], n=12)
    add_prim('sphere', "Skull", (0, 0.012, 0.15), (0.100, 0.108, 0.122), col, m["skin"], head, subsurf=1, seg=24, rings=16)
    add_prim('sphere', "Chin", (0, 0.05, 0.075), (0.056, 0.058, 0.05), col, m["skin"], head, subsurf=1)
    ecol = m["eye"]
    for sx in (-1, 1):
        add_prim('sphere', f"Eye_{sx}", (sx * 0.04, 0.095, 0.158), (0.028, 0.012, 0.019), col, ecol, head)
        add_prim('cube', f"Brow_{sx}", (sx * 0.042, 0.098, 0.186), (0.026, 0.006, 0.005), col,
                 m["hair"], head, rot=(0, 0, sx * math.radians(-12)), subsurf=1)
        # pointed elven ears
        add_prim('cone', f"Ear_{sx}", (sx * 0.108, 0.0, 0.17), (0.020, 0.012, 0.075), col, m["skin"], head,
                 rot=(math.radians(8), sx * math.radians(78), 0), r1=1.0, r2=0.0, depth=2.0, verts=8)
    add_prim('sphere', "Lips", (0, 0.098, 0.100), (0.020, 0.008, 0.007), col,
             m["petal2"] if fairy else m["silk"], head)

    # hair: cap + long flowing mane on a swayable pivot
    add_prim('sphere', "HairCap", (0, -0.034, 0.185), (0.110, 0.108, 0.112), col, m["hair"], head, subsurf=1, seg=24, rings=16)
    for sx in (-1, 1):  # face-framing locks
        lk = limb(f"Lock_{sx}", col, m["hair"], head, [0.20, 0.10, 0.0, -0.10], [0.022, 0.026, 0.02, 0.008], n=8)
        lk.location = (sx * 0.098, 0.05, 0.04)
    hair = empty("HairPivot", col, head, (0, -0.075, 0.20))
    R["hair"] = hair
    limb("Mane", col, m["hair"], hair, [0.0, -0.18, -0.38, -0.58, -0.76],
         [0.090, 0.095, 0.085, 0.060, 0.012], [0.040, 0.050, 0.040, 0.030, 0.008], n=14, cy=-0.04)

    # arms (hanging along -Z, T-pose by pivot rotation)
    for side, sx in (("l", 1), ("r", -1)):
        sh = empty(f"Arm_{side}", col, torso, (sx * 0.165, 0.0, 0.455))
        R[f"arm_{side}"] = sh
        add_prim('sphere', f"Shoulder_{side}", (0, 0, 0), (0.05, 0.05, 0.05), col, m["skin"], sh)
        limb(f"UpperArm_{side}", col, m["skin"], sh, [0.0, -0.12, -0.26], [0.042, 0.038, 0.032], n=12)
        fa = empty(f"Forearm_{side}", col, sh, (0, 0, -0.26))
        R[f"forearm_{side}"] = fa
        add_prim('sphere', f"Elbow_{side}", (0, 0, 0), (0.033, 0.033, 0.033), col, m["skin"], fa)
        limb(f"Forearm_{side}_M", col, m["skin"], fa, [0.0, -0.12, -0.25], [0.034, 0.029, 0.022], n=12)
        add_prim('sphere', f"Hand_{side}", (0, 0.006, -0.285), (0.028, 0.024, 0.040), col, m["skin"], fa)
        for k in range(3):  # slender fingers
            add_prim('cyl', f"Finger_{side}_{k}", (0.012 * (k - 1), 0.012, -0.325), (0.006, 0.006, 0.026), col, m["skin"], fa, verts=8)

    # legs
    for side, sx in (("l", 1), ("r", -1)):
        lg = empty(f"Leg_{side}", col, pelvis, (sx * 0.075, 0.0, -0.04))
        R[f"leg_{side}"] = lg
        limb(f"Thigh_{side}", col, m["skin"], lg, [0.02, -0.12, -0.28, -0.42], [0.072, 0.066, 0.056, 0.042], n=14)
        sn = empty(f"Shin_{side}", col, lg, (0, 0, -0.42))
        R[f"shin_{side}"] = sn
        add_prim('sphere', f"Knee_{side}", (0, 0, 0), (0.042, 0.042, 0.042), col, m["skin"], sn)
        limb(f"Calf_{side}", col, m["skin"], sn, [0.0, -0.10, -0.26, -0.40], [0.040, 0.044, 0.030, 0.020], n=12)
        add_prim('cone', f"Foot_{side}", (0, 0.045, -0.44), (0.032, 0.032, 0.075), col, m["skin"], sn,
                 rot=(math.radians(-100), 0, 0), r1=1.0, r2=0.35, depth=2.0, verts=10)

    R["fx"] = []
    if fairy:
        build_fairy_outfit(col, m, R)
    else:
        build_succubus_outfit(col, m, R)
    return R


def build_fairy_outfit(col, m, R):
    torso, pelvis, head = R["torso"], R["pelvis"], R["head"]
    # living-leaf bodice with golden trim
    bod = [ring_pts((0, 0.006, z), rx, ry, 18) for z, rx, ry in
           [(0.22, 0.100, 0.083), (0.30, 0.126, 0.100), (0.375, 0.146, 0.118), (0.425, 0.150, 0.100)]]
    for ring, bump in zip(bod, (0, 0.0, 0.012, 0.0)):
        for v in ring:
            if v.y > 0:
                v.y += bump
    create_loft_mesh("Bodice", bod, col, m["leaf"], torso, subsurf=2)
    add_prim('torus', "Bodice_Trim", (0, 0.006, 0.425), (0.150, 0.100, 0.30), col, m["gold"], torso, maj=1.0, min=0.05, mseg=24, nseg=8)
    add_prim('sphere', "Bodice_Gem", (0, 0.118, 0.34), (0.026, 0.014, 0.030), col, m["crystal"], torso)
    for sx in (-1, 1):  # petal shoulder caps
        add_prim('sphere', f"ShoulderPetal_{sx}", (sx * 0.17, 0.0, 0.50), (0.075, 0.05, 0.035), col, m["petal"], torso,
                 rot=(0, sx * math.radians(-18), sx * math.radians(14)), subsurf=1)
    # tiered petal skirt (animated pivot)
    skirt = empty("Skirt", col, R["pelvis"])
    R["skirt"] = skirt
    for tier, (rad, ln, wd, zc, mat, count, tilt) in enumerate([
        (0.13, 0.34, 0.075, -0.06, m["petal"], 10, 20), (0.10, 0.28, 0.068, -0.02, m["petal2"], 9, 12)]):
        for i in range(count):
            a = (i / count) * TAU + tier * 0.3
            px, py = math.cos(a) * rad, math.sin(a) * rad
            petal = add_prim('sphere', f"Petal_{tier}_{i}", (px, py, zc - ln * 0.45), (wd, wd * 0.28, ln), col, mat, skirt,
                             rot=(0, 0, 0), subsurf=1, seg=14, rings=10)
            # tilt outward around hip
            petal.rotation_euler = Euler((math.radians(tilt) * math.sin(a), -math.radians(tilt) * math.cos(a), 0), 'XYZ')
            petal.rotation_euler.rotate(Euler((0, 0, 0)))
            petal.location = (px, py, zc - ln * 0.30)
            # rotate petal about z so the broad face points outward
            petal.rotation_euler = Euler((math.radians(tilt) * math.sin(a), -math.radians(tilt) * math.cos(a), a - math.pi / 2), 'XYZ')
    add_prim('torus', "Waist_Sash", (0, 0, 0.04), (0.132, 0.10, 0.30), col, m["gold"], R["pelvis"], maj=1.0, min=0.05, mseg=24, nseg=8)
    # flower circlet + crystal
    add_prim('torus', "Circlet", (0, 0.005, 0.215), (0.105, 0.108, 0.42), col, m["gold"], head, maj=1.0, min=0.04, mseg=28, nseg=8,
             rot=(math.radians(-6), 0, 0))
    add_prim('sphere', "Circlet_Gem", (0, 0.108, 0.235), (0.022, 0.014, 0.030), col, m["crystal"], head)
    for i, a in enumerate((-60, -30, 30, 60)):
        ar = math.radians(a)
        add_prim('sphere', f"Blossom_{i}", (math.sin(ar) * 0.108, 0.07 + math.cos(ar) * 0.03, 0.222), (0.028, 0.014, 0.02),
                 col, m["petal"] if i % 2 else m["petal2"], head, rot=(0, 0, ar))
    # vine bracelets & choker
    for side in ("l", "r"):
        add_prim('torus', f"Bracer_{side}", (0, 0, -0.18), (0.034, 0.034, 0.6), col, m["leaf"], R[f"forearm_{side}"], maj=1.0, min=0.06, mseg=16, nseg=8)
        add_prim('torus', f"Anklet_{side}", (0, 0, -0.34), (0.034, 0.034, 0.6), col, m["gold"], R[f"shin_{side}"], maj=1.0, min=0.05, mseg=16, nseg=8)
    # Living-wood staff with crystal (right hand)
    staff = empty("Staff", col, R["forearm_r"], (0.0, 0.015, -0.29))
    R["weapon"] = staff
    path = [(0, 0, -0.55 + 0.1 * i) for i in range(0, 14)]
    tube("Staff_Shaft", col, m["wood"], staff, [(0.010 * math.sin(i * 0.9), 0.010 * math.cos(i * 0.9), -0.35 + 0.1 * i) for i in range(11)],
         [0.026 if i < 9 else 0.032 for i in range(11)], n=8)
    add_prim('torus', "Staff_Curl", (0, 0, 0.78), (0.085, 0.085, 0.8), col, m["wood"], staff, maj=1.0, min=0.03, mseg=24, nseg=8,
             rot=(math.radians(90), 0, 0))
    add_prim('ico', "Staff_Crystal", (0, 0, 0.78), (0.062, 0.062, 0.105), col, m["crystal"], staff, sub=2)
    for i, a in enumerate((0, 2.1, 4.2)):
        add_prim('sphere', f"Staff_Leaf_{i}", (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.40), (0.05, 0.012, 0.09), col, m["leaf"], staff,
                 rot=(0, math.radians(30), a))
    # dragonfly wings: 2 upper, 2 lower
    wingp = empty("Wings", col, torso, (0, -0.075, 0.42))
    R["wings"] = wingp
    for side, d in (("l", 1), ("r", -1)):
        up = empty(f"WingUp_{side}", col, wingp, (d * 0.03, 0, 0.04))
        make_card(f"WingUpCard_{side}", col, m["wing"], up, (512, 320), (4, 165), 1.18, direction=d)
        R[f"wing_up_{side}"] = up
    # sparkling mote halo
    fx = empty("Sparkles", col, R["root"])
    R["fxp"] = fx
    for i in range(16):
        s = add_prim('ico', f"Mote_{i}", (0, 0, 0), (0.022, 0.022, 0.022), col, m["spark"], fx, sub=1)
        R["fx"].append(s)


def build_succubus_outfit(col, m, R):
    torso, pelvis, head = R["torso"], R["pelvis"], R["head"]
    # blackened-leather corset with gold keel & ruby
    cor = [ring_pts((0, 0.006, z), rx, ry, 18) for z, rx, ry in
           [(0.12, 0.100, 0.082), (0.22, 0.096, 0.078), (0.30, 0.124, 0.098), (0.345, 0.134, 0.108)]]
    create_loft_mesh("Corset", cor, col, m["leather"], torso, subsurf=2)
    # bikini-plate bustier (angular hellsteel cups)
    for sx in (-1, 1):
        add_prim('cone', f"Cup_{sx}", (sx * 0.062, 0.095, 0.385), (0.066, 0.056, 0.066), col, m["steel"], torso,
                 rot=(math.radians(-82), 0, sx * math.radians(8)), r1=1.0, r2=0.25, depth=1.6, verts=14)
        add_prim('cone', f"CupSpike_{sx}", (sx * 0.064, 0.158, 0.388), (0.014, 0.014, 0.05), col, m["gold"], torso,
                 rot=(math.radians(-86), 0, 0), verts=8)
    add_prim('cube', "Bustier_Strap", (0, 0.11, 0.455), (0.14, 0.012, 0.016), col, m["gold"], torso, subsurf=1)
    add_prim('cube', "Keel", (0, 0.118, 0.26), (0.016, 0.016, 0.1), col, m["gold"], torso, subsurf=1)
    add_prim('sphere', "Corset_Ruby", (0, 0.124, 0.36), (0.022, 0.012, 0.028), col, m["ruby"], torso)
    # spiked pauldrons
    for sx in (-1, 1):
        add_prim('sphere', f"Pauldron_{sx}", (sx * 0.19, 0.0, 0.50), (0.085, 0.07, 0.05), col, m["steel"], torso,
                 rot=(0, sx * math.radians(-14), 0), subsurf=1)
        for k, (ox, oz, ang) in enumerate([(0.06, 0.04, 28), (0.0, 0.07, 0), (-0.05, 0.05, -26)]):
            add_prim('cone', f"PSpike_{sx}_{k}", (sx * (0.19 + ox), 0.0, 0.52 + oz), (0.014, 0.014, 0.05), col, m["gold"], torso,
                     rot=(0, math.radians(ang) * sx, 0), verts=8)
    # hip armour + crimson loincloth
    skirt = empty("Skirt", col, pelvis)
    R["skirt"] = skirt
    for sx in (-1, 1):
        add_prim('cube', f"HipPlate_{sx}", (sx * 0.14, 0.02, -0.02), (0.035, 0.085, 0.085), col, m["steel"], pelvis, subsurf=1,
                 rot=(0, sx * math.radians(14), 0))
        add_prim('cone', f"HipSpike_{sx}", (sx * 0.185, 0.02, -0.0), (0.016, 0.016, 0.07), col, m["gold"], pelvis,
                 rot=(0, sx * math.radians(84), 0), verts=8)
    add_prim('cube', "Loin_Front", (0, 0.105, -0.15), (0.055, 0.010, 0.12), col, m["silk"], skirt, subsurf=1,
             rot=(math.radians(-6), 0, 0))
    add_prim('cube', "Loin_Back", (0, -0.105, -0.18), (0.08, 0.010, 0.17), col, m["silk"], skirt, subsurf=1,
             rot=(math.radians(6), 0, 0))
    add_prim('cone', "Loin_Tip", (0, 0.108, -0.285), (0.055, 0.010, 0.04), col, m["gold"], skirt, rot=(math.radians(180), 0, 0), r1=1.0, r2=0.0, depth=2.0, verts=4)
    add_prim('torus', "Belt", (0, 0, 0.07), (0.135, 0.105, 0.30), col, m["gold"], pelvis, maj=1.0, min=0.05, mseg=24, nseg=8)
    add_prim('sphere', "Belt_Ruby", (0, 0.107, 0.07), (0.028, 0.014, 0.028), col, m["ruby"], pelvis)
    # thigh-high spiked boots & gauntlets
    for side in ("l", "r"):
        sh = R[f"shin_{side}"]
        limb(f"Boot_{side}", col, m["leather"], sh, [0.02, -0.10, -0.26, -0.40], [0.048, 0.052, 0.038, 0.027], n=14)
        limb(f"BootCuff_{side}", col, m["steel"], sh, [0.075, 0.035], [0.056, 0.058], n=14, subsurf=0)
        add_prim('cone', f"BootToe_{side}", (0, 0.05, -0.44), (0.036, 0.036, 0.085), col, m["leather"], sh,
                 rot=(math.radians(-100), 0, 0), r1=1.0, r2=0.3, depth=2.0, verts=10)
        add_prim('cone', f"HeelSpike_{side}", (0, -0.045, -0.43), (0.014, 0.014, 0.06), col, m["gold"], sh,
                 rot=(math.radians(150), 0, 0), verts=8)
        add_prim('cone', f"KneeSpike_{side}", (0, 0.045, 0.0), (0.016, 0.016, 0.055), col, m["gold"], sh,
                 rot=(math.radians(-90), 0, 0), verts=8)
        lg = R[f"leg_{side}"]
        limb(f"ThighBand_{side}", col, m["leather"], lg, [-0.30, -0.37], [0.062, 0.058], n=14, subsurf=0)
        fa = R[f"forearm_{side}"]
        limb(f"Gauntlet_{side}", col, m["steel"], fa, [-0.04, -0.12, -0.22], [0.040, 0.040, 0.030], n=12)
        add_prim('cone', f"GauntletSpike_{side}", (0, -0.035, -0.10), (0.012, 0.012, 0.05), col, m["gold"], fa,
                 rot=(math.radians(120), 0, 0), verts=8)
    # horns (curled ram horns), pointed ears already present
    for sx in (-1, 1):
        path = []
        for i in range(10):
            t = i / 9.0
            ang = t * math.radians(230)
            r = 0.115 - 0.05 * t
            path.append((sx * (0.085 + (1 - math.cos(ang)) * 0.075 + t * 0.045), -0.02 - math.sin(ang) * 0.065 * (1 - t * 0.2),
                         0.19 + t * 0.07 + math.sin(ang * 0.5) * 0.12))
        # tip sweeps forward for the classic crown silhouette
        tube(f"Horn_{sx}", col, m["horn"], head, path, [0.030 * (1.0 - 0.9 * (i / 9.0)) + 0.004 for i in range(10)], n=10)
    # silver circlet with ruby
    add_prim('torus', "Circlet", (0, 0.005, 0.212), (0.104, 0.108, 0.30), col, m["gold"], head, maj=1.0, min=0.03, mseg=28, nseg=8,
             rot=(math.radians(-6), 0, 0))
    add_prim('cone', "Circlet_Spike", (0, 0.105, 0.245), (0.014, 0.014, 0.06), col, m["gold"], head, verts=8)
    add_prim('sphere', "Circlet_Ruby", (0, 0.108, 0.222), (0.018, 0.012, 0.024), col, m["ruby"], head)
    # barbed tail: chain of 7 swaying segments + spade tip
    tail_root = empty("Tail0", col, pelvis, (0, -0.10, -0.02))
    R["tail"] = [tail_root]
    prev = tail_root
    for i in range(7):
        seg_len = 0.15
        r0 = 0.030 * (1 - i / 9.0)
        r1 = 0.030 * (1 - (i + 1) / 9.0)
        limb(f"TailSeg_{i}", col, m["skin"], prev, [0.0, -0.075, -seg_len], [r0, (r0 + r1) / 1.8, r1], n=8)
        prev.children[-1].rotation_euler = Euler((math.pi, 0, 0))  # lofts along -Z; flip so it extends +Z (then rotated to point back)
        nxt = empty(f"Tail{i + 1}", col, prev, (0, 0, seg_len))
        R["tail"].append(nxt)
        prev = nxt
    spade = add_prim('cone', "TailSpade", (0, 0, 0.07), (0.075, 0.016, 0.075), col, m["ruby"], prev, rot=(0, 0, 0),
                     r1=1.0, r2=0.0, depth=2.0, verts=4, subsurf=0)
    add_prim('cone', "TailSpadeB", (0, 0, 0.02), (0.075, 0.016, 0.045), col, m["ruby"], prev, rot=(math.pi, 0, 0),
             r1=1.0, r2=0.0, depth=2.0, verts=4)
    # bat wings
    wingp = empty("Wings", col, torso, (0, -0.075, 0.40))
    R["wings"] = wingp
    for side, d in (("l", 1), ("r", -1)):
        up = empty(f"WingUp_{side}", col, wingp, (d * 0.03, 0, 0.0))
        make_card(f"BatWingCard_{side}", col, m["wing"], up, (512, 320), (30, 250), 1.55, direction=d)
        R[f"wing_up_{side}"] = up
    # Infernal scepter (right) & hellfire orb (left)
    sc = empty("Scepter", col, R["forearm_r"], (0.0, 0.015, -0.29))
    R["weapon"] = sc
    tube("Scepter_Shaft", col, m["steel"], sc, [(0, 0, -0.35 + 0.1 * i) for i in range(11)], [0.024] * 11, n=8)
    add_prim('torus', "Scepter_Ring", (0, 0, 0.72), (0.07, 0.07, 0.8), col, m["gold"], sc, maj=1.0, min=0.025, mseg=20, nseg=8,
             rot=(math.radians(90), 0, 0))
    add_prim('ico', "Scepter_Gem", (0, 0, 0.72), (0.06, 0.06, 0.09), col, m["ruby"], sc, sub=2)
    for k in range(4):
        a = k * math.pi / 2
        add_prim('cone', f"Scepter_Horn_{k}", (math.cos(a) * 0.07, math.sin(a) * 0.07, 0.85), (0.012, 0.012, 0.06), col, m["gold"], sc,
                 rot=(math.sin(a) * -0.4, math.cos(a) * 0.4, 0), verts=6)
    orb = empty("Orb", col, R["forearm_l"], (0.0, 0.03, -0.36))
    R["orb"] = orb
    add_prim('ico', "Orb_Core", (0, 0, 0.0), (0.07, 0.07, 0.07), col, m["ember"], orb, sub=2)
    for k in range(5):
        a = k * TAU / 5
        add_prim('cone', f"Flame_{k}", (math.cos(a) * 0.045, math.sin(a) * 0.045, 0.085), (0.024, 0.024, 0.075), col, m["ember"], orb,
                 rot=(math.sin(a) * 0.25, -math.cos(a) * 0.25, 0), verts=6)
    # embers drifting around
    fx = empty("Embers", col, R["root"])
    R["fxp"] = fx
    for i in range(14):
        s = add_prim('ico', f"Ember_{i}", (0, 0, 0), (0.02, 0.02, 0.02), col, m["ember"], fx, sub=1)
        R["fx"].append(s)


# ---------------------------------------------------------------------------
# poses
# ---------------------------------------------------------------------------
def rot(obj, x=0.0, y=0.0, z=0.0):
    obj.rotation_euler = Euler((x, y, z), 'XYZ')


def pose_tail(R, th, amp, speed, spread=1.0):
    d = math.radians
    for i, t in enumerate(R["tail"]):
        if i == 0:
            t.rotation_euler = Euler((d(112), 0, math.sin(th * speed) * d(8) * amp), 'XYZ')
        else:
            t.rotation_euler = Euler((d(-13) + math.sin(th * speed - i * 0.6) * d(7) * amp, 0,
                                      math.sin(th * speed - i * 0.75) * d(15) * amp), 'XYZ')


def pose(R, kind, phase, mode):
    """+X rotation tips the +Z axis toward -Y (backwards); hanging limbs swing FORWARD (+Y) for +X."""
    th = phase * TAU
    fairy = (kind == "fairy")
    d = math.radians
    if mode == "tpose":
        R["root"].location = (0, 0, 0.0)
        for k in ("pelvis", "torso", "head", "forearm_l", "forearm_r", "skirt"):
            rot(R[k])
        rot(R["arm_l"], 0, d(-90), 0)
        rot(R["arm_r"], 0, d(90), 0)
        for s in ("l", "r"):
            rot(R[f"leg_{s}"], 0, d(-4 if s == "l" else 4), 0)
            rot(R[f"shin_{s}"])
        rot(R["hair"], d(-6), 0, 0)
        R["weapon"].rotation_euler = Euler((0, d(-90), 0))   # staff/scepter stands vertical beside the hand
        if "orb" in R:
            R["orb"].scale = (1, 1, 1)
        for s, dd in (("l", 1), ("r", -1)):
            rot(R[f"wing_up_{s}"], 0, -dd * d(24 if fairy else 30), -dd * d(34 if fairy else 24))
        if not fairy:
            pose_tail(R, 0.0, 0.0, 1.0)
        place_fx(R, kind, phase, spread=1.0)
        return

    moving = (mode == "move")
    flap = math.sin(th * (2.0 if moving else 1.0))
    lean = d(20) if moving else d(3)
    bob = (math.sin(th * 2.0) * 0.045 + 0.02) if moving else math.sin(th) * 0.035
    R["root"].location = (0, 0, (0.24 if fairy else 0.30) + bob)
    rot(R["pelvis"], -lean * 0.4, 0, 0)
    torso_x = -lean * 0.6
    rot(R["torso"], torso_x, 0, math.sin(th) * d(2.0))
    rot(R["head"], lean * 0.8 + math.sin(th + 0.6) * d(2.5), 0, math.sin(th) * d(3))
    for s, dd in (("l", 1), ("r", -1)):
        sweep = -dd * (d(30) + flap * d(22 if fairy else 18))
        tilt = -dd * (d(22) + flap * d(30 if fairy else 36))
        rot(R[f"wing_up_{s}"], 0, tilt, sweep)
    if fairy:
        ax, fx_ = d(18) + (d(8) if moving else 0), d(40)
        rot(R["arm_r"], ax, d(10), d(-6))
        rot(R["forearm_r"], fx_, 0, 0)
        rot(R["arm_l"], d(10) + math.sin(th) * d(5), d(-26) + (d(-10) if moving else 0), 0)
        rot(R["forearm_l"], d(34), d(8), 0)
    else:
        ax, fx_ = d(22) + (d(8) if moving else 0), d(48)
        rot(R["arm_r"], ax, d(12), d(-6))
        rot(R["forearm_r"], fx_, 0, 0)
        rot(R["arm_l"], d(30), d(-20), 0)
        rot(R["forearm_l"], d(58), d(8), 0)
        k = 1 + 0.12 * math.sin(th * 3)
        R["orb"].scale = (k, k, 1 + 0.18 * math.sin(th * 3 + 1))
    R["weapon"].rotation_euler = Euler((-(torso_x + ax + fx_) - d(8), 0, 0))
    for s, sgn in (("l", 1), ("r", -1)):
        rot(R[f"leg_{s}"], -(d(20) if moving else d(5)) + sgn * math.sin(th) * d(5), 0, sgn * d(3))
        rot(R[f"shin_{s}"], -(d(46) if moving else d(22)) + math.sin(th + sgn) * d(7), 0, 0)
    rot(R["hair"], -(d(26) if moving else d(8)) + math.sin(th - 0.8) * d(9), 0, math.sin(th * 0.5 + 1) * d(5))
    R["skirt"].scale = (1.0 + 0.06 * flap, 1.0 + 0.06 * flap, 1.0)
    rot(R["skirt"], -(d(10) if moving else d(3)) + math.sin(th - 0.6) * d(4), 0, 0)
    if not fairy:
        pose_tail(R, th, 1.6 if moving else 1.0, 2 if moving else 1)
    place_fx(R, kind, phase, spread=1.3 if moving else 1.0)


def place_fx(R, kind, phase, spread=1.0):
    th = phase * TAU
    n = len(R["fx"])
    for i, s in enumerate(R["fx"]):
        a = th + i * TAU / n * 2.0
        rr = (0.45 + 0.28 * ((i * 7) % 5) / 4.0) * spread
        z = 0.15 + ((i * 0.13 + phase * (1 if i % 2 else -1)) % 1.0) * 1.7
        s.location = (math.cos(a) * rr, math.sin(a) * rr * 0.9, z)
        k = 0.6 + 0.6 * (0.5 + 0.5 * math.sin(th * 3 + i * 1.7))
        s.scale = (k * 0.022, k * 0.022, k * 0.022)


# ---------------------------------------------------------------------------
# studio renders
# ---------------------------------------------------------------------------
def studio_background(kind):
    yy, xx = np.mgrid[0:1024, 0:1024].astype(np.float32) / 1024.0
    dist = np.sqrt(((xx - 0.5) * 1.1) ** 2 + ((yy - 0.42) * 1.2) ** 2)
    halo = np.clip(1.0 - dist * 1.3, 0.0, 1.0) ** 2.0
    cloud = 0.5 + 0.5 * np.sin(xx * 9.0 + np.cos(yy * 7.0) * 1.8) * np.cos(yy * 6.0 - xx * 4.0)
    horz = np.clip(1.0 - np.abs(yy - 0.72) * 2.5, 0.0, 1.0) ** 1.5
    if kind == "fairy":   # emerald-rose twilight glade
        r = 16 + 40 * cloud * (1 - yy * .4) + 120 * halo + 60 * horz
        g = 34 + 56 * cloud * (1 - yy * .3) + 140 * halo + 44 * horz
        b = 44 + 50 * cloud * (1 - yy * .3) + 110 * halo + 40 * horz
    else:                 # crimson-violet hellfire
        r = 30 + 56 * cloud * (1 - yy * .4) + 190 * halo + 90 * horz
        g = 10 + 18 * cloud * (1 - yy * .4) + 40 * halo + 20 * horz
        b = 36 + 40 * cloud * (1 - yy * .3) + 70 * halo + 40 * horz
    vig = np.clip(1.0 - (np.sqrt((xx - .5) ** 2 + (yy - .5) ** 2) * 1.18) ** 2.2, 0.22, 1.0)
    arr = np.stack([np.clip(r * vig, 0, 255), np.clip(g * vig, 0, 255), np.clip(b * vig, 0, 255), np.full((1024, 1024), 255.0)], -1)
    return arr.astype(np.uint8)


def render_studio(scene, kind, R, m, tag):
    studio = bpy.data.collections.new("Studio")
    scene.collection.children.link(studio)
    stone = make_textured_mat("Studio_Dais", "pearl_birch.png" if kind == "fairy" else "hellstone.png",
                              tint=(0.9, 0.9, 0.95, 1.0), roughness=0.7, scale=(1.4, 1.4, 1.4), bump_strength=0.25)
    add_prim('cyl', "Pedestal", (0, 0, -0.095), (0.96, 0.96, 0.10), studio, stone, verts=32)
    add_prim('torus', "PedestalRim", (0, 0, -0.005), (0.96, 0.96, 0.24), studio, m["gold"], maj=1.0, min=0.045, mseg=36, nseg=12)
    if kind == "fairy":
        lights = [("Key", 400.0, (1.0, 0.95, 0.80), (-2.1, 2.3, 2.7), 1.5), ("Rim", 420.0, (0.55, 1.0, 0.75), (2.0, -2.0, 2.3), 1.7),
                  ("Fill", 170.0, (1.0, 0.7, 0.95), (2.4, 2.0, 1.4), 2.4)]
    else:
        lights = [("Key", 380.0, (1.0, 0.82, 0.78), (-2.1, 2.3, 2.7), 1.5), ("Rim", 600.0, (1.0, 0.30, 0.12), (2.0, -2.0, 2.3), 1.7),
                  ("Fill", 160.0, (0.7, 0.45, 1.0), (2.4, 2.0, 1.4), 2.4)]
    for lname, energy, c, loc, sz in lights:
        ld = bpy.data.lights.new(lname, type='AREA')
        ld.energy, ld.color, ld.size = energy, c, sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.15)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        studio.objects.link(lo)
    scene.render.film_transparent = True
    scene.cycles.samples = 48
    setup_preview_camera(scene, 1024, 1024, location=(0.0, 3.6, 1.2), target=(0.0, 0.0, 1.02), lens=54.0)
    raw = "/tmp/coh_%s_tpose_raw.png" % tag
    render_to(raw, postprocess=True, saturation=1.2, contrast=1.14, warmth=1.05, sharpen_amount=0.35)
    fg = Image.open(raw).convert("RGBA")
    bg = studio_background(kind)
    comp = Image.alpha_composite(Image.fromarray(bg, "RGBA"), fg)
    out = os.path.join(PREVIEW_DIR, "hero_%s_tpose.png" % tag)
    comp.convert("RGB").save(out, optimize=True)
    print("Saved T-pose preview:", out)

    # portrait
    scene.cycles.samples = 40
    setup_preview_camera(scene, 256, 256, location=(-0.30, 1.05, 1.70), target=(0.0, 0.0, 1.64), lens=62.0)
    rawp = "/tmp/coh_%s_port_raw.png" % tag
    render_to(rawp, postprocess=True, saturation=1.22, contrast=1.16, warmth=1.05, sharpen_amount=0.45)
    pfg = Image.open(rawp).convert("RGBA")
    pbg = Image.fromarray(bg, "RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    Image.alpha_composite(pbg, pfg).resize((128, 128), Image.Resampling.LANCZOS).convert("RGB").save(
        os.path.join(HERO_DIR, "%s_portrait.png" % tag), optimize=True)
    studio.hide_render = True
    for o in studio.objects:
        o.hide_render = True


def main():
    kind = sys.argv[sys.argv.index("--") + 1:][0] if "--" in sys.argv else [a for a in sys.argv if a in ("fairy", "succubus")][0]
    fast = "--fast" in sys.argv
    os.makedirs(HERO_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    scene = clear_scene()
    setup_uniform_lighting(scene)
    m = make_mats(kind)
    col = bpy.data.collections.new("Hero")
    scene.collection.children.link(col)
    dirp = empty("Dir_Pivot", col)
    R = build_body(kind, col, m)
    R["root"].parent = dirp

    pose(R, kind, 0.0, "tpose")
    bpy.context.view_layer.update()
    save_blend("hero_%s.blend" % kind)
    render_studio(scene, kind, R, m, kind)

    # --- isometric sprite sheets ---
    create_shadow_catcher(size=10.0, z=0.0)
    scene.render.film_transparent = True
    scene.cycles.samples = 14 if fast else 20
    scene.cycles.adaptive_threshold = 0.035
    target_z = 0.96
    setup_iso_camera(scene, FRAME_W, FRAME_H, target=(0, 0, target_z), tile_px_w=64)
    anchor_y = int(round(FRAME_H / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    tmp = "/tmp/coh_%s_frame.png" % kind
    for anim, out_file in (("idle", "%s_idle_sheet.png" % kind), ("move", "%s_move_sheet.png" % kind)):
        sheet = Image.new("RGBA", (FRAME_W * NFR, FRAME_H * 8), (0, 0, 0, 0))
        for row, dname in enumerate(DIRECTIONS):
            dirp.rotation_euler = Euler((0, 0, DIR_YAWS[dname]))
            for ci in range(NFR):
                pose(R, kind, ci / float(NFR), anim)
                bpy.context.view_layer.update()
                scene.render.filepath = tmp
                bpy.ops.render.render(write_still=True)
                postprocess_sprite(tmp, saturation=1.24, contrast=1.14, warmth=1.05, sharpen_amount=0.5)
                sheet.paste(Image.open(tmp).convert("RGBA"), (ci * FRAME_W, row * FRAME_H))
            print(f"  {kind} {anim} dir={dname}", flush=True)
        sheet.save(os.path.join(HERO_DIR, out_file), optimize=True)
    meta = {
        "frame_w": FRAME_W, "frame_h": FRAME_H, "anchor_x": FRAME_W // 2, "anchor_y": anchor_y,
        "directions": DIRECTIONS,
        "animations": {
            "idle": {"frames": NFR, "fps": 10.0, "sheet": "%s_idle_sheet.png" % kind},
            "move": {"frames": NFR, "fps": 16.0, "sheet": "%s_move_sheet.png" % kind},
        },
        "portrait": "%s_portrait.png" % kind,
    }
    with open(os.path.join(HERO_DIR, "%s_meta.json" % kind), "w") as fp:
        json.dump(meta, fp, indent=2)
    print("HERO", kind, "COMPLETE")


if __name__ == "__main__":
    main()
