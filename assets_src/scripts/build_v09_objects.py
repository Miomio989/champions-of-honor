"""
v0.09 adventure-object sprites - painted procedurally with plain PyGame (4x supersampled, same projection and
Canvas helpers as build_v07_mines.py).  Structures use the 224x204 canvas with the anchor at (112, 136).

  drill_yard        Warden's Drill Yard    sand ring, two straw dummies, a spear rack and a lion banner  (+1 Attack)
  bulwark_monument  Shieldwall Monument    stepped plinth and a tall slab carved with a kite shield      (+1 Defense)
  observatory       Starwatch Observatory  round stone tower, brass dome, slit and a long telescope      (+1 Knowledge)
  archer_lodge      Marchwarden Lodge      green-roofed timber lodge, archery butt, hay                  (recruit archers)
  griffin_aerie     Skyrider Aerie         rock crag with a woven nest, eggs and a perched griffin       (recruit griffins)
  waystone          Pathmaker's Waystone   ring of standing stones round a glowing rune pillar, 12 frames (teleporter pair)
  trading_post      Wayfarer's Trading Post striped awning, crates, barrels, scales                      (trade resources)
  merchant_wagon    Merchant Wagon         (pickup, 100x100) tilted covered wagon with a broken wheel and a crate

Usage:  python3 assets_src/scripts/build_v09_objects.py   (COH_ONLY=waystone,... to limit)
"""
import json
import math
import os
import random
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pygame
import build_v07_mines as M
from build_v07_mines import Canvas, SS, shade, mix, planks, stones, shingles, post, log_x

ROOT = os.path.normpath(os.path.join(M.HERE, "..", ".."))
STRUCT = os.path.join(ROOT, "assets", "sprites", "structures")
PICK = os.path.join(ROOT, "assets", "sprites", "pickups")
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))
FRAMES = 12


def cylinder(c, x, y, z0, z1, r, col, tex=None, rr=None):
    """Upright cylinder centred on world (x, y)."""
    rr = rr or r
    n = 30
    bot = [c.P(x + math.cos(a) * r, y + math.sin(a) * rr, z0) for a in [i * math.tau / n for i in range(n)]]
    top = [c.P(x + math.cos(a) * r, y + math.sin(a) * rr, z1) for a in [i * math.tau / n for i in range(n)]]
    # side: shaded in vertical strips (light from the upper left)
    for i in range(n):
        a = i * math.tau / n
        if math.sin(a) < -0.05 and math.cos(a) > -0.6 and False:
            continue
        j = (i + 1) % n
        am = a + math.pi / n
        if math.sin(am) < 0:        # back half is hidden by the top
            continue
        k = 0.62 + 0.55 * (0.5 - 0.5 * math.cos(am - 2.4))
        c.poly([bot[i], bot[j], top[j], top[i]], shade(col, k))
    if tex:
        pass
    c.poly(top, shade(col, 1.2), shade(col, 0.45))
    return top


def dome(c, x, y, z, r, col):
    px, py = c.P(x, y, z)
    R = r * SS
    pygame.draw.ellipse(c.s, shade(col, 0.4), (px - R - SS, py - R - SS, 2 * R + 2 * SS, R * 2 + 2 * SS))
    lay = pygame.Surface((int(2 * R) + 4, int(R) + 4), pygame.SRCALPHA)
    for i in range(12):
        k = 1.0 - i / 12.0
        f = 0.55 + 0.75 * (1 - k)
        pygame.draw.ellipse(lay, shade(col, f) + (255,), (R * (1 - k * 0.8) - R * 0.25 * (1 - k) + 2, R * (1 - k) * 0.6, 2 * R * k * 0.82 + R * 0.1, 2 * R * k))
    # clip to upper half
    lay2 = pygame.Surface((int(2 * R) + 4, int(R) + 4), pygame.SRCALPHA)
    lay2.blit(lay, (0, 0))
    c.s.blit(lay2, (px - R - 2, py - R))


