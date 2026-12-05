"""
Painterly texture additions for Champions of Honor v0.03 (Fairy & Succubus factions,
new adventure objects).  Pure numpy + Pillow so it runs anywhere.

Outputs (assets_src/textures/):
  pearl_birch.png      - pale pearl-white living-wood / moonstone masonry with rose veins (Fairy castle)
  petal_silk.png       - hand-brushed rose-lilac silk (Fairy cloth / roofs)
  hellstone.png        - blackened basalt with glowing ember cracks (Succubus castle)
  wing_membrane.png    - crimson-violet leathery membrane
  fairy_wing.png       - RGBA iridescent dragonfly wing cut-out card
  bat_wing.png         - RGBA scalloped demonic bat wing cut-out card with finger bones
  rune_stone.png       - mossy rune-carved standing stone (Obelisk / Tree of Knowledge)
  ore_crystal.png      - faceted crystal vein rock (Crystal Cavern)
"""
import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), "textures")
os.makedirs(TEX, exist_ok=True)
RNG = np.random.default_rng(1337)
S = 512


def vnoise(size, cells, seed=None):
    r = np.random.default_rng(seed if seed is not None else RNG.integers(1 << 30))
    base = r.random((cells, cells)).astype(np.float32)
    img = Image.fromarray((base * 255).astype(np.uint8)).resize((size, size), Image.Resampling.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def fbm(size=S, octaves=5, base=4, seed=0):
    out = np.zeros((size, size), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += vnoise(size, base * (2 ** o), seed + o * 17) * amp
        tot += amp
        amp *= 0.5
    return out / tot


def brush(arr, n=220, length=(30, 120), width=(2, 6), light=(0.06, 0.14), seed=1, angle=(-0.5, 0.5), color=None):
    """Simulated pressure-tapered Wacom strokes composited onto arr (H,W,3 float 0..1)."""
    rnd = random.Random(seed)
    h, w, _ = arr.shape
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        a = rnd.uniform(*angle) + (math.pi * 0.5 if rnd.random() < 0.15 else 0)
        L = rnd.uniform(*length)
        wd = rnd.uniform(*width)
        lt = rnd.uniform(*light) * (1 if rnd.random() < 0.55 else -1)
        col = (255, 255, 255) if lt > 0 else (0, 0, 0)
        if color is not None and lt > 0:
            col = color
        steps = 8
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            ww = wd * math.sin(math.pi * (t0 + t1) * 0.5) + 0.6
            d.line([(x + math.cos(a) * L * t0, y + math.sin(a) * L * t0),
                    (x + math.cos(a) * L * t1, y + math.sin(a) * L * t1)],
                   fill=col + (int(abs(lt) * 255),), width=max(1, int(ww)))
    layer = layer.filter(ImageFilter.GaussianBlur(0.8))
    base = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
    return np.asarray(Image.alpha_composite(base, layer).convert("RGB"), dtype=np.float32) / 255.0


def ramp(t, stops):
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    xs = [s[0] for s in stops]
    for c in range(3):
        out[..., c] = np.interp(t, xs, [s[1][c] for s in stops])
    return out


def save(arr, name):
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGB").save(os.path.join(TEX, name), optimize=True)
    print("texture", name)


def voronoi_edges(size, pts, seed):
    r = np.random.default_rng(seed)
    p = r.random((pts, 2)) * size
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    d1 = np.full((size, size), 1e9, np.float32)
    d2 = np.full((size, size), 1e9, np.float32)
    for (px, py) in p:
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                d = np.sqrt((xx - px - ox) ** 2 + (yy - py - oy) ** 2)
                m = d < d1
                d2 = np.where(m, d1, np.minimum(d2, d))
                d1 = np.where(m, d, d1)
    return d2 - d1  # small near cell borders


def pearl_birch():
    n = fbm(S, 5, 3, 11)
    streak = vnoise(S, 3, 5)
    grain = np.asarray(Image.fromarray((vnoise(S, 64, 9) * 255).astype(np.uint8)).resize((S, S // 8)).resize((S, S)), np.float32) / 255
    t = 0.55 * n + 0.25 * grain + 0.2 * streak
    img = ramp(t, [(0, (0.74, 0.68, 0.70)), (0.45, (0.93, 0.89, 0.86)), (0.75, (1.0, 0.96, 0.92)), (1, (0.98, 0.86, 0.88))])
    e = voronoi_edges(S, 26, 21)
    img *= (0.80 + 0.20 * np.clip(e / 14.0, 0, 1))[..., None]
    veins = np.clip(1 - np.abs(fbm(S, 3, 4, 40) - 0.5) * 18, 0, 1) ** 2
    img = img * (1 - veins[..., None] * 0.35) + veins[..., None] * 0.35 * np.array([0.92, 0.62, 0.74])
    img = brush(img, 260, (30, 140), (2, 7), (0.05, 0.12), 3, color=(255, 240, 230))
    save(img, "pearl_birch.png")


def petal_silk():
    n = fbm(S, 5, 4, 71)
    t = 0.7 * n + 0.3 * np.sin(np.linspace(0, 20, S))[None, :] * 0.5 + 0.3
    img = ramp(t, [(0, (0.74, 0.34, 0.62)), (0.5, (0.93, 0.58, 0.78)), (1, (1.0, 0.82, 0.92))])
    img = brush(img, 380, (40, 160), (3, 9), (0.05, 0.13), 7, angle=(1.0, 1.5), color=(255, 230, 245))
    save(img, "petal_silk.png")


def hellstone():
    e = voronoi_edges(S, 40, 5)
    cracks = np.clip(1 - e / 7.0, 0, 1) ** 2.2
    n = fbm(S, 5, 4, 91)
    img = ramp(n, [(0, (0.04, 0.03, 0.05)), (0.5, (0.12, 0.09, 0.12)), (1, (0.26, 0.17, 0.20))])
    glow = cracks * (0.55 + 0.45 * fbm(S, 3, 3, 33))
    ember = ramp(glow, [(0, (0, 0, 0)), (0.4, (0.75, 0.12, 0.04)), (1, (1.0, 0.72, 0.22))])
    img = img * (1 - np.clip(glow, 0, 1)[..., None] * 0.7) + ember * 0.9
    img = brush(img, 220, (30, 110), (2, 5), (0.04, 0.09), 9, color=(150, 90, 110))
    save(img, "hellstone.png")


def wing_membrane():
    n = fbm(S, 4, 3, 17)
    img = ramp(n, [(0, (0.36, 0.05, 0.18)), (0.5, (0.62, 0.10, 0.26)), (1, (0.86, 0.26, 0.38))])
    e = voronoi_edges(S, 14, 3)
    img *= (0.72 + 0.28 * np.clip(e / 12.0, 0, 1))[..., None]
    img = brush(img, 160, (60, 200), (2, 5), (0.04, 0.10), 5, color=(255, 150, 160))
    save(img, "wing_membrane.png")


def rune_stone():
    n = fbm(S, 5, 3, 47)
    img = ramp(n, [(0, (0.30, 0.31, 0.34)), (0.5, (0.50, 0.52, 0.54)), (1, (0.72, 0.74, 0.74))])
    moss = np.clip((fbm(S, 4, 3, 8) - 0.52) * 4, 0, 1)[..., None]
    img = img * (1 - moss * 0.6) + moss * 0.6 * np.array([0.30, 0.50, 0.20])
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    rnd = random.Random(4)
    for k in range(18):  # carved glowing-cyan rune glyph scratches
        x, y = rnd.randint(30, S - 60), rnd.randint(30, S - 60)
        pts = [(x, y)]
        for _ in range(rnd.randint(3, 5)):
            x += rnd.choice((-18, 0, 18))
            y += rnd.choice((-22, 0, 22))
            pts.append((x, y))
        d.line(pts, fill=(120, 230, 255, 255), width=3)
    arr = np.asarray(im.convert("RGB"), np.float32) / 255
    arr = brush(arr, 140, (20, 80), (2, 5), (0.04, 0.08), 6)
    save(arr, "rune_stone.png")


def ore_crystal():
    e = voronoi_edges(S, 30, 77)
    n = fbm(S, 5, 4, 66)
    base = ramp(n, [(0, (0.22, 0.16, 0.30)), (0.5, (0.40, 0.30, 0.52)), (1, (0.62, 0.52, 0.76))])
    facet = np.clip(e / 10.0, 0, 1)[..., None]
    img = base * (0.7 + 0.3 * facet)
    img = np.where((e < 3.0)[..., None], img * 0.55 + np.array([0.5, 0.4, 0.7]) * 0.45, img)
    img = brush(img, 200, (20, 90), (2, 6), (0.05, 0.12), 12, color=(230, 200, 255))
    save(img, "ore_crystal.png")


def wing_card(name, kind):
    W, H = 512, 320
    K = 2
    size = (W * K, H * K)
    if kind == "fairy":
        yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))

        def lobe(cx, cy, rx, ry, rot, c0, c1):
            lay = Image.new("L", size, 0)
            ld = ImageDraw.Draw(lay)
            pts = []
            for i in range(140):
                a = i / 140 * math.tau
                r = 1 + 0.08 * math.sin(a * 3 + 1)
                x = math.cos(a) * rx * r
                y = math.sin(a) * ry * r
                pts.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
            ld.polygon(pts, fill=255)
            mask = np.asarray(lay, np.float32) / 255
            t = np.clip((xx - (cx - rx)) / (2 * rx), 0, 1)
            col = np.stack([c0[i] * (1 - t) + c1[i] * t for i in range(3)], -1)
            sheen = 0.5 + 0.5 * np.sin(xx * 0.02 + yy * 0.03)
            col = col * (0.85 + 0.25 * sheen[..., None])
            a = (mask * (170 + 60 * t)).astype(np.uint8)
            return Image.fromarray(np.dstack([np.clip(col, 0, 255).astype(np.uint8), a]), "RGBA")

        specs = [(250 * K, 215 * K, 170 * K, 66 * K, 0.22, (255, 200, 90), (170, 130, 255)),
                 (300 * K, 120 * K, 230 * K, 95 * K, -0.18, (255, 120, 215), (110, 240, 255))]
        for sp in specs:
            canvas = Image.alpha_composite(canvas, lobe(*sp))
        vein_layer = Image.new("RGBA", size, (0, 0, 0, 0))
        d = ImageDraw.Draw(vein_layer)
        for (cx, cy, rx, ry, rot, _, _) in specs:
            for k in range(-4, 5):
                ex = cx + math.cos(rot) * rx * 0.92 - math.sin(rot) * ry * k * 0.2
                ey = cy + math.sin(rot) * rx * 0.92 + math.cos(rot) * ry * k * 0.2 + k * ry * 0.1
                d.line([(cx - rx * 0.95, cy), (ex, ey)], fill=(255, 255, 255, 150), width=3)
        vm = np.asarray(vein_layer).copy()
        vm[..., 3] = (vm[..., 3].astype(np.float32) * (np.asarray(canvas)[..., 3] > 40)).astype(np.uint8)
        im = Image.alpha_composite(canvas, Image.fromarray(vm, "RGBA"))
    else:
        mask_im = Image.new("L", size, 0)
        d = ImageDraw.Draw(mask_im)
        root = (30 * K, 250 * K)
        tips = [(120 * K, 20 * K), (290 * K, 8 * K), (430 * K, 70 * K), (480 * K, 190 * K)]
        bottom = (190 * K, 300 * K)
        pts = [root, tips[0]]
        chain = tips + [bottom]
        for a, b in zip(chain[:-1], chain[1:]):
            mid = ((a[0] + b[0]) / 2 - 10 * K, (a[1] + b[1]) / 2 + 42 * K)
            for t in np.linspace(0, 1, 14):
                pts.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * mid[0] + t * t * b[0],
                            (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * mid[1] + t * t * b[1]))
        pts.append(root)
        d.polygon(pts, fill=255)
        mem = Image.open(os.path.join(TEX, "wing_membrane.png")).convert("RGB").resize(size)
        im = Image.new("RGBA", size, (0, 0, 0, 0))
        im.paste(mem, (0, 0), mask_im)
        d = ImageDraw.Draw(im)
        for tp in tips:
            d.line([root, tp], fill=(38, 12, 22, 255), width=11)
            d.ellipse([tp[0] - 7, tp[1] - 7, tp[0] + 7, tp[1] + 7], fill=(60, 24, 30, 255))
        d.line([root, bottom], fill=(38, 12, 22, 255), width=9)
    im = im.resize((W, H), Image.Resampling.LANCZOS)
    im.save(os.path.join(TEX, name), optimize=True)
    print("texture", name)


if __name__ == "__main__":
    pearl_birch()
    petal_silk()
    hellstone()
    wing_membrane()
    rune_stone()
    ore_crystal()
    wing_card("fairy_wing.png", "fairy")
    wing_card("bat_wing.png", "bat")
    print("v0.03 textures complete")
