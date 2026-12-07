"""
v0.08 Relic Cache sprite - painted procedurally with plain PyGame (no Blender needed), 4x supersampled.

  relic_cache - a moss-streaked stone plinth carrying an ornate azure-and-gold reliquary casket with a gem
                clasp; a column of soft light pulses above it and motes of light drift upward (12 frames).
                Opening one gives a specific artifact (payload "artifact_id", see data/artifacts.json).

Usage:  python3 assets_src/scripts/build_v08_relics.py
Writes assets/sprites/pickups/relic_cache_sheet.png and merges the entry into pickups_meta.json.
"""
import json
import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "sprites", "pickups"))
W, H = 100, 116
AX, AY = 50, 84
SS = 4
FRAMES = 12


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def P(x, y):
    return (int(x * SS), int(y * SS))


def poly(s, pts, col, outline=(30, 20, 14), w=1.2):
    pts = [P(*p) for p in pts]
    pygame.draw.polygon(s, col, pts)
    pygame.draw.polygon(s, outline, pts, max(1, int(w * SS)))


def frame(i):
    s = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    t = i / float(FRAMES)
    pulse = 0.5 + 0.5 * math.sin(t * math.tau)
    cx = AX
    # ground shadow
    sh = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 80), (P(cx - 36, AY + 2), (72 * SS, 22 * SS)))
    s.blit(sh, (0, 0))
    # light column behind the casket
    glow = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    for k, (rw, a) in enumerate(((26, 26), (18, 38), (10, 56))):
        a = int(a * (0.6 + 0.4 * pulse))
        pygame.draw.polygon(glow, (255, 232, 150, a), [P(cx - rw * 0.45, 8), P(cx + rw * 0.45, 8), P(cx + rw, AY - 10), P(cx - rw, AY - 10)])
    for r, a in ((34, 34), (24, 52), (14, 80)):
        pygame.draw.circle(glow, (255, 226, 140, int(a * (0.65 + 0.35 * pulse))), P(cx, AY - 22), r * SS)
    s.blit(glow, (0, 0))

    # stone plinth (two-tier octagonal block in 2:1 iso)
    stone, moss = (150, 146, 134), (92, 128, 70)
    def slab(y0, w, h, col):
        top = [(cx, y0 - h // 2), (cx + w, y0), (cx, y0 + h // 2), (cx - w, y0)]
        poly(s, [(cx - w, y0), (cx, y0 + h // 2), (cx, y0 + h // 2 + 9), (cx - w, y0 + 9)], shade(col, 0.82))
        poly(s, [(cx + w, y0), (cx, y0 + h // 2), (cx, y0 + h // 2 + 9), (cx + w, y0 + 9)], shade(col, 0.62))
        poly(s, top, shade(col, 1.12))
    slab(AY - 2, 34, 18, stone)
    slab(AY - 12, 24, 13, shade(stone, 1.06))
    pygame.draw.ellipse(s, moss, (P(cx - 30, AY + 4), (14 * SS, 5 * SS)))
    pygame.draw.ellipse(s, shade(moss, 1.2), (P(cx + 14, AY + 3), (12 * SS, 4 * SS)))

    # casket (hovers one pixel up and down)
    bob = math.sin(t * math.tau) * 1.4
    by = AY - 24 + bob
    blue, gold = (52, 96, 196), (240, 196, 84)
    # body
    poly(s, [(cx - 20, by - 12), (cx, by - 3), (cx, by + 18), (cx - 20, by + 8)], shade(blue, 0.9))
    poly(s, [(cx + 20, by - 12), (cx, by - 3), (cx, by + 18), (cx + 20, by + 8)], shade(blue, 0.62))
    # lid (rounded in two facets) + top
    poly(s, [(cx - 20, by - 12), (cx - 15, by - 21), (cx, by - 14), (cx, by - 3)], shade(blue, 1.05))
    poly(s, [(cx + 20, by - 12), (cx + 15, by - 21), (cx, by - 14), (cx, by - 3)], shade(blue, 0.78))
    poly(s, [(cx - 15, by - 21), (cx, by - 28), (cx + 15, by - 21), (cx, by - 14)], shade(blue, 1.3))
    # gold bands and corner studs
    for sgn in (-1, 1):
        k = 0.95 if sgn < 0 else 0.7
        poly(s, [(cx + sgn * 13, by - 8), (cx + sgn * 17, by - 8), (cx + sgn * 17, by + 11), (cx + sgn * 13, by + 8)], shade(gold, k), w=0.8)
        poly(s, [(cx + sgn * 4, by - 4), (cx + sgn * 8, by - 6), (cx + sgn * 8, by + 13), (cx + sgn * 4, by + 15)], shade(gold, k), w=0.8)
    poly(s, [(cx - 16, by - 20), (cx - 12, by - 22), (cx + 12, by - 22), (cx + 16, by - 20), (cx, by - 13)], shade(gold, 1.0), w=0.8)
    # gem clasp
    gem = (255, 96, 150) if pulse > 0.5 else (240, 70, 130)
    poly(s, [(cx, by - 4), (cx + 5, by + 2), (cx, by + 8), (cx - 5, by + 2)], gem, w=0.9)
    pygame.draw.polygon(s, (255, 214, 232), [P(cx, by - 2), P(cx + 2, by + 2), P(cx, by + 3), P(cx - 2, by + 1)])

    # motes of light drifting up
    rnd = random.Random(11)
    for n in range(9):
        ph = (t + rnd.random()) % 1.0
        mx = cx + rnd.uniform(-20, 20) + math.sin(ph * 6.28 + n) * 3
        my = AY - 26 - ph * 64
        a = int(255 * math.sin(ph * math.pi))
        r = 1.0 + rnd.random() * 1.1
        m = pygame.Surface((12 * SS, 12 * SS), pygame.SRCALPHA)
        pygame.draw.circle(m, (255, 240, 180, a // 3), (6 * SS, 6 * SS), int(r * 2.6 * SS))
        pygame.draw.circle(m, (255, 252, 226, a), (6 * SS, 6 * SS), int(r * SS))
        s.blit(m, (int(mx * SS) - 6 * SS, int(my * SS) - 6 * SS))
    return pygame.transform.smoothscale(s, (W, H))


def main():
    pygame.init()
    pygame.display.set_mode((16, 16))
    sheet = pygame.Surface((W * FRAMES, H), pygame.SRCALPHA)
    for i in range(FRAMES):
        sheet.blit(frame(i), (i * W, 0))
    pygame.image.save(sheet, os.path.join(OUT_DIR, "relic_cache_sheet.png"))
    path = os.path.join(OUT_DIR, "pickups_meta.json")
    with open(path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    meta["relic_cache"] = {"file": "relic_cache_sheet.png", "w": W, "h": H, "frames": FRAMES, "fps": 8.0,
                           "anchor_x": AX, "anchor_y": AY}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print("built relic_cache")
    pygame.quit()


if __name__ == "__main__":
    main()
