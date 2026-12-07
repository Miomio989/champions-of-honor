"""
v0.10 adventure-object sprites - procedural PyGame (4x supersampled, same Canvas projection as the v0.07 / v0.09 builders).

  scholar_tower   Scholar's Tower       slender violet-stone tower, blue conical roof, lit windows, orbiting tomes   (teaches a Discipline)
  stables         Wayfarer's Stables    long timber stable with a shingled lean-to roof, hay, trough, horseshoe sign (restores movement)
  war_memorial    Warriors' Barrow      grassy burial mound with a stone doorway, ring of pennant spears, helm cairn (grants experience)

Usage:  python3 assets_src/scripts/build_v10_objects.py   (COH_ONLY=stables,... to limit)
"""
import json
import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pygame
import build_v07_mines as M
from build_v07_mines import Canvas, SS, shade, mix, planks, stones, shingles, post
from build_v09_objects import cylinder, dome, barrel

ROOT = os.path.normpath(os.path.join(M.HERE, "..", ".."))
STRUCT = os.path.join(ROOT, "assets", "sprites", "structures")
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


def cone(c, x, y, z, r, h, col):
    """Conical roof: lit left half, shaded right half, eave ring below."""
    base = [c.P(x + math.cos(a) * r, y + math.sin(a) * r, z) for a in [i * math.pi / 16 for i in range(0, 17)]]
    apex = c.P(x, y, z + h)
    left = [apex] + base[:9]
    right = [apex] + base[8:]
    c.poly(left, shade(col, 1.12), shade(col, 0.45))
    c.poly(right, shade(col, 0.72), shade(col, 0.45))
    for k in (0.3, 0.55, 0.8):          # shingle courses
        ring = [c.P(x + math.cos(a) * r * (1 - k), y + math.sin(a) * r * (1 - k), z + h * k) for a in [i * math.pi / 16 for i in range(0, 17)]]
        pygame.draw.lines(c.s, shade(col, 0.5), False, ring, SS)


def scholar_tower():
    c = Canvas(41)
    c.shadow(0.0, 0.0, 92, 32)
    stone = (170, 162, 196)
    c.iso_ellipse(0.0, 0.0, 0, 1.3, 1.15, (124, 150, 96))
    cylinder(c, 0.0, 0.0, 0, 10, 0.95, shade(stone, 0.75))
    cylinder(c, 0.0, 0.0, 10, 66, 0.68, stone)
    for z in range(22, 66, 11):
        a = [c.P(math.cos(t) * 0.68, math.sin(t) * 0.68, z) for t in [i * math.pi / 14 for i in range(0, 15)]]
        pygame.draw.lines(c.s, shade(stone, 0.55), False, a, SS)
    # windows (warm light) and arched door
    for z, ang in ((30, 0.55), (44, 1.1), (56, 0.8)):
        px, py = c.P(math.cos(ang) * 0.68, math.sin(ang) * 0.68, z)
        pygame.draw.ellipse(c.s, (40, 32, 56), (px - 4 * SS, py - 10 * SS, 8 * SS, 16 * SS))
        c.glow(px, py - 2 * SS, 9 * SS, (255, 214, 110), alpha=110, steps=4)
        pygame.draw.ellipse(c.s, (255, 226, 140), (px - 2.4 * SS, py - 8 * SS, 4.8 * SS, 12 * SS))
    px, py = c.P(math.cos(1.95) * 0.68, math.sin(1.95) * 0.68, 0)
    pygame.draw.ellipse(c.s, (70, 44, 30), (px - 9 * SS, py - 28 * SS, 18 * SS, 34 * SS))
    pygame.draw.ellipse(c.s, (118, 78, 48), (px - 7 * SS, py - 25 * SS, 14 * SS, 30 * SS))
    # balcony ring + roof
    cylinder(c, 0.0, 0.0, 66, 71, 0.86, (128, 118, 156))
    cone(c, 0.0, 0.0, 71, 0.8, 42, (74, 92, 196))
    px, py = c.P(0.0, 0.0, 113)
    pygame.draw.line(c.s, (240, 200, 90), (px, py), (px, py - 14 * SS), 2 * SS)
    c.glow(px, py - 16 * SS, 8 * SS, (255, 232, 140), alpha=200, steps=4)
    pygame.draw.circle(c.s, (255, 244, 190), (px, py - 15 * SS), 3 * SS)
    # orbiting tomes
    rng = c.rng
    for i in range(4):
        a = i * math.tau / 4 + 0.5
        bx, by = c.P(math.cos(a) * 1.15, math.sin(a) * 0.95, 46 + 12 * math.sin(a * 2))
        col = [(160, 48, 52), (48, 110, 170), (60, 140, 84), (190, 140, 50)][i]
        c.glow(bx, by, 14 * SS, (255, 236, 160), alpha=70, steps=4)
        pygame.draw.polygon(c.s, shade(col, 0.5), [(bx - 11 * SS, by - 6 * SS), (bx + 9 * SS, by - 8 * SS), (bx + 11 * SS, by + 6 * SS), (bx - 9 * SS, by + 8 * SS)])
        pygame.draw.polygon(c.s, col, [(bx - 10 * SS, by - 6 * SS), (bx + 8 * SS, by - 7 * SS), (bx + 10 * SS, by + 4 * SS), (bx - 8 * SS, by + 6 * SS)])
        pygame.draw.line(c.s, (246, 232, 190), (bx - 8 * SS, by + 6 * SS), (bx + 10 * SS, by + 5 * SS), SS)
    # bookshelf cart + banner
    c.box(0.7, 0.55, 1.15, 0.9, 0, 18, (126, 88, 54), tex_side=planks((78, 52, 30), 3, True, 6, 5), top_col=(176, 136, 90))
    return c.finish("scholar_tower")


