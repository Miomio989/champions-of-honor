#!/usr/bin/env python3
"""
Procedural Painterly Texture Generator for Champions of Honor.
Produces stylized hand-painted fantasy textures inspired by King's Bounty (2008),
Royal Quest, World of Warcraft, Diablo II/III, and Heroes of Might and Magic III/IV.
All textures are saved into assets_src/textures/ for use by Blender 3D models.
"""
import os
import math
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(BASE_DIR, "textures")
os.makedirs(TEX_DIR, exist_ok=True)


def tileable_fbm(size, octaves=5, base_freq=4, seed=42):
    """Generate seamless tileable 2D value fBm noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    result = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for o in range(octaves):
        freq = base_freq * (2 ** o)
        grid = rng.random((freq, freq)).astype(np.float32)
        # Upsample smoothly with periodic wrap via FFT/bicubic tiling
        ys = np.linspace(0, freq, size, endpoint=False)
        xs = np.linspace(0, freq, size, endpoint=False)
        y0 = np.floor(ys).astype(int) % freq
        x0 = np.floor(xs).astype(int) % freq
        y1 = (y0 + 1) % freq
        x1 = (x0 + 1) % freq
        fy = ys - np.floor(ys)
        fx = xs - np.floor(xs)
        # Smoothstep
        sy = fy * fy * (3.0 - 2.0 * fy)
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = sy[:, None]
        sx = sx[None, :]
        v00 = grid[np.ix_(y0, x0)]
        v10 = grid[np.ix_(y0, x1)]
        v01 = grid[np.ix_(y1, x0)]
        v11 = grid[np.ix_(y1, x1)]
        top = v00 * (1.0 - sx) + v10 * sx
        bot = v01 * (1.0 - sx) + v11 * sx
        layer = top * (1.0 - sy) + bot * sy
        result += layer * amp
        norm += amp
        amp *= 0.5
    result /= norm
    return np.clip(result, 0.0, 1.0)


def save_rgb(arr, name):
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    img.save(os.path.join(TEX_DIR, name), optimize=True)
    print(f"  saved {name} ({img.size[0]}x{img.size[1]})")


def make_grass(size=256):
    n1 = tileable_fbm(size, 5, 4, seed=101)
    n2 = tileable_fbm(size, 4, 16, seed=202)
    blades = tileable_fbm(size, 3, 32, seed=303)
    # Lush HoMM2/3 vibrant meadow palette
    r = 62 + n1 * 38 + (blades - 0.5) * 26 + (n2 - 0.5) * 18
    g = 112 + n1 * 48 + (blades - 0.5) * 32 + (n2 - 0.5) * 22
    b = 34 + n1 * 22 + (blades - 0.5) * 14
    # Subtle sunlit clover patches
    clover = np.clip((n2 - 0.65) * 3.0, 0, 1)
    r += clover * 28
    g += clover * 34
    b += clover * 8
    rgb = np.stack([r, g, b], axis=-1)
    save_rgb(rgb, "grass_meadow.png")


def make_cobblestone(size=256):
    """Weathered grey-purple medieval cobblestone road texture."""
    n = tileable_fbm(size, 5, 6, seed=404)
    detail = tileable_fbm(size, 4, 24, seed=405)
    # Voronoi-like stones on a periodic grid
    rng = np.random.default_rng(77)
    cells = 8
    pts_y = (np.arange(cells)[:, None] + 0.2 + 0.6 * rng.random((cells, cells))) / cells
    pts_x = (np.arange(cells)[None, :] + 0.2 + 0.6 * rng.random((cells, cells))) / cells
    pts_y = pts_y.ravel()
    pts_x = pts_x.ravel()
    stone_tint = rng.uniform(-18, 22, size=len(pts_x))
    yy, xx = np.mgrid[0:size, 0:size] / float(size)
    d1 = np.full((size, size), 99.0, dtype=np.float32)
    d2 = np.full((size, size), 99.0, dtype=np.float32)
    cid = np.zeros((size, size), dtype=np.int32)
    for i, (py, px) in enumerate(zip(pts_y, pts_x)):
        dy = np.abs(yy - py)
        dy = np.minimum(dy, 1.0 - dy)
        dx = np.abs(xx - px)
        dx = np.minimum(dx, 1.0 - dx)
        dist = np.sqrt(dx * dx + dy * dy)
        closer = dist < d1
        d2 = np.where(closer, d1, np.minimum(d2, dist))
        cid = np.where(closer, i, cid)
        d1 = np.where(closer, dist, d1)
    edge = np.clip((d2 - d1) * 42.0, 0.0, 1.0)
    mortar = edge < 0.22
    tint = stone_tint[cid]
    bevel = np.clip((d2 - d1) * 14.0, 0.2, 1.0)
    r = (118 + tint + (detail - 0.5) * 26) * bevel + (n - 0.5) * 18
    g = (114 + tint * 0.9 + (detail - 0.5) * 24) * bevel + (n - 0.5) * 16
    b = (128 + tint * 1.05 + (detail - 0.5) * 26) * bevel + (n - 0.5) * 18
    # Dark earthy/mossy mortar seams
    r = np.where(mortar, 58 + detail * 22, r)
    g = np.where(mortar, 64 + detail * 26, g)
    b = np.where(mortar, 54 + detail * 18, b)
    save_rgb(np.stack([r, g, b], axis=-1), "cobblestone.png")


def make_castle_stone(size=256):
    """Warm-grey medieval masonry stone blocks for fortress walls & towers."""
    n = tileable_fbm(size, 5, 4, seed=501)
    detail = tileable_fbm(size, 4, 24, seed=502)
    yy, xx = np.mgrid[0:size, 0:size]
    rows = 8
    cols = 4
    row_h = size // rows
    col_w = size // cols
    row_idx = yy // row_h
    x_shift = (xx + (row_idx % 2) * (col_w // 2)) % size
    col_idx = x_shift // col_w
    local_y = (yy % row_h) / float(row_h)
    local_x = (x_shift % col_w) / float(col_w)
    # Slightly wavy mortar
    wobble = (n - 0.5) * 0.06
    mortar = (local_y < 0.09 + wobble) | (local_y > 0.94 + wobble) | (local_x < 0.05 + wobble) | (local_x > 0.96 + wobble)
    rng = np.random.default_rng(88)
    btint = rng.uniform(-22, 22, size=(rows + 1, cols + 1))
    t = btint[row_idx % rows, col_idx % cols]
    r = 152 + t + (n - 0.5) * 32 + (detail - 0.5) * 28
    g = 142 + t * 0.95 + (n - 0.5) * 28 + (detail - 0.5) * 24
    b = 130 + t * 0.85 + (n - 0.5) * 24 + (detail - 0.5) * 22
    # Subtle bevel top highlight
    r += np.where(local_y < 0.18, 12, 0) - np.where(local_y > 0.85, 16, 0)
    g += np.where(local_y < 0.18, 11, 0) - np.where(local_y > 0.85, 15, 0)
    b += np.where(local_y < 0.18, 9, 0) - np.where(local_y > 0.85, 14, 0)
    r = np.where(mortar, 64 + detail * 20, r)
    g = np.where(mortar, 59 + detail * 18, g)
    b = np.where(mortar, 52 + detail * 16, b)
    save_rgb(np.stack([r, g, b], axis=-1), "castle_stone.png")


def make_thatch_roof(size=256):
    """Warm golden-ochre rustic medieval roof shingles / thatch."""
    n = tileable_fbm(size, 5, 6, seed=601)
    fine = tileable_fbm(size, 4, 32, seed=602)
    yy, xx = np.mgrid[0:size, 0:size]
    # Vertical reed / shingle grain
    streak = np.sin(xx * 0.45 + n * 5.0) * 0.5 + 0.5
    rows = 12
    row_h = size / float(rows)
    row_pos = (yy % row_h) / row_h
    shadow = np.where(row_pos < 0.15, 0.72, 1.0)
    r = (168 + streak * 32 + (n - 0.5) * 38 + (fine - 0.5) * 24) * shadow
    g = (122 + streak * 24 + (n - 0.5) * 30 + (fine - 0.5) * 18) * shadow
    b = (68 + streak * 14 + (n - 0.5) * 20 + (fine - 0.5) * 14) * shadow
    save_rgb(np.stack([r, g, b], axis=-1), "thatch_roof.png")


def make_wood_planks(size=256):
    """Rich warm medieval oak timber planks for windmill, mine, castle ramparts."""
    n = tileable_fbm(size, 5, 4, seed=701)
    grain = tileable_fbm(size, 4, 24, seed=702)
    yy, xx = np.mgrid[0:size, 0:size]
    planks = 6
    pw = size // planks
    pidx = xx // pw
    local_x = (xx % pw) / float(pw)
    seam = (local_x < 0.06) | (local_x > 0.95)
    ring = np.sin(yy * 0.08 + n * 10.0 + pidx * 1.7) * 0.5 + 0.5
    rng = np.random.default_rng(99)
    ptint = rng.uniform(-16, 16, size=planks + 1)[pidx % planks]
    r = 122 + ptint + ring * 26 + (grain - 0.5) * 24
    g = 82 + ptint * 0.75 + ring * 18 + (grain - 0.5) * 18
    b = 46 + ptint * 0.5 + ring * 10 + (grain - 0.5) * 12
    r = np.where(seam, 38, r)
    g = np.where(seam, 24, g)
    b = np.where(seam, 14, b)
    save_rgb(np.stack([r, g, b], axis=-1), "wood_planks.png")


def make_mountain_rock(size=256):
    """Dark craggy slate rock with mossy highlights."""
    n = tileable_fbm(size, 5, 4, seed=801)
    crag = tileable_fbm(size, 5, 12, seed=802)
    ridge = 1.0 - np.abs(crag * 2.0 - 1.0)
    r = 66 + ridge * 48 + (n - 0.5) * 26
    g = 72 + ridge * 50 + (n - 0.5) * 28
    b = 76 + ridge * 52 + (n - 0.5) * 26
    save_rgb(np.stack([r, g, b], axis=-1), "mountain_rock.png")


def make_tree_bark(size=256):
    n = tileable_fbm(size, 5, 6, seed=901)
    yy, xx = np.mgrid[0:size, 0:size]
    furrow = np.sin(xx * 0.35 + n * 8.0) * 0.5 + 0.5
    r = 64 + furrow * 34 + (n - 0.5) * 24
    g = 48 + furrow * 24 + (n - 0.5) * 18
    b = 34 + furrow * 14 + (n - 0.5) * 14
    save_rgb(np.stack([r, g, b], axis=-1), "tree_bark.png")


def make_foliage_pine(size=256):
    n = tileable_fbm(size, 5, 8, seed=1001)
    needle = tileable_fbm(size, 4, 32, seed=1002)
    r = 34 + n * 28 + (needle - 0.5) * 24
    g = 86 + n * 48 + (needle - 0.5) * 34
    b = 40 + n * 22 + (needle - 0.5) * 18
    save_rgb(np.stack([r, g, b], axis=-1), "foliage_pine.png")


def make_foliage_oak(size=256):
    n = tileable_fbm(size, 5, 8, seed=1101)
    leaf = tileable_fbm(size, 4, 28, seed=1102)
    # Vibrant Wesnoth / HoMM2 sunlit chartreuse-emerald oak leaves
    r = 68 + n * 64 + (leaf - 0.5) * 38
    g = 126 + n * 68 + (leaf - 0.5) * 42
    b = 26 + n * 22 + (leaf - 0.5) * 18
    save_rgb(np.stack([r, g, b], axis=-1), "foliage_oak.png")


def make_water(size=256):
    """Shimmering fairytale cobalt/azure water ripples."""
    n1 = tileable_fbm(size, 5, 6, seed=1201)
    n2 = tileable_fbm(size, 4, 16, seed=1202)
    yy, xx = np.mgrid[0:size, 0:size]
    wave = np.sin(xx * (2.0 * math.pi * 5.0 / size) + yy * (2.0 * math.pi * 4.0 / size) + n1 * 4.2) * 0.5 + 0.5
    shimmer = np.clip((wave * 0.6 + n2 * 0.4 - 0.55) * 2.5, 0, 1)
    r = 46 + wave * 34 + shimmer * 64
    g = 104 + wave * 42 + shimmer * 58
    b = 152 + wave * 46 + shimmer * 46
    save_rgb(np.stack([r, g, b], axis=-1), "water_azure.png")


def make_gold_metal(size=256):
    n = tileable_fbm(size, 5, 8, seed=1301)
    r = 228 + (n - 0.5) * 40
    g = 182 + (n - 0.5) * 44
    b = 46 + (n - 0.5) * 30
    save_rgb(np.stack([r, g, b], axis=-1), "gold_metal.png")


def make_royal_fabric(size=256):
    """Deep heroic royal blue knight cloak/banner fabric with subtle weave."""
    n = tileable_fbm(size, 4, 8, seed=1401)
    yy, xx = np.mgrid[0:size, 0:size]
    weave = ((xx % 4 == 0).astype(np.float32) + (yy % 4 == 0).astype(np.float32)) * 6.0
    r = 22 + (n - 0.5) * 18 + weave
    g = 52 + (n - 0.5) * 24 + weave
    b = 178 + (n - 0.5) * 42 + weave
    save_rgb(np.stack([r, g, b], axis=-1), "royal_blue_cloth.png")


def make_marble_stone(size=256):
    """Weathered fountain / mausoleum carved grey-blue marble."""
    n = tileable_fbm(size, 5, 5, seed=1501)
    vein = np.abs(np.sin(n * 14.0))
    r = 148 + vein * 36 + (n - 0.5) * 22
    g = 154 + vein * 34 + (n - 0.5) * 20
    b = 162 + vein * 32 + (n - 0.5) * 22
    save_rgb(np.stack([r, g, b], axis=-1), "marble_stone.png")


def main():
    print("Generating painterly stylized textures into:", TEX_DIR)
    make_grass()
    make_cobblestone()
    make_castle_stone()
    make_thatch_roof()
    make_wood_planks()
    make_mountain_rock()
    make_tree_bark()
    make_foliage_pine()
    make_foliage_oak()
    make_water()
    make_gold_metal()
    make_royal_fabric()
    make_marble_stone()
    print("Done generating all textures!")


if __name__ == "__main__":
    main()
