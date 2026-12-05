"""
Desert Texture Studio + Sand Terrain Generator for Champions of Honor (v0.03).

Procedural, seamless, hand-painted-look textures (numpy + PIL, no Blender needed):
  sand_dune, sandstone_red (banded canyon strata), sandstone_tan (carved blocks),
  pyramid_stone (weathered grey ziggurat blocks), palm_bark (ringed trunk),
  palm_frond (RGBA feather-leaf card), reptile_scales, feathers, log_end (tree rings)
Terrain: sand_0..3 isometric 64x32 tiles + sand_bg (outer-wastes backdrop).
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_SRC_DIR = os.path.dirname(SCRIPTS_DIR)
REPO_ROOT = os.path.dirname(ASSETS_SRC_DIR)
TEX_DIR = os.path.join(ASSETS_SRC_DIR, "textures")
TERRAIN_DIR = os.path.join(REPO_ROOT, "assets", "sprites", "terrain")
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(TERRAIN_DIR, exist_ok=True)


def fbm(size, octaves=5, base_freq=4, seed=1):
    """Tileable fractal value noise in [0,1]."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    res = np.zeros((size, size), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        f = base_freq * (2 ** o)
        g = rng.random((f, f)).astype(np.float32)
        fx, fy = xx / size * f, yy / size * f
        x0, y0 = np.floor(fx).astype(int) % f, np.floor(fy).astype(int) % f
        x1, y1 = (x0 + 1) % f, (y0 + 1) % f
        tx, ty = fx - np.floor(fx), fy - np.floor(fy)
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        v = (g[y0, x0] * (1 - tx) + g[y0, x1] * tx) * (1 - ty) + (g[y1, x0] * (1 - tx) + g[y1, x1] * tx) * ty
        res += v * amp
        tot += amp
        amp *= 0.5
    return res / tot


