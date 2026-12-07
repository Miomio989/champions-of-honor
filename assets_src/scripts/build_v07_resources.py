"""
v0.07 resource pile remakes (Blender / bpy), rendered 2x supersampled and Lanczos-reduced for crisp,
artefact-free 64px-per-tile sprites:

  gold_pile   - a properly heaped hoard: ~300 embossed coins dropped one by one onto a height field
                with an angle of repose (so they really pile up and slide down the flanks), tidy coin
                stacks, bullion bars and rubies. No ground disc, no blown-out yellow blob.
  wood_pile   - watertight barked logs with real end-grain rings held by four driven stakes.
                No floating rope arcs, no axe, no cap discs, a few chips on the ground.
  sulfur_pile - faceted brimstone lumps and needle crystals on a scorched rock bed (two-tone).
  gems_pile   - cut gems (table + pavilion) heaped together, five colours + diamonds.

Usage:  python3 build_v07_resources.py      (COH_ONLY=gold_pile,wood_pile ... to limit)
"""
import os
import sys
import math
import random
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_common import (clear_scene, setup_uniform_lighting, create_shadow_catcher, setup_iso_camera,
                           make_textured_mat, postprocess_sprite, SPRITES_DIR)
from build_pickups import add_prim, link_to, make_pickup_mats, _make_log
from desert_common import anchor_y_for, merge_meta

PICK_DIR = os.path.join(SPRITES_DIR, "pickups")
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))
SS = 2   # supersampling factor


def wanted(k):
    return (not ONLY) or k in ONLY


def mats():
    m = make_pickup_mats()
    M = make_textured_mat
    m["coin_a"] = M("V7_CoinA", "gold_metal.png", tint=(1.0, 0.80, 0.32, 1), roughness=0.34, metallic=0.9, specular=0.5,
                    scale=(4.0, 4.0, 4.0), bump_strength=0.30, ao_strength=0.55, ao_distance=0.12)
    m["coin_b"] = M("V7_CoinB", "gold_metal.png", tint=(0.96, 0.70, 0.24, 1), roughness=0.38, metallic=0.9, specular=0.5,
                    scale=(4.0, 4.0, 4.0), bump_strength=0.30, ao_strength=0.55, ao_distance=0.12)
    m["v7_rim"] = M("V7_CoinRim", "gold_metal.png", tint=(0.80, 0.52, 0.16, 1), roughness=0.30, metallic=0.95,
                    scale=(4.0, 4.0, 4.0), bump_strength=0.15, ao_strength=0.6, ao_distance=0.12)
    m["sulf_a"] = M("V7_SulfurA", "gold_metal.png", tint=(0.96, 0.86, 0.14, 1), roughness=0.42, metallic=0.0, specular=0.5,
                    scale=(3.0, 3.0, 3.0), bump_strength=0.35, ao_strength=0.5, ao_distance=0.2)
    m["sulf_b"] = M("V7_SulfurB", "gold_metal.png", tint=(0.86, 0.62, 0.06, 1), roughness=0.5, metallic=0.0, specular=0.4,
                    scale=(3.0, 3.0, 3.0), bump_strength=0.35, ao_strength=0.5, ao_distance=0.2)
    m["sulf_rock"] = M("V7_SulfurRock", "mountain_rock.png", tint=(0.42, 0.34, 0.26, 1), roughness=0.95,
                       scale=(2.0, 2.0, 2.0), bump_strength=0.5, ao_strength=0.6)
    g = lambda n, c, em: M(n, None, tint=(*c, 1), roughness=0.14, metallic=0.1, specular=0.6, ao_strength=0.3,
                           emission_color=c, emission_strength=em)
    m["g_ruby"] = g("V7_Ruby", (0.72, 0.03, 0.09), 0.10)
    m["g_sapphire"] = g("V7_Sapphire", (0.05, 0.24, 0.85), 0.10)
    m["g_emerald"] = g("V7_Emerald", (0.03, 0.62, 0.20), 0.10)
    m["g_amethyst"] = g("V7_Amethyst", (0.50, 0.10, 0.78), 0.10)
    m["g_topaz"] = g("V7_Topaz", (0.92, 0.46, 0.04), 0.10)
    m["stake"] = M("V7_Stake", "wood_planks.png", tint=(0.62, 0.44, 0.30, 1), roughness=0.85, scale=(3, 3, 3),
                   bump_strength=0.4, ao_strength=0.5)
    return m


