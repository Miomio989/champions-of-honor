"""
Dervish / Arabian-Nights Texture Studio for Champions of Honor (v0.03).

Procedural, hand-painted-look textures (numpy + PIL only, no Blender needed), inspired by
classical Islamic art: Persian carpets, zellige tile-work, arabesque gold filigree,
watered 'wootz' (damascus) steel, silk damask, adobe kasbah mudbrick and white plaster.

Outputs (assets_src/textures/):
  persian_carpet.png  - flying-carpet field with medallion, borders & palmette lattice (UV mapped)
  silk_teal.png       - teal silk damask robe fabric (seamless)
  silk_ivory.png      - ivory striped tanoura / turban cloth (seamless)
  silk_saffron.png    - saffron-and-crimson sash silk (seamless)
  damask_steel.png    - watered wootz scimitar steel (seamless)
  gold_arabesque.png  - engraved gold rosette filigree (seamless)
  zellige_blue.png    - turquoise / cobalt / white 8-point-star zellige mosaic (seamless)
  zellige_green.png   - emerald variant for minaret bands (seamless)
  mudbrick.png        - sun-baked adobe brick for the Kasbah (seamless)
  white_plaster.png   - whitewashed stucco with sun-stains (seamless)
  carved_cedar.png    - dark carved cedar with geometric lattice (seamless)
"""
import os
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_desert_textures import fbm, lerp_palette, save_rgb  # noqa: E402

SS = 2  # supersample factor for crisp vector-like linework


def to_img(arr):
    return Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB")


def noise_like(w, h, base_freq, seed):
    """fbm resized to an arbitrary w x h canvas, in [0,1]."""
    n = fbm(max(w, h), 5, base_freq, seed)
    im = Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0


def weave(w, h, strength=0.06):
    yy, xx = np.mgrid[0:h, 0:w]
    return 1.0 - strength + strength * (0.5 + 0.5 * np.sin(xx * 1.9) * np.sin(yy * 1.9))


def diamond(d, cx, cy, rx, ry, **kw):
    d.polygon([(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)], **kw)


