"""
UI kit generator for Champions of Honor (v0.11).

Produces real UI *assets* (not code-drawn rectangles) into assets/sprites/ui_kit/:

    panel_frame.png   96x96 RGBA 9-slice (corner 34): embossed gold frame, scrolled corner ornaments with
                      ruby bosses, bevelled inner groove and a baked inner shadow.  Centre is transparent.
    panel_fill.png    128x128 seamless tooled-leather texture (grey, tinted at runtime)
    btn_<state>.png   64x44 9-slice (corner 14): lacquered plate in a gold bezel.  States: normal / hover /
                      pressed / disabled / accent (jade) / active (royal blue)
    slot.png          48x48 9-slice (corner 10): recessed socket for portraits, army slots, list rows
    title_plate.png   256x40 banner plaque
    ornament_divider.png  192x14 filigree divider

Method: every metal element is drawn as a *height map* (supersampled vector shapes -> gaussian profile), then
lit like a PBR bevel (diffuse + specular from a top-left key) and mapped through a gold gradient ramp.  This is
the same recipe a UI artist uses with emboss + gradient-map layers, just made reproducible.

Run:  python assets_src/scripts/build_ui_kit.py          (needs numpy + Pillow only)
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, "assets", "sprites", "ui_kit")
os.makedirs(OUT, exist_ok=True)
SS = 4  # supersampling factor

GOLD = [(0.00, (52, 28, 8)), (0.28, (140, 88, 26)), (0.52, (214, 158, 58)),
        (0.74, (255, 222, 128)), (0.90, (255, 244, 188)), (1.00, (255, 252, 232))]
STEEL = [(0.00, (22, 24, 30)), (0.35, (70, 76, 88)), (0.62, (128, 136, 150)), (0.85, (190, 198, 210)), (1.00, (238, 242, 248))]
BRONZE = [(0.0, (30, 20, 12)), (0.4, (92, 62, 30)), (0.75, (166, 120, 54)), (1.0, (230, 190, 110))]


def ramp(v, stops):
    v = np.clip(v, 0.0, 1.0)
    pos = [s[0] for s in stops]
    out = np.zeros(v.shape + (3,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(v, pos, [s[1][ch] for s in stops])
    return out


def blur(a, r):
    im = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im, np.float32) / 255.0


def shade(height, stops, strength=5.0, spec_pow=26.0, spec_gain=0.55, light=(-0.55, -0.62, 0.56), grain=0.0, seed=1):
    """Bevel-light a height map -> rgb float (0-255)."""
    gy, gx = np.gradient(height)
    nx, ny, nz = -gx * strength * SS, -gy * strength * SS, np.ones_like(height)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    lx, ly, lz = light
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ll, ly / ll, lz / ll
    diff = np.clip(nx * lx + ny * ly + nz * lz, 0, 1)
    hx, hy, hz = lx, ly, lz + 1.0
    hl = math.sqrt(hx * hx + hy * hy + hz * hz)
    spec = np.clip((nx * hx + ny * hy + nz * hz) / hl, 0, 1) ** spec_pow
    tone = np.clip((diff - 0.52) * 1.25 + 0.46 + height * 0.06, 0, 1)
    if grain:
        rng = np.random.RandomState(seed)
        tone = np.clip(tone + (rng.rand(*height.shape) - 0.5) * grain, 0, 1)
    rgb = ramp(tone, stops) + spec[..., None] * spec_gain * 255.0
    return np.clip(rgb, 0, 255)


def spiral_pts(cx, cy, r0, r1, a0, turns, n=60, ccw=True):
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        r = r0 + (r1 - r0) * t
        a = a0 + (1 if ccw else -1) * t * turns * 2 * math.pi
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def thick_line(draw, pts, w, fill=255):
    draw.line(pts, fill=fill, width=int(w), joint="curve")
    r = w / 2.0
    for p in (pts[0], pts[-1]):
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=fill)


def tileable_noise(n, octaves, seed, power=1.6):
    rng = np.random.RandomState(seed)
    acc = np.zeros((n, n), np.float32)
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    for o in range(octaves):
        spec = (rng.randn(n, n) + 1j * rng.randn(n, n)) / (f ** power)
        cut = 0.5 / (2 ** o)
        spec[f < 0.004 * (2 ** o)] = 0
        spec *= np.exp(-((f / (cut * 1.4)) ** 4))
        a = np.fft.ifft2(spec).real
        a = (a - a.mean()) / (a.std() + 1e-6)
        acc += a * (0.6 ** o)
    return (acc - acc.min()) / (acc.max() - acc.min())


def edge_dist(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return np.minimum(np.minimum(xx, yy), np.minimum(w - 1 - xx, h - 1 - yy)) / SS, xx, yy


def save(arr_rgba, size, name):
    Image.fromarray(np.clip(arr_rgba, 0, 255).astype(np.uint8), "RGBA").resize(size, Image.LANCZOS).save(
        os.path.join(OUT, name), optimize=True)


# ----------------------------------------------------------------------------------------------- panel fill
def build_fill():
    n = 128
    base = tileable_noise(n, 4, 11, power=1.9)
    fine = tileable_noise(n, 2, 12, power=0.7)
    pebbles = np.sin(base * 17.0) * 0.5 + 0.5
    lum = 0.62 + 0.26 * base + 0.07 * fine + 0.05 * pebbles
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    stitch = (np.abs(((xx + yy) % 32) - 16) < 0.8) | (np.abs(((xx - yy) % 32) - 16) < 0.8)
    lum = np.clip(lum - stitch * 0.045, 0, 1)
    Image.fromarray((np.stack([lum] * 3, -1) * 255).astype(np.uint8), "RGB").save(os.path.join(OUT, "panel_fill.png"), optimize=True)


# ----------------------------------------------------------------------------------------------- panel frame
def ruby_boss(shape, cx, cy, r):
    """Gold-ringed ruby cabochon -> (rgb, alpha)."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (r * SS)
    ring = np.clip(1 - np.abs(d - 0.82) / 0.22, 0, 1) * (d < 1.05)
    stone = d < 0.66
    k = np.clip(1 - d / 0.66, 0, 1)
    lx, ly = xx - (cx - 0.22 * r * SS), yy - (cy - 0.24 * r * SS)
    hl = np.exp(-((lx * lx + ly * ly) / (0.20 * r * SS) ** 2))
    ruby = np.zeros((h, w, 3), np.float32)
    ruby[..., 0] = 120 + 120 * k ** 0.7
    ruby[..., 1] = 8 + 30 * k ** 2
    ruby[..., 2] = 24 + 30 * k ** 2
    ruby += hl[..., None] * np.array([150, 140, 130], np.float32)
    ruby *= (0.9 + 0.1 * np.cos(np.arctan2(yy - cy, xx - cx) * 6))[..., None]
    gold = shade(blur(ring.astype(np.float32), 0.9 * SS), GOLD, strength=6.0)
    rgb = np.where((ring > 0.01)[..., None], gold, 0)
    rgb = np.where(stone[..., None], ruby, rgb)
    a = blur(np.clip(np.maximum(stone.astype(np.float32), ring), 0, 1), 0.35 * SS)
    return rgb, a