def stables():
    c = Canvas(42)
    c.shadow(0.0, 0.0, 112, 36)
    c.iso_ellipse(0.0, 0.1, 0, 1.75, 1.45, (160, 132, 88))
    wood = (150, 104, 64)
    # back wall and side wall of the long shed
    c.box(-1.2, -0.95, 1.2, -0.7, 0, 52, wood, tex_side=planks((88, 58, 34), 12, True, 30, 7))
    c.box(-1.2, -0.95, -0.95, 0.5, 0, 52, shade(wood, 0.95), tex_side=planks((88, 58, 34), 6, True, 14, 8))
    # stall dividers
    for xx in (-0.35, 0.45):
        c.box(xx, -0.7, xx + 0.07, 0.35, 0, 30, (126, 88, 54), tex_side=planks((78, 52, 30), 3, True, 4, 9))
    # lean-to roof (sloped planes)
    shing = (122, 66, 48)
    front_l, front_r = c.P(-1.3, 0.62, 66), c.P(1.35, 0.62, 66)
    back_r, back_l = c.P(1.35, -1.05, 92), c.P(-1.3, -1.05, 92)
    c.face([front_l, front_r, back_r, back_l], shing, shingles(shade(shing, 0.55), 6), grad=0.12, outline=shade(shing, 0.4))
    side = [c.P(-1.3, 0.62, 66), c.P(-1.3, -1.05, 92), c.P(-1.3, -1.05, 86), c.P(-1.3, 0.62, 60)]
    c.poly(side, shade(shing, 0.7), shade(shing, 0.4))
    for xx in (-1.2, 1.25):             # front posts
        post(c, xx, 0.52, 0, 66, 0.07, (100, 68, 40))
    post(c, 0.0, 0.52, 0, 62, 0.06, (100, 68, 40))
    # horses' hint: two warm silhouettes in the dark stalls
    for hx in (-0.75, 0.05, 0.85):
        px, py = c.P(hx, -0.2, 18)
        pygame.draw.ellipse(c.s, (64, 38, 24), (px - 12 * SS, py - 14 * SS, 24 * SS, 16 * SS))
        pygame.draw.polygon(c.s, (64, 38, 24), [(px + 6 * SS, py - 8 * SS), (px + 16 * SS, py - 24 * SS), (px + 22 * SS, py - 20 * SS), (px + 14 * SS, py - 4 * SS)])
        pygame.draw.circle(c.s, (230, 200, 150), (px + 18 * SS, py - 20 * SS), SS)
    # hay bales, trough, rail
    for (x_, y_, z_) in ((0.85, 0.85, 0), (1.25, 0.8, 0), (1.05, 0.82, 18)):
        c.box(x_ - 0.22, y_ - 0.16, x_ + 0.22, y_ + 0.16, z_, z_ + 18, (214, 184, 88), tex_side=planks((156, 126, 50), 4, False, 20, int(x_ * 10 + z_)), top_col=(232, 204, 110))
    c.box(-1.1, 0.85, -0.2, 1.1, 0, 12, (126, 88, 54), tex_side=planks((78, 52, 30), 2, True, 4, 3), top_col=(70, 120, 150))
    for xx in (-1.0, 0.1):
        post(c, xx, 0.8, 0, 22, 0.05, (100, 68, 40))
    c.poly([c.P(-1.05, 0.78, 22), c.P(0.15, 0.78, 22), c.P(0.15, 0.78, 18), c.P(-1.05, 0.78, 18)], (136, 92, 54), (70, 46, 28))
    # horseshoe sign
    a, b = c.P(1.5, 0.3, 0), c.P(1.5, 0.3, 74)
    pygame.draw.line(c.s, (90, 60, 36), a, b, 3 * SS)
    pygame.draw.arc(c.s, (60, 60, 70), (b[0] - 11 * SS, b[1] - 6 * SS, 22 * SS, 22 * SS), math.radians(-30), math.radians(210), 4 * SS)
    pygame.draw.arc(c.s, (200, 204, 214), (b[0] - 11 * SS, b[1] - 6 * SS, 22 * SS, 22 * SS), math.radians(-30), math.radians(210), 2 * SS)
    return c.finish("stables")


