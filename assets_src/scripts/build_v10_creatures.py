"""
v0.10 neutral creature sprites - procedural PyGame art (no Blender), 12 animation frames, facing right.

  bramble_treant    Bramble Treant     a hunched oak-spirit: bark trunk, glowing amber eyes, thorned branch arms, leafy crown (NEW drawing)
  cinder_hound      Cinder Hound       the Dune Jackal sheet re-lit to charcoal fur with ember-orange cracks and a glowing mane
  dusk_harrier      Dusk Harrier       the Carrion Vulture sheet re-lit to indigo plumage with a golden crest and breast
  sunbaked_colossus The Rockhide Golem sheet re-lit to red sandstone with turquoise rune-fire and a heavier glow

Usage:  python3 assets_src/scripts/build_v10_creatures.py   (COH_ONLY=bramble_treant,... to limit)
Writes assets/sprites/creatures/<key>_sheet.png and merges the entries into creatures_meta.json.
"""
import json
import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pygame
import build_v09_creatures as V9
from build_v09_creatures import Pen, sheet_of, shade, mix

OUT = V9.OUT
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


def treant(p, t):
    ph = t * math.tau
    bob = abs(math.sin(ph)) * 2.5
    sway = math.sin(ph) * 2.5
    p.shadow(70, 112, 34, 8, 80)
    bark, dark = (110, 74, 44), (52, 34, 20)
    leaf = [(74, 150, 62), (96, 176, 70), (58, 124, 54)]
    # root-legs (alternate)
    for sgn in (-1, 1):
        lift = max(0.0, math.sin(ph + (0 if sgn < 0 else math.pi))) * 7
        fx = 70 + sgn * 15 + math.cos(ph + (0 if sgn < 0 else math.pi)) * 5
        pts = [(70 + sgn * 6, 84 - bob), (fx - 6, 108 - lift), (fx - 13, 113 - lift), (fx + 1, 112 - lift),
               (fx + 13, 113 - lift), (fx + 7, 108 - lift)]
        p.poly(pts, bark + (255,), shade(bark, 0.4))
    # far arm (behind trunk)
    def arm(side, col, swing):
        sx, sy = 70 + side * 18, 56 - bob
        ex = sx + side * 28 + swing * 6
        ey = sy + 26 + swing * 4
        mx, my = sx + side * 22, sy + 4
        p.line((sx, sy), (mx, my), shade(col, 0.55), 9)
        p.line((mx, my), (ex, ey), shade(col, 0.55), 7)
        p.line((sx, sy), (mx, my), col, 7)
        p.line((mx, my), (ex, ey), col, 5)
        for k in range(4):             # thorns
            q = 0.2 + k * 0.22
            tx, ty = mx + (ex - mx) * q, my + (ey - my) * q
            p.poly([(tx - 2, ty), (tx + 2, ty), (tx + side * 1, ty - 7)], (214, 200, 160, 255), (70, 50, 30))
        for k in range(3):             # twig fingers
            a = 0.6 + k * 0.5
            p.line((ex, ey), (ex + math.cos(a) * 9 * side, ey + math.sin(a) * 9), shade(col, 0.7), 2)
    arm(-1, shade(bark, 0.8), -math.sin(ph))
    # trunk
    p.blob(70 + sway * 0.4, 64 - bob, 24, 38, bark, steps=9)
    for i in range(7):                 # bark grooves
        y = 38 + i * 8 - bob
        p.line((52 + sway * 0.4 + (i % 2) * 3, y), (60 + sway * 0.4, y + 6), dark, 1.2)
        p.line((78 + sway * 0.4, y + 3), (88 + sway * 0.4 - (i % 2) * 3, y - 2), dark, 1.2)
    # moss and berries
    for (mx_, my_, r) in ((56, 80, 6), (82, 90, 5), (64, 96, 4)):
        p.blob(mx_ + sway * 0.3, my_ - bob, r, r * 0.7, (78, 128, 56), outline=False, steps=4)
    for (bx, by) in ((60, 70), (84, 74), (72, 84)):
        p.ellipse(bx + sway * 0.3, by - bob, 2.2, 2.2, (214, 52, 60), shade((214, 52, 60), 0.4))
    # face: hollow eyes with amber glow, jagged mouth
    fx, fy = 76 + sway * 0.5, 50 - bob
    p.ellipse(fx - 8, fy, 5.5, 6.5, (30, 18, 10))
    p.ellipse(fx + 6, fy, 5, 6, (30, 18, 10))
    for ex_ in (fx - 8, fx + 6):
        p.glow(ex_, fy, 8, (255, 190, 60), alpha=170, steps=5)
        p.ellipse(ex_ + 0.8, fy, 2.6, 3.4, (255, 214, 96))
    p.poly([(fx - 8, fy + 12), (fx - 4, fy + 10), (fx, fy + 13), (fx + 4, fy + 10), (fx + 8, fy + 12), (fx, fy + 18)], (30, 18, 10, 255))
    # near arm
    arm(1, bark, math.sin(ph))
    # leafy crown
    cx, cy = 70 + sway, 24 - bob
    for i, (dx, dy, r, ci) in enumerate(((-22, 6, 13, 2), (22, 7, 13, 2), (-12, -6, 15, 0), (13, -5, 15, 0), (0, -13, 14, 1),
                                         (-26, 14, 8, 1), (27, 15, 8, 1), (0, 2, 16, 0))):
        wob = math.sin(ph * 2 + i) * 1.2
        p.blob(cx + dx, cy + dy + wob, r, r * 0.82, leaf[ci], steps=6)
    for i in range(6):                 # falling leaves
        a = (ph + i / 6.0 * math.tau)
        lx = cx + math.cos(a) * 30
        ly = cy + 12 + ((t * 3 + i / 6.0) % 1.0) * 60
        p.ellipse(lx, ly, 2.4, 1.3, (130, 190, 70))


