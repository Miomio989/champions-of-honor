"""
v0.09 neutral creature sprites - painted procedurally with plain PyGame (no Blender needed), 3x supersampled,
12 animation frames each (horizontal sheet, facing right, same layout as the Blender-rendered creatures).

  glimmer_wisp    - Glimmerwood Wisp: a floating orb of teal light with a comet tail, flapping leaf-wings, orbiting sparks
  greymane_wolf   - Greymane Wolf: the Dune Jackal sheet recoloured to a frost-grey pelt with a pale mane
  thornback_boar  - Thornback Boar: a bristling brown boar with a ridge of bone thorns, ivory tusks, galloping legs
  rockhide_golem  - Rockhide Golem: a hulking moss-capped stone giant with glowing amber eyes and rune cracks

Usage:  python3 assets_src/scripts/build_v09_creatures.py   (COH_ONLY=glimmer_wisp,... to limit)
Writes assets/sprites/creatures/<key>_sheet.png and merges the entries into creatures_meta.json.
"""
import json
import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "sprites", "creatures"))
SS = 3
FRAMES = 12
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Pen:
    """Supersampled drawing surface; all coordinates are in final pixels."""
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.s = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)

    def P(self, x, y):
        return (x * SS, y * SS)

    def poly(self, pts, col, outline=None, width=1):
        q = [self.P(*p) for p in pts]
        pygame.draw.polygon(self.s, col, q)
        if outline:
            pygame.draw.polygon(self.s, outline, q, max(1, int(width * SS)))

    def ellipse(self, cx, cy, rx, ry, col, outline=None, width=1):
        r = pygame.Rect((cx - rx) * SS, (cy - ry) * SS, rx * 2 * SS, ry * 2 * SS)
        pygame.draw.ellipse(self.s, col, r)
        if outline:
            pygame.draw.ellipse(self.s, outline, r, max(1, int(width * SS)))

    def blob(self, cx, cy, rx, ry, col, outline=True, steps=7):
        """Shaded ellipse: darker rim, light from the upper left."""
        if outline:
            self.ellipse(cx, cy, rx + 0.8, ry + 0.8, shade(col, 0.32))
        for i in range(steps):
            k = 1.0 - i / float(steps)
            f = 0.62 + 0.62 * (1 - k)
            ox, oy = -rx * 0.28 * (1 - k), -ry * 0.34 * (1 - k)
            self.ellipse(cx + ox, cy + oy, rx * (0.35 + 0.65 * k), ry * (0.35 + 0.65 * k), shade(col, f))

    def line(self, a, b, col, w=1.0):
        pygame.draw.line(self.s, col, self.P(*a), self.P(*b), max(1, int(w * SS)))

    def glow(self, cx, cy, r, col, alpha=140, steps=10):
        lay = pygame.Surface((int(r * 2 * SS) + 4, int(r * 2 * SS) + 4), pygame.SRCALPHA)
        c = lay.get_width() // 2
        for i in range(steps):
            k = 1.0 - i / float(steps)
            pygame.draw.circle(lay, col + (int(alpha / steps * 1.5),), (c, c), max(1, int(r * SS * k)))
        self.s.blit(lay, (cx * SS - c, cy * SS - c))

    def shadow(self, cx, cy, rx, ry, a=90):
        lay = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
        for i in range(6):
            k = 1.0 - i * 0.12
            pygame.draw.ellipse(lay, (10, 10, 16, int(a / 6.0 * 1.4)), ((cx - rx * k) * SS, (cy - ry * k) * SS, rx * 2 * k * SS, ry * 2 * k * SS))
        self.s.blit(lay, (0, 0))

    def done(self):
        return pygame.transform.smoothscale(self.s, (self.w, self.h))


def sheet_of(draw, w, h):
    sh = pygame.Surface((w * FRAMES, h), pygame.SRCALPHA)
    for i in range(FRAMES):
        pen = Pen(w, h)
        draw(pen, i / float(FRAMES))
        sh.blit(pen.done(), (i * w, 0))
    return sh