def lerp_palette(t, stops):
    """t in [0,1] array; stops = [(pos, (r,g,b))...] (0..1 floats) -> HxWx3."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (t >= p0) & (t <= p1)
        k = ((t - p0) / max(1e-6, p1 - p0))[..., None]
        seg = np.array(c0) * (1 - k) + np.array(c1) * k
        out[m] = seg[m]
    return out


def save_rgb(arr, name):
    Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), "RGB").save(os.path.join(TEX_DIR, name), optimize=True)


def make_sand(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n_big = fbm(size, 4, 3, 11)
    n_mid = fbm(size, 4, 8, 12)
    grain = np.random.default_rng(13).random((size, size)).astype(np.float32)
    # Soft wind ripples: diagonal sine bands warped by noise, tileable (integer cycles)
    ripple = np.sin((xx * 3 + yy * 1) / size * 2 * np.pi * 6 + n_big * 9.0)
    ripple = (ripple * 0.5 + 0.5) ** 2.2
    t = 0.46 + 0.30 * (n_big - 0.5) + 0.20 * (n_mid - 0.5) + 0.13 * ripple + 0.07 * (grain - 0.5)
    img = lerp_palette(t, [
        (0.00, (0.62, 0.44, 0.24)),
        (0.35, (0.82, 0.62, 0.36)),
        (0.55, (0.92, 0.76, 0.48)),
        (0.80, (0.97, 0.86, 0.60)),
        (1.00, (1.00, 0.93, 0.74)),
    ])
    img = np.clip(img + (grain > 0.985)[..., None] * 0.10, 0, 1)
    save_rgb(img, "sand_dune.png")
    return img


def make_sandstone_red(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    warp = fbm(size, 4, 4, 21)
    fine = fbm(size, 5, 12, 22)
    band = (yy / size * 14.0 + warp * 2.4 + (fine - 0.5) * 0.9)
    k = np.sin(band * np.pi * 2) * 0.5 + 0.5
    k2 = np.sin(band * np.pi * 5.3 + 1.7) * 0.5 + 0.5
    t = 0.5 * k + 0.25 * k2 + 0.25 * fine
    img = lerp_palette(t, [
        (0.00, (0.36, 0.13, 0.09)),
        (0.30, (0.60, 0.24, 0.16)),
        (0.55, (0.78, 0.40, 0.28)),
        (0.78, (0.90, 0.68, 0.54)),
        (1.00, (0.97, 0.88, 0.76)),
    ])
    save_rgb(img, "sandstone_red.png")


def make_blocks(size, rows, name, pal, seed, mortar, wear=0.22):
    """Running-bond masonry with per-block tone, weathering noise and soft mortar."""
    rng = np.random.default_rng(seed)
    n = fbm(size, 5, 6, seed + 1)
    img = np.zeros((size, size, 3), np.float32)
    mortar_mask = np.zeros((size, size), np.float32)
    bh = size // rows
    for r in range(rows):
        cols = 3 if r % 2 == 0 else 4
        bw = size // cols
        off = 0 if r % 2 == 0 else bw // 2
        for c in range(cols):
            tone = rng.uniform(0.0, 1.0)
            xs = (np.arange(bw) + c * bw + off) % size
            img[r * bh:(r + 1) * bh][:, xs] = np.array(pal(tone))
            for k in range(3):
                mortar_mask[r * bh:(r + 1) * bh, (c * bw + off + k) % size] = 1.0
        mortar_mask[r * bh:r * bh + 3, :] = 1.0
    img = img * (0.88 + wear * (n[..., None] - 0.5) * 2)
    mm = np.array(Image.fromarray((mortar_mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255.0
    img = img * (1 - mm * 0.8) + np.array(mortar) * mm * 0.8
    img += (np.random.default_rng(seed + 5).random((size, size, 1)) - 0.5) * 0.05
    save_rgb(img, name)


def make_palm_bark(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = fbm(size, 5, 6, 31)
    ring = np.sin(yy / size * 2 * np.pi * 22 + n * 2.0) * 0.5 + 0.5
    fib = np.sin(xx / size * 2 * np.pi * 40 + n * 6.0) * 0.5 + 0.5
    t = 0.45 * ring ** 0.8 + 0.2 * fib + 0.35 * n
    save_rgb(lerp_palette(t, [
        (0.0, (0.20, 0.12, 0.07)), (0.4, (0.42, 0.28, 0.16)),
        (0.7, (0.62, 0.46, 0.28)), (1.0, (0.78, 0.62, 0.40))]), "palm_bark.png")


def make_scales(size=512):
    """Overlapping rounded reptile scales."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cells = 22
    cs = size / cells
    row = np.floor(yy / cs)
    xo = xx + (row % 2) * cs * 0.5
    cx = (np.floor(xo / cs) + 0.5) * cs
    cy = (row + 0.5) * cs
    d = np.sqrt((xo - cx) ** 2 + ((yy - cy) * 1.1) ** 2) / (cs * 0.62)
    shade = np.clip(1.0 - d ** 2.2, 0, 1)
    n = fbm(size, 4, 8, 41)
    t = 0.25 + 0.55 * shade + 0.2 * (n - 0.5)
    save_rgb(lerp_palette(t, [(0.0, (0.10, 0.20, 0.10)), (0.5, (0.34, 0.60, 0.22)), (1.0, (0.78, 0.92, 0.40))]), "reptile_scales.png")


