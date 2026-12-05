#!/usr/bin/env python3
"""
Builds all 3D Nature obstacles (Craggy Moss-Capped Mountains, Evergreen Pines,
Gnarled Oaks, Mossy Boulders) in Blender, saves assets_src/models/nature.blend,
renders uniform-lit isometric sprites into assets/sprites/nature/,
and generates seamless 64x32 isometric terrain tiles (grass, animated water,
feathered cobblestone roads, and shoreline transitions) into assets/sprites/terrain/.
"""
import os
import sys
import math
import json
import random
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (
    clear_scene, setup_uniform_lighting, create_shadow_catcher,
    setup_iso_camera, make_textured_mat, set_smooth, save_blend,
    SPRITES_DIR, TEX_DIR
)

NATURE_DIR = os.path.join(SPRITES_DIR, "nature")
TERRAIN_DIR = os.path.join(SPRITES_DIR, "terrain")
os.makedirs(NATURE_DIR, exist_ok=True)
os.makedirs(TERRAIN_DIR, exist_ok=True)


def link_to_col(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_mats():
    m = {}
    m["rock"] = make_textured_mat("Nat_Rock", "mountain_rock.png", (0.76, 0.80, 0.84, 1.0), roughness=0.86, scale=(1.0, 1.0, 1.0), bump_strength=0.35)
    m["rock_dark"] = make_textured_mat("Nat_RockDark", "mountain_rock.png", (0.50, 0.54, 0.58, 1.0), roughness=0.90, scale=(1.2, 1.2, 1.2), bump_strength=0.38)
    m["moss"] = make_textured_mat("Nat_Moss", "grass_meadow.png", (0.90, 1.06, 0.78, 1.0), roughness=0.90, scale=(1.2, 1.2, 1.2), bump_strength=0.22)
    m["bark"] = make_textured_mat("Nat_Bark", "tree_bark.png", (0.74, 0.62, 0.50, 1.0), roughness=0.88, scale=(1.8, 1.8, 1.8), bump_strength=0.32)
    m["bark_dark"] = make_textured_mat("Nat_BarkDark", "tree_bark.png", (0.42, 0.36, 0.32, 1.0), roughness=0.90, scale=(2.0, 2.0, 2.0), bump_strength=0.34)
    m["pine_dark"] = make_textured_mat("Nat_PineDark", "foliage_pine.png", (0.82, 0.94, 0.82, 1.0), roughness=0.82, scale=(1.6, 1.6, 1.6), bump_strength=0.28)
    m["pine_light"] = make_textured_mat("Nat_PineLight", "foliage_pine.png", (1.02, 1.12, 0.92, 1.0), roughness=0.80, scale=(1.6, 1.6, 1.6), bump_strength=0.26)
    m["oak_leaf"] = make_textured_mat("Nat_OakLeaf", "foliage_oak.png", (1.02, 1.06, 0.82, 1.0), roughness=0.78, scale=(1.8, 1.8, 1.8), bump_strength=0.26)
    m["oak_leaf_hi"] = make_textured_mat("Nat_OakHi", "foliage_oak.png", (1.18, 1.18, 0.82, 1.0), roughness=0.75, scale=(1.8, 1.8, 1.8), bump_strength=0.22)
    return m


def make_craggy_peak(col, name, loc, base_r, height, seed, m):
    """Sculpt a dramatic jagged craggy rock spire with vibrant moss clinging to lower/mid ridges!"""
    rng = random.Random(seed)
    bm = bmesh.new()
    rings = 7
    segs = 11
    ring_verts = []
    for ir in range(rings):
        t = ir / float(rings - 1)
        z = height * (t ** 1.15)
        r_base = base_r * ((1.0 - t) ** 0.78)
        row = []
        for iseg in range(segs):
            ang = iseg * (2.0 * math.pi / segs) + t * 0.25
            # Sharp vertical rocky fluted ridges
            ridge = 1.0 + 0.34 * math.sin(ang * 3.0 + seed) + 0.20 * rng.uniform(-1.0, 1.0)
            r = max(0.02, r_base * ridge)
            x = loc[0] + r * math.cos(ang) + rng.uniform(-0.04, 0.04) * (1.0 - t)
            y = loc[1] + r * math.sin(ang) + rng.uniform(-0.04, 0.04) * (1.0 - t)
            row.append(bm.verts.new((x, y, z)))
        ring_verts.append(row)
    tip = bm.verts.new((loc[0] + rng.uniform(-0.08, 0.08), loc[1] + rng.uniform(-0.08, 0.08), height * 1.06))
    for ir in range(rings - 1):
        for iseg in range(segs):
            ns = (iseg + 1) % segs
            f = bm.faces.new((ring_verts[ir][iseg], ring_verts[ir][ns], ring_verts[ir + 1][ns], ring_verts[ir + 1][iseg]))
            # Assign moss material to lower/sloped sunlit faces and dark slate rock to steep upper crags!
            f.material_index = 1 if (ir <= 2 or (ir == 3 and (iseg % 2 == 0))) else 0
    for iseg in range(segs):
        ns = (iseg + 1) % segs
        f = bm.faces.new((ring_verts[-1][iseg], ring_verts[-1][ns], tip))
        f.material_index = 0
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(m["rock"])
    obj.data.materials.append(m["moss"])
    set_smooth(obj, False)  # crisp jagged alpine rock facets!
    col.objects.link(obj)
    return obj


def build_mountain_cluster(col, variant, m):
    if variant == 1:
        make_craggy_peak(col, "Mtn1_Main", (0.0, 0.0, 0.0), 0.78, 1.85, 11, m)
        make_craggy_peak(col, "Mtn1_SubA", (-0.52, -0.24, 0.0), 0.56, 1.28, 12, m)
        make_craggy_peak(col, "Mtn1_SubB", (0.48, 0.28, 0.0), 0.52, 1.15, 13, m)
        make_craggy_peak(col, "Mtn1_SubC", (0.28, -0.48, 0.0), 0.44, 0.86, 14, m)
    elif variant == 2:
        make_craggy_peak(col, "Mtn2_Main", (-0.15, 0.12, 0.0), 0.82, 2.05, 21, m)
        make_craggy_peak(col, "Mtn2_Twin", (0.46, -0.22, 0.0), 0.66, 1.62, 22, m)
        make_craggy_peak(col, "Mtn2_Low", (-0.58, -0.35, 0.0), 0.50, 0.98, 23, m)
    else:
        make_craggy_peak(col, "Mtn3_Peak", (0.0, 0.0, 0.0), 0.62, 1.42, 31, m)
        make_craggy_peak(col, "Mtn3_Shoulder", (0.42, 0.15, 0.0), 0.44, 0.92, 32, m)


def build_pine_tree(col, variant, m):
    """Build a multi-tiered lush evergreen conifer/fir matching champions.jpg!"""
    rng = random.Random(100 + variant * 17)
    tall = [2.15, 1.80, 1.55][variant - 1]
    base_r = [0.64, 0.56, 0.48][variant - 1]
    # Trunk
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.11, radius2=0.03, depth=tall * 0.72, location=(0, 0, tall * 0.36))
    trunk = bpy.context.active_object
    trunk.name = f"Pine{variant}_Trunk"
    trunk.data.materials.append(m["bark"])
    set_smooth(trunk, True)
    link_to_col(trunk, col)

    # 6 to 7 overlapping feathery scalloped pine tiers
    tiers = 7 if variant == 1 else 6
    for i in range(tiers):
        t = i / float(tiers - 1)
        z = 0.34 + t * (tall - 0.55)
        r = base_r * (1.0 - t * 0.80) * rng.uniform(0.92, 1.08)
        h = (tall / tiers) * 1.48
        # Build scalloped jagged pine skirt boughs
        bm = bmesh.new()
        segs = 14
        ring = []
        for s in range(segs):
            a = s * (2 * math.pi / segs) + i * 0.45
            rad = r * (0.76 if s % 2 == 0 else 1.14)
            dz = -0.08 if s % 2 == 1 else 0.02
            ring.append(bm.verts.new((rad * math.cos(a), rad * math.sin(a), z + dz)))
        top = bm.verts.new((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), z + h))
        bot = bm.verts.new((0, 0, z + 0.04))
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((ring[s], ring[ns], top))
            bm.faces.new((ring[ns], ring[s], bot))
        mesh = bpy.data.meshes.new(f"Pine{variant}_Tier{i}")
        bm.to_mesh(mesh)
        bm.free()
        o = bpy.data.objects.new(f"Pine{variant}_Tier{i}", mesh)
        o.data.materials.append(m["pine_light"] if i >= tiers - 3 else m["pine_dark"])
        set_smooth(o, False)
        col.objects.link(o)


