"""
Hex-battle backdrops (v0.11): painted sky + horizon + ground, orthographic side view.

Layers (all procedural, numpy + Pillow, 1280x720):
  sky gradient with sun bloom -> anisotropic cloud deck with sun-lit rims -> three mountain ridges
  (ridged fractal silhouettes, slope lighting, snow caps, aerial perspective) -> tree line / dunes ->
  ground built from the project's own hand-painted textures (two tile scales, colour patches, sun shafts,
  hand-placed grass blades/flowers or sand ripples/pebbles).  The ground is NOT foreshortened: it is the flat
  plane the hex lattice sits on (HoMM2/3 style), fading into haze only at the horizon.

Run: python assets_src/scripts/build_combat_backdrops.py
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, "assets", "sprites", "combat")
TEX = os.path.join(REPO, "assets_src", "textures")
os.makedirs(OUT, exist_ok=True)
W, H, HOR = 1280, 720, 172


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fbm(h, w, seed, power=1.9):
    rng = np.random.RandomState(seed)
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1
    spec = (rng.randn(h, w) + 1j * rng.randn(h, w)) / f ** power
    spec[0, 0] = 0
    a = np.fft.ifft2(spec).real
    return (a - a.min()) / (a.max() - a.min())


def stretched(h, w, sh, sw, seed, power=1.9):
    small = fbm(sh, sw, seed, power)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255.0


def ridge1d(n, seed, power=1.55):
    rng = np.random.RandomState(seed)
    f = np.abs(np.fft.rfftfreq(n))
    f[0] = 1
    spec = (rng.randn(len(f)) + 1j * rng.randn(len(f))) / f ** power
    spec[0] = 0
    a = np.fft.irfft(spec, n)
    a = (a - a.min()) / (a.max() - a.min())
    return 1.0 - np.abs(2 * a - 1.0)


def mix(a, b, t):
    return a + (b - a) * t[..., None] if np.ndim(t) else a + (b - a) * t


def sky(theme):
    yy = np.linspace(0, 1, HOR + 40, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    if theme == "meadow":
        zen, hor, glow_c, sun = np.array((52, 98, 192), np.float32), np.array((252, 228, 190), np.float32), np.array((255, 236, 186), np.float32), (1010, 128)
    else:
        zen, hor, glow_c, sun = np.array((70, 110, 190), np.float32), np.array((255, 214, 160), np.float32), np.array((255, 222, 150), np.float32), (300, 120)
    img = zen[None, None] + (hor - zen)[None, None] * (yy ** 1.45)[..., None]
    yy2, xx2 = np.mgrid[0:HOR + 40, 0:W].astype(np.float32)
    d2 = (xx2 - sun[0]) ** 2 + (yy2 - sun[1]) ** 2
    glow = np.exp(-d2 / (2 * 190 ** 2)) * 0.5 + np.exp(-d2 / (2 * 46 ** 2)) * 0.7
    img = img + glow[..., None] * glow_c[None, None]
    # cloud deck
    n = stretched(HOR + 40, W, 22, 70, 5) * 0.62 + stretched(HOR + 40, W, 56, 190, 6, 2.2) * 0.38
    cover = smooth(0.52 if theme == "meadow" else 0.60, 0.74, n)
    fade = smooth(4, 34, yy2) * (1 - smooth(HOR - 62, HOR - 6, yy2))
    sh = np.roll(np.roll(n, 4, axis=0), -5, axis=1)
    lit = np.clip((n - sh) * 7.0 + 0.55, 0, 1)
    shadow_c, light_c = np.array((150, 148, 196), np.float32), np.array((255, 242, 224), np.float32)
    cloud = shadow_c[None, None] + (light_c - shadow_c)[None, None] * lit[..., None]
    near_sun = np.exp(-d2 / (2 * 320 ** 2))[..., None]
    cloud = cloud + near_sun * np.array((26, 14, -10), np.float32)
    a = (cover * fade * 0.93)[..., None]
    return img * (1 - a) + cloud * a


def mountains(base_img, theme):
    img = base_img.copy()
    haze = np.array((196, 208, 232), np.float32) if theme == "meadow" else np.array((236, 206, 170), np.float32)
    yy, xx = np.mgrid[0:img.shape[0], 0:W].astype(np.float32)
    layers = [
        dict(seed=3, base=HOR - 4, amp=86, col=(142, 160, 204), haze=0.50, snow=True),
        dict(seed=9, base=HOR - 1, amp=54, col=(98, 122, 170), haze=0.30, snow=True),
        dict(seed=14, base=HOR + 4, amp=26, col=(62, 98, 96), haze=0.16, snow=False),
    ]
    if theme != "meadow":
        layers = [
            dict(seed=3, base=HOR - 2, amp=44, col=(188, 138, 104), haze=0.46, snow=False),
            dict(seed=9, base=HOR + 2, amp=26, col=(200, 150, 96), haze=0.28, snow=False),
        ]
    for L in layers:
        prof = ridge1d(W, L["seed"], 1.55 if theme == "meadow" else 2.1)
        y = L["base"] - L["amp"] * (0.18 + 0.82 * prof ** 1.25)
        slope = np.gradient(y)
        mask = (yy >= y[None, :]).astype(np.float32)
        edge = np.clip((yy - y[None, :]) / 1.6, 0, 1)
        mask = edge
        rel = np.clip((L["base"] - y[None, :] - (yy - L["base"] + L["amp"]) * 0) / L["amp"], 0, 1)
        depth = np.clip((yy - y[None, :]) / (L["amp"] * 1.1), 0, 1)
        n2 = stretched(img.shape[0], W, 90, 300, L["seed"] + 40, 1.7)
        light = np.clip(0.52 + 0.5 * np.tanh(slope * 0.55), 0.1, 1.0)[None, :]
        base = np.array(L["col"], np.float32)[None, None]
        col = base * (0.72 + 0.46 * light[..., None] + (n2 - 0.5)[..., None] * 0.5)
        col = col * (1.0 - 0.18 * depth[..., None]) + np.array((255, 214, 150), np.float32) * (np.clip(light - 0.62, 0, 1) * (1 - depth) * 0.55)[..., None]
        if L["snow"]:
            snow = smooth(0.58, 0.78, rel + (n2 - 0.5) * 0.22) * smooth(-0.1, 0.4, light) * (1 - smooth(0.05, 0.38, depth))
            col = col * (1 - snow[..., None]) + np.array((246, 248, 255), np.float32) * (0.78 + 0.22 * light[..., None]) * snow[..., None]
        hz = L["haze"] + 0.5 * smooth(0.0, 1.0, (yy - (HOR - 90)) / 110.0)
        col = col * (1 - np.clip(hz, 0, 0.9)[..., None]) + haze[None, None] * np.clip(hz, 0, 0.9)[..., None]
        img = img * (1 - mask[..., None]) + col * mask[..., None]
    return img


def treeline(img, theme, seed=4):
    rnd = random.Random(seed)
    SS = 3
    layer = Image.new("RGBA", (W * SS, (HOR + 40) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if theme == "meadow":
        x = -10
        while x < W + 10:
            h = rnd.uniform(16, 38)
            by = HOR + rnd.uniform(2, 10)
            wd = h * rnd.uniform(0.30, 0.42)
            dark = rnd.choice([(20, 54, 40), (26, 66, 46), (32, 74, 50)])
            lit = (min(255, dark[0] + 56), min(255, dark[1] + 62), min(255, dark[2] + 34))
            for t in range(4):
                k = t / 4.0
                ty = by - h * (k + 0.25)
                tw = wd * (1 - k * 0.72)
                tri = [(x * SS, (ty - h * 0.30) * SS), ((x - tw) * SS, ty * SS), ((x + tw) * SS, ty * SS)]
                d.polygon(tri, fill=dark + (255,))
                d.polygon([(x * SS, (ty - h * 0.30) * SS), ((x + tw * 0.15) * SS, ty * SS), ((x + tw) * SS, ty * SS)], fill=lit + (150,))
            d.rectangle(((x - 1) * SS, by * SS, (x + 1) * SS, (by + 6) * SS), fill=(40, 26, 18, 255))
            x += rnd.uniform(5, 11)
    else:
        for (cx, s) in ((150, 64), (270, 36), (1130, 50)):                    # distant pyramids
            by = HOR + 8
            d.polygon([((cx - s) * SS, by * SS), (cx * SS, (by - s * 0.82) * SS), ((cx + s) * SS, by * SS)], fill=(182, 134, 100, 255))
            d.polygon([(cx * SS, (by - s * 0.82) * SS), ((cx + s) * SS, by * SS), ((cx + s * 0.1) * SS, by * SS)], fill=(220, 174, 120, 255))
        x = 20
        while x < W:
            if rnd.random() < 0.06:
                by = HOR + rnd.uniform(6, 12)
                hh = rnd.uniform(18, 30)
                d.line([(x * SS, by * SS), ((x + 2) * SS, (by - hh) * SS)], fill=(60, 40, 26, 255), width=2 * SS)
                for a in range(7):
                    ang = math.radians(-160 + a * 50)
                    d.line([((x + 2) * SS, (by - hh) * SS), ((x + 2 + math.cos(ang) * 11) * SS, (by - hh + math.sin(ang) * 6 + 3) * SS)], fill=(46, 84, 44, 255), width=2 * SS)
            x += rnd.uniform(14, 36)
    layer = layer.filter(ImageFilter.GaussianBlur(0.7 * SS)).resize((W, HOR + 40), Image.LANCZOS)
    la = np.asarray(layer, np.float32)
    yy = np.mgrid[0:HOR + 40, 0:W][0].astype(np.float32)
    hz = (0.22 + 0.5 * smooth(HOR - 30, HOR + 6, yy))[..., None] * (1.0 if theme == "meadow" else 0.8)
    haze = np.array((196, 206, 226) if theme == "meadow" else (238, 206, 168), np.float32)
    rgb = la[..., :3] * (1 - hz) + haze[None, None] * hz
    a = (la[..., 3:4] / 255.0)
    return img * (1 - a) + rgb * a


def ground(theme):
    gh = H - HOR
    tex_name = "grass_meadow.png" if theme == "meadow" else "sand_dune.png"
    t = Image.open(os.path.join(TEX, tex_name)).convert("RGB")
    t1 = np.asarray(t.resize((384, 384), Image.LANCZOS), np.float32)
    t2 = np.asarray(t.resize((250, 250), Image.LANCZOS), np.float32)

    def tile(a):
        reps = (gh // a.shape[0] + 2, W // a.shape[1] + 2, 1)
        return np.tile(a, reps)[:gh, :W]
    g = tile(t1) * 0.58 + np.roll(tile(t2), (37, 91), axis=(0, 1)) * 0.42
    lum = g.mean(axis=2, keepdims=True)
    g = (g - lum) * 0.8 + lum
    patch = stretched(gh, W, 9, 26, 31, 1.7)
    patch2 = stretched(gh, W, 30, 90, 32, 1.6)
    if theme == "meadow":
        dark, bright = np.array((0.60, 0.80, 0.50), np.float32), np.array((1.15, 1.18, 0.62), np.float32)
    else:
        dark, bright = np.array((0.86, 0.72, 0.62), np.float32), np.array((1.18, 1.10, 0.92), np.float32)
    tint = dark[None, None] + (bright - dark)[None, None] * patch[..., None]
    g = g * tint * (0.9 + 0.2 * patch2[..., None])
    yy, xx = np.mgrid[0:gh, 0:W].astype(np.float32)
    # sun shafts across the plain
    shaft = (np.sin((xx + yy * 0.7) * 0.018 + patch * 6.0) * 0.5 + 0.5) ** 3
    g = g * (1.0 + 0.16 * shaft[..., None]) + shaft[..., None] * np.array((14, 10, 0), np.float32)
    if theme != "meadow":
        rip = np.sin(xx * 0.07 + patch * 14.0 + yy * 0.02) * 0.5 + 0.5
        g = g * (0.90 + 0.18 * rip[..., None])
    # horizon haze + vignette
    hz = np.exp(-yy / 46.0) * 0.62
    haze = np.array((190, 208, 190) if theme == "meadow" else (232, 200, 150), np.float32)
    g = g * (1 - hz[..., None]) + haze[None, None] * hz[..., None]
    vig = 1.0 - 0.34 * ((xx / W - 0.5) * 2) ** 2 - 0.2 * (yy / gh) ** 2
    g = g * vig[..., None]
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
    # painterly detail strokes
    rnd = random.Random(8)
    d = ImageDraw.Draw(im, "RGBA")
    if theme == "meadow":
        for _ in range(3200):
            x, y = rnd.uniform(0, W), rnd.uniform(6, gh)
            k = y / gh
            L = 3 + 7 * k
            c = rnd.choice([(150, 210, 90, 120), (60, 128, 56, 130), (210, 232, 120, 100), (34, 90, 46, 120)])
            d.line([(x, y), (x + rnd.uniform(-2, 2), y - L)], fill=c, width=1)
        for _ in range(130):
            x, y = rnd.uniform(0, W), rnd.uniform(14, gh)
            r = 1 + 2.4 * y / gh
            c = rnd.choice([(255, 250, 240, 230), (255, 224, 90, 230), (216, 150, 255, 220), (255, 150, 150, 220)])
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    else:
        for _ in range(900):
            x, y = rnd.uniform(0, W), rnd.uniform(10, gh)
            r = 1 + 2.5 * y / gh
            c = rnd.choice([(120, 92, 62, 150), (240, 214, 160, 120), (150, 118, 84, 130)])
            d.ellipse((x - r, y - r * 0.6, x + r, y + r * 0.6), fill=c)
    return np.asarray(im.convert("RGB"), np.float32)


def build(theme):
    s = sky(theme)
    s = mountains(s, theme)
    s = treeline(s, theme)
    full = np.zeros((H, W, 3), np.float32)
    full[:HOR + 40] = s
    gr = ground(theme)
    # ground over the sky buffer with a soft seam
    seam = np.linspace(0, 1, 14)[:, None, None]
    full[HOR:] = gr
    full[HOR:HOR + 14] = full[HOR:HOR + 14] * 0 + (s[HOR:HOR + 14] * (1 - seam) + gr[:14] * seam)
    # warm cinematic grade + gentle bloom
    im = Image.fromarray(np.clip(full, 0, 255).astype(np.uint8))
    glow = im.filter(ImageFilter.GaussianBlur(18))
    arr = np.asarray(im, np.float32) * 0.9 + np.asarray(glow, np.float32) * 0.14 + 4
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    sheet = Image.new("RGB", (W, H // 2 * 2 + 8))
    for i, th in enumerate(("meadow", "desert")):
        im = build(th)
        im.save(os.path.join(OUT, "bg_%s.png" % th), optimize=True)
        sheet.paste(im.resize((W // 2, H // 2), Image.LANCZOS), (i * (W // 2), 0))
    print("combat backdrops built ->", OUT)