# ------------------------------------------------------------------ Glimmer Wisp
def wisp(p, t):
    ph = t * math.tau
    cx, cy = 56, 60 + math.sin(ph) * 5
    p.shadow(56, 92, 20 - math.sin(ph) * 2, 6, 70)
    teal, white = (92, 226, 206), (236, 255, 248)
    # comet tail (behind = left)
    for i in range(9):
        k = i / 9.0
        tx = cx - 10 - k * 34
        ty = cy + 8 + math.sin(ph - k * 2.8) * 6 + k * 10
        r = 12 * (1 - k) + 2
        p.glow(tx, ty, r + 5, (70, 210, 190), alpha=90, steps=5)
        p.ellipse(tx, ty, r, r * 0.8, mix(teal, (30, 120, 130), k), None)
    # leaf wings
    flap = math.sin(ph * 2) * 0.5
    for sgn, col in ((-1, (120, 236, 170)), (1, (150, 250, 190))):
        base = (cx - 3, cy - 8)
        ang = -1.1 + flap * sgn * 0.5 - (0.35 if sgn < 0 else 0)
        L = 30
        tip = (base[0] + math.cos(ang) * L * 0.9 + sgn * 6, base[1] + math.sin(ang) * L)
        mid1 = (base[0] + math.cos(ang - 0.5) * L * 0.55 + sgn * 4, base[1] + math.sin(ang - 0.5) * L * 0.55)
        mid2 = (base[0] + math.cos(ang + 0.5) * L * 0.55 + sgn * 4, base[1] + math.sin(ang + 0.5) * L * 0.55)
        p.poly([base, mid1, tip, mid2], col + (255,), shade(col, 0.45))
        p.line(base, tip, shade(col, 0.6), 0.8)
    # orb body
    p.glow(cx, cy, 30, teal, alpha=140, steps=10)
    p.blob(cx, cy, 17, 17, teal, steps=9)
    p.ellipse(cx - 4, cy - 5, 9, 9, mix(teal, white, 0.65))
    p.ellipse(cx - 6, cy - 7, 4, 4, white)
    # face
    p.ellipse(cx + 5, cy - 1, 2.4, 3.2, (20, 56, 66))
    p.ellipse(cx + 11, cy - 1, 2.0, 2.8, (20, 56, 66))
    p.ellipse(cx + 5.6, cy - 2, 0.9, 0.9, white)
    # sparks
    for i in range(5):
        a = ph * 2 + i * math.tau / 5
        sx, sy = cx + math.cos(a) * 27, cy + math.sin(a) * 15
        p.glow(sx, sy, 5, (255, 244, 170), alpha=200, steps=4)
        p.ellipse(sx, sy, 1.5, 1.5, (255, 252, 220))