def build_oak_tree(col, variant, m):
    """Build a gnarled dark-barked deciduous forest oak with vibrant sunlit leaf clusters!"""
    rng = random.Random(200 + variant * 29)
    # Gnarled curved main trunk + 3 twisted limbs
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.16, radius2=0.09, depth=0.85, location=(0, 0, 0.40))
    tr = bpy.context.active_object
    tr.name = f"Oak{variant}_Trunk"
    tr.rotation_euler = Euler((0.08 * variant, -0.10, 0), 'XYZ')
    tr.data.materials.append(m["bark_dark"])
    set_smooth(tr, True)
    link_to_col(tr, col)

    # Exposed roots
    for k in range(4):
        a = k * 1.57 + 0.3
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.08, radius2=0.02, depth=0.38,
                                        location=(0.16 * math.cos(a), 0.16 * math.sin(a), 0.08))
        rt = bpy.context.active_object
        rt.rotation_euler = Euler((math.radians(72) * math.sin(a), -math.radians(72) * math.cos(a), 0), 'XYZ')
        rt.data.materials.append(m["bark_dark"])
        link_to_col(rt, col)

    # Twisted branching limbs + lush organic sunlit leafy clusters
    limbs = [
        (0.0, 0.0, 1.38, 0.42),
        (0.42, 0.22, 1.16, 0.38),
        (-0.38, 0.28, 1.24, 0.36),
        (0.24, -0.40, 1.08, 0.36),
        (-0.32, -0.26, 1.02, 0.34),
    ]
    if variant == 2:
        limbs = [(-x, y * 0.9, z * 0.95, r * 1.04) for (x, y, z, r) in limbs]

    for i, (lx, ly, lz, cr) in enumerate(limbs):
        # Branch connecting trunk top (0,0,0.72) to canopy cluster
        v0 = Vector((0, 0, 0.72))
        v1 = Vector((lx, ly, lz - 0.10))
        mid = (v0 + v1) * 0.5
        dvec = v1 - v0
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.055, depth=dvec.length, location=mid)
        br = bpy.context.active_object
        br.name = f"Oak{variant}_Branch_{i}"
        br.rotation_euler = dvec.to_track_quat('Z', 'Y').to_euler()
        br.data.materials.append(m["bark_dark"])
        link_to_col(br, col)

        # Multi-lobe vibrant leaf canopy puffs (sculpted faceted organic foliage!)
        for sub in range(7):
            ox = lx + rng.uniform(-cr * 0.72, cr * 0.72)
            oy = ly + rng.uniform(-cr * 0.72, cr * 0.72)
            oz = lz + rng.uniform(-cr * 0.40, cr * 0.55)
            sr = rng.uniform(0.18, 0.30)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=sr, location=(ox, oy, oz))
            lf = bpy.context.active_object
            lf.name = f"Oak{variant}_Leaf_{i}_{sub}"
            lf.scale = (rng.uniform(0.85, 1.25), rng.uniform(0.85, 1.25), rng.uniform(0.70, 1.05))
            lf.data.materials.append(m["oak_leaf_hi"] if oz > lz + 0.08 else m["oak_leaf"])
            set_smooth(lf, False)
            link_to_col(lf, col)