# ------------------------------------------------------------------ gold
def coin_mesh(name, coins, col, m):
    """coins = [(centre, normal, radius, thickness)] -> one mesh with embossed (inset) faces."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)
    bm = bmesh.new()
    for centre, normal, rad, th in coins:
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=rad, radius2=rad, depth=th)
        vs = set(res["verts"])
        caps = [f for f in bm.faces if len(f.verts) == 14 and all(v in vs for v in f.verts)]
        bmesh.ops.inset_region(bm, faces=caps, thickness=rad * 0.20, depth=-th * 0.35, use_even_offset=True)
        q = Vector((0, 0, 1)).rotation_difference(normal)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(centre) @ q.to_matrix().to_4x4(), verts=list(vs))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for key in ("coin_a", "coin_b", "v7_rim"):
        obj.data.materials.append(m[key])
    # union-find islands so each coin gets one of two gold tones; side/ring quads use the dark rim tone
    parent = list(range(len(mesh.vertices)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e in mesh.edges:
        ra, rb = find(e.vertices[0]), find(e.vertices[1])
        if ra != rb:
            parent[ra] = rb
    for poly in mesh.polygons:
        poly.use_smooth = False
        if len(poly.vertices) == 14:
            poly.material_index = ((find(poly.vertices[0]) * 2654435761) >> 9) & 1
        else:
            poly.material_index = 2
    return obj


def heap_coins(rng, n, rad, th, sigma, repose=0.075):
    cell = 0.03
    half = 1.3
    N = int(2 * half / cell)
    H = np.zeros((N, N), np.float32)

    def gi(v):
        return int((v + half) / cell)

    def footprint(x, y, r):
        k = max(1, int(r / cell))
        cx, cy = gi(x), gi(y)
        return float(H[max(0, cy - k):cy + k + 1, max(0, cx - k):cx + k + 1].max())

    out = []
    for i in range(n):
        x, y = rng.gauss(0, sigma), rng.gauss(0, sigma * 0.85)
        for _ in range(26):                       # roll downhill until the slope is below the angle of repose
            h0 = footprint(x, y, rad * 0.8)
            best = None
            for a in range(8):
                ang = a / 8 * math.tau + rng.uniform(-0.2, 0.2)
                nx, ny = x + math.cos(ang) * 0.1, y + math.sin(ang) * 0.1
                h1 = footprint(nx, ny, rad * 0.8)
                if h1 < h0 - repose * 0.1 and (best is None or h1 < best[0]):
                    best = (h1, nx, ny)
            if best is None:
                break
            _, x, y = best
        z = footprint(x, y, rad * 0.8) + th * 0.5
        d = 0.09
        gx = (footprint(x + d, y, rad * 0.5) - footprint(x - d, y, rad * 0.5)) / (2 * d)
        gy = (footprint(x, y + d, rad * 0.5) - footprint(x, y - d, rad * 0.5)) / (2 * d)
        nrm = Vector((-gx * 1.4 + rng.uniform(-0.35, 0.35), -gy * 1.4 + rng.uniform(-0.35, 0.35), 1.0)).normalized()
        k = max(1, int(rad / cell))
        cx, cy = gi(x), gi(y)
        for yy in range(max(0, cy - k), min(N, cy + k + 1)):
            for xx in range(max(0, cx - k), min(N, cx + k + 1)):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= k * k:
                    H[yy, xx] = max(H[yy, xx], z + th * 0.5 + 0.02)
        out.append((Vector((x, y, z)), nrm, rad * rng.uniform(0.92, 1.08), th))
    return out


def build_gold_pile(col, m):
    rng = random.Random(2077)
    heap = heap_coins(rng, 200, 0.105, 0.030, 0.28, repose=0.05)
    coins = list(heap)
    for (sx, sy, cnt) in [(0.42, -0.36, 8), (0.58, -0.22, 5), (0.30, -0.54, 4)]:      # tidy coin stacks in front
        for k in range(cnt):
            coins.append((Vector((sx + rng.uniform(-0.008, 0.008), sy + rng.uniform(-0.008, 0.008), 0.016 + k * 0.032)),
                          Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 1)).normalized(), 0.098, 0.030))
    for i in range(12):                                                                # coins spilled on the ground
        a = rng.uniform(-1.9, 0.5)
        r = rng.uniform(0.62, 0.86)
        coins.append((Vector((math.cos(a) * r, math.sin(a) * r, 0.016)),
                      Vector((rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10), 1)).normalized(), 0.095, 0.030))
    coin_mesh("Gold_Coins", coins, col, m)
    for bi, (bx, by, bz, rz) in enumerate([(-0.52, 0.30, 0.06, 0.55), (-0.38, 0.46, 0.06, 0.70), (-0.46, 0.38, 0.17, 0.62)]):
        add_prim('cube', f"Gold_Bar_{bi}", (bx, by, bz), (0.20, 0.085, 0.055), col, m["gold_bar"],
                 rot=(0, 0, rz), smooth=False, bevel=0.014)
    for gi_, (gx, gy) in enumerate([(0.10, -0.12), (-0.14, 0.04), (0.18, 0.12)]):
        z = max((c[0].z for c in heap if (c[0].x - gx) ** 2 + (c[0].y - gy) ** 2 < 0.02), default=0.3) + 0.04
        add_prim('ico', f"Gold_Ruby_{gi_}", (gx, gy, z), (0.065, 0.065, 0.08), col, m["gem_ruby"],
                 rot=(0.4 * gi_, 0.7, 0.2), smooth=False, sub=1)


# ------------------------------------------------------------------ wood
def build_wood_pile(col, m):
    root = bpy.data.objects.new("Wood_Root", None)
    root.rotation_euler = Euler((0, 0, math.radians(-35.0)))
    link_to(root, col)
    rng = random.Random(77)
    rows = [(0.135, [-0.29, 0.0, 0.29]), (0.36, [-0.145, 0.145]), (0.565, [0.0])]
    idx = 0
    for lz, ys in rows:
        for ly in ys:
            ln = rng.uniform(1.00, 1.10)
            _make_log(f"Log_{idx}", (rng.uniform(-0.03, 0.03), ly, lz), ln, 0.135,
                      (0, math.pi * 0.5, rng.uniform(-0.04, 0.04)), col, m, root, 500 + idx)
            idx += 1
    for si, (sx, sy) in enumerate([(-0.33, -0.50), (0.33, -0.50), (-0.33, 0.50), (0.33, 0.50)]):
        lean = -0.07 if sy < 0 else 0.07
        add_prim('cone', f"Wood_Stake_{si}", (sx, sy, 0.34), (0.045, 0.045, 0.38), col, m["stake"], root,
                 rot=(lean, 0, 0), verts=8, r1=1.0, r2=0.78, depth=2.0)
    for bi, (bx, by, rz) in enumerate([(0.62, -0.56, 0.5), (-0.62, -0.50, 1.9), (0.70, 0.30, 0.2)]):
        add_prim('cyl', f"Wood_Billet_{bi}", (bx, by, 0.055), (0.07, 0.07, 0.09), col, m["log_end"], root,
                 rot=(math.pi / 2, 0, rz), verts=12)
    for ci in range(7):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(0.7, 0.95)
        add_prim('cube', f"Wood_Chip_{ci}", (math.cos(a) * r, math.sin(a) * r, 0.012), (0.05, 0.022, 0.008), col,
                 m["cut_wood"], root, rot=(0, 0, rng.uniform(0, math.tau)), smooth=False)


# ------------------------------------------------------------------ sulfur
def lump(name, loc, size, mat, col, rng, squash=0.8):
    mesh = bpy.data.meshes.new(name + "_M")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        v.co *= rng.uniform(0.75, 1.2)
        v.co.z *= squash
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = False
    obj.location = loc
    obj.scale = (size, size * rng.uniform(0.8, 1.1), size)
    obj.rotation_euler = (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, math.tau))
    return obj


def build_sulfur_pile(col, m):
    rng = random.Random(402)
    add_prim('cone', "Sulf_Bed", (0, 0, 0.05), (0.64, 0.56, 0.04), col, m["sulf_rock"], r1=1.0, r2=0.80, depth=2.0,
             verts=14, smooth=False)
    for i in range(46):
        a = rng.uniform(0, math.tau)
        r = (rng.random() ** 0.8) * 0.58
        size = rng.uniform(0.09, 0.17)
        z = 0.30 * max(0.0, 1.0 - (r / 0.66) ** 2) + size * 0.55
        lump(f"Sulf_Lump_{i}", (math.cos(a) * r, math.sin(a) * r * 0.9, z), size,
             m["sulf_a"] if rng.random() < 0.62 else m["sulf_b"], col, rng)
    for i in range(14):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(0.0, 0.42)
        h = rng.uniform(0.18, 0.34)
        base = 0.30 * max(0.0, 1.0 - (r / 0.66) ** 2) + 0.06
        add_prim('cone', f"Sulf_Needle_{i}", (math.cos(a) * r, math.sin(a) * r, base + h * 0.4), (0.05, 0.05, h * 0.55),
                 col, m["sulf_a"], rot=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, math.tau)),
                 verts=5, r1=1.0, r2=0.08, depth=2.0, smooth=False)


# ------------------------------------------------------------------ gems
def cut_gem(name, loc, size, mat, col, rng):
    mesh = bpy.data.meshes.new(name + "_M")
    obj = bpy.data.objects.new(name, mesh)
    link_to(obj, col)
    bm = bmesh.new()
    n = 8
    gird = [bm.verts.new((math.cos(i / n * math.tau), math.sin(i / n * math.tau), 0.0)) for i in range(n)]
    table = [bm.verts.new((math.cos(i / n * math.tau + 0.2) * 0.58, math.sin(i / n * math.tau + 0.2) * 0.58, 0.42)) for i in range(n)]
    tip = bm.verts.new((0, 0, -0.95))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((gird[i], gird[j], table[j]))
        bm.faces.new((gird[i], table[j], table[i]))
        bm.faces.new((gird[j], gird[i], tip))
    bm.faces.new(table[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = False
    obj.location = loc
    obj.scale = (size, size, size)
    obj.rotation_euler = (rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2), rng.uniform(0, math.tau))
    return obj


def build_gems_pile(col, m):
    rng = random.Random(909)
    keys = ["g_ruby", "g_sapphire", "g_emerald", "g_amethyst", "g_topaz"]
    for i in range(30):
        a = rng.uniform(0, math.tau)
        r = (rng.random() ** 0.8) * 0.52
        size = rng.uniform(0.15, 0.21)
        z = 0.20 * max(0.0, 1.0 - (r / 0.62) ** 2) + size * 0.62
        cut_gem(f"Gem_{i}", (math.cos(a) * r, math.sin(a) * r * 0.9, z), size, m[keys[i % 5]], col, rng)


# ------------------------------------------------------------------ render
def downscale_rgba(im, size):
    """Premultiplied Lanczos reduction (no dark fringes)."""
    a = np.array(im.convert("RGBA")).astype(np.float32)
    al = a[..., 3:4] / 255.0
    chans = [a[..., 0] * al[..., 0], a[..., 1] * al[..., 0], a[..., 2] * al[..., 0], a[..., 3]]
    red = [np.array(Image.fromarray(c, "F").resize(size, Image.LANCZOS)) for c in chans]
    alpha = np.clip(red[3], 0, 255)
    k = np.maximum(alpha / 255.0, 1e-4)
    rgb = [np.clip(red[i] / k, 0, 255) for i in range(3)]
    rgb = [np.where(alpha > 0.5, c, 0) for c in rgb]
    return Image.fromarray(np.dstack(rgb + [alpha]).astype(np.uint8), "RGBA")


def render_ss(scene, col, name, rx, ry, tz, sat=1.10, con=1.10, warm=1.03, sharp=0.40):
    col.hide_render = False
    setup_iso_camera(scene, rx * SS, ry * SS, target=(0, 0, tz), tile_px_w=64 * SS)
    tmp = "/tmp/coh_v7_big.png"
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    path = os.path.join(PICK_DIR, name)
    downscale_rgba(Image.open(tmp), (rx, ry)).save(path)
    postprocess_sprite(path, saturation=sat, contrast=con, warmth=warm, sharpen_amount=sharp)
    col.hide_render = True
    print("Rendered", name)
    return {"file": name, "w": rx, "h": ry, "frames": 1, "anchor_x": rx // 2, "anchor_y": anchor_y_for(ry, tz)}


def main():
    scene = clear_scene()
    setup_uniform_lighting(scene)
    create_shadow_catcher(size=10.0, z=0.0)
    scene.cycles.samples = 48
    m = mats()
    jobs = [
        ("gold_pile", build_gold_pile, "gold_pile.png", 96, 96, 0.24),
        ("wood_pile", build_wood_pile, "wood_pile.png", 100, 96, 0.28),
        ("sulfur_pile", build_sulfur_pile, "sulfur_pile.png", 96, 96, 0.22),
        ("gems_pile", build_gems_pile, "gems_pile.png", 96, 88, 0.20),
    ]
    meta = {}
    for key, fn, fname, rx, ry, tz in jobs:
        if not wanted(key):
            continue
        c = bpy.data.collections.new(key)
        scene.collection.children.link(c)
        fn(c, m)
        meta[key] = render_ss(scene, c, fname, rx, ry, tz)
    merge_meta(os.path.join(PICK_DIR, "pickups_meta.json"), meta)


if __name__ == "__main__":
    main()