def build_frame():
    S, C = 96, 34
    W = S * SS
    s = SS
    height = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(height)
    d.rounded_rectangle((0, 0, W - 1, W - 1), radius=5 * s, fill=255)
    d.rounded_rectangle((6 * s, 6 * s, W - 1 - 6 * s, W - 1 - 6 * s), radius=2 * s, fill=0)
    d.rounded_rectangle((9 * s, 9 * s, W - 1 - 9 * s, W - 1 - 9 * s), radius=1 * s, outline=150, width=int(1.6 * s))
    quad = Image.new("L", (C * s, C * s), 0)
    q = ImageDraw.Draw(quad)
    thick_line(q, spiral_pts(25 * s, 14.5 * s, 4.6 * s, 1.2 * s, math.pi * 0.5, 1.15, ccw=False), 2.3 * s)
    thick_line(q, spiral_pts(14.5 * s, 25 * s, 4.6 * s, 1.2 * s, 0.0, 1.15, ccw=True), 2.3 * s)
    q.polygon([(14 * s, 13 * s), (30 * s, 9.2 * s), (21 * s, 14.6 * s)], fill=255)
    q.polygon([(13 * s, 14 * s), (9.2 * s, 30 * s), (14.6 * s, 21 * s)], fill=255)
    q.ellipse((3.2 * s, 3.2 * s, 21.5 * s, 21.5 * s), fill=255)
    qh = np.asarray(quad, np.float32)
    n = C * s
    full = np.zeros((W, W), np.float32)
    full[:n, :n] = qh
    full[:n, W - n:] = qh[:, ::-1]
    full[W - n:, :n] = qh[::-1, :]
    full[W - n:, W - n:] = qh[::-1, ::-1]
    hm = np.maximum(np.asarray(height, np.float32) / 255.0, full / 255.0)
    prof = blur(hm, 1.35 * s) * 0.8 + blur(hm, 0.55 * s) * 0.2 + blur(full / 255.0, 0.9 * s) * 0.35
    metal = shade(prof, GOLD, strength=5.5, grain=0.04)
    alpha = blur((hm > 0.5).astype(np.float32), 0.4 * s)

    dist, xx, yy = edge_dist(W, W)
    inner = dist > 6.0
    shadow_a = 0.78 * np.exp(-np.clip(dist - 6.0, 0, None) / 4.2) * inner
    groove = (np.abs(dist - 7.2) < 0.8).astype(np.float32) * inner

    rgba = np.zeros((W, W, 4), np.float32)
    rgba[..., :3] = metal * alpha[..., None]
    rgba[..., 3] = np.maximum(alpha, shadow_a * (1 - alpha)) * 255.0
    liner = (np.abs(dist - 6.6) < 0.55) & (alpha < 0.5)
    rgba[..., :3] = np.where(liner[..., None], np.array([150, 104, 40], np.float32), rgba[..., :3])
    rgba[..., 3] = np.where(liner, 255.0, rgba[..., 3])
    rgba[..., :3] = rgba[..., :3] * (1 - groove[..., None] * 0.35)
    for (cx, cy) in ((12.2, 12.2), (S - 12.2, 12.2), (12.2, S - 12.2), (S - 12.2, S - 12.2)):
        rgb, a = ruby_boss((W, W), cx * s, cy * s, 6.3)
        rgba[..., :3] = rgba[..., :3] * (1 - a[..., None]) + rgb * a[..., None]
        rgba[..., 3] = np.maximum(rgba[..., 3], a * 255.0)
    save(rgba, (S, S), "panel_frame.png")