# ---------------------------------------------------------------- carpet
def make_persian_carpet(w=512, h=768):
    S = SS
    gold, ivory, indigo = (226, 176, 70), (240, 226, 190), (24, 40, 98)
    crim, teal, deep = (150, 28, 40), (22, 120, 126), (74, 14, 28)

    # ---- inner field (everything inside the border frame)
    field = Image.new("RGB", (w * S, h * S), (136, 24, 38))
    d = ImageDraw.Draw(field)
    for gy in range(130, h - 110, 52):
        for gx in range(130, w - 110, 52):
            cx = gx + (26 if ((gy // 52) % 2) else 0)
            if cx > w - 120:
                continue
            diamond(d, cx * S, gy * S, 13 * S, 13 * S, fill=indigo, outline=gold, width=2 * S)
            d.ellipse([(cx - 4) * S, (gy - 4) * S, (cx + 4) * S, (gy + 4) * S], fill=ivory)
    # corner spandrel quarter-rosettes
    for bx, by in ((104, 104), (w - 104, 104), (104, h - 104), (w - 104, h - 104)):
        for r, col in ((92, gold), (80, indigo), (64, teal), (46, ivory), (26, crim)):
            d.ellipse([(bx - r) * S, (by - r) * S, (bx + r) * S, (by + r) * S], fill=col)
    # central stepped lozenge medallion
    cx, cy = w // 2, h // 2
    for r, col in ((210, gold), (198, indigo), (182, ivory), (170, teal), (146, crim), (120, gold), (108, indigo)):
        diamond(d, cx * S, cy * S, r * 0.68 * S, r * S, fill=col)
    for ang0, col in ((0.0, ivory), (math.pi / 4, gold)):
        pts = [(cx * S + math.cos(ang0 + k * math.pi / 2) * 78 * S, cy * S + math.sin(ang0 + k * math.pi / 2) * 78 * S) for k in range(4)]
        d.polygon(pts, fill=col)
    d.ellipse([(cx - 36) * S, (cy - 36) * S, (cx + 36) * S, (cy + 36) * S], fill=crim, outline=indigo, width=3 * S)
    d.ellipse([(cx - 17) * S, (cy - 17) * S, (cx + 17) * S, (cy + 17) * S], fill=gold)

    # ---- border frame
    frame = Image.new("RGB", (w * S, h * S), gold)
    f = ImageDraw.Draw(frame)

    def ring(inset, col):
        f.rectangle([inset * S, inset * S, (w - inset) * S, (h - inset) * S], fill=col)

    ring(8, indigo); ring(26, ivory); ring(34, deep)
    s = 40
    for t in range(0, w, s):
        for y, col, r in ((17, gold, 9), (h - 17, gold, 9), (60, teal, 14), (h - 60, teal, 14)):
            diamond(f, (t + 20) * S, y * S, r * S, r * S, fill=col)
            f.ellipse([(t + 17) * S, (y - 3) * S, (t + 23) * S, (y + 3) * S], fill=crim if col == teal else indigo)
    for t in range(0, h, s):
        for x, col, r in ((17, gold, 9), (w - 17, gold, 9), (60, teal, 14), (w - 60, teal, 14)):
            diamond(f, x * S, (t + 20) * S, r * S, r * S, fill=col)
            f.ellipse([(x - 3) * S, (t + 17) * S, (x + 3) * S, (t + 23) * S], fill=crim if col == teal else indigo)
    ring(86, gold); ring(92, crim)

    mask = Image.new("L", (w * S, h * S), 0)
    ImageDraw.Draw(mask).rectangle([100 * S, 100 * S, (w - 100) * S, (h - 100) * S], fill=255)
    im = Image.composite(field, frame, mask).resize((w, h), Image.LANCZOS)

    a = np.asarray(im, dtype=np.float32) / 255.0
    a *= weave(w, h)[..., None]
    a *= (0.88 + 0.24 * noise_like(w, h, 12, 11)[..., None])
    save_rgb(np.clip(a, 0, 1), "persian_carpet.png")


# ---------------------------------------------------------------- silks
def make_silk(name, base, accent, seed, stripes=False, size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = fbm(size, 5, 4, seed)
    folds = 0.5 + 0.5 * np.sin((xx * 7.0 + n * 1.8) * math.tau)
    sheen = 0.84 + 0.20 * folds
    col = np.ones((size, size, 3), np.float32) * (np.array(base, np.float32) / 255.0)
    u, v = (xx * 8.0) % 1.0, (yy * 8.0) % 1.0
    dia = np.clip(1.0 - (np.abs(u - 0.5) + np.abs(v - 0.5)) * 2.4, 0, 1)
    u2, v2 = (xx * 8.0 + 0.5) % 1.0, (yy * 8.0 + 0.5) % 1.0
    dia2 = np.clip(1.0 - (np.abs(u2 - 0.5) + np.abs(v2 - 0.5)) * 6.0, 0, 1)
    pat = np.clip(dia * 0.55 + dia2 * 0.9, 0, 1)
    if stripes:
        pat = (0.5 + 0.5 * np.sin(xx * 16 * math.tau)) ** 6 * 0.9 + pat * 0.25
    acc = np.array(accent, np.float32) / 255.0
    col = col * (1 - pat[..., None] * 0.55) + acc * pat[..., None] * 0.55
    col = col * sheen[..., None] * weave(size, size, 0.08)[..., None]
    col *= (0.96 + 0.08 * fbm(size, 5, 8, seed + 5)[..., None])
    save_rgb(np.clip(col, 0, 1), name)


# ---------------------------------------------------------------- steel & gold
def make_damask_steel(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = fbm(size, 6, 3, 21)
    n2 = fbm(size, 5, 6, 22)
    band = np.sin((yy * 22 + n1 * 5.5 + np.sin(xx * math.tau * 2) * 0.35) * math.tau)
    band2 = np.sin((yy * 55 + n2 * 9.0) * math.tau)
    v = np.clip(0.52 + 0.20 * band + 0.08 * band2 + (n2 - 0.5) * 0.12, 0, 1)
    cols = lerp_palette(v, [(0.0, (0.15, 0.17, 0.2)), (0.45, (0.50, 0.54, 0.58)),
                            (0.8, (0.82, 0.86, 0.90)), (1.0, (0.96, 0.97, 1.0))])
    save_rgb(np.clip(cols, 0, 1), "damask_steel.png")


def make_gold_arabesque(size=512):
    W = size * SS
    im = Image.new("RGB", (W, W), (196, 142, 38))
    d = ImageDraw.Draw(im)
    cell = W // 4
    dark, lite = (110, 70, 14), (255, 224, 118)
    for gy in range(5):
        for gx in range(5):
            cx, cy = gx * cell, gy * cell
            for r in (cell * 0.5, cell * 0.36):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=dark, width=int(3.5 * SS))
            for k in range(8):
                a = k * math.pi / 4
                d.line([cx, cy, cx + math.cos(a) * cell * 0.5, cy + math.sin(a) * cell * 0.5],
                       fill=lite if k % 2 else dark, width=2 * SS)
                bx, by = cx + math.cos(a + 0.35) * cell * 0.3, cy + math.sin(a + 0.35) * cell * 0.3
                d.ellipse([bx - 5 * SS, by - 5 * SS, bx + 5 * SS, by + 5 * SS], fill=lite, outline=dark)
            d.ellipse([cx - 9 * SS, cy - 9 * SS, cx + 9 * SS, cy + 9 * SS], fill=lite, outline=dark, width=2 * SS)
    im = im.filter(ImageFilter.GaussianBlur(0.8 * SS)).resize((size, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    a *= (0.86 + 0.28 * fbm(size, 5, 6, 31)[..., None])
    save_rgb(np.clip(a, 0, 1), "gold_arabesque.png")


# ---------------------------------------------------------------- tile-work
def make_zellige(name, pal, size=512, cells=8, seed=40):
    W = size * SS
    c = W // cells
    base, star, ring, cross, line = pal
    im = Image.new("RGB", (W, W), base)
    d = ImageDraw.Draw(im)
    for gy in range(cells):
        for gx in range(cells):
            x0, y0 = gx * c, gy * c
            cx, cy = x0 + c / 2, y0 + c / 2
            R = c * 0.47
            for rot in (0.0, math.pi / 4):
                pts = [(cx + math.cos(rot + k * math.pi / 2 + math.pi / 4) * R * 0.99,
                        cy + math.sin(rot + k * math.pi / 2 + math.pi / 4) * R * 0.99) for k in range(4)]
                d.polygon(pts, fill=star, outline=line)
            d.ellipse([cx - R * 0.5, cy - R * 0.5, cx + R * 0.5, cy + R * 0.5], fill=ring, outline=line, width=2 * SS)
            d.ellipse([cx - R * 0.2, cy - R * 0.2, cx + R * 0.2, cy + R * 0.2], fill=cross, outline=line, width=SS)
            r2 = c * 0.15
            for ox, oy in ((0, 0), (c, 0), (0, c), (c, c)):
                diamond(d, x0 + ox, y0 + oy, r2 * 1.6, r2 * 1.6, fill=cross, outline=line)
    for k in range(cells + 1):
        d.line([k * c, 0, k * c, W], fill=line, width=SS)
        d.line([0, k * c, W, k * c], fill=line, width=SS)
    im = im.resize((size, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    n = fbm(size, 5, 16, seed)
    rnd = (np.random.default_rng(seed).random((cells, cells)) * 255).astype(np.uint8)
    tile = np.asarray(Image.fromarray(rnd).resize((size, size), Image.NEAREST), dtype=np.float32) / 255.0
    a *= (0.82 + 0.20 * n[..., None] + 0.10 * tile[..., None])
    save_rgb(np.clip(a, 0, 1), name)


# ---------------------------------------------------------------- masonry
def make_mudbrick(size=512):
    rows, cols = 8, 4
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    bh, bw = size / rows, size / cols
    row = (yy // bh).astype(int)
    bx = (xx + (row % 2) * bw * 0.5) % size
    colid = (bx // bw).astype(int)
    lx, ly = (bx % bw) / bw, (yy % bh) / bh
    tone = np.random.default_rng(51).random((rows, cols)).astype(np.float32)
    t = tone[row, colid]
    n = fbm(size, 6, 6, 52)
    n2 = fbm(size, 4, 24, 53)
    edge = np.minimum(np.minimum(lx, 1 - lx) * 4.0, np.minimum(ly, 1 - ly) * 7.0)
    mortar = np.clip(1.0 - edge * 2.2, 0, 1)
    v = 0.35 + 0.35 * t + 0.35 * n + 0.1 * n2
    rgb = lerp_palette(np.clip(v, 0, 1), [(0.0, (0.42, 0.28, 0.17)), (0.5, (0.70, 0.52, 0.32)), (1.0, (0.86, 0.70, 0.46))])
    mort = np.array([0.40, 0.31, 0.22], np.float32)
    out = rgb * (1 - mortar[..., None] * 0.75) + mort * mortar[..., None] * 0.75
    out *= (0.92 + 0.14 * n2[..., None])
    save_rgb(np.clip(out, 0, 1), "mudbrick.png")


def make_plaster(size=512):
    n = fbm(size, 6, 4, 61)
    n2 = fbm(size, 5, 18, 62)
    yy = np.mgrid[0:size, 0:size][0].astype(np.float32) / size
    stain = np.clip(fbm(size, 4, 3, 63) - 0.45, 0, 1) * 1.8 * (0.4 + yy * 0.8)
    v = 0.84 + 0.10 * n + 0.05 * n2 - stain * 0.20
    save_rgb(np.clip(np.stack([v, v * 0.965, v * 0.88], axis=-1), 0, 1), "white_plaster.png")


def make_carved_cedar(size=512):
    W = size * SS
    im = Image.new("RGB", (W, W), (74, 42, 24))
    d = ImageDraw.Draw(im)
    c = W // 8
    for gy in range(8):
        for gx in range(8):
            x0, y0 = gx * c, gy * c
            m = c * 0.12
            d.rectangle([x0 + m, y0 + m, x0 + c - m, y0 + c - m], outline=(36, 18, 10), width=3 * SS, fill=(88, 52, 30))
            cx, cy = x0 + c / 2, y0 + c / 2
            diamond(d, cx, cy, c * 0.30, c * 0.30, outline=(190, 138, 60), width=2 * SS, fill=(62, 34, 20))
            d.ellipse([cx - 5 * SS, cy - 5 * SS, cx + 5 * SS, cy + 5 * SS], fill=(210, 160, 70))
    im = im.resize((size, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    yy = np.mgrid[0:size, 0:size][0].astype(np.float32) / size
    grain = 0.5 + 0.5 * np.sin((yy * 40 + fbm(size, 5, 4, 71) * 6) * math.tau)
    a *= (0.82 + 0.18 * grain[..., None] + 0.15 * fbm(size, 5, 10, 72)[..., None])
    save_rgb(np.clip(a, 0, 1), "carved_cedar.png")


def main():
    make_persian_carpet()
    make_silk("silk_teal.png", (18, 118, 124), (120, 226, 214), 81)
    make_silk("silk_ivory.png", (238, 226, 196), (190, 150, 90), 82, stripes=True)
    make_silk("silk_saffron.png", (232, 150, 28), (150, 24, 36), 83)
    make_damask_steel()
    make_gold_arabesque()
    make_zellige("zellige_blue.png", ((18, 70, 150), (240, 236, 220), (34, 168, 190), (230, 190, 70), (10, 36, 90)))
    make_zellige("zellige_green.png", ((10, 82, 62), (240, 232, 210), (38, 158, 108), (226, 182, 66), (6, 44, 34)), seed=41)
    make_mudbrick()
    make_plaster()
    make_carved_cedar()
    print("DERVISH TEXTURES COMPLETE")


if __name__ == "__main__":
    main()