def recolor(src_name, fn):
    src = pygame.image.load(os.path.join(OUT, src_name)).convert_alpha()
    out = pygame.Surface(src.get_size(), pygame.SRCALPHA)
    w, h = src.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src.get_at((x, y))
            if a:
                out.set_at((x, y), fn(r, g, b) + (a,))
    return out


def _lum(r, g, b):
    return (0.30 * r + 0.59 * g + 0.11 * b) / 255.0


def cinder(r, g, b):
    k = _lum(r, g, b) ** 1.1
    base = (int(34 + k * 70), int(32 + k * 62), int(36 + k * 66))
    glow = max(0.0, k - 0.62) * 2.6                      # the brightest fur turns into ember cracks
    return (min(255, base[0] + int(glow * 220)), min(255, base[1] + int(glow * 96)), min(255, base[2] + int(glow * 8)))


def harrier(r, g, b):
    k = _lum(r, g, b) ** 0.85
    warm = max(0.0, (r - b) / 255.0)
    c = (int(40 + k * 80), int(46 + k * 90), int(92 + k * 150))
    if warm > 0.28 and k > 0.35:                         # warm patches (beak, legs, crest) become gold
        return (min(255, 200 + int(k * 55)), min(255, 160 + int(k * 60)), 60)
    return c


def colossus(r, g, b):
    k = _lum(r, g, b)
    if g > r * 1.12 and g > 120:                         # mossy cap -> turquoise rune-fire
        return (60, min(255, int(120 + k * 160)), min(255, int(130 + k * 130)))
    if r > 190 and g > 130 and b < 110:                  # amber eyes / cracks -> hot turquoise
        return (140, 255, 240)
    kk = k ** 0.9
    return (min(255, int(60 + kk * 230)), min(255, int(30 + kk * 120)), min(255, int(18 + kk * 82)))


def main():
    pygame.init()
    pygame.display.set_mode((16, 16))
    meta_path = os.path.join(OUT, "creatures_meta.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    if not ONLY or "bramble_treant" in ONLY:
        pygame.image.save(sheet_of(treant, 140, 128), os.path.join(OUT, "bramble_treant_sheet.png"))
        meta["bramble_treant"] = {"file": "bramble_treant_sheet.png", "w": 140, "h": 128, "frames": 12, "anchor_x": 70,
                                  "anchor_y": 113, "fps": 8.0}
        print("built bramble_treant")
    for key, src, fn in (("cinder_hound", "dune_jackal", cinder), ("dusk_harrier", "carrion_vulture", harrier),
                         ("sunbaked_colossus", "rockhide_golem", colossus)):
        if ONLY and key not in ONLY:
            continue
        pygame.image.save(recolor(src + "_sheet.png", fn), os.path.join(OUT, key + "_sheet.png"))
        meta[key] = dict(meta[src], file=key + "_sheet.png")
        print("built", key)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    main()