# ------------------------------------------------------------------ Thornback Boar
def boar(p, t):
    ph = t * math.tau
    bob = abs(math.sin(ph * 2)) * 2.0
    hide, dark = (126, 86, 58), (84, 56, 40)
    p.shadow(70, 90, 46, 8, 90)
    cx, cy = 66, 60 - bob

    def leg(x, phase, far):
        sw = math.sin(ph * 2 + phase) * 9
        top = (x, cy + 12)
        knee = (x + sw * 0.4, cy + 26)
        foot = (x + sw, 86 - max(0, -math.sin(ph * 2 + phase)) * 5)
        col = shade(dark if far else hide, 0.85 if far else 1.0)
        p.poly([(top[0] - 5, top[1]), (top[0] + 5, top[1]), (knee[0] + 3, knee[1]), (foot[0] + 3, foot[1]),
                (foot[0] - 3, foot[1]), (knee[0] - 3, knee[1])], col, shade(col, 0.4), 0.8)
        p.ellipse(foot[0], foot[1] + 1, 5, 2.6, (46, 32, 26), None)
    leg(50, 0.0, True)
    leg(82, math.pi, True)
    # tail
    p.line((cx - 38, cy - 4), (cx - 48, cy - 12 + math.sin(ph * 2) * 4), dark, 2.0)
    # body
    p.blob(cx, cy, 42, 25, hide, steps=9)
    p.blob(cx - 6, cy + 6, 30, 14, shade(hide, 1.12), outline=False, steps=5)
    # thorn ridge
    for i in range(9):
        x = cx - 36 + i * 8
        yy = cy - 22 + abs(i - 4) * 1.6
        hgt = 15 - abs(i - 4) * 0.9 + math.sin(ph * 2 + i) * 0.8
        p.poly([(x - 3.5, yy + 3), (x + 1, yy - hgt), (x + 4.5, yy + 3)], (214, 200, 164), (92, 74, 56), 0.8)
    # head
    hx, hy = cx + 40, cy + 6 + math.sin(ph * 2) * 1.2
    p.blob(hx, hy, 17, 15, shade(hide, 1.05), steps=8)
    p.blob(hx + 14, hy + 5, 9, 7, (166, 118, 98), steps=5)
    p.ellipse(hx + 20, hy + 4, 1.5, 2.2, (36, 22, 20))
    p.ellipse(hx + 17, hy + 8, 1.5, 2.0, (36, 22, 20))
    # tusks
    for dy in (0, -1):
        p.poly([(hx + 9, hy + 9 + dy), (hx + 14, hy + 11), (hx + 12, hy - 3 + dy * 2), (hx + 10, hy + 3)],
               (246, 238, 214), (120, 104, 84), 0.7)
    # ear + eye
    p.poly([(hx - 8, hy - 11), (hx - 2, hy - 20), (hx + 3, hy - 9)], shade(hide, 0.7), shade(dark, 0.6), 0.8)
    p.ellipse(hx + 6, hy - 3, 3.2, 3.2, (250, 230, 190))
    p.ellipse(hx + 7, hy - 3, 1.9, 1.9, (200, 36, 28))
    p.ellipse(hx + 7.6, hy - 3.6, 0.7, 0.7, (255, 255, 255))
    leg(40, math.pi * 0.5, False)
    leg(90, math.pi * 1.5, False)


