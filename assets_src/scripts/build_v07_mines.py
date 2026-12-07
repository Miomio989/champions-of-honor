"""
v0.07 resource mine sprites - painted procedurally with plain PyGame (no Blender needed), 4x supersampled
and smooth-scaled down to the 64px-per-tile isometric grid so the edges stay crisp.

  sawmill         - plank-walled timber shed under a shingled gable roof, circular saw blade, log stack,
                    sawn-plank pile and a sawdust apron.   (+2 Wood / day)
  sulfur_pit      - scorched crater with a glowing ember floor, ring of basalt, brimstone crystal veins,
                    a wooden hoist with a bucket and drifting yellow fumes.   (+1 Sulfur / day)
  gem_quarry      - three stepped terraces of cut grey stone studded with ruby / sapphire / emerald /
                    amethyst / topaz, a timber crane and an ore cart heaped with gems.   (+1 Gems / day)
  crystal_cavern  - a rocky knoll with a timber-framed cave mouth glowing violet from inside, with huge
                    azure / violet / rose mana crystals bursting from the stone.   (+1 Crystal / day)

Same projection as the rest of the game: x right-down (+32,+16 px per tile), y left-down (-32,+16 px),
z up in pixels. Light comes from the upper left (top brightest, +y face lit, +x face in shade).

Usage:  python3 assets_src/scripts/build_v07_mines.py     (COH_ONLY=sawmill,gem_quarry ... to limit)
Writes assets/sprites/structures/<key>.png and merges the entries into structures_meta.json.
"""
import json
import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "sprites", "structures"))
W, H = 224, 204
AX, AY = 112, 136          # anchor: tile centre of the structure on the ground
SS = 4                     # supersampling factor
ONLY = set(filter(None, os.environ.get("COH_ONLY", "").split(",")))