def make_feathers(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = fbm(size, 5, 4, 51)
    streak = np.sin(xx / size * 2 * np.pi * 36 + n * 5.0) * 0.5 + 0.5
    layer = np.sin(yy / size * 2 * np.pi * 14 + np.sin(xx / size * 2 * np.pi * 6) * 1.2) * 0.5 + 0.5
    t = 0.35 * streak + 0.4 * layer + 0.25 * n
    save_rgb(lerp_palette(t, [(0.0, (0.13, 0.08, 0.05)), (0.45, (0.34, 0.22, 0.13)),
                              (0.8, (0.58, 0.42, 0.26)), (1.0, (0.80, 0.68, 0.48))]), "feathers.png")


def make_log_end(size=512):
    """Cut-log end grain: concentric growth rings + radial checks (UV-mapped to cap faces)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2
    n = fbm(size, 4, 4, 61)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (size * 0.5) + (n - 0.5) * 0.12
    rings = np.sin(d * np.pi * 2 * 9.0) * 0.5 + 0.5
    t = 0.55 + 0.25 * rings - 0.35 * np.clip(d - 0.86, 0, 1) * 4
    img = lerp_palette(t, [(0.0, (0.34, 0.20, 0.10)), (0.5, (0.74, 0.54, 0.30)), (1.0, (0.92, 0.76, 0.50))])
    ang = np.arctan2(yy - cy, xx - cx)
    crack = (np.abs(np.sin(ang * 5.0 + n * 3)) < 0.03) & (d < 0.8) & (d > 0.08)
    img[crack] *= 0.65
    save_rgb(img, "log_end.png")


def make_palm_frond(size=512):
    """Feathery palm frond card. Root at TOP of image (V=1), tip pointing down, RGBA."""
    S = size * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(71)
    cxm = S / 2
    n_leaf = 30
    top, bot = S * 0.03, S * 0.96

    def rib(t):
        return (cxm + np.sin(t * 2.2) * S * 0.03 * t, top + (bot - top) * t)

    for side in (-1, 1):
        for i in range(n_leaf):
            t = 0.02 + 0.95 * i / (n_leaf - 1)
            x, y = rib(t)
            length = S * (0.40 * np.sin(np.pi * (0.12 + 0.80 * t)) ** 0.8 + 0.05)
            sweep = 0.40 + 0.35 * t           # leaflets sweep toward the frond tip
            ex = x + side * length * (1.0 - sweep * 0.55)
            ey = y + length * sweep * 1.05 + length * 0.10
            mx, my = (x + ex) / 2, (y + ey) / 2 - length * 0.10
            w = S * 0.012 * (1.0 - 0.3 * t)
            nrm = np.array([-(ey - y), (ex - x)])
            nrm = nrm / (np.linalg.norm(nrm) + 1e-6) * w
            poly = [(x, y), (mx + nrm[0], my + nrm[1]), (ex, ey), (mx - nrm[0], my - nrm[1])]
            sh = rng.uniform(0.0, 1.0)
            d.polygon(poly, fill=(int(34 + 42 * sh), int(108 + 66 * sh), int(28 + 20 * sh), 255))
            d.line([(x, y), (mx, my), (ex, ey)], fill=(int(110 + 40 * sh), int(170 + 40 * sh), int(56 + 20 * sh), 255), width=2)
    pts = [rib(k / 60.0) for k in range(61)]
    d.line(pts, fill=(96, 120, 44, 255), width=8)
    d.line(pts, fill=(150, 168, 72, 255), width=3)
    im = im.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(TEX_DIR, "palm_frond.png"), optimize=True)


def generate_sand_terrain(sand):
    W, H = 64, 32
    yy, xx = np.mgrid[0:H, 0:W]
    dx = np.abs(xx - (W - 1) / 2.0) / (W / 2.0)
    dy = np.abs(yy - (H - 1) / 2.0) / (H / 2.0)
    diamond = (dx + dy) <= 1.028
    ts = sand.shape[0]
    tints = [np.array(t) for t in ((1.0, 1.0, 1.0), (0.97, 0.96, 0.95), (1.03, 1.02, 0.99), (0.99, 0.98, 1.0))]
    for i in range(4):
        ox, oy = (i * 131) % ts, (i * 97) % ts
        sy = (yy * 4 + oy) % ts
        sx = (xx * 2 + ox) % ts
        px = np.clip(sand[sy, sx] * 255 * tints[i], 0, 255).astype(np.uint8)
        a = (diamond * 255).astype(np.uint8)
        Image.fromarray(np.dstack([px, a[..., None]]), "RGBA").save(os.path.join(TERRAIN_DIR, f"sand_{i}.png"), optimize=True)
    bg = np.clip(sand[:256, :256] * np.array([0.80, 0.74, 0.68]), 0, 1)
    Image.fromarray((bg * 255).astype(np.uint8), "RGB").save(os.path.join(TERRAIN_DIR, "sand_bg.png"), optimize=True)


def main():
    sand = make_sand()
    make_sandstone_red()
    make_blocks(512, 8, "sandstone_tan.png", lambda t: (0.80 + 0.12 * t, 0.66 + 0.12 * t, 0.46 + 0.10 * t),
                81, mortar=(0.48, 0.38, 0.26), wear=0.16)
    make_blocks(512, 6, "pyramid_stone.png", lambda t: (0.42 + 0.20 * t, (0.42 + 0.20 * t) * 0.98, (0.42 + 0.20 * t) * 0.94),
                91, mortar=(0.16, 0.15, 0.14), wear=0.30)
    make_palm_bark()
    make_palm_frond()
    make_scales()
    make_feathers()
    make_log_end()
    generate_sand_terrain(sand)
    print("Desert textures + sand terrain done.")


if __name__ == "__main__":
    main()