def war_memorial():
    c = Canvas(43)
    c.shadow(0.0, 0.1, 106, 36)
    c.iso_ellipse(0.0, 0.1, 0, 1.75, 1.5, (112, 150, 84))
    # the barrow: a smooth grass mound built from stacked rings
    N = 44
    for k in range(N):
        f = k / float(N)
        rad = 1.55 * math.sqrt(max(0.0, 1.0 - f ** 2.2))
        if rad < 0.05:
            break
        col = mix((70, 118, 56), (150, 196, 98), f ** 0.8)
        c.iso_ellipse(-0.1 - 0.05 * f, -0.15 - 0.05 * f, f * 76, rad, rad * 0.86, col)
    rng = c.rng
    for _ in range(50):
        ang = rng.uniform(0, math.tau)
        rr = rng.uniform(0.2, 1.3)
        zz = 76 * (1 - (rr / 1.55) ** 2.2) ** 0.45
        px, py = c.P(-0.1 + math.cos(ang) * rr, -0.15 + math.sin(ang) * rr * 0.86, zz)
        pygame.draw.line(c.s, rng.choice([(70, 118, 56), (150, 200, 100), (100, 160, 72)]), (px, py), (px + rng.uniform(-2, 2) * SS, py - 4 * SS), SS)
    # stone doorway in the mound face
    c.box(-0.5, 0.15, 0.4, 0.45, 0, 44, (176, 170, 160), tex_side=stones((100, 96, 92), 4, 3), top_col=(196, 190, 180))
    px, py = c.P(-0.05, 0.45, 0)
    pygame.draw.ellipse(c.s, (24, 18, 26), (px - 12 * SS, py - 34 * SS, 24 * SS, 40 * SS))
    c.glow(px, py - 10 * SS, 12 * SS, (150, 200, 255), alpha=120, steps=5)
    # lintel and carved lion
    c.box(-0.6, 0.1, 0.5, 0.5, 44, 52, (196, 188, 174), tex_side=stones((110, 104, 96), 1, 5), top_col=(216, 208, 192))
    pygame.draw.circle(c.s, (214, 176, 80), c.P(-0.05, 0.5, 48), 4 * SS)
    # ring of pennant spears
    for i in range(7):
        a = math.pi * 0.15 + i * math.pi * 1.7 / 6
        x_, y_ = math.cos(a) * 1.5, math.sin(a) * 1.2
        if y_ > 0.55 and abs(x_) < 0.7:
            continue
        b0, b1 = c.P(x_, y_, 0), c.P(x_, y_, 78 + 8 * (i % 2))
        pygame.draw.line(c.s, (110, 76, 46), b0, b1, 2 * SS)
        c.poly([(b1[0] - 2 * SS, b1[1] + 3 * SS), (b1[0], b1[1] - 11 * SS), (b1[0] + 2 * SS, b1[1] + 3 * SS)], (206, 212, 224), (70, 76, 90))
        col = (46, 94, 200) if i % 2 == 0 else (200, 168, 70)
        c.poly([(b1[0], b1[1] + 5 * SS), (b1[0] + 22 * SS, b1[1] + 9 * SS), (b1[0] + 17 * SS, b1[1] + 14 * SS), (b1[0] + 22 * SS, b1[1] + 20 * SS), (b1[0], b1[1] + 18 * SS)], col, shade(col, 0.45))
    # helm cairn on the summit
    top = c.P(-0.15, -0.2, 78)
    for (dx, dy, r) in ((-9, 8, 9), (8, 8, 8), (0, 2, 8)):
        c.rock(top[0] + dx * SS, top[1] + dy * SS, r, (150, 146, 140))
    hx, hy = top[0], top[1] - 6 * SS
    pygame.draw.ellipse(c.s, (70, 76, 92), (hx - 10 * SS, hy - 14 * SS, 20 * SS, 20 * SS))
    pygame.draw.ellipse(c.s, (176, 184, 202), (hx - 8.5 * SS, hy - 13 * SS, 17 * SS, 18 * SS))
    pygame.draw.rect(c.s, (40, 40, 52), (hx - 6 * SS, hy - 5 * SS, 12 * SS, 3 * SS))
    pygame.draw.polygon(c.s, (200, 60, 52), [(hx - SS, hy - 14 * SS), (hx + SS, hy - 14 * SS), (hx + 5 * SS, hy - 26 * SS), (hx - 4 * SS, hy - 22 * SS)])
    return c.finish("war_memorial")


BUILDERS = {"scholar_tower": scholar_tower, "stables": stables, "war_memorial": war_memorial}
FLAGS = {"scholar_tower": (-30, 110), "stables": (-40, 90), "war_memorial": (-20, 90)}


def merge_meta():
    path = os.path.join(STRUCT, "structures_meta.json")
    with open(path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    for k in BUILDERS:
        if not ONLY or k in ONLY:
            meta[k] = {"file": k + ".png", "w": M.W, "h": M.H, "frames": 1, "anchor_x": M.AX, "anchor_y": M.AY,
                       "flag_x": FLAGS[k][0], "flag_y": FLAGS[k][1]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((16, 16))
    for key, fn in BUILDERS.items():
        if not ONLY or key in ONLY:
            fn()
            print("built", key)
    merge_meta()