# ------------------------------------------------------------------ Rockhide Golem
def golem(p, t):
    ph = t * math.tau
    breathe = math.sin(ph) * 1.3
    stone, moss = (128, 122, 114), (86, 134, 62)
    p.shadow(66, 124, 40, 9, 100)
    step = math.sin(ph)

    def limb(x0, y0, x1, y1, wid, col):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * wid, dx / L * wid
        p.poly([(x0 + nx, y0 + ny), (x1 + nx * 1.1, y1 + ny * 1.1), (x1 - nx * 1.1, y1 - ny * 1.1), (x0 - nx, y0 - ny)],
               col, shade(col, 0.35), 1.0)

    # legs
    for lx, off, far in ((50, 1, True), (80, -1, False)):
        col = shade(stone, 0.78 if far else 1.0)
        foot = (lx + step * 6 * off, 119 - max(0, step * off) * 4)
        limb(lx, 82, lx + step * 3 * off, 100, 9, col)
        limb(lx + step * 3 * off, 100, foot[0], foot[1], 8, col)
        p.blob(foot[0] + 2, foot[1] + 2, 12, 6, shade(col, 0.9), steps=4)
    # arms (behind torso)
    sw = math.sin(ph) * 8
    limb(36, 56 - breathe, 24 - sw, 86, 8, shade(stone, 0.8))
    p.blob(23 - sw, 92, 11, 11, shade(stone, 0.82), steps=5)
    # torso
    cx, cy = 66, 58 - breathe
    p.blob(cx, cy, 31, 33, stone, steps=9)
    for (x0, y0, x1, y1) in ((50, 40, 56, 54), (74, 66, 82, 80), (58, 72, 52, 84)):
        p.line((x0, y0 - breathe), (x1, y1 - breathe), (40, 36, 34), 1.2)
    glowc = 0.55 + 0.45 * math.sin(ph * 2)
    rune = (255, int(150 + 70 * glowc), 60)
    p.glow(cx, cy + 6, 12, rune, alpha=int(80 + 80 * glowc), steps=6)
    p.line((cx - 5, cy + 2), (cx, cy + 12), rune, 1.6)
    p.line((cx, cy + 12), (cx + 6, cy), rune, 1.6)
    p.line((cx - 6, cy + 5), (cx + 7, cy + 5), rune, 1.2)
    # moss patches
    for mx, my, r in ((48, 32, 9), (84, 36, 8), (60, 28, 6)):
        p.blob(mx, my - breathe, r, r * 0.6, moss, outline=False, steps=4)
    # head
    hx, hy = 70, 26 - breathe
    p.blob(hx, hy, 14, 13, shade(stone, 1.08), steps=7)
    p.poly([(hx - 12, hy - 8 + 0), (hx - 7, hy - 20), (hx - 2, hy - 10)], shade(stone, 0.95), shade(stone, 0.35), 0.8)
    p.poly([(hx + 2, hy - 11), (hx + 8, hy - 21), (hx + 13, hy - 8)], shade(stone, 0.9), shade(stone, 0.35), 0.8)
    for ex in (hx + 1, hx + 10):
        p.glow(ex, hy - 1, 6, (255, 190, 70), alpha=220, steps=5)
        p.ellipse(ex, hy - 1, 2.8, 2.0, (255, 226, 130))
    p.line((hx - 2, hy + 7), (hx + 12, hy + 7), (40, 36, 34), 1.4)
    # near arm
    limb(94, 54 - breathe, 108 + sw, 82, 9, stone)
    p.blob(109 + sw, 90, 13, 12, shade(stone, 1.05), steps=5)
    p.blob(106 + sw, 86, 5, 3, moss, outline=False, steps=3)


# ------------------------------------------------------------------ Greymane Wolf (recolour of the jackal)
def wolf_sheet():
    src = pygame.image.load(os.path.join(OUT, "dune_jackal_sheet.png")).convert_alpha()
    out = pygame.Surface(src.get_size(), pygame.SRCALPHA)
    w, h = src.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src.get_at((x, y))
            if a == 0:
                continue
            lum = 0.30 * r + 0.59 * g + 0.11 * b
            warm = max(0.0, (r - b) / 255.0)            # tan fur -> grey, keep darker details
            k = (lum / 255.0) ** 0.78
            gr = (int(k * 205 + 14), int(k * 214 + 18), int(k * 232 + 26))
            out.set_at((x, y), (min(255, gr[0]), min(255, gr[1]), min(255, gr[2]), a))
    return out


SPRITES = {
    "glimmer_wisp": (wisp, 112, 110, 56, 88),
    "thornback_boar": (boar, 140, 110, 70, 88),
    "rockhide_golem": (golem, 132, 140, 66, 121),
}


def main():
    pygame.init()
    pygame.display.set_mode((16, 16))
    meta_path = os.path.join(OUT, "creatures_meta.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    for key, (fn, w, h, ax, ay) in SPRITES.items():
        if ONLY and key not in ONLY:
            continue
        pygame.image.save(sheet_of(fn, w, h), os.path.join(OUT, key + "_sheet.png"))
        meta[key] = {"file": key + "_sheet.png", "w": w, "h": h, "frames": FRAMES, "anchor_x": ax, "anchor_y": ay, "fps": 8.0}
        print("built", key)
    if not ONLY or "greymane_wolf" in ONLY:
        pygame.image.save(wolf_sheet(), os.path.join(OUT, "greymane_wolf_sheet.png"))
        j = meta["dune_jackal"]
        meta["greymane_wolf"] = dict(j, file="greymane_wolf_sheet.png")
        print("built greymane_wolf")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    main()