# ------------------------------------------------------------------ DRILL YARD
def drill_yard():
    c = Canvas(31)
    c.shadow(0.2, 0.2, 110, 36)
    c.iso_ellipse(0.2, 0.2, 0, 1.55, 1.55, (170, 134, 86))
    c.iso_ellipse(0.2, 0.2, 0, 1.3, 1.3, (208, 176, 122))
    rng = c.rng
    for _ in range(90):
        px, py = c.P(rng.uniform(-1, 1.4), rng.uniform(-1, 1.4), 0)
        pygame.draw.circle(c.s, rng.choice([(230, 204, 150), (186, 150, 98), (216, 186, 134)]), (px, py), rng.randint(1, 2) * SS // 2)
    # fence posts along the back
    for i in range(6):
        post(c, -1.0 + i * 0.42, -1.0 + i * 0.0 - 0.12 * i * 0, 0, 22, 0.05, (110, 74, 44))
    c.poly([c.P(-1.0, -1.0, 17), c.P(1.5, -1.0, 17), c.P(1.5, -1.0, 13), c.P(-1.0, -1.0, 13)], (136, 92, 54), (70, 46, 28))
    # straw dummies
    for (dx_, dy_, tilt) in ((-0.1, -0.3, 0.0), (0.7, -0.25, 1.0)):
        x0, y0 = c.P(dx_, dy_, 0)
        x1, y1 = c.P(dx_, dy_, 46)
        pygame.draw.line(c.s, (96, 64, 38), (x0, y0), (x1, y1), 4 * SS)
        arm0, arm1 = c.P(dx_ - 0.35, dy_ + 0.35, 38), c.P(dx_ + 0.35, dy_ - 0.35, 38)
        pygame.draw.line(c.s, (110, 74, 44), arm0, arm1, 3 * SS)
        bx, by = c.P(dx_, dy_, 30)
        pygame.draw.ellipse(c.s, (92, 70, 40), (bx - 11 * SS, by - 18 * SS, 22 * SS, 30 * SS))
        pygame.draw.ellipse(c.s, (214, 180, 96), (bx - 10 * SS, by - 19 * SS, 20 * SS, 28 * SS))
        pygame.draw.line(c.s, (160, 120, 60), (bx - 8 * SS, by - 8 * SS), (bx + 8 * SS, by - 6 * SS), SS)
        hx, hy = c.P(dx_, dy_, 52)
        pygame.draw.circle(c.s, (96, 70, 40), (hx, hy), 8 * SS)
        pygame.draw.circle(c.s, (222, 190, 112), (hx, hy), 7 * SS)
        pygame.draw.circle(c.s, (60, 40, 28), (hx - 2 * SS, hy - SS), SS)
        pygame.draw.circle(c.s, (60, 40, 28), (hx + 3 * SS, hy - SS), SS)
        # a wooden sword stuck in the dummy
        pygame.draw.line(c.s, (170, 120, 70), (bx + 8 * SS, by - 12 * SS), (bx + (22 if tilt else -22) * SS, by - 26 * SS), 2 * SS)
    # spear rack
    c.box(-1.2, 0.5, -0.8, 0.9, 0, 6, (110, 76, 46), tex_side=planks((70, 46, 28), 2, True, 4, 4))
    for i in range(4):
        a, b = c.P(-1.15 + i * 0.1, 0.55 + i * 0.09, 5), c.P(-0.95 + i * 0.1, 0.5 + i * 0.09, 62)
        pygame.draw.line(c.s, (126, 90, 54), a, b, 2 * SS)
        c.poly([(b[0] - 3 * SS, b[1] + 3 * SS), (b[0], b[1] - 12 * SS), (b[0] + 3 * SS, b[1] + 3 * SS)], (206, 212, 224), (70, 76, 90))
    # banner pole with a gold lion on azure
    a, b = c.P(1.3, 0.3, 0), c.P(1.3, 0.3, 92)
    pygame.draw.line(c.s, (90, 60, 36), a, b, 3 * SS)
    c.poly([(b[0], b[1]), (b[0] + 30 * SS, b[1] + 4 * SS), (b[0] + 30 * SS, b[1] + 40 * SS), (b[0] + 15 * SS, b[1] + 48 * SS), (b[0], b[1] + 40 * SS)],
           (46, 94, 200), (24, 46, 110))
    pygame.draw.circle(c.s, (238, 198, 92), (b[0] + 15 * SS, b[1] + 20 * SS), 7 * SS)
    c.poly([(b[0] + 11 * SS, b[1] + 14 * SS), (b[0] + 15 * SS, b[1] + 8 * SS), (b[0] + 19 * SS, b[1] + 14 * SS)], (238, 198, 92))
    return c.finish("drill_yard")


# ------------------------------------------------------------------ BULWARK MONUMENT
def bulwark_monument():
    c = Canvas(32)
    c.shadow(0.0, 0.0, 100, 34)
    grey = (150, 150, 156)
    c.box(-1.0, -1.0, 0.9, 0.6, 0, 10, shade(grey, 0.9), tex_side=stones((80, 80, 88), 2, 3))
    c.box(-0.8, -0.8, 0.7, 0.4, 10, 20, grey, tex_side=stones((80, 80, 88), 2, 4))
    c.box(-0.5, -0.55, 0.4, 0.15, 20, 112, shade(grey, 1.05), tex_side=stones((84, 84, 92), 7, 5))
    # pointed cap
    t = [c.P(-0.5, 0.15, 112), c.P(0.4, 0.15, 112), c.P(-0.05, 0.15, 128)]
    c.face(t, shade(grey, 1.0), None, outline=shade(grey, 0.4))
    c.face([c.P(0.4, 0.15, 112), c.P(0.4, -0.55, 112), c.P(-0.05, -0.2, 128)], shade(grey, 0.68), None, outline=shade(grey, 0.4))
    # carved kite shield on the +y face (azure with gold rim)
    y1 = 0.15
    pts = [(-0.38, 100), (0.28, 100), (0.28, 78), (0.0, 42), (-0.38 + 0.0, 78)]
    pts = [(-0.34, 102), (0.24, 102), (0.24, 78), (-0.05, 40), (-0.34, 78)]
    c.poly([c.P(x, y1, z) for x, z in pts], (236, 196, 88), (120, 88, 30))
    inner = [(-0.29, 97), (0.19, 97), (0.19, 79), (-0.05, 49), (-0.29, 79)]
    c.poly([c.P(x, y1, z) for x, z in inner], (44, 88, 190))
    c.poly([c.P(x, y1, z) for x, z in [(-0.05, 97), (0.19, 97), (0.19, 79), (-0.05, 49)]], (34, 70, 160))
    # gold cross band
    c.poly([c.P(x, y1, z) for x, z in [(-0.29, 82), (0.19, 82), (0.19, 76), (-0.29, 76)]], (236, 196, 88))
    c.poly([c.P(x, y1, z) for x, z in [(-0.08, 97), (-0.02, 97), (-0.02, 52), (-0.08, 52)]], (236, 196, 88))
    # moss + flowers at the base
    rng = c.rng
    for _ in range(14):
        px, py = c.P(rng.uniform(-1.0, 0.9), rng.uniform(0.6, 0.9), rng.uniform(0, 3))
        pygame.draw.circle(c.s, rng.choice([(96, 150, 70), (120, 170, 80)]), (px, py), rng.randint(2, 4) * SS)
    for _ in range(5):
        px, py = c.P(rng.uniform(-0.9, 0.8), rng.uniform(0.62, 0.95), 4)
        pygame.draw.circle(c.s, rng.choice([(250, 240, 200), (240, 130, 150)]), (px, py), 2 * SS)
    # laurel torches at the plinth corners
    for (tx, ty) in ((-1.0, 0.6), (0.9, 0.6)):
        a, b = c.P(tx, ty, 10), c.P(tx, ty, 34)
        pygame.draw.line(c.s, (70, 50, 34), a, b, 3 * SS)
        c.glow(b[0], b[1] - 4 * SS, 10 * SS, (255, 190, 80), alpha=170)
        c.poly([(b[0] - 3 * SS, b[1]), (b[0], b[1] - 12 * SS), (b[0] + 3 * SS, b[1])], (255, 170, 60))
    return c.finish("bulwark_monument")


# ------------------------------------------------------------------ OBSERVATORY
def observatory():
    c = Canvas(33)
    c.shadow(0.0, 0.0, 100, 34)
    stone = (200, 190, 168)
    cylinder(c, -0.1, -0.1, 0, 8, 0.95, shade(stone, 0.8))
    cylinder(c, -0.1, -0.1, 8, 84, 0.72, stone)
    # stone courses
    for z in range(20, 84, 12):
        a = [c.P(-0.1 + math.cos(t) * 0.72, -0.1 + math.sin(t) * 0.72, z) for t in [i * math.pi / 14 for i in range(0, 15)]]
        pygame.draw.lines(c.s, shade(stone, 0.55), False, a, SS)
    # slit windows (dark) with glow
    for z, ang in ((30, 0.6), (56, 1.15)):
        px, py = c.P(-0.1 + math.cos(ang) * 0.72, -0.1 + math.sin(ang) * 0.72, z)
        pygame.draw.rect(c.s, (30, 26, 40), (px - 3 * SS, py - 8 * SS, 6 * SS, 16 * SS))
        c.glow(px, py, 8 * SS, (140, 180, 255), alpha=70, steps=4)
    # door
    px, py = c.P(-0.1 + math.cos(1.9) * 0.72, -0.1 + math.sin(1.9) * 0.72, 0)
    pygame.draw.ellipse(c.s, (92, 62, 38), (px - 8 * SS, py - 26 * SS, 16 * SS, 30 * SS))
    # gallery ring + brass dome
    cylinder(c, -0.1, -0.1, 84, 90, 0.82, (120, 96, 60))
    dome(c, -0.1, -0.1, 90, 26, (214, 168, 70))
    px, py = c.P(-0.1, -0.1, 92)
    # open slot with telescope
    pygame.draw.polygon(c.s, (30, 26, 44), [(px + 2 * SS, py - 4 * SS), (px + 14 * SS, py - 18 * SS), (px + 8 * SS, py - 24 * SS), (px - 2 * SS, py - 12 * SS)])
    a, b = (px + 2 * SS, py - 8 * SS), (px + 44 * SS, py - 46 * SS)
    pygame.draw.line(c.s, (92, 64, 28), a, b, 9 * SS)
    pygame.draw.line(c.s, (230, 186, 84), a, b, 6 * SS)
    pygame.draw.line(c.s, (255, 236, 160), (a[0], a[1] - 2 * SS), (b[0], b[1] - 2 * SS), SS)
    pygame.draw.circle(c.s, (120, 200, 255), b, 4 * SS)
    # stars
    rng = c.rng
    for _ in range(9):
        sx, sy = px + rng.uniform(-56, 56) * SS, py - rng.uniform(36, 70) * SS
        c.glow(sx, sy, 5 * SS, (255, 244, 180), alpha=190, steps=4)
        pygame.draw.circle(c.s, (255, 255, 230), (sx, sy), SS)
    return c.finish("observatory")


# ------------------------------------------------------------------ ARCHER LODGE
def archer_lodge():
    c = Canvas(34)
    c.shadow(0.0, 0.0, 112, 38)
    c.iso_ellipse(0.1, 0.1, 0, 1.8, 1.55, (96, 140, 70))
    c.iso_ellipse(0.0, 0.0, 0, 1.45, 1.2, (112, 156, 82))
    wood = (140, 96, 58)
    c.box(-0.85, -0.85, 0.5, 0.25, 0, 42, wood, tex_side=planks((88, 58, 34), 8, True, 30, 6))
    # door + window
    c.face([c.P(-0.3, 0.25, 30), c.P(0.1, 0.25, 30), c.P(0.1, 0.25, 0), c.P(-0.3, 0.25, 0)], (70, 46, 28), None, grad=0.3)
    c.face([c.P(0.5, -0.4, 30), c.P(0.5, -0.1, 30), c.P(0.5, -0.1, 18), c.P(0.5, -0.4, 18)], (255, 214, 120), None)
    # green shingled roof, ridge along x
    zr, zt, ov = 42, 82, 0.18
    xa, xb = -0.85 - ov, 0.5 + ov
    ya, ym, yb = -1.05, -0.3, 0.45
    c.face([c.P(0.5, 0.25, zr), c.P(0.5, ym, zt), c.P(0.5, -0.85, zr)], shade(wood, 0.62), planks((70, 46, 26), 7, True, 10, 9))
    c.face([c.P(xa, ya, zr - 2), c.P(xb, ya, zr - 2), c.P(xb, ym, zt), c.P(xa, ym, zt)], (66, 112, 64), shingles((36, 66, 38)), grad=0.1, outline=(30, 56, 32))
    c.face([c.P(xa, ym, zt), c.P(xb, ym, zt), c.P(xb, yb, zr - 2), c.P(xa, yb, zr - 2)], (92, 150, 84), shingles((52, 96, 52)), grad=0.14, outline=(34, 62, 36))
    pygame.draw.line(c.s, (176, 220, 150), c.P(xa, ym, zt), c.P(xb, ym, zt), SS)
    # archery butt (straw target on a stand) at the right
    bx, by = c.P(1.05, -0.35, 26)
    for r, col in ((20, (250, 244, 224)), (16, (200, 48, 44)), (11, (250, 244, 224)), (7, (200, 48, 44)), (3, (240, 196, 70))):
        pygame.draw.ellipse(c.s, col, (bx - r * SS * 0.8, by - r * SS, r * SS * 1.6, r * SS * 2), 0)
    pygame.draw.ellipse(c.s, (70, 50, 30), (bx - 16 * SS, by - 20 * SS, 32 * SS, 40 * SS), SS)
    for (ax_, ay_) in ((3, 3), (-6, -5), (8, -8)):
        a = (bx + ax_ * SS, by + ay_ * SS)
        pygame.draw.line(c.s, (140, 100, 60), a, (a[0] - 22 * SS, a[1] - 7 * SS), 2 * SS)
        c.poly([(a[0] - 22 * SS, a[1] - 7 * SS), (a[0] - 30 * SS, a[1] - 9 * SS), (a[0] - 26 * SS, a[1] - 3 * SS)], (60, 160, 90))
    for x_ in (-0.2, 0.2):
        a, b = c.P(1.05 + x_, -0.35, 0), c.P(1.05 + x_ * 0.3, -0.35, 22)
        pygame.draw.line(c.s, (96, 66, 38), a, b, 3 * SS)
    # hay bales + banner
    for (hx, hy, hz) in ((-1.1, 0.55, 0), (-0.75, 0.75, 0), (-0.95, 0.65, 13)):
        c.box(hx - 0.2, hy - 0.15, hx + 0.2, hy + 0.15, hz, hz + 13, (222, 188, 96), tex_side=planks((176, 140, 62), 1, False, 6, 3), top_col=(236, 206, 118))
    a, b = c.P(0.85, 0.85, 0), c.P(0.85, 0.85, 76)
    pygame.draw.line(c.s, (90, 60, 36), a, b, 3 * SS)
    c.poly([b, (b[0] + 24 * SS, b[1] + 8 * SS), (b[0] + 18 * SS, b[1] + 18 * SS), (b[0] + 24 * SS, b[1] + 30 * SS), (b[0], b[1] + 24 * SS)], (60, 150, 84), (28, 72, 40))
    return c.finish("archer_lodge")


# ------------------------------------------------------------------ GRIFFIN AERIE
def griffin_aerie():
    c = Canvas(35)
    c.shadow(0.0, 0.0, 110, 38)
    rock = (150, 136, 118)
    c.iso_ellipse(0.0, 0.1, 0, 1.6, 1.4, (112, 100, 86))
    for (px, py, r, col) in ((-0.9, 0.5, 40, shade(rock, 0.85)), (0.8, 0.5, 38, shade(rock, 0.9)), (-0.5, 0.9, 30, rock),
                             (0.0, 0.7, 52, rock), (-0.7, 0.0, 52, shade(rock, 0.95)), (0.5, -0.1, 50, shade(rock, 1.0)),
                             (-0.2, -0.3, 62, shade(rock, 1.05))):
        x, y = c.P(px, py, 0)
        c.rock(x, y - r * 0.2 * SS, r, col, n=9, flat=0.78)
    # upper crag
    for (px, py, z, r, k) in ((-0.2, -0.1, 34, 44, 1.1), (0.15, 0.0, 52, 34, 1.15), (-0.35, -0.2, 62, 30, 1.2)):
        x, y = c.P(px, py, z)
        c.rock(x, y, r, shade(rock, k), n=9, flat=0.8)
    # nest ring of branches
    nx, ny = c.P(-0.12, -0.08, 82)
    pygame.draw.ellipse(c.s, (60, 40, 26), (nx - 34 * SS, ny - 12 * SS, 68 * SS, 26 * SS))
    pygame.draw.ellipse(c.s, (150, 104, 62), (nx - 31 * SS, ny - 11 * SS, 62 * SS, 22 * SS))
    pygame.draw.ellipse(c.s, (96, 66, 40), (nx - 24 * SS, ny - 8 * SS, 48 * SS, 15 * SS))
    rng = c.rng
    for _ in range(26):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(18, 32)
        p1 = (nx + math.cos(a) * r * SS, ny + math.sin(a) * r * 0.36 * SS)
        p2 = (p1[0] + rng.uniform(-9, 9) * SS, p1[1] + rng.uniform(-3, 3) * SS)
        pygame.draw.line(c.s, rng.choice([(176, 128, 78), (120, 84, 50), (200, 150, 96)]), p1, p2, SS)
    # eggs
    for (ex, ey) in ((-12, 0), (6, 3)):
        pygame.draw.ellipse(c.s, (150, 140, 120), (nx + (ex - 7) * SS, ny + (ey - 9) * SS, 14 * SS, 17 * SS))
        pygame.draw.ellipse(c.s, (240, 232, 206), (nx + (ex - 6) * SS, ny + (ey - 9) * SS, 12 * SS, 15 * SS))
        pygame.draw.ellipse(c.s, (255, 255, 244), (nx + (ex - 4) * SS, ny + (ey - 7) * SS, 4 * SS, 5 * SS))
    # perched griffin
    gx_, gy_ = nx + 18 * SS, ny - 22 * SS
    pygame.draw.ellipse(c.s, (92, 62, 30), (gx_ - 22 * SS, gy_ - 6 * SS, 44 * SS, 28 * SS))
    pygame.draw.ellipse(c.s, (186, 132, 62), (gx_ - 20 * SS, gy_ - 6 * SS, 40 * SS, 26 * SS))
    c.poly([(gx_ - 14 * SS, gy_ - 2 * SS), (gx_ - 42 * SS, gy_ - 34 * SS), (gx_ - 28 * SS, gy_ - 6 * SS)], (214, 168, 90), (110, 76, 34))
    c.poly([(gx_ - 6 * SS, gy_ - 4 * SS), (gx_ - 24 * SS, gy_ - 42 * SS), (gx_ - 18 * SS, gy_ - 4 * SS)], (236, 196, 120), (110, 76, 34))
    pygame.draw.circle(c.s, (96, 64, 30), (gx_ + 14 * SS, gy_ - 14 * SS), 11 * SS)
    pygame.draw.circle(c.s, (248, 244, 232), (gx_ + 14 * SS, gy_ - 14 * SS), 10 * SS)
    c.poly([(gx_ + 20 * SS, gy_ - 18 * SS), (gx_ + 36 * SS, gy_ - 12 * SS), (gx_ + 21 * SS, gy_ - 7 * SS)], (250, 200, 60), (120, 80, 20))
    pygame.draw.circle(c.s, (30, 24, 18), (gx_ + 18 * SS, gy_ - 16 * SS), 2 * SS)
    # golden banner on a crag pole
    a, b = c.P(0.9, 0.4, 0), c.P(0.9, 0.4, 104)
    pygame.draw.line(c.s, (90, 60, 36), a, b, 3 * SS)
    c.poly([b, (b[0] + 26 * SS, b[1] + 8 * SS), (b[0] + 20 * SS, b[1] + 20 * SS), (b[0] + 26 * SS, b[1] + 32 * SS), (b[0], b[1] + 26 * SS)], (240, 200, 80), (130, 90, 24))
    return c.finish("griffin_aerie")


# ------------------------------------------------------------------ TRADING POST
def barrel(c, x, y, z, r=0.2, h=24, col=(140, 96, 58)):
    cylinder(c, x, y, z, z + h, r, col)
    for k in (0.25, 0.75):
        zz = z + h * k
        pts = [c.P(x + math.cos(a) * r, y + math.sin(a) * r, zz) for a in [i * math.pi / 12 for i in range(0, 13)]]
        pygame.draw.lines(c.s, (60, 60, 70), False, pts, 2 * SS)


def trading_post():
    c = Canvas(36)
    c.shadow(0.0, 0.0, 112, 38)
    c.iso_ellipse(0.1, 0.1, 0, 1.75, 1.5, (170, 138, 92))
    c.iso_ellipse(0.0, 0.0, 0, 1.4, 1.15, (200, 170, 118))
    wood = (146, 102, 62)
    # back wall + counter
    c.box(-0.85, -0.85, 0.5, -0.55, 0, 52, wood, tex_side=planks((88, 58, 34), 8, True, 24, 8))
    c.box(-0.85, -0.2, 0.5, 0.2, 0, 22, shade(wood, 1.1), tex_side=planks((88, 58, 34), 6, True, 16, 9), top_col=(196, 150, 96))
    for x_, col in ((-0.7, (200, 60, 52)), (-0.4, (244, 232, 204)), (-0.1, (200, 60, 52)), (0.2, (244, 232, 204))):
        pass
    # posts and striped awning
    for (px_, py_) in ((-0.85, 0.2), (0.5, 0.2)):
        post(c, px_, py_, 0, 62, 0.06, (100, 68, 40))
    n = 6
    xa, xb = -0.95, 0.6
    for i in range(n):
        x0 = xa + (xb - xa) * i / n
        x1 = xa + (xb - xa) * (i + 1) / n
        col = (206, 62, 54) if i % 2 == 0 else (246, 236, 208)
        c.poly([c.P(x0, -0.7, 74), c.P(x1, -0.7, 74), c.P(x1, 0.45, 56), c.P(x0, 0.45, 56)], col, shade(col, 0.5))
        c.poly([c.P(x0, 0.45, 56), c.P(x1, 0.45, 56), c.P(x1, 0.45, 48), c.P(x0, 0.45, 50)], shade(col, 0.82), shade(col, 0.5))
    # goods on the counter: sacks and a scale
    for (sx_, sy_, col) in ((-0.65, 0.0, (214, 190, 140)), (-0.45, 0.02, (196, 170, 120))):
        px, py = c.P(sx_, sy_, 22)
        pygame.draw.ellipse(c.s, shade(col, 0.5), (px - 12 * SS, py - 18 * SS, 24 * SS, 24 * SS))
        pygame.draw.ellipse(c.s, col, (px - 11 * SS, py - 18 * SS, 22 * SS, 22 * SS))
        pygame.draw.line(c.s, (110, 80, 50), (px - 5 * SS, py - 17 * SS), (px + 5 * SS, py - 17 * SS), 2 * SS)
    px, py = c.P(0.05, 0.0, 22)
    pygame.draw.line(c.s, (60, 50, 40), (px, py), (px, py - 22 * SS), 2 * SS)
    pygame.draw.line(c.s, (60, 50, 40), (px - 16 * SS, py - 22 * SS), (px + 16 * SS, py - 22 * SS), 2 * SS)
    for sgn in (-1, 1):
        pygame.draw.ellipse(c.s, (230, 190, 80), (px + sgn * 16 * SS - 8 * SS, py - 15 * SS, 16 * SS, 5 * SS))
        pygame.draw.line(c.s, (60, 50, 40), (px + sgn * 16 * SS, py - 22 * SS), (px + sgn * 16 * SS, py - 14 * SS), SS)
    # crates + barrels
    c.box(0.75, -0.7, 1.25, -0.2, 0, 22, (160, 114, 70), tex_side=planks((92, 62, 36), 4, True, 6, 11), top_col=(190, 144, 92))
    c.box(0.85, -0.55, 1.2, -0.25, 22, 40, (176, 128, 80), tex_side=planks((92, 62, 36), 3, True, 6, 12), top_col=(200, 154, 100))
    barrel(c, -1.15, 0.7, 0, 0.24, 26)
    barrel(c, -0.75, 0.9, 0, 0.22, 24, (126, 86, 52))
    # coin sign
    a, b = c.P(1.0, 0.6, 0), c.P(1.0, 0.6, 70)
    pygame.draw.line(c.s, (90, 60, 36), a, b, 3 * SS)
    pygame.draw.circle(c.s, (120, 84, 30), b, 12 * SS)
    pygame.draw.circle(c.s, (240, 200, 82), b, 11 * SS)
    pygame.draw.circle(c.s, (190, 146, 40), b, 7 * SS, SS)
    return c.finish("trading_post")


# ------------------------------------------------------------------ WAYSTONE (animated)
def waystone_frames():
    sheet = pygame.Surface((M.W * FRAMES, M.H), pygame.SRCALPHA)
    for f in range(FRAMES):
        ph = f / float(FRAMES) * math.tau
        c = Canvas(37)
        c.shadow(0.0, 0.0, 84, 30)
        c.iso_ellipse(0.0, 0.0, 0, 1.3, 1.3, (110, 106, 96))
        c.iso_ellipse(0.0, 0.0, 0, 1.0, 1.0, (86, 84, 80))
        pulse = 0.55 + 0.45 * math.sin(ph)
        c.iso_ellipse(0.0, 0.0, 1, 0.85, 0.85, mix((60, 70, 96), (110, 220, 255), 0.25 + 0.35 * pulse))
        stone = (156, 152, 146)
        order = []
        for i in range(5):
            a = i * math.tau / 5 + 0.4
            order.append((math.sin(a) * 1.0 + math.cos(a) * 1.0, a))
        for _, a in sorted(order):
            x, y = math.cos(a) * 0.95, math.sin(a) * 0.95
            h = 44 + 8 * math.sin(a * 3)
            c.box(x - 0.17, y - 0.14, x + 0.17, y + 0.14, 0, h, stone, tex_side=stones((84, 82, 80), 3, int(a * 10)))
            px, py = c.P(x, y, h * 0.6)
            c.glow(px, py, 8 * SS, (110, 210, 255), alpha=int(40 + 50 * pulse), steps=4)
        # central rune pillar
        c.box(-0.26, -0.2, 0.26, 0.2, 0, 84, shade(stone, 1.1), tex_side=stones((88, 86, 84), 6, 9))
        top = [c.P(-0.26, -0.2, 84), c.P(0.26, -0.2, 84), c.P(0.26, 0.2, 84), c.P(-0.26, 0.2, 84)]
        c.poly([(top[0][0], top[0][1]), (top[1][0], top[1][1]), c.P(0.0, 0.0, 100)], shade(stone, 1.2), shade(stone, 0.4))
        c.poly([c.P(-0.26, 0.2, 84), c.P(0.26, 0.2, 84), c.P(0.0, 0.0, 100)], shade(stone, 0.95), shade(stone, 0.4))
        # glowing spiral on the +y face
        spiral = []
        for i in range(46):
            t = i / 45.0
            a = t * 3.2 * math.pi
            r = 0.04 + t * 0.16
            spiral.append(c.P(math.cos(a) * r, 0.2, 52 + math.sin(a) * r * 90))
        glowc = mix((90, 190, 255), (230, 252, 255), pulse)
        c.glow(*c.P(0.0, 0.2, 52), r=24 * SS, col=(90, 190, 255), alpha=int(80 + 80 * pulse))
        pygame.draw.lines(c.s, glowc, False, spiral, 3 * SS)
        # rising motes
        for k in range(7):
            tt = (f / float(FRAMES) + k / 7.0) % 1.0
            mx, my = c.P(math.cos(k * 2.4) * 0.4 * (1 - tt * 0.6), math.sin(k * 2.4) * 0.4 * (1 - tt * 0.6), 20 + tt * 110)
            c.glow(mx, my, 5 * SS, (150, 230, 255), alpha=int(220 * (1 - tt)), steps=4)
            pygame.draw.circle(c.s, (235, 252, 255), (mx, my), SS)
        sheet.blit(c.finish_surface(), (f * M.W, 0))
    pygame.image.save(sheet, os.path.join(STRUCT, "waystone_sheet.png"))


def _finish_surface(self):
    return pygame.transform.smoothscale(self.s, (M.W, M.H))


Canvas.finish_surface = _finish_surface


# ------------------------------------------------------------------ MERCHANT WAGON (pickup 100x100)
def merchant_wagon():
    ow, oh, oax, oay = M.W, M.H, M.AX, M.AY
    M.W, M.H, M.AX, M.AY = 100, 100, 50, 66
    try:
        c = Canvas(38)
        c.shadow(0.0, 0.0, 44, 15, alpha=90)
        # bed
        c.box(-0.55, -0.32, 0.5, 0.32, 8, 17, (150, 104, 62), tex_side=planks((90, 60, 34), 6, True, 10, 3), top_col=(176, 128, 80))
        # tilted tarp arch (cream) on the near side
        for i in range(8):
            x0 = -0.5 + i * 0.13
            x1 = x0 + 0.13
            col = (232, 220, 188) if i % 2 == 0 else (214, 200, 164)
            c.poly([c.P(x0, -0.3, 17), c.P(x1, -0.3, 17), c.P(x1, -0.25, 46 - abs(i - 3.5) * 2), c.P(x0, -0.25, 46 - abs(i - 3.5) * 2)], col, shade(col, 0.6))
            c.poly([c.P(x0, 0.3, 17), c.P(x1, 0.3, 17), c.P(x1, 0.25, 44 - abs(i - 3.5) * 2), c.P(x0, 0.25, 44 - abs(i - 3.5) * 2)], shade(col, 1.05), shade(col, 0.6))
        # dark open back of the tarp + crate spilling out
        c.face([c.P(-0.5, 0.3, 17), c.P(-0.5, -0.3, 17), c.P(-0.5, -0.25, 40), c.P(-0.5, 0.25, 40)], (50, 40, 36), None)
        c.box(0.55, 0.0, 0.85, 0.3, 0, 12, (176, 128, 80), tex_side=planks((92, 62, 36), 3, True, 4, 5), top_col=(200, 154, 100))
        px, py = c.P(0.7, 0.15, 12)
        pygame.draw.circle(c.s, (240, 200, 82), (px, py - 2 * SS), 4 * SS)
        pygame.draw.circle(c.s, (190, 146, 40), (px, py - 2 * SS), 2 * SS)
        # wheels: near one intact, far one broken and leaning
        wx, wy = c.P(0.0, 0.34, 11)
        R = 12 * SS
        pygame.draw.ellipse(c.s, (70, 46, 28), (wx - R, wy - R, 2 * R, 2 * R), 3 * SS)
        for k in range(8):
            a = k * math.pi / 4
            pygame.draw.line(c.s, (110, 74, 44), (wx, wy), (wx + math.cos(a) * R, wy + math.sin(a) * R), SS)
        pygame.draw.circle(c.s, (60, 40, 26), (wx, wy), 3 * SS)
        lx, ly = c.P(0.45, 0.62, 3)
        pygame.draw.ellipse(c.s, (70, 46, 28), (lx - 12 * SS, ly - 5 * SS, 24 * SS, 10 * SS), 2 * SS)
        pygame.draw.line(c.s, (110, 74, 44), (lx - 10 * SS, ly), (lx + 10 * SS, ly), SS)
        # shaft
        a, b = c.P(0.5, -0.1, 12), c.P(1.25, 0.3, 4)
        pygame.draw.line(c.s, (96, 66, 38), a, b, 3 * SS)
        out = pygame.transform.smoothscale(c.s, (M.W, M.H))
        pygame.image.save(out, os.path.join(PICK, "merchant_wagon.png"))
    finally:
        M.W, M.H, M.AX, M.AY = ow, oh, oax, oay


BUILDERS = {"drill_yard": drill_yard, "bulwark_monument": bulwark_monument, "observatory": observatory,
            "archer_lodge": archer_lodge, "griffin_aerie": griffin_aerie, "trading_post": trading_post}
FLAGS = {"drill_yard": (-4, 100), "bulwark_monument": (-30, 80), "observatory": (-40, 110), "archer_lodge": (-20, 100),
         "griffin_aerie": (30, 90), "trading_post": (-20, 100), "waystone": (0, 90)}


def merge_meta():
    for folder, name, entries in (
        (STRUCT, "structures_meta.json",
         {**{k: {"file": k + ".png", "w": M.W, "h": M.H, "frames": 1, "anchor_x": M.AX, "anchor_y": M.AY} for k in BUILDERS},
          "waystone": {"file": "waystone_sheet.png", "w": M.W, "h": M.H, "frames": FRAMES, "fps": 8.0, "anchor_x": M.AX, "anchor_y": M.AY}}),
        (PICK, "pickups_meta.json",
         {"merchant_wagon": {"file": "merchant_wagon.png", "w": 100, "h": 100, "frames": 1, "anchor_x": 50, "anchor_y": 66}}),
    ):
        path = os.path.join(folder, name)
        with open(path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        for k, v in entries.items():
            if not ONLY or k in ONLY:
                v = dict(v)
                if k in FLAGS:
                    v["flag_x"], v["flag_y"] = FLAGS[k]
                meta[k] = v
        with open(path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((16, 16))
    for key, fn in BUILDERS.items():
        if not ONLY or key in ONLY:
            fn()
            print("built", key)
    if not ONLY or "waystone" in ONLY:
        waystone_frames()
        print("built waystone")
    if not ONLY or "merchant_wagon" in ONLY:
        merchant_wagon()
        print("built merchant_wagon")
    merge_meta()