# ----------------------------------------------------------------------------- helpers
def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, seed):
        self.s = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
        self.rng = random.Random(seed)

    # world -> supersampled screen
    def P(self, x, y, z=0.0):
        return ((AX + (x - y) * 32) * SS, (AY + (x + y) * 16 - z) * SS)

    def poly(self, pts, col, outline=None):
        pygame.draw.polygon(self.s, col, pts)
        if outline:
            pygame.draw.polygon(self.s, outline, pts, max(1, SS // 2))

    def face(self, pts, col, tex=None, grad=0.0, outline=None):
        """Fill a polygon with a vertical gradient + texture callback, clipped to the polygon."""
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = int(min(xs)) - 1, int(min(ys)) - 1
        w, h = int(max(xs)) - x0 + 2, int(max(ys)) - y0 + 2
        if w < 2 or h < 2:
            return
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for yy in range(h):
            t = yy / float(h)
            layer.fill(shade(col, 1.0 + grad * (0.5 - t) * 2.0) + (255,), (0, yy, w, 1))
        loc = [(p[0] - x0, p[1] - y0) for p in pts]
        if tex:
            tex(layer, loc)
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), loc)
        layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        self.s.blit(layer, (x0, y0))
        if outline:
            pygame.draw.polygon(self.s, outline, pts, max(1, SS // 2))

    def shadow(self, cx, cy, rx, ry, alpha=95):
        lay = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
        px, py = self.P(cx, cy)
        for i in range(8):
            k = 1.0 - i * 0.09
            pygame.draw.ellipse(lay, (14, 12, 18, int(alpha / 8.0 * 1.3)),
                                (px - rx * k * SS, py - ry * k * SS + 6 * SS, rx * 2 * k * SS, ry * 2 * k * SS))
        self.s.blit(lay, (0, 0))

    def glow(self, px, py, r, col, alpha=120, steps=10):
        r = int(r)
        lay = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        for i in range(steps):
            k = 1.0 - i / float(steps)
            pygame.draw.circle(lay, col + (int(alpha / steps * 1.6),), (r + 2, r + 2), max(1, int(r * k)))
        self.s.blit(lay, (px - r - 2, py - r - 2))

    def iso_ellipse(self, x, y, z, rx, ry, col, outline=None, n=28):
        pts = [self.P(x + math.cos(a) * rx, y + math.sin(a) * ry, z) for a in [i * math.tau / n for i in range(n)]]
        self.poly(pts, col, outline)
        return pts

    def box(self, x0, y0, x1, y1, z0, z1, base, tex_side=None, tex_top=None, top_col=None, edge=True):
        """Textured box: top, +y (left) face and +x (right) face."""
        top = [self.P(x0, y0, z1), self.P(x1, y0, z1), self.P(x1, y1, z1), self.P(x0, y1, z1)]
        left = [self.P(x0, y1, z1), self.P(x1, y1, z1), self.P(x1, y1, z0), self.P(x0, y1, z0)]
        right = [self.P(x1, y1, z1), self.P(x1, y0, z1), self.P(x1, y0, z0), self.P(x1, y1, z0)]
        ol = shade(base, 0.42) if edge else None
        self.face(left, shade(base, 1.0), tex_side, grad=0.10, outline=ol)
        self.face(right, shade(base, 0.68), tex_side, grad=0.10, outline=ol)
        self.face(top, top_col or shade(base, 1.2), tex_top, grad=0.05, outline=ol)

    def rock(self, px, py, r, col, n=8, flat=0.62):
        """Faceted boulder painted at supersampled px,py with radius r (in final pixels)."""
        r *= SS
        rng = self.rng
        pts = []
        for i in range(n):
            a = i * math.tau / n + rng.uniform(-0.2, 0.2)
            k = rng.uniform(0.75, 1.1)
            pts.append((px + math.cos(a) * r * k, py + math.sin(a) * r * k * flat))
        self.poly(pts, shade(col, 0.55))
        hi = [(px + (x - px) * 0.82 - r * 0.06, py + (y - py) * 0.78 - r * 0.10) for x, y in pts]
        self.poly(hi, col)
        top = [(px + (x - px) * 0.52 - r * 0.12, py + (y - py) * 0.5 - r * 0.2) for x, y in pts[: n // 2 + 2]]
        if len(top) >= 3:
            self.poly(top, shade(col, 1.22))
        pygame.draw.polygon(self.s, shade(col, 0.4), pts, max(1, SS // 2))

    def crystal(self, px, py, h, w, tilt, col, glow=True):
        """Hexagonal-prism crystal rooted at supersampled (px, py); h, w, tilt in final pixels."""
        h, w, tilt = h * SS, w * SS, tilt * SS
        l, r = px - w, px + w
        tl, tr = (l + tilt, py - h), (r + tilt, py - h)
        mid = (px + tilt * 0.9, py - h + w * 0.55)
        apex = (px + tilt * 1.05, py - h - w * 1.7)
        if glow:
            self.glow(px + tilt * 0.5, py - h * 0.5, max(h, w * 3) * 0.75, col, alpha=70, steps=6)
        self.poly([(l, py), (px, py + w * 0.35), mid, tl], shade(col, 1.0))
        self.poly([(px, py + w * 0.35), (r, py), tr, mid], shade(col, 0.62))
        self.poly([tl, mid, apex], shade(col, 1.35))
        self.poly([mid, tr, apex], shade(col, 0.82))
        pygame.draw.line(self.s, mix(col, (255, 255, 255), 0.75), (l + tilt * 0.15 + w * 0.25, py - h * 0.15),
                         (tl[0] + w * 0.2, tl[1] + h * 0.12), max(1, SS))
        pygame.draw.polygon(self.s, shade(col, 0.35), [(l, py), (px, py + w * 0.35), (r, py), tr, apex, tl], max(1, SS // 2))

    def finish(self, name):
        small = pygame.transform.smoothscale(self.s, (W, H))
        pygame.image.save(small, os.path.join(OUT_DIR, name + ".png"))
        return small


# ----------------------------------------------------------------------------- textures
def planks(col_line, n=6, vertical=True, speck=22, seed=1):
    rng = random.Random(seed)

    def t(layer, loc):
        w, h = layer.get_size()
        for i in range(1, n):
            f = i / float(n)
            if vertical:
                pygame.draw.line(layer, col_line, (w * f, 0), (w * f, h), max(1, SS // 2))
            else:
                pygame.draw.line(layer, col_line, (0, h * f), (w, h * f), max(1, SS // 2))
        for _ in range(speck):
            x, y = rng.randrange(w), rng.randrange(h)
            pygame.draw.line(layer, col_line, (x, y), (x + rng.randrange(-3, 4) * SS, y + rng.randrange(2, 7) * SS), 1)
    return t


def stones(col_line, rows=4, seed=2):
    rng = random.Random(seed)

    def t(layer, loc):
        w, h = layer.get_size()
        for r in range(1, rows):
            y = h * r / float(rows)
            pygame.draw.line(layer, col_line, (0, y), (w, y), max(1, SS // 2))
        for r in range(rows):
            y0, y1 = h * r / float(rows), h * (r + 1) / float(rows)
            x = rng.uniform(0, 14 * SS)
            while x < w:
                pygame.draw.line(layer, col_line, (x, y0), (x, y1), max(1, SS // 2))
                x += rng.uniform(14, 26) * SS
    return t


def shingles(col_line, rows=5):
    def t(layer, loc):
        w, h = layer.get_size()
        for r in range(rows):
            y = h * (r + 1) / float(rows)
            pygame.draw.line(layer, col_line, (0, y), (w, y), max(1, SS))
            x = (r % 2) * 6 * SS
            while x < w:
                pygame.draw.line(layer, col_line, (x, y - h / float(rows)), (x, y), max(1, SS // 2))
                x += 12 * SS
    return t


# ----------------------------------------------------------------------------- wood bits
def log_x(c, x, y, z, length, rad, bark=(112, 74, 42)):
    """A log lying along +x. End grain shows on the +x end."""
    a, b = c.P(x, y, z), c.P(x + length, y, z)
    d = rad * SS
    c.poly([(a[0], a[1] - d), (b[0], b[1] - d), (b[0], b[1] + d), (a[0], a[1] + d)], bark)
    c.poly([(a[0], a[1] - d), (b[0], b[1] - d), (b[0], b[1] - d * 0.2), (a[0], a[1] - d * 0.2)], shade(bark, 1.25))
    for i in range(4):
        yy = a[1] - d + (i + 0.5) * d * 0.5
        xx = a[0] + (b[0] - a[0]) * (0.5 + 0.1 * i)
        pygame.draw.line(c.s, shade(bark, 0.7), (a[0] + (xx - a[0]) * 0.1, yy), (xx, yy + (b[1] - a[1]) * 0.1), max(1, SS // 2))
    pygame.draw.ellipse(c.s, shade(bark, 0.6), (b[0] - d * 0.55, b[1] - d, d * 1.1, d * 2.0))
    pygame.draw.ellipse(c.s, (214, 170, 108), (b[0] - d * 0.44, b[1] - d * 0.86, d * 0.88, d * 1.72))
    for k in (0.62, 0.34):
        pygame.draw.ellipse(c.s, (168, 124, 76), (b[0] - d * 0.44 * k, b[1] - d * 0.86 * k, d * 0.88 * k, d * 1.72 * k), max(1, SS // 2))


def post(c, x, y, z0, z1, wid, col):
    """A thin square post: two visible faces."""
    c.box(x - wid, y - wid, x + wid, y + wid, z0, z1, col, tex_side=planks(shade(col, 0.6), 2, True, 4, int(x * 7 + y * 3)))


# ----------------------------------------------------------------------------- SAWMILL
def sawmill():
    c = Canvas(11)
    c.shadow(0.0, 0.1, 118, 38)
    c.iso_ellipse(0.1, 0.35, 0, 1.75, 1.35, (176, 142, 92))
    c.iso_ellipse(0.0, 0.3, 0, 1.45, 1.05, (206, 176, 124))
    rng = c.rng
    for _ in range(120):
        px, py = c.P(rng.uniform(-1.4, 1.5), rng.uniform(-0.8, 1.5), 0)
        pygame.draw.circle(c.s, rng.choice([(230, 204, 150), (190, 156, 100), (214, 184, 132)]), (px, py), rng.randint(1, 2) * SS // 2)
    wood = (150, 104, 62)
    c.box(-1.15, -0.85, 0.65, 0.25, 0, 46, wood, tex_side=planks((92, 60, 34), 9, True, 40, 3))
    # open cutting bay (dark) on the +y face, with a log on the saw table
    c.face([c.P(-0.85, 0.25, 40), c.P(0.1, 0.25, 40), c.P(0.1, 0.25, 4), c.P(-0.85, 0.25, 4)], (36, 24, 18), None, grad=0.6)
    log_x(c, -0.80, 0.27, 14, 0.85, 7)
    for (px_, py_) in ((-1.15, 0.25), (0.65, 0.25)):
        post(c, px_, py_, 0, 50, 0.07, (96, 64, 38))
    post(c, -0.9, 0.27, 0, 44, 0.05, (96, 64, 38))
    post(c, 0.12, 0.27, 0, 44, 0.05, (96, 64, 38))
    # gabled shingled roof, ridge along x
    zr, zt, ov = 46, 84, 0.18
    xa, xb = -1.15 - ov, 0.65 + ov
    ya, ym, yb = -1.10, -0.30, 0.50
    c.face([c.P(0.65, 0.25, zr), c.P(0.65, ym, zt), c.P(0.65, -0.85, zr)], shade(wood, 0.62), planks((70, 46, 26), 7, True, 10, 9))
    c.face([c.P(xa, ya, zr - 2), c.P(xb, ya, zr - 2), c.P(xb, ym, zt), c.P(xa, ym, zt)], (122, 58, 42), shingles((74, 32, 24)), grad=0.1, outline=(58, 26, 20))
    c.face([c.P(xa, ym, zt), c.P(xb, ym, zt), c.P(xb, yb, zr - 2), c.P(xa, yb, zr - 2)], (172, 84, 56), shingles((104, 46, 32)), grad=0.14, outline=(70, 32, 22))
    pygame.draw.line(c.s, (214, 150, 104), c.P(xa, ym, zt), c.P(xb, ym, zt), SS)
    # circular saw blade on the +x wall
    xc, yc, zc = 0.70, -0.30, 24
    teeth = []
    for i in range(32):
        a = i * math.tau / 32
        r = 1.0 if i % 2 == 0 else 0.84
        teeth.append(c.P(xc, yc + math.cos(a) * 0.52 * r, zc + math.sin(a) * 19 * r))
    c.poly(teeth, (176, 184, 196), (70, 76, 90))
    c.poly([c.P(xc + 0.01, yc + math.cos(a) * 0.20, zc + math.sin(a) * 7.5) for a in [i * math.tau / 14 for i in range(14)]], (86, 92, 108), (40, 44, 56))
    pygame.draw.line(c.s, (240, 246, 255), c.P(xc, yc - 0.32, zc + 9), c.P(xc, yc - 0.1, zc + 15), SS)
    # hanging lantern
    pygame.draw.line(c.s, (60, 44, 30), c.P(0.35, 0.3, 42), c.P(0.35, 0.3, 30), SS)
    c.glow(*c.P(0.35, 0.3, 27), r=9 * SS, col=(255, 206, 110), alpha=170)
    pygame.draw.circle(c.s, (255, 238, 170), c.P(0.35, 0.3, 27), 2 * SS)
    # log stack (3-2-1) front left
    bark = [(112, 74, 42), (124, 82, 46), (100, 66, 38)]
    k = 0
    for row, n in enumerate((3, 2, 1)):
        for i in range(n):
            log_x(c, -1.3, 1.05 + 0.2 * (i - (n - 1) / 2.0) * 2.0 - 0.15 * (i - 1), 5 + row * 11, 0.95, 6, bark[k % 3])
            k += 1
    # plank pile right
    for i in range(5):
        c.box(0.55, 0.55, 1.45, 1.05, i * 3, i * 3 + 3, (212, 172, 114) if i % 2 else (200, 158, 100), tex_side=planks((140, 104, 62), 1, False, 3, i))
    # stump with axe
    c.box(-0.4, 1.0, -0.1, 1.3, 0, 12, (126, 88, 52), tex_side=planks((84, 56, 32), 3, True, 6, 5), top_col=(214, 170, 108))
    pygame.draw.line(c.s, (92, 62, 36), c.P(-0.25, 1.15, 12), c.P(-0.3, 1.05, 32), 2 * SS)
    c.poly([c.P(-0.34, 1.05, 32), c.P(-0.16, 1.05, 32), c.P(-0.14, 1.05, 24), c.P(-0.32, 1.05, 26)], (190, 198, 210), (60, 66, 80))
    return c.finish("sawmill")


# ----------------------------------------------------------------------------- SULFUR PIT
def sulfur_pit():
    c = Canvas(23)
    c.shadow(0.0, 0.1, 118, 40)
    c.iso_ellipse(0.0, 0.0, 0, 2.0, 1.75, (92, 74, 52))
    c.iso_ellipse(0.0, 0.0, 0, 1.7, 1.45, (66, 52, 38))
    rng = c.rng
    for _ in range(46):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0.9, 1.7)
        px, py = c.P(math.cos(a) * d, math.sin(a) * d)
        pygame.draw.ellipse(c.s, rng.choice([(222, 196, 60), (190, 160, 38), (236, 214, 90)]),
                            (px, py, rng.randint(5, 12) * SS, rng.randint(2, 5) * SS))
    # crater: stepped dark walls down to a glowing floor
    c.iso_ellipse(0.0, 0.0, 0, 1.38, 1.16, (50, 36, 28), (24, 16, 12))
    c.iso_ellipse(0.0, 0.0, -3, 1.18, 0.98, (82, 36, 18))
    c.iso_ellipse(0.0, 0.0, -6, 0.96, 0.78, (170, 62, 18))
    c.iso_ellipse(0.0, 0.0, -8, 0.66, 0.52, (236, 120, 34))
    c.iso_ellipse(0.0, 0.0, -9, 0.34, 0.26, (255, 206, 96))
    px, py = c.P(0, 0, -8)
    c.glow(px, py, 31 * SS, (255, 142, 40), alpha=120)
    for (gx, gy) in ((-0.3, -0.1), (0.25, 0.2), (0.05, -0.25), (-0.1, 0.25)):
        x, y = c.P(gx, gy, -8)
        pygame.draw.circle(c.s, (250, 232, 110), (x, y), 3 * SS)
        pygame.draw.circle(c.s, (255, 252, 190), (x - SS, y - SS), SS)
    # basalt rim, back half first
    rim = [(i * math.tau / 22, 1.42 + 0.1 * math.sin(i * math.tau / 22 * 3)) for i in range(22)]
    for a, rr in sorted(rim, key=lambda t: math.sin(t[0])):
        x, y = c.P(math.cos(a) * rr, math.sin(a) * rr * 0.9, 0)
        c.rock(x, y, 9 + 3 * abs(math.sin(a * 2)), (96, 82, 74) if math.sin(a) < 0.2 else (112, 96, 84), 8)
    ycol = [(246, 222, 70), (232, 196, 40), (255, 238, 120)]
    for (gx, gy, h, w, t) in ((-1.55, 0.35, 34, 6, -4), (-1.35, 0.7, 24, 5, 3), (-1.75, 0.1, 20, 4, -2), (1.35, 0.8, 30, 6, 3),
                              (1.62, 0.45, 20, 4, 2), (1.1, 1.05, 16, 4, -2), (0.0, -1.5, 22, 5, 3), (-0.45, -1.45, 14, 4, -3)):
        x, y = c.P(gx, gy)
        c.crystal(x, y, h, w, t, ycol[int(abs(gx * 10 + gy * 7)) % 3], glow=False)
    # wooden hoist over the pit
    for sx_ in (-0.9, 0.9):
        post(c, sx_ * 0.55, 1.35 + sx_ * 0.2, 0, 62, 0.06, (118, 80, 48))
    c.box(-0.62, 1.2, 0.62, 1.34, 62, 70, (134, 92, 56), tex_side=planks((84, 56, 32), 5, True, 6, 8))
    pulley = c.P(0.0, 1.27, 62)
    pygame.draw.circle(c.s, (60, 62, 72), pulley, 5 * SS)
    pygame.draw.circle(c.s, (150, 156, 170), pulley, 3 * SS)
    bx, by = c.P(0.0, 0.95, 24)
    pygame.draw.line(c.s, (214, 190, 140), pulley, (bx, by), max(1, SS))
    c.poly([(bx - 8 * SS, by), (bx + 8 * SS, by), (bx + 6 * SS, by + 11 * SS), (bx - 6 * SS, by + 11 * SS)], (96, 66, 40), (46, 30, 18))
    c.poly([(bx - 7 * SS, by + SS), (bx + 7 * SS, by + SS), (bx + 6 * SS, by + 4 * SS), (bx - 6 * SS, by + 4 * SS)], (244, 220, 80))
    for hy_ in (5, 9):
        pygame.draw.line(c.s, (60, 62, 72), (bx - 7 * SS, by + hy_ * SS), (bx + 7 * SS, by + hy_ * SS), SS)
    # drifting fumes
    fum = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    for i in range(9):
        t = i / 8.0
        x, y = c.P(-0.1 + 0.25 * math.sin(t * 5), 0.1, -4 + t * 78)
        pygame.draw.circle(fum, (236, 226, 120, int(70 * (1 - t) + 12)), (x, y), int((7 + t * 15) * SS))
    c.s.blit(fum, (0, 0))
    for _ in range(14):
        x, y = c.P(rng.uniform(-0.7, 0.7), rng.uniform(-0.5, 0.5), rng.uniform(6, 54))
        pygame.draw.circle(c.s, (255, rng.randint(150, 210), 60), (x, y), SS)
    return c.finish("sulfur_pit")


# ----------------------------------------------------------------------------- GEM QUARRY
GEMS = [(214, 30, 52), (40, 98, 232), (30, 190, 84), (170, 70, 226), (248, 160, 28), (240, 248, 255)]


def gem(c, px, py, size, col):
    s = size * SS
    pts = [(px, py - s), (px + s * 0.8, py - s * 0.2), (px + s * 0.5, py + s * 0.7), (px - s * 0.5, py + s * 0.7), (px - s * 0.8, py - s * 0.2)]
    c.poly(pts, shade(col, 0.8), shade(col, 0.4))
    c.poly([pts[0], pts[1], (px, py + s * 0.05), pts[4]], shade(col, 1.25))
    c.poly([(px, py + s * 0.05), pts[1], pts[2], pts[3]], shade(col, 0.95))
    pygame.draw.line(c.s, (255, 255, 255), (px - s * 0.25, py - s * 0.55), (px + s * 0.05, py - s * 0.75), max(1, SS // 2))


def gem_quarry():
    c = Canvas(37)
    c.shadow(0.0, 0.2, 118, 40)
    c.iso_ellipse(0.0, 0.3, 0, 2.0, 1.55, (128, 112, 84))
    c.iso_ellipse(0.0, 0.3, 0, 1.6, 1.2, (150, 134, 102))
    stone = (150, 152, 160)
    rng = c.rng
    c.box(-1.5, -1.3, 1.0, 0.7, 0, 24, stone, tex_side=stones((96, 98, 108), 3, 4), top_col=(184, 186, 194))
    c.box(-1.2, -1.1, 0.55, 0.3, 24, 46, shade(stone, 0.96), tex_side=stones((92, 94, 104), 3, 8), top_col=(190, 192, 200))
    c.box(-0.9, -0.95, 0.05, -0.15, 46, 66, shade(stone, 0.92), tex_side=stones((88, 90, 100), 3, 12), top_col=(196, 198, 206))
    for (gx, gy, z) in ((-0.7, -0.5, 66), (-0.9, -0.35, 66), (0.1, 0.0, 46), (-0.5, 0.05, 46), (0.7, -0.5, 24), (0.2, 0.4, 24)):
        x, y = c.P(gx, gy, z)
        c.rock(x, y, 6 + rng.random() * 3, (164, 164, 172), 7)
    spots = [(-1.15, 0.7, 14), (-0.6, 0.7, 8), (0.0, 0.7, 17), (0.5, 0.7, 6), (-0.7, 0.3, 36), (-0.2, 0.3, 30), (0.3, 0.3, 38),
             (-0.45, -0.15, 56), (-0.05, -0.15, 52), (1.0, 0.3, 14), (1.0, -0.2, 8), (1.0, -0.6, 17), (0.55, 0.0, 34), (0.55, -0.5, 40)]
    for i, (gx, gy, z) in enumerate(spots):
        x, y = c.P(gx, gy, z)
        col = GEMS[i % len(GEMS)]
        c.glow(x, y, 10 * SS, col, alpha=70, steps=5)
        gem(c, x, y, 5 + (i % 3), col)
    # timber crane on the top terrace
    post(c, -0.75, -0.55, 66, 94, 0.07, (120, 82, 48))
    a, b = c.P(-0.75, -0.55, 92), c.P(-0.1, -0.05, 86)
    pygame.draw.line(c.s, (134, 92, 56), a, b, 5 * SS)
    pygame.draw.line(c.s, (88, 58, 34), a, (b[0], b[1] + 4 * SS), SS)
    pygame.draw.line(c.s, (214, 190, 140), b, (b[0], b[1] + 30 * SS), max(1, SS))
    bx, by = b[0], b[1] + 30 * SS
    c.poly([(bx - 9 * SS, by), (bx + 9 * SS, by), (bx + 7 * SS, by + 10 * SS), (bx - 7 * SS, by + 10 * SS)], (112, 76, 44), (50, 32, 20))
    gem(c, bx, by + SS, 5, GEMS[1])
    gem(c, bx + 4 * SS, by + SS, 4, GEMS[0])
    # ore cart with gems (front right)
    cx_, cy_ = 0.95, 1.15
    c.box(cx_ - 0.35, cy_ - 0.25, cx_ + 0.35, cy_ + 0.25, 8, 24, (128, 90, 54), tex_side=planks((82, 56, 32), 5, True, 6, 21), top_col=(66, 48, 34))
    for i in range(14):
        x, y = c.P(cx_ + rng.uniform(-0.28, 0.28), cy_ + rng.uniform(-0.18, 0.18), 26)
        gem(c, x, y, 3.2 + rng.random() * 1.6, GEMS[i % len(GEMS)])
    for wx_ in (-0.2, 0.2):
        x, y = c.P(cx_ + wx_, cy_ + 0.27, 8)
        pygame.draw.circle(c.s, (50, 36, 26), (x, y), 7 * SS)
        pygame.draw.circle(c.s, (120, 88, 56), (x, y), 4 * SS)
        pygame.draw.circle(c.s, (200, 180, 140), (x, y), SS)
    # pickaxe leaning on the terrace
    pygame.draw.line(c.s, (96, 64, 38), c.P(-1.2, 0.9, 0), c.P(-1.05, 0.72, 26), 2 * SS)
    ax_, ay_ = c.P(-1.05, 0.72, 26)
    pygame.draw.polygon(c.s, (170, 178, 192), [(ax_ - 8 * SS, ay_ + 2 * SS), (ax_, ay_ - 3 * SS), (ax_ + 8 * SS, ay_ + 2 * SS), (ax_, ay_ - SS)])
    return c.finish("gem_quarry")


# ----------------------------------------------------------------------------- CRYSTAL CAVERN
def crystal_cavern():
    c = Canvas(51)
    c.shadow(0.0, 0.1, 118, 40)
    c.iso_ellipse(0.0, 0.1, 0, 2.0, 1.6, (96, 104, 92))
    rng = c.rng
    rockc = (94, 96, 122)
    for (gx, gy, h, w, t, col) in ((-0.5, -1.3, 52, 11, -5, (150, 90, 240)), (0.2, -1.4, 64, 14, 4, (110, 120, 255)),
                                   (0.9, -1.1, 46, 10, 5, (240, 110, 200))):
        x, y = c.P(gx, gy, 18)
        c.crystal(x, y, h, w, t, col)
    for (gx, gy, r) in ((-0.2, -0.9, 34), (0.55, -0.7, 32), (-1.0, -0.5, 30), (0.9, -0.1, 30), (-1.25, 0.2, 28), (0.0, -0.5, 38)):
        x, y = c.P(gx, gy, 6)
        c.rock(x, y, r, shade(rockc, 0.9), 9, 0.9)
    # cave mouth
    mx, my = c.P(-0.35, 0.55, 0)
    cw, chh = 24 * SS, 52 * SS
    c.poly([(mx - cw - 8 * SS, my + 6 * SS), (mx - cw - 6 * SS, my - chh * 0.7), (mx, my - chh - 12 * SS), (mx + cw + 6 * SS, my - chh * 0.7),
            (mx + cw + 8 * SS, my - 6 * SS)], shade(rockc, 0.7), (28, 26, 40))
    arch = [(mx - cw, my + 4 * SS), (mx - cw, my - chh * 0.6), (mx - cw * 0.55, my - chh * 0.92), (mx, my - chh), (mx + cw * 0.55, my - chh * 0.92),
            (mx + cw, my - chh * 0.6), (mx + cw, my - 6 * SS)]
    c.poly(arch, (20, 12, 40))
    lay = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    for i in range(10):
        k = 1.0 - i / 10.0
        pygame.draw.ellipse(lay, (160, 90, 255, 26), (mx - cw * k, my - chh * 0.55 - chh * 0.5 * k, cw * 2 * k, chh * k))
    m = pygame.Surface((W * SS, H * SS), pygame.SRCALPHA)
    pygame.draw.polygon(m, (255, 255, 255, 255), arch)
    lay.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    c.s.blit(lay, (0, 0))
    for (dx, h, w, col) in ((-10, 20, 4, (190, 140, 255)), (6, 28, 5, (130, 150, 255)), (-2, 14, 3, (250, 150, 220))):
        c.crystal(mx + dx * SS, my - 2 * SS, h, w, dx * 0.08, col, glow=False)
    # timber frame
    for sx_ in (-1, 1):
        px_ = mx + sx_ * (cw + 2 * SS)
        c.poly([(px_ - 4 * SS, my + 4 * SS), (px_ - 4 * SS, my - chh * 0.86), (px_ + 4 * SS, my - chh * 0.86), (px_ + 4 * SS, my + 4 * SS)], (126, 86, 50), (60, 38, 22))
        pygame.draw.line(c.s, (170, 124, 78), (px_ - 2 * SS, my + 2 * SS), (px_ - 2 * SS, my - chh * 0.84), SS)
    ytop = my - chh * 0.84
    c.poly([(mx - cw - 10 * SS, ytop), (mx + cw + 10 * SS, ytop), (mx + cw + 10 * SS, ytop - 9 * SS), (mx - cw - 10 * SS, ytop - 9 * SS)], (140, 96, 56), (62, 40, 24))
    for sx_ in (-1, 1):
        pygame.draw.line(c.s, (110, 74, 44), (mx + sx_ * (cw + 2 * SS), my - chh * 0.5), (mx + sx_ * (cw - 12 * SS), ytop), 3 * SS)
    pygame.draw.line(c.s, (60, 44, 30), (mx, ytop), (mx, ytop + 10 * SS), SS)
    c.glow(mx, ytop + 14 * SS, 12 * SS, (255, 210, 120), alpha=170)
    pygame.draw.circle(c.s, (255, 240, 180), (mx, ytop + 13 * SS), 3 * SS)
    # mine-cart rails running out of the cave
    for off in (-10, 10):
        pygame.draw.line(c.s, (70, 66, 72), (mx + off * SS, my + 4 * SS), (mx + off * SS * 1.6 + 20 * SS, my + 40 * SS), 2 * SS)
    for i in range(5):
        t = i / 4.0
        x = mx + 10 * SS + 22 * SS * t
        y = my + 8 * SS + 30 * SS * t
        pygame.draw.line(c.s, (112, 78, 46), (x - 18 * SS * (1 + t * 0.5), y - 5 * SS), (x + 14 * SS * (1 + t * 0.5), y + 3 * SS), 2 * SS)
    # crystals bursting from the stone
    for (gx, gy, z, h, w, t, col) in ((-1.2, -0.1, 30, 52, 9, -6, (110, 120, 255)), (0.9, 0.35, 12, 44, 8, 5, (176, 100, 255)),
                                      (1.35, 0.8, 0, 30, 6, 3, (250, 130, 210)), (-1.7, 0.75, 0, 26, 5, -3, (140, 160, 255)),
                                      (0.35, -0.55, 50, 44, 10, 2, (190, 110, 255)), (-0.5, -0.4, 52, 30, 7, -4, (120, 180, 255))):
        x, y = c.P(gx, gy, z)
        c.crystal(x, y, h, w, t, col)
    for _ in range(10):
        x, y = c.P(rng.uniform(-1.8, 1.8), rng.uniform(0.9, 1.6), 0)
        c.crystal(x, y, rng.randint(7, 15), rng.randint(2, 3), rng.randint(-2, 2), rng.choice([(176, 110, 255), (120, 150, 255), (250, 140, 214)]), glow=False)
    return c.finish("crystal_cavern")


BUILDERS = {"sawmill": sawmill, "sulfur_pit": sulfur_pit, "gem_quarry": gem_quarry, "crystal_cavern": crystal_cavern}


# where the owner's banner is planted (offset from the anchor, in px)
FLAG_OFFSETS = {"sawmill": (-30, 104), "sulfur_pit": (20, 92), "gem_quarry": (-4, 118), "crystal_cavern": (-60, 96)}


def merge_meta():
    path = os.path.join(OUT_DIR, "structures_meta.json")
    with open(path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    for key in BUILDERS:
        if (not ONLY) or key in ONLY:
            fx, fy = FLAG_OFFSETS[key]
            meta[key] = {"file": key + ".png", "w": W, "h": H, "frames": 1, "anchor_x": AX, "anchor_y": AY,
                         "flag_x": fx, "flag_y": fy}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((16, 16))
    for key, fn in BUILDERS.items():
        if (not ONLY) or key in ONLY:
            fn()
            print("built", key)
    merge_meta()