# ----------------------------------------------------------------------------------------------- buttons
BTN_STATES = {
    #            top colour       bottom colour   rim    light-flip gloss
    "normal":   ((118, 52, 34),  (56, 22, 16),  GOLD,  False, 0.22),
    "hover":    ((176, 84, 46),  (96, 40, 22),  GOLD,  False, 0.34),
    "pressed":  ((44, 18, 12),   (84, 36, 22),  GOLD,  True,  0.06),
    "disabled": ((62, 58, 54),   (36, 34, 32),  STEEL, False, 0.06),
    "accent":   ((52, 142, 106), (18, 72, 52),  GOLD,  False, 0.30),
    "active":   ((70, 108, 200), (24, 44, 112), GOLD,  False, 0.30),
}


def build_button(name, spec):
    top, bot, rim_stops, flip, gloss = spec
    w, h = 64, 44
    W, H = w * SS, h * SS
    hm = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(hm)
    d.rounded_rectangle((0, 0, W - 1, H - 1), radius=7 * SS, fill=255)
    d.rounded_rectangle((3.2 * SS, 3.2 * SS, W - 1 - 3.2 * SS, H - 1 - 3.2 * SS), radius=4.2 * SS, fill=0)
    rim_mask = np.asarray(hm, np.float32) / 255.0
    full_img = Image.new("L", (W, H), 0)
    ImageDraw.Draw(full_img).rounded_rectangle((0, 0, W - 1, H - 1), radius=7 * SS, fill=255)
    full = np.asarray(full_img, np.float32) / 255.0
    prof = blur(rim_mask, 1.1 * SS)
    if flip:
        prof = prof.max() - prof * 0.9
    light = (0.55, 0.62, 0.56) if flip else (-0.55, -0.62, 0.56)
    metal = shade(prof, rim_stops, strength=6.0, light=light, grain=0.03)
    edge, xx, yy = edge_dist(W, H)
    k = (yy / H) ** 1.15
    t, b = np.array(top, np.float32), np.array(bot, np.float32)
    field = t[None, None, :] * (1 - k[..., None]) + b[None, None, :] * k[..., None]
    grain = blur(np.random.RandomState(7).rand(H, W).astype(np.float32), 0.7 * SS) - 0.5
    field *= (1.0 + grain[..., None] * 0.35)
    field *= (0.78 + 0.22 * np.clip((edge - 3.2) / 7.0, 0, 1))[..., None]
    gl = np.clip(1 - (yy / (H * 0.52)), 0, 1) ** 1.4 * np.clip((edge - 3.4) / 3.0, 0, 1)
    gl *= 1.0 - 0.35 * np.abs((xx / W) - 0.5) * 2
    field = field + gl[..., None] * gloss * 255.0
    field *= (1 - 0.5 * np.exp(-((edge - 3.5) / 0.55) ** 2))[..., None]
    rim_a = blur(rim_mask, 0.45 * SS)
    rgb = field * (1 - rim_a[..., None]) + metal * rim_a[..., None]
    rgba = np.dstack([rgb, blur(full, 0.35 * SS) * 255.0])
    for cx, cy in ((7.4, 7.4), (w - 7.4, 7.4), (7.4, h - 7.4), (w - 7.4, h - 7.4)):
        r = 1.5 * SS
        rv = np.exp(-(((xx - cx * SS) ** 2 + (yy - cy * SS) ** 2) / (r * r)) ** 2)
        hl = np.exp(-(((xx - cx * SS + 0.5 * SS) ** 2 + (yy - cy * SS + 0.5 * SS) ** 2) / (0.6 * SS) ** 2))
        col = np.array([200, 150, 60] if rim_stops is GOLD else [150, 156, 166], np.float32)
        rivet = col * (0.55 + 0.45 * rv[..., None]) + hl[..., None] * 160
        rgba[..., :3] = rgba[..., :3] * (1 - rv[..., None] * 0.9) + rivet * rv[..., None] * 0.9
    save(rgba, (w, h), "btn_%s.png" % name)