def build_boulders(col, variant, m):
    rng = random.Random(300 + variant * 13)
    specs = [
        (0.0, 0.0, 0.22, (0.38, 0.32, 0.26)),
        (-0.34, 0.16, 0.13, (0.22, 0.20, 0.16)),
        (0.32, -0.18, 0.11, (0.18, 0.16, 0.13)),
    ] if variant == 1 else [
        (-0.10, 0.05, 0.18, (0.32, 0.26, 0.22)),
        (0.26, 0.12, 0.14, (0.24, 0.22, 0.17)),
    ]
    for i, (x, y, z, sc) in enumerate(specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, z))
        o = bpy.context.active_object
        o.name = f"Rock{variant}_{i}"
        o.scale = sc
        o.rotation_euler = Euler((rng.uniform(0, 2), rng.uniform(0, 2), rng.uniform(0, 2)), 'XYZ')
        # Slightly roughen vertices
        for v in o.data.vertices:
            v.co *= rng.uniform(0.86, 1.14)
        o.data.materials.append(m["rock"] if i == 0 else m["rock_dark"])
        set_smooth(o, False)
        link_to_col(o, col)


def render_nature_sprite(scene, col, out_name, res_x, res_y, target_z):
    col.hide_render = False
    setup_iso_camera(scene, res_x, res_y, target=(0, 0, target_z), tile_px_w=64)
    scene.render.filepath = os.path.join(NATURE_DIR, out_name)
    bpy.ops.render.render(write_still=True)
    col.hide_render = True
    anchor_y = int(round(res_y / 2.0 + target_z * math.cos(math.radians(30.0)) * (64.0 / math.sqrt(2.0))))
    print(f"Rendered nature: {out_name} ({res_x}x{res_y})")
    return {"file": out_name, "w": res_x, "h": res_y, "frames": 1, "anchor_x": res_x // 2, "anchor_y": anchor_y}


def generate_terrain_tiles():
    """
    Generate crisp 64x32 seamless 2:1 isometric diamond terrain tiles directly from
    our painterly stylized textures so neighboring tiles stitch with ZERO seam gaps!
    Also generates feathered cobblestone road tiles and organic shoreline edges.
    """
    W, H = 64, 32
    yy, xx = np.mgrid[0:H, 0:W]
    # Exact diamond mask: |x - 31.5|/32 + |y - 15.5|/16 <= 1.0
    dx = np.abs(xx - (W - 1) / 2.0) / (W / 2.0)
    dy = np.abs(yy - (H - 1) / 2.0) / (H / 2.0)
    diamond = (dx + dy) <= 1.025  # +0.5px overlap eliminates subpixel hairline cracks between tiles!

    grass_tex = np.array(Image.open(os.path.join(TEX_DIR, "grass_meadow.png")).convert("RGB"), dtype=np.float32)
    water_tex = np.array(Image.open(os.path.join(TEX_DIR, "water_azure.png")).convert("RGB"), dtype=np.float32)
    cobble_tex = np.array(Image.open(os.path.join(TEX_DIR, "cobblestone.png")).convert("RGB"), dtype=np.float32)

    # 4 natural meadow grass diamond tiles sampled at distinct offsets of the seamless texture
    for i in range(4):
        ox = (i * 53) % 256
        oy = (i * 37) % 256
        patch = np.zeros((H, W, 4), dtype=np.uint8)
        for y in range(H):
            for x in range(W):
                if diamond[y, x]:
                    # Subtle lush tint variation across variants
                    tint = [1.0, 0.96, 1.03, 0.98][i]
                    px = grass_tex[(y * 2 + oy) % 256, (x + ox) % 256] * tint
                    patch[y, x, :3] = np.clip(px, 0, 255)
                    patch[y, x, 3] = 255
        Image.fromarray(patch, "RGBA").save(os.path.join(TERRAIN_DIR, f"grass_{i}.png"), optimize=True)

    # 4 animated shimmering azure water tiles (scrolling gentle wave ripple!)
    for f in range(4):
        ox = f * 16
        oy = f * 10
        patch = np.zeros((H, W, 4), dtype=np.uint8)
        for y in range(H):
            for x in range(W):
                if diamond[y, x]:
                    px = water_tex[(y * 2 + oy) % 256, (x + ox) % 256]
                    # Subtle sparkling wave highlight
                    glint = 14.0 * math.sin((x * 0.25 + y * 0.35) + f * math.pi * 0.5)
                    patch[y, x, :3] = np.clip(px + glint, 0, 255)
                    patch[y, x, 3] = 255
        Image.fromarray(patch, "RGBA").save(os.path.join(TERRAIN_DIR, f"water_{f}.png"), optimize=True)

    # Feathered Cobblestone Road overlay (oval-diamond organic stone patch that stitches cleanly along roads!)
    rng = np.random.default_rng(77)
    noise = rng.uniform(-0.10, 0.10, size=(H, W))
    road_dist = np.sqrt(((xx - 31.5) / 29.0) ** 2 + ((yy - 15.5) / 14.5) ** 2) + noise
    road_alpha = np.clip((1.05 - road_dist) * 3.8, 0.0, 1.0)
    road_img = np.zeros((H, W, 4), dtype=np.uint8)
    for y in range(H):
        for x in range(W):
            a = int(road_alpha[y, x] * 255)
            if a > 4:
                px = cobble_tex[(y * 2) % 256, (x * 2) % 256]
                road_img[y, x, :3] = np.clip(px, 0, 255)
                road_img[y, x, 3] = a
    Image.fromarray(road_img, "RGBA").save(os.path.join(TERRAIN_DIR, "road_overlay.png"), optimize=True)

    # Soft grassy coastal overhang fringe (drawn over water tiles adjacent to grass for smooth organic shorelines!)
    # 4 directional edge fringes corresponding to which edge of a water tile touches grass:
    # 'nw' (top-left edge), 'ne' (top-right edge), 'sw' (bottom-left edge), 'se' (bottom-right edge)
    nx_n = (xx - 31.5) / 32.0
    ny_n = (yy - 15.5) / 16.0
    # Signed distance from each of the 4 diamond sides:
    # In diamond coords: u = nx_n + ny_n in [-1, 1] (SE is +1, NW is -1)
    #                    v = -nx_n + ny_n in [-1, 1] (SW is +1, NE is -1)
    u = nx_n + ny_n
    v = -nx_n + ny_n
    wob = np.sin(xx * 0.32 + yy * 0.25) * 0.12 + np.cos(xx * 0.18 - yy * 0.40) * 0.08
    sides = {
        "nw": (-u - 0.32 + wob),  # grass is NW -> encroaches from u = -1 inward!
        "se": ( u - 0.32 + wob),
        "ne": (-v - 0.32 + wob),
        "sw": ( v - 0.32 + wob),
    }
    for sname, val in sides.items():
        fringe = np.zeros((H, W, 4), dtype=np.uint8)
        alpha_f = np.clip(val * 2.8, 0.0, 1.0)
        for y in range(H):
            for x in range(W):
                if diamond[y, x] and alpha_f[y, x] > 0.03:
                    a = alpha_f[y, x]
                    # Subtle sandy/shallow shoreline tint right along the water transition!
                    px = grass_tex[(y * 2 + 20) % 256, (x + 20) % 256]
                    if a < 0.45:
                        px = px * 0.85 + np.array([150.0, 145.0, 105.0]) * 0.15
                    fringe[y, x, :3] = np.clip(px, 0, 255)
                    fringe[y, x, 3] = int(a * 255)
        Image.fromarray(fringe, "RGBA").save(os.path.join(TERRAIN_DIR, f"shore_{sname}.png"), optimize=True)

    print("Generated all seamless isometric terrain tiles (grass, water, road, shorelines)!")


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=18.0, z=0.0)
    scene.cycles.samples = 20
    m = make_mats()

    names = ["Mountain1", "Mountain2", "Mountain3", "Pine1", "Pine2", "Pine3", "Oak1", "Oak2", "Rock1", "Rock2"]
    cols = {}
    for n in names:
        c = bpy.data.collections.new(n)
        scene.collection.children.link(c)
        cols[n] = c

    build_mountain_cluster(cols["Mountain1"], 1, m)
    build_mountain_cluster(cols["Mountain2"], 2, m)
    build_mountain_cluster(cols["Mountain3"], 3, m)
    build_pine_tree(cols["Pine1"], 1, m)
    build_pine_tree(cols["Pine2"], 2, m)
    build_pine_tree(cols["Pine3"], 3, m)
    build_oak_tree(cols["Oak1"], 1, m)
    build_oak_tree(cols["Oak2"], 2, m)
    build_boulders(cols["Rock1"], 1, m)
    build_boulders(cols["Rock2"], 2, m)

    save_blend("nature.blend")

    for c in cols.values():
        c.hide_render = True

    meta = {}
    meta["mountain_1"] = render_nature_sprite(scene, cols["Mountain1"], "mountain_1.png", 208, 184, 0.82)
    meta["mountain_2"] = render_nature_sprite(scene, cols["Mountain2"], "mountain_2.png", 216, 192, 0.90)
    meta["mountain_3"] = render_nature_sprite(scene, cols["Mountain3"], "mountain_3.png", 144, 144, 0.65)
    meta["pine_1"] = render_nature_sprite(scene, cols["Pine1"], "pine_1.png", 152, 176, 0.95)
    meta["pine_2"] = render_nature_sprite(scene, cols["Pine2"], "pine_2.png", 144, 160, 0.85)
    meta["pine_3"] = render_nature_sprite(scene, cols["Pine3"], "pine_3.png", 104, 136, 0.72)
    meta["oak_1"] = render_nature_sprite(scene, cols["Oak1"], "oak_1.png", 176, 160, 0.78)
    meta["oak_2"] = render_nature_sprite(scene, cols["Oak2"], "oak_2.png", 176, 160, 0.78)
    meta["rock_1"] = render_nature_sprite(scene, cols["Rock1"], "rock_1.png", 88, 72, 0.22)
    meta["rock_2"] = render_nature_sprite(scene, cols["Rock2"], "rock_2.png", 80, 68, 0.20)

    with open(os.path.join(NATURE_DIR, "nature_meta.json"), "w") as fp:
        json.dump(meta, fp, indent=2)

    generate_terrain_tiles()
    print("ALL 3D NATURE & TERRAIN ASSETS COMPLETE!")


if __name__ == "__main__":
    main()