# ----------------------------------------------------------------------------------------------- slot
def build_slot():
    w = h = 48
    W = w * SS
    edge, _, _ = edge_dist(W, W)
    hm = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(hm)
    d.rounded_rectangle((0, 0, W - 1, W - 1), radius=4 * SS, fill=255)
    d.rounded_rectangle((2.4 * SS, 2.4 * SS, W - 1 - 2.4 * SS, W - 1 - 2.4 * SS), radius=2 * SS, fill=0)
    hmf = np.asarray(hm, np.float32) / 255.0
    metal = shade(blur(hmf, 0.9 * SS), BRONZE, strength=5.0, light=(0.5, 0.6, 0.6))
    alpha_rim = blur(hmf, 0.35 * SS)
    field_a = 0.82 * np.exp(-np.clip(edge - 2.4, 0, None) / 4.0) * (edge > 2.3)
    rgba = np.zeros((W, W, 4), np.float32)
    rgba[..., :3] = metal * alpha_rim[..., None]
    rgba[..., 3] = np.maximum(alpha_rim, field_a) * 255.0
    save(rgba, (w, h), "slot.png")


# ----------------------------------------------------------------------------------------------- plate + divider
def build_title_plate():
    w, h = 256, 40
    W, H = w * SS, h * SS
    pts = [(8 * SS, 6 * SS), (W - 8 * SS, 6 * SS), (W - 1, H // 2), (W - 8 * SS, H - 6 * SS), (8 * SS, H - 6 * SS), (0, H // 2)]
    inner = [(14 * SS, 11 * SS), (W - 14 * SS, 11 * SS), (W - 8 * SS, H // 2), (W - 14 * SS, H - 11 * SS), (14 * SS, H - 11 * SS), (8 * SS, H // 2)]
    hm = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(hm)
    d.polygon(pts, fill=255)
    d.polygon(inner, fill=0)
    hmf = np.asarray(hm, np.float32) / 255.0
    metal = shade(blur(hmf, 1.1 * SS), GOLD, strength=5.5, grain=0.04)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    full = np.asarray(m, np.float32) / 255.0
    yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
    k = yy / H
    field = np.array((84, 30, 22), np.float32)[None, None] * (1 - k[..., None]) + np.array((38, 12, 10), np.float32)[None, None] * k[..., None]
    field *= (1.0 + (blur(np.random.RandomState(3).rand(H, W).astype(np.float32), 0.7 * SS) - 0.5)[..., None] * 0.3)
    field += (np.clip(1 - yy / (H * 0.5), 0, 1) ** 1.5)[..., None] * 38
    rim = blur(hmf, 0.5 * SS)
    rgb = field * (1 - rim[..., None]) + metal * rim[..., None]
    save(np.dstack([rgb, blur(full, 0.35 * SS) * 255.0]), (w, h), "title_plate.png")


def build_divider():
    w, h = 192, 14
    W, H = w * SS, h * SS
    hm = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(hm)
    cy = H / 2
    d.line([(10 * SS, cy), (W / 2 - 14 * SS, cy)], fill=255, width=int(1.6 * SS))
    d.line([(W / 2 + 14 * SS, cy), (W - 10 * SS, cy)], fill=255, width=int(1.6 * SS))
    d.polygon([(W / 2, cy - 6 * SS), (W / 2 + 7 * SS, cy), (W / 2, cy + 6 * SS), (W / 2 - 7 * SS, cy)], fill=255)
    for side in (-1, 1):
        for off, rr in ((20, 2.2), (32, 1.5)):
            x = W / 2 + side * off * SS
            d.ellipse((x - rr * SS, cy - rr * SS, x + rr * SS, cy + rr * SS), fill=255)
    hmf = np.asarray(hm, np.float32) / 255.0
    metal = shade(blur(hmf, 0.8 * SS), GOLD, strength=5.0)
    save(np.dstack([metal, blur((hmf > 0.4).astype(np.float32), 0.3 * SS) * 255.0]), (w, h), "ornament_divider.png")


# ----------------------------------------------------------------------------------------------- preview
def nine(img, w, h, c):
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sw, sh = img.size
    for box, pos in (((0, 0, c, c), (0, 0)), ((sw - c, 0, sw, c), (w - c, 0)),
                     ((0, sh - c, c, sh), (0, h - c)), ((sw - c, sh - c, sw, sh), (w - c, h - c))):
        out.alpha_composite(img.crop(box), pos)
    out.alpha_composite(img.crop((c, 0, sw - c, c)).resize((w - 2 * c, c)), (c, 0))
    out.alpha_composite(img.crop((c, sh - c, sw - c, sh)).resize((w - 2 * c, c)), (c, h - c))
    out.alpha_composite(img.crop((0, c, c, sh - c)).resize((c, h - 2 * c)), (0, c))
    out.alpha_composite(img.crop((sw - c, c, sw, sh - c)).resize((c, h - 2 * c)), (w - c, c))
    out.alpha_composite(img.crop((c, c, sw - c, sh - c)).resize((w - 2 * c, h - 2 * c)), (c, c))
    return out


def contact_sheet():
    sheet = Image.new("RGB", (880, 300), (30, 24, 18))
    fill = Image.open(os.path.join(OUT, "panel_fill.png")).convert("RGB")
    big = Image.new("RGB", (384, 256))
    for y in range(0, 256, 128):
        for x in range(0, 384, 128):
            big.paste(fill, (x, y))
    big = Image.fromarray(np.clip(np.asarray(big, np.float32) * (np.array((62, 42, 28), np.float32) / 150.0) * 2.2, 0, 255).astype(np.uint8))
    p = Image.new("RGBA", (360, 260), (0, 0, 0, 0))
    p.paste(big.crop((0, 0, 360, 256)), (0, 0))
    p.alpha_composite(nine(Image.open(os.path.join(OUT, "panel_frame.png")), 360, 260, 34))
    sheet.paste(p.convert("RGB"), (16, 16), p)
    for i, nme in enumerate(BTN_STATES):
        b2 = nine(Image.open(os.path.join(OUT, "btn_%s.png" % nme)), 150, 44, 14)
        sheet.paste(b2.convert("RGB"), (400 + (i % 3) * 160, 20 + (i // 3) * 56), b2)
    sl = nine(Image.open(os.path.join(OUT, "slot.png")), 100, 100, 10)
    sheet.paste(sl.convert("RGB"), (400, 150), sl)
    tp = Image.open(os.path.join(OUT, "title_plate.png"))
    sheet.paste(tp.convert("RGB"), (520, 160), tp)
    dv = Image.open(os.path.join(OUT, "ornament_divider.png"))
    sheet.paste(dv.convert("RGB"), (550, 220), dv)
    return sheet.resize((1760, 600), Image.LANCZOS)


if __name__ == "__main__":
    build_fill()
    build_frame()
    for n_, s_ in BTN_STATES.items():
        build_button(n_, s_)
    build_slot()
    build_title_plate()
    build_divider()
    prev = os.path.join(REPO, "visuals-preview", "ui_kit_sheet.png")
    contact_sheet().save(prev, optimize=True)
    print("UI kit built ->", OUT)
