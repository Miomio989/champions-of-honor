"""
Vector Mesh-Gradient & Digital Painting (Wacom Brushstroke) Texture Studio
for Champions of Honor (v0.02).

Uses PyCairo vector tools (Coons-patch cairo.MeshPattern mesh gradients, bezier paths,
multi-layer alpha compositing, blend operators) + simulated Wacom pressure-tapered
painterly bristle brushstrokes to create hand-painted Warcraft III / King's Bounty /
Diablo III / Frank Frazetta quality textures, 2D alpha-cutout leaf-cluster sprites
for trees, and 12-frame animated ocean & meadow isometric terrain tiles.
"""
import os
import math
import cairo
import numpy as np
from PIL import Image, ImageFilter

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_SRC_DIR = os.path.dirname(SCRIPTS_DIR)
REPO_ROOT = os.path.dirname(ASSETS_SRC_DIR)
TEX_DIR = os.path.join(ASSETS_SRC_DIR, "textures")
TERRAIN_DIR = os.path.join(REPO_ROOT, "assets", "sprites", "terrain")
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(TERRAIN_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# CORE VECTOR + WACOM DIGITAL PAINTING ENGINE (PyCairo + NumPy)
# ---------------------------------------------------------------------------
def new_canvas(w, h):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    return surf, ctx


def surf_to_pil(surf):
    w, h = surf.get_width(), surf.get_height()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((h, w, 4)).copy()
    # Cairo ARGB32 on little-endian is premultiplied BGRA -> convert to straight RGBA
    b, g, r, a = buf[..., 0], buf[..., 1], buf[..., 2], buf[..., 3]
    out = np.zeros_like(buf)
    af = a.astype(np.float32) / 255.0
    nz = af > 1e-4
    out[..., 0] = np.where(nz, np.clip(r / np.where(nz, af, 1.0), 0, 255), 0).astype(np.uint8)
    out[..., 1] = np.where(nz, np.clip(g / np.where(nz, af, 1.0), 0, 255), 0).astype(np.uint8)
    out[..., 2] = np.where(nz, np.clip(b / np.where(nz, af, 1.0), 0, 255), 0).astype(np.uint8)
    out[..., 3] = a
    return Image.fromarray(out, "RGBA")


def save_surf_rgb(surf, filename, out_dir=TEX_DIR):
    img = surf_to_pil(surf).convert("RGB")
    path = os.path.join(out_dir, filename)
    img.save(path, optimize=True)
    print(f"  [TEX RGB]  {filename} ({img.size[0]}x{img.size[1]})")
    return img


def save_surf_rgba(surf, filename, out_dir=TEX_DIR):
    img = surf_to_pil(surf)
    path = os.path.join(out_dir, filename)
    img.save(path, optimize=True)
    print(f"  [TEX RGBA] {filename} ({img.size[0]}x{img.size[1]})")
    return img


def fill_mesh_gradient(ctx, x0, y0, x1, y1, c00, c10, c11, c01, alpha=1.0):
    """
    True vector Coons-patch Mesh Gradient (4-corner bilinear/bicubic color mesh)
    using cairo.MeshPattern — creates painterly multi-hue ambient shifts!
    """
    pat = cairo.MeshPattern()
    pat.begin_patch()
    pat.move_to(x0, y0)
    pat.line_to(x1, y0)
    pat.line_to(x1, y1)
    pat.line_to(x0, y1)
    pat.set_corner_color_rgba(0, c00[0], c00[1], c00[2], alpha)
    pat.set_corner_color_rgba(1, c10[0], c10[1], c10[2], alpha)
    pat.set_corner_color_rgba(2, c11[0], c11[1], c11[2], alpha)
    pat.set_corner_color_rgba(3, c01[0], c01[1], c01[2], alpha)
    pat.end_patch()
    ctx.set_source(pat)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()


def fill_seamless_mesh_grid(ctx, size, colors_2d):
    """
    Tileable 4x4 Coons-patch mesh gradient field across (0..size, 0..size)
    where edge colors wrap toroidally for zero-seam painterly tonal flow!
    """
    ny = len(colors_2d)
    nx = len(colors_2d[0])
    cw = size / nx
    ch = size / ny
    pat = cairo.MeshPattern()
    for iy in range(ny):
        for ix in range(nx):
            x0, y0 = ix * cw, iy * ch
            x1, y1 = x0 + cw, y0 + ch
            c00 = colors_2d[iy % ny][ix % nx]
            c10 = colors_2d[iy % ny][(ix + 1) % nx]
            c11 = colors_2d[(iy + 1) % ny][(ix + 1) % nx]
            c01 = colors_2d[(iy + 1) % ny][ix % nx]
            pat.begin_patch()
            pat.move_to(x0, y0)
            pat.line_to(x1, y0)
            pat.line_to(x1, y1)
            pat.line_to(x0, y1)
            pat.set_corner_color_rgb(0, *c00)
            pat.set_corner_color_rgb(1, *c10)
            pat.set_corner_color_rgb(2, *c11)
            pat.set_corner_color_rgb(3, *c01)
            pat.end_patch()
    ctx.set_source(pat)
    ctx.rectangle(0, 0, size, size)
    ctx.fill()


def wacom_stroke(ctx, x0, y0, angle, length, width, color, alpha=0.65,
                 curve=0.18, bristles=4, wrap_size=None, rng=None):
    """
    Simulated Wacom stylus pressure-tapered digital painterly brushstroke:
    - Tapered ribbon geometry (thin entry -> thick loaded belly -> tapered dry tail)
    - Multi-filament bristle streaks with slight hue/alpha jitter
    - Optional toroidal wrapping across tile boundaries for 100% seamless textures!
    """
    if rng is None:
        rng = np.random.default_rng(1)
    dx = math.cos(angle)
    dy = math.sin(angle)
    nx, ny = -dy, dx

    offsets = [(0, 0)]
    if wrap_size is not None:
        margin = length + width * 2 + 8
        xs = [0]
        ys = [0]
        if x0 < margin:
            xs.append(wrap_size)
        if x0 > wrap_size - margin:
            xs.append(-wrap_size)
        if y0 < margin:
            ys.append(wrap_size)
        if y0 > wrap_size - margin:
            ys.append(-wrap_size)
        offsets = [(ox, oy) for ox in xs for oy in ys]

    # Sample curved spine with pressure profile
    steps = 7
    pts_left = []
    pts_right = []
    bend = curve * length
    for i in range(steps + 1):
        t = i / steps
        # Classic Wacom stylus pressure envelope: swells smoothly at t=0.35, tapers dry at tail
        press = math.sin(math.pi * (t ** 0.78)) * (0.65 + 0.35 * (1.0 - t))
        w = max(0.35, width * 0.5 * press)
        cx = x0 + dx * (t * length) + nx * (math.sin(t * math.pi) * bend)
        cy = y0 + dy * (t * length) + ny * (math.sin(t * math.pi) * bend)
        pts_left.append((cx + nx * w, cy + ny * w))
        pts_right.append((cx - nx * w, cy - ny * w))

    for ox, oy in offsets:
        # Main painterly pigment body
        ctx.new_path()
        ctx.move_to(pts_left[0][0] + ox, pts_left[0][1] + oy)
        for px, py in pts_left[1:]:
            ctx.line_to(px + ox, py + oy)
        for px, py in reversed(pts_right):
            ctx.line_to(px + ox, py + oy)
        ctx.close_path()
        ctx.set_source_rgba(color[0], color[1], color[2], alpha * 0.78)
        ctx.fill()

        # Bristle filament highlights & micro-streaks inside the stroke
        for b in range(bristles):
            frac = ((b + 0.5) / max(1, bristles) - 0.5) * 0.78
            tint = 1.0 + (rng.uniform(-0.12, 0.14))
            br = min(1.0, max(0.0, color[0] * tint))
            bg = min(1.0, max(0.0, color[1] * tint))
            bb = min(1.0, max(0.0, color[2] * tint))
            ctx.set_source_rgba(br, bg, bb, alpha * rng.uniform(0.35, 0.72))
            ctx.set_line_width(max(0.6, width * rng.uniform(0.10, 0.22)))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.new_path()
            for i in range(steps + 1):
                lx, ly = pts_left[i]
                rx, ry = pts_right[i]
                mx = 0.5 * (lx + rx) + (lx - rx) * frac + ox
                my = 0.5 * (ly + ry) + (ly - ry) * frac + oy
                if i == 0:
                    ctx.move_to(mx, my)
                else:
                    ctx.line_to(mx, my)
            ctx.stroke()


def tileable_fbm(size, octaves=4, base_freq=4, seed=42):
    """Fast tileable fBm noise in [0, 1] for subtle painted canvas grain."""
    rng = np.random.default_rng(seed)
    res = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    total = 0.0
    yy, xx = np.mgrid[0:size, 0:size]
    for o in range(octaves):
        freq = base_freq * (2 ** o)
        grid = rng.random((freq, freq)).astype(np.float32)
        fx = (xx / size) * freq
        fy = (yy / size) * freq
        x0 = np.floor(fx).astype(np.int32) % freq
        y0 = np.floor(fy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        v00 = grid[y0, x0]
        v10 = grid[y0, x1]
        v01 = grid[y1, x0]
        v11 = grid[y1, x1]
        v = (v00 * (1 - tx) + v10 * tx) * (1 - ty) + (v01 * (1 - tx) + v11 * tx) * ty
        res += v * amp
        total += amp
        amp *= 0.5
    return res / total


# ---------------------------------------------------------------------------
# 1. 2D SPRITE-BASED LEAF CLUSTERS (ALPHA-CUTOUT TREE FOLIAGE CARDS!)
# ---------------------------------------------------------------------------
def draw_painted_oak_leaf(ctx, cx, cy, angle, scale, base_col, hi_col, sh_col, rng):
    """Draw a hand-painted scalloped lobed oak leaf using vector bezier + mesh gradient + veins."""
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(angle)
    ctx.scale(scale, scale)

    # Scalloped oak-leaf silhouette (5 organic rounded lobes)
    def leaf_path():
        ctx.new_path()
        ctx.move_to(0, 0)
        ctx.curve_to(-10, -10, -24, -14, -22, -26)
        ctx.curve_to(-20, -34, -34, -40, -30, -54)
        ctx.curve_to(-26, -66, -18, -72, -14, -84)
        ctx.curve_to(-8, -96, 8, -96, 14, -84)
        ctx.curve_to(18, -72, 26, -66, 30, -54)
        ctx.curve_to(34, -40, 20, -34, 22, -26)
        ctx.curve_to(24, -14, 10, -10, 0, 0)
        ctx.close_path()

    # Soft cast drop-shadow beneath leaf for layered canopy depth
    ctx.save()
    ctx.translate(3.5, 4.5)
    leaf_path()
    ctx.set_source_rgba(0.03, 0.08, 0.03, 0.36)
    ctx.fill()
    ctx.restore()

    # Coons-patch mesh gradient fill across leaf blade (rich shadowed base -> sunlit golden tip!)
    leaf_path()
    pat = cairo.MeshPattern()
    pat.begin_patch()
    pat.move_to(-36, -98)
    pat.line_to(36, -98)
    pat.line_to(36, 4)
    pat.line_to(-36, 4)
    pat.set_corner_color_rgba(0, hi_col[0], hi_col[1], hi_col[2], 1.0)
    pat.set_corner_color_rgba(1, min(1.0, hi_col[0] * 1.08), min(1.0, hi_col[1] * 1.06), hi_col[2] * 0.9, 1.0)
    pat.set_corner_color_rgba(2, sh_col[0], sh_col[1], sh_col[2], 1.0)
    pat.set_corner_color_rgba(3, base_col[0], base_col[1], base_col[2], 1.0)
    pat.end_patch()
    ctx.set_source(pat)
    ctx.fill_preserve()

    # Crisp dark forest edge ink-wash outline
    ctx.set_source_rgba(sh_col[0] * 0.55, sh_col[1] * 0.65, sh_col[2] * 0.55, 0.55)
    ctx.set_line_width(2.2)
    ctx.stroke()

    # Clipped Wacom brushstroke highlight along sunlit lobe side
    ctx.save()
    leaf_path()
    ctx.clip()
    wacom_stroke(ctx, -10, -24, -math.pi * 0.44, 58, 13, hi_col, alpha=0.45, curve=0.12, bristles=3, rng=rng)
    wacom_stroke(ctx, 8, -32, -math.pi * 0.56, 48, 10, hi_col, alpha=0.35, curve=-0.12, bristles=2, rng=rng)
    # Central midrib & veins
    ctx.set_source_rgba(min(1.0, hi_col[0] * 1.15), min(1.0, hi_col[1] * 1.12), hi_col[2] * 0.85, 0.62)
    ctx.set_line_width(2.2)
    ctx.move_to(0, -2)
    ctx.curve_to(-2, -32, 2, -62, 0, -86)
    ctx.stroke()
    ctx.set_line_width(1.3)
    for vy, vx in [(-24, 15), (-46, 22), (-68, 13)]:
        ctx.move_to(0, vy)
        ctx.line_to(-vx, vy - 11)
        ctx.move_to(0, vy)
        ctx.line_to(vx, vy - 11)
    ctx.stroke()
    ctx.restore()
    ctx.restore()


def make_leaf_oak_clusters(size=512):
    """Paint two lush 2D RGBA alpha-cutout Oak Leaf Cluster sprite cards!"""
    for variant, fname, seed in [
        ("rich", "leaf_oak_cluster.png", 101),
        ("sunlit", "leaf_oak_sunlit.png", 202),
    ]:
        rng = np.random.default_rng(seed)
        surf, ctx = new_canvas(size, size)

        # Draw woody branching twigs radiating from lower-center
        cx, cy = size * 0.50, size * 0.56
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        twigs = [
            ((cx, size * 0.90), (cx, cy), 11.0),
            ((cx, cy + 28), (cx - 125, cy - 85), 6.5),
            ((cx, cy + 16), (cx + 130, cy - 75), 6.5),
            ((cx, cy), (cx - 35, cy - 155), 5.5),
            ((cx, cy), (cx + 48, cy - 140), 5.0),
            ((cx - 70, cy - 30), (cx - 165, cy + 18), 4.2),
            ((cx + 72, cy - 25), (cx + 165, cy + 22), 4.2),
        ]
        for (x0, y0), (x1, y1), lw in twigs:
            ctx.set_source_rgba(0.24, 0.16, 0.10, 0.96)
            ctx.set_line_width(lw)
            ctx.move_to(x0, y0)
            ctx.curve_to((x0 + x1) * 0.5 - 12, (y0 + y1) * 0.5 + 8,
                         (x0 + x1) * 0.5 + 10, (y0 + y1) * 0.5 - 10, x1, y1)
            ctx.stroke()
            ctx.set_source_rgba(0.42, 0.30, 0.18, 0.65)
            ctx.set_line_width(lw * 0.35)
            ctx.move_to(x0 - 1.5, y0 - 1.5)
            ctx.line_to(x1 - 1.5, y1 - 1.5)
            ctx.stroke()

        # Three depth layers of individual hand-painted oak leaves (back shadow -> mid -> sunlit crown)
        if variant == "rich":
            layers = [
                (26, (0.09, 0.28, 0.08), (0.19, 0.44, 0.12), (0.05, 0.16, 0.06), 0.72, 1.05, 195),
                (28, (0.18, 0.46, 0.12), (0.38, 0.68, 0.18), (0.09, 0.28, 0.08), 0.62, 0.95, 165),
                (20, (0.34, 0.64, 0.16), (0.64, 0.84, 0.25), (0.18, 0.44, 0.11), 0.50, 0.82, 130),
            ]
        else:
            layers = [
                (24, (0.13, 0.36, 0.09), (0.28, 0.56, 0.14), (0.07, 0.21, 0.07), 0.70, 1.00, 190),
                (26, (0.28, 0.58, 0.14), (0.56, 0.79, 0.21), (0.14, 0.36, 0.10), 0.60, 0.92, 160),
                (22, (0.50, 0.76, 0.20), (0.82, 0.92, 0.32), (0.26, 0.52, 0.13), 0.48, 0.80, 130),
            ]

        for count, bcol, hcol, scol, smin, smax, rad in layers:
            for i in range(count):
                ang = (i / count) * math.tau + rng.uniform(-0.22, 0.22)
                dist = (rng.random() ** 0.68) * rad
                lx = cx + math.cos(ang) * dist
                ly = (cy - 22) + math.sin(ang) * dist * 0.86
                # Point leaves mostly outward from cluster center
                leaf_ang = math.atan2(ly - (cy + 18), lx - cx) + math.pi * 0.5 + rng.uniform(-0.55, 0.55)
                sc = rng.uniform(smin, smax)
                jitter = rng.uniform(0.90, 1.12)
                bc = tuple(min(1.0, c * jitter) for c in bcol)
                hc = tuple(min(1.0, c * jitter) for c in hcol)
                draw_painted_oak_leaf(ctx, lx, ly, leaf_ang, sc, bc, hc, scol, rng)

        save_surf_rgba(surf, fname)


def make_leaf_pine_bough(size=512):
    """Paint a feathery 2D RGBA alpha-cutout Pine/Spruce needle bough sprite card!"""
    rng = np.random.default_rng(303)
    surf, ctx = new_canvas(size, size)

    # Central woody pine branch & lateral sub-twigs radiating fan-like from top-center downward/outward
    root_x, root_y = size * 0.50, size * 0.14
    sub_branches = [
        (0.0, 390, 0.0),
        (-0.42, 340, -0.08),
        ( 0.42, 340,  0.08),
        (-0.82, 265, -0.14),
        ( 0.82, 265,  0.14),
        (-1.14, 190, -0.18),
        ( 1.14, 190,  0.18),
    ]

    # First draw dark inner shadow needle puffs for rich silhouette fullness
    for b_ang, b_len, bend in sub_branches:
        ang = math.pi * 0.5 + b_ang
        steps = 44
        for s in range(steps):
            t = s / steps
            bx = root_x + math.cos(ang) * (t * b_len) + math.sin(t * math.pi) * bend * 85
            by = root_y + math.sin(ang) * (t * b_len)
            spread = (1.0 - t * 0.58) * 58.0 + 16.0
            for side in (-1, 1):
                n_ang = ang + side * rng.uniform(0.42, 1.12)
                n_len = spread * rng.uniform(0.68, 1.18)
                col = (0.04 + rng.uniform(0, 0.04),
                       0.16 + rng.uniform(0, 0.08),
                       0.09 + rng.uniform(0, 0.04))
                wacom_stroke(ctx, bx, by, n_ang, n_len, rng.uniform(5.5, 9.5),
                             col, alpha=0.88, curve=side * 0.14, bristles=2, rng=rng)

    # Draw reddish-brown pine shoot twigs
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for b_ang, b_len, bend in sub_branches:
        ang = math.pi * 0.5 + b_ang
        ex = root_x + math.cos(ang) * (b_len * 0.90)
        ey = root_y + math.sin(ang) * (b_len * 0.90)
        ctx.set_source_rgba(0.28, 0.16, 0.09, 0.95)
        ctx.set_line_width(7.0 if b_ang == 0 else 4.2)
        ctx.move_to(root_x, root_y)
        ctx.line_to(ex, ey)
        ctx.stroke()

    # Midtone rich evergreen needles + crisp sunlit emerald-jade outer needle tips!
    for b_ang, b_len, bend in sub_branches:
        ang = math.pi * 0.5 + b_ang
        steps = 48
        for s in range(steps):
            t = s / steps
            bx = root_x + math.cos(ang) * (t * b_len) + math.sin(t * math.pi) * bend * 85
            by = root_y + math.sin(ang) * (t * b_len)
            spread = (1.0 - t * 0.55) * 54.0 + 15.0
            for side in (-1, 1):
                # Mid evergreen needles
                n_ang = ang + side * rng.uniform(0.32, 0.98)
                n_len = spread * rng.uniform(0.65, 1.15)
                col = (0.09 + 0.08 * t + rng.uniform(0, 0.04),
                       0.32 + 0.15 * t + rng.uniform(0, 0.08),
                       0.15 + 0.06 * t + rng.uniform(0, 0.04))
                wacom_stroke(ctx, bx, by, n_ang, n_len, rng.uniform(4.0, 7.2),
                             col, alpha=0.86, curve=side * 0.12, bristles=2, rng=rng)
                # Sunlit top-tip jade/lime-pine highlights (concentrated toward outer shoots)
                if rng.random() < (0.35 + 0.45 * t):
                    h_ang = ang + side * rng.uniform(0.25, 0.78)
                    h_col = (0.24 + rng.uniform(0, 0.08),
                             0.54 + rng.uniform(0, 0.12),
                             0.22 + rng.uniform(0, 0.06))
                    wacom_stroke(ctx, bx + math.cos(h_ang) * 8, by + math.sin(h_ang) * 8,
                                 h_ang, n_len * 0.72, rng.uniform(2.8, 4.8),
                                 h_col, alpha=0.78, curve=side * 0.10, bristles=2, rng=rng)

    save_surf_rgba(surf, "leaf_pine_bough.png")


# ---------------------------------------------------------------------------
# 2. HAND-PAINTED VECTOR MESH-GRADIENT & WACOM BRUSH TEXTURES (512x512)
# ---------------------------------------------------------------------------
def make_grass(size=512):
    rng = np.random.default_rng(11)
    surf, ctx = new_canvas(size, size)
    # 4x4 seamless mesh-gradient lush meadow base (warm sunlit olive -> rich emerald -> mossy shade)
    palette = [
        [(0.24, 0.47, 0.13), (0.30, 0.54, 0.15), (0.22, 0.44, 0.12), (0.28, 0.51, 0.14)],
        [(0.29, 0.53, 0.15), (0.36, 0.59, 0.17), (0.26, 0.49, 0.13), (0.23, 0.45, 0.12)],
        [(0.22, 0.45, 0.12), (0.28, 0.52, 0.14), (0.33, 0.57, 0.16), (0.25, 0.48, 0.13)],
        [(0.27, 0.50, 0.14), (0.23, 0.46, 0.12), (0.29, 0.53, 0.15), (0.34, 0.58, 0.17)],
    ]
    fill_seamless_mesh_grid(ctx, size, palette)

    # Layer 1: Broad painterly meadow mottling strokes
    for _ in range(380):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        ang = rng.uniform(-0.4, 0.4) - math.pi * 0.42
        c = (rng.uniform(0.16, 0.36), rng.uniform(0.38, 0.62), rng.uniform(0.09, 0.18))
        wacom_stroke(ctx, x, y, ang, rng.uniform(22, 52), rng.uniform(10, 22),
                     c, alpha=0.28, curve=rng.uniform(-0.2, 0.2), bristles=3, wrap_size=size, rng=rng)

    # Layer 2: Crisp Wacom grass-blade tufts & sunlit clover dabs
    for _ in range(950):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        ang = -math.pi * 0.5 + rng.uniform(-0.55, 0.55)
        is_hi = rng.random() < 0.38
        if is_hi:
            c = (rng.uniform(0.38, 0.58), rng.uniform(0.64, 0.80), rng.uniform(0.16, 0.26))
        else:
            c = (rng.uniform(0.12, 0.24), rng.uniform(0.31, 0.46), rng.uniform(0.08, 0.14))
        wacom_stroke(ctx, x, y, ang, rng.uniform(9, 22), rng.uniform(2.2, 5.2),
                     c, alpha=rng.uniform(0.35, 0.68), curve=rng.uniform(-0.28, 0.28),
                     bristles=2, wrap_size=size, rng=rng)

    # Layer 3: Subtle fairytale meadow wildflowers (tiny golden buttercups & cream daisies)
    for _ in range(36):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        col = (0.95, 0.85, 0.28) if rng.random() < 0.62 else (0.96, 0.94, 0.84)
        for ox in (0, -size, size):
            for oy in (0, -size, size):
                if -8 <= x + ox <= size + 8 and -8 <= y + oy <= size + 8:
                    ctx.set_source_rgba(col[0], col[1], col[2], 0.72)
                    ctx.arc(x + ox, y + oy, rng.uniform(1.6, 2.8), 0, math.tau)
                    ctx.fill()

    save_surf_rgb(surf, "grass_meadow.png")


def make_cobblestone(size=512):
    rng = np.random.default_rng(22)
    surf, ctx = new_canvas(size, size)
    # Deep mossy earthy mortar base
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.17, 0.21, 0.13), (0.20, 0.19, 0.14),
                       (0.16, 0.20, 0.12), (0.21, 0.22, 0.15))

    # Voronoi-relaxed organic flagstone pavers wrapped seamlessly
    rows, cols = 9, 9
    cw, ch = size / cols, size / rows
    for r in range(rows):
        off = (r % 2) * (cw * 0.48)
        for c in range(cols):
            cx = (c * cw + off + rng.uniform(-4, 4)) % size
            cy = (r * ch + rng.uniform(-4, 4)) % size
            rx = cw * rng.uniform(0.49, 0.57)
            ry = ch * rng.uniform(0.47, 0.55)
            rot = rng.uniform(-0.18, 0.18)

            # Warm sandstone / cool granite / weathered taupe variation
            tone = rng.uniform(0.46, 0.68)
            warm = rng.uniform(-0.04, 0.06)
            base = (min(1, tone + warm), min(1, tone + warm * 0.5), min(1, tone - warm * 0.6 + 0.03))
            hi = tuple(min(1.0, v * 1.24) for v in base)
            sh = tuple(max(0.0, v * 0.64) for v in base)

            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    px, py = cx + ox, cy + oy
                    if px < -rx * 2 or px > size + rx * 2 or py < -ry * 2 or py > size + ry * 2:
                        continue
                    ctx.save()
                    ctx.translate(px, py)
                    ctx.rotate(rot)
                    # Rounded polygonal stone
                    ctx.new_path()
                    npts = 7
                    for k in range(npts):
                        a = (k / npts) * math.tau
                        rad_j = 0.88 + 0.18 * math.sin(k * 2.3 + r + c)
                        vx = math.cos(a) * rx * rad_j
                        vy = math.sin(a) * ry * rad_j
                        if k == 0:
                            ctx.move_to(vx, vy)
                        else:
                            ctx.line_to(vx, vy)
                    ctx.close_path()

                    # Per-stone Coons-patch mesh gradient (sunlit NW top-left -> shaded SE bevel)
                    pat = cairo.MeshPattern()
                    pat.begin_patch()
                    pat.move_to(-rx, -ry)
                    pat.line_to(rx, -ry)
                    pat.line_to(rx, ry)
                    pat.line_to(-rx, ry)
                    pat.set_corner_color_rgb(0, *hi)
                    pat.set_corner_color_rgb(1, *base)
                    pat.set_corner_color_rgb(2, *sh)
                    pat.set_corner_color_rgb(3, *base)
                    pat.end_patch()
                    ctx.set_source(pat)
                    ctx.fill_preserve()
                    ctx.set_source_rgba(0.11, 0.13, 0.09, 0.72)
                    ctx.set_line_width(2.2)
                    ctx.stroke()

                    # Painterly top-left bevel glint
                    ctx.set_source_rgba(hi[0], hi[1], hi[2], 0.55)
                    ctx.set_line_width(1.6)
                    ctx.arc(0, 0, min(rx, ry) * 0.68, math.pi * 1.05, math.pi * 1.65)
                    ctx.stroke()
                    ctx.restore()

    # Subtle moss tufts in mortar crevices
    for _ in range(180):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        wacom_stroke(ctx, x, y, rng.uniform(0, math.tau), rng.uniform(7, 16), rng.uniform(3, 6),
                     (0.24, 0.42, 0.15), alpha=0.34, bristles=2, wrap_size=size, rng=rng)

    save_surf_rgb(surf, "cobblestone.png")


def make_stone_masonry(size=512, filename="castle_stone.png", dark_gothic=False):
    rng = np.random.default_rng(33 if not dark_gothic else 34)
    surf, ctx = new_canvas(size, size)
    # Mortar background
    mortar = (0.14, 0.15, 0.18) if dark_gothic else (0.28, 0.25, 0.21)
    ctx.set_source_rgb(*mortar)
    ctx.rectangle(0, 0, size, size)
    ctx.fill()

    rows = 8
    rh = size / rows
    for r in range(rows):
        cols = 4 if (r % 2 == 0) else 5
        cw = size / cols
        off = (r % 2) * (cw * 0.5)
        for c in range(cols):
            bx = (c * cw + off) % size
            by = r * rh
            bw = cw - 5.0
            bh = rh - 5.0
            if dark_gothic:
                t = rng.uniform(0.26, 0.42)
                base = (t * 0.92, t * 0.96, t * 1.08)
            else:
                t = rng.uniform(0.56, 0.74)
                warm = rng.uniform(-0.03, 0.05)
                base = (min(1, t + warm), min(1, t + warm * 0.4 - 0.02), min(1, t - warm * 0.7 - 0.06))
            hi = tuple(min(1.0, v * 1.24) for v in base)
            sh = tuple(max(0.0, v * 0.62) for v in base)

            for ox in (0, -size):
                x0 = bx + ox + 2.5
                y0 = by + 2.5
                if x0 + bw < -4 or x0 > size + 4:
                    continue
                # Beveled ashlar block with mesh gradient
                ctx.save()
                ctx.rectangle(x0, y0, bw, bh)
                ctx.clip()
                fill_mesh_gradient(ctx, x0, y0, x0 + bw, y0 + bh, hi, base, sh, base)
                # Wacom painterly surface chisel dabs
                for _ in range(7):
                    sx = x0 + rng.uniform(6, bw - 6)
                    sy = y0 + rng.uniform(6, bh - 6)
                    col = hi if rng.random() < 0.45 else sh
                    wacom_stroke(ctx, sx, sy, rng.uniform(-0.3, 0.3), rng.uniform(14, 34),
                                 rng.uniform(4, 10), col, alpha=0.28, bristles=3, rng=rng)
                # Crisp hand-painted sunlit top/left bevel & deep bottom/right shadow
                ctx.set_source_rgba(hi[0], hi[1], hi[2], 0.62)
                ctx.set_line_width(3.0)
                ctx.move_to(x0 + 1, y0 + bh - 1)
                ctx.line_to(x0 + 1, y0 + 1)
                ctx.line_to(x0 + bw - 1, y0 + 1)
                ctx.stroke()
                ctx.set_source_rgba(sh[0] * 0.65, sh[1] * 0.65, sh[2] * 0.72, 0.72)
                ctx.move_to(x0 + bw - 1, y0 + 2)
                ctx.line_to(x0 + bw - 1, y0 + bh - 1)
                ctx.line_to(x0 + 2, y0 + bh - 1)
                ctx.stroke()
                # Occasional hairline crack
                if rng.random() < 0.38:
                    cx0 = x0 + rng.uniform(bw * 0.2, bw * 0.8)
                    cy0 = y0 + rng.uniform(4, bh * 0.4)
                    ctx.set_source_rgba(0.10, 0.10, 0.12, 0.55)
                    ctx.set_line_width(1.4)
                    ctx.move_to(cx0, cy0)
                    ctx.line_to(cx0 + rng.uniform(-14, 14), cy0 + rng.uniform(10, 22))
                    ctx.line_to(cx0 + rng.uniform(-18, 18), cy0 + rng.uniform(22, 38))
                    ctx.stroke()
                ctx.restore()

    # Weathering moss & vertical rain streaks (transparent glaze layer)
    moss_count = 160 if dark_gothic else 75
    for _ in range(moss_count):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        c = (0.16, 0.32, 0.14) if dark_gothic else (0.24, 0.38, 0.14)
        wacom_stroke(ctx, x, y, math.pi * 0.5 + rng.uniform(-0.35, 0.35),
                     rng.uniform(12, 34), rng.uniform(4, 11), c, alpha=0.26, bristles=3, wrap_size=size, rng=rng)

    save_surf_rgb(surf, filename)


def make_thatch_and_slate(size=512):
    # A. Rich warm hand-painted wooden shingle / thatch roof (thatch_roof.png)
    rng = np.random.default_rng(44)
    surf, ctx = new_canvas(size, size)
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.66, 0.44, 0.19), (0.58, 0.38, 0.16),
                       (0.48, 0.30, 0.12), (0.60, 0.40, 0.17))
    # Overlapping weathered medieval cedar/thatch courses
    rows = 12
    rh = size / rows
    for r in range(rows):
        y0 = r * rh
        cols = 10
        cw = size / cols
        off = (r % 2) * (cw * 0.5)
        for c in range(cols):
            x0 = (c * cw + off) % size
            tone = rng.uniform(0.84, 1.16)
            base = (min(1, 0.62 * tone), min(1, 0.41 * tone), min(1, 0.18 * tone))
            hi = tuple(min(1, v * 1.22) for v in base)
            sh = tuple(max(0, v * 0.55) for v in base)
            for ox in (0, -size):
                px = x0 + ox
                if px + cw < -4 or px > size + 4:
                    continue
                fill_mesh_gradient(ctx, px, y0, px + cw - 2, y0 + rh, hi, base, sh, base)
                # Straw/wood grain brushstrokes
                for _ in range(5):
                    wacom_stroke(ctx, px + rng.uniform(4, cw - 6), y0 + 2,
                                 math.pi * 0.5 + rng.uniform(-0.12, 0.12),
                                 rh * rng.uniform(0.75, 1.05), rng.uniform(2.0, 4.2),
                                 hi if rng.random() < 0.45 else sh, alpha=0.42, bristles=2, rng=rng)
                # Bottom lip shadow
                ctx.set_source_rgba(0.16, 0.09, 0.04, 0.68)
                ctx.rectangle(px, y0 + rh - 3.5, cw, 3.5)
                ctx.fill()
    # Moss flecks on shingles
    for _ in range(60):
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(0, math.tau), rng.uniform(8, 18), rng.uniform(4, 8),
                     (0.24, 0.40, 0.14), alpha=0.30, bristles=2, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "thatch_roof.png")

    # B. Royal Medieval Slate/Terracotta Castle Roof Tiles (roof_slate_tiles.png)
    rng = np.random.default_rng(45)
    surf, ctx = new_canvas(size, size)
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.24, 0.30, 0.42), (0.19, 0.25, 0.36),
                       (0.15, 0.20, 0.30), (0.22, 0.28, 0.40))
    rows, cols = 12, 10
    rh, cw = size / rows, size / cols
    for r in range(rows):
        y0 = r * rh
        off = (r % 2) * (cw * 0.5)
        for c in range(cols):
            x0 = (c * cw + off) % size
            t = rng.uniform(0.84, 1.18)
            base = (min(1, 0.22 * t), min(1, 0.30 * t), min(1, 0.44 * t))
            hi = tuple(min(1, v * 1.32) for v in base)
            sh = tuple(max(0, v * 0.54) for v in base)
            for ox in (0, -size):
                px = x0 + ox
                if px + cw < -4 or px > size + 4:
                    continue
                ctx.save()
                ctx.new_path()
                ctx.move_to(px + 1, y0)
                ctx.line_to(px + cw - 2, y0)
                ctx.line_to(px + cw - 2, y0 + rh * 0.68)
                ctx.curve_to(px + cw - 2, y0 + rh * 1.08, px + 1, y0 + rh * 1.08, px + 1, y0 + rh * 0.68)
                ctx.close_path()
                ctx.clip()
                fill_mesh_gradient(ctx, px, y0, px + cw, y0 + rh, hi, base, sh, base)
                ctx.restore()
                ctx.set_source_rgba(0.06, 0.08, 0.14, 0.72)
                ctx.set_line_width(2.0)
                ctx.move_to(px + 1, y0 + rh * 0.68)
                ctx.curve_to(px + 1, y0 + rh * 1.05, px + cw - 2, y0 + rh * 1.05, px + cw - 2, y0 + rh * 0.68)
                ctx.stroke()
    save_surf_rgb(surf, "roof_slate_tiles.png")


def make_wood_planks(size=512):
    rng = np.random.default_rng(55)
    surf, ctx = new_canvas(size, size)
    planks = 8
    ph = size / planks
    for p in range(planks):
        y0 = p * ph
        t = rng.uniform(0.82, 1.15)
        c_hi = (min(1, 0.56 * t), min(1, 0.36 * t), min(1, 0.18 * t))
        c_mid = (min(1, 0.44 * t), min(1, 0.27 * t), min(1, 0.13 * t))
        c_sh = (min(1, 0.30 * t), min(1, 0.18 * t), min(1, 0.08 * t))
        fill_mesh_gradient(ctx, 0, y0, size, y0 + ph, c_hi, c_mid, c_sh, c_mid)
        # Painterly wood grain strokes
        for _ in range(32):
            gy = y0 + rng.uniform(4, ph - 4)
            col = c_hi if rng.random() < 0.4 else c_sh
            wacom_stroke(ctx, rng.uniform(0, size), gy, rng.uniform(-0.05, 0.05),
                         rng.uniform(48, 130), rng.uniform(2.5, 6.5), col,
                         alpha=0.38, curve=rng.uniform(-0.08, 0.08), bristles=3, wrap_size=size, rng=rng)
        # Plank groove & warm sunlit upper bevel
        ctx.set_source_rgba(0.11, 0.06, 0.03, 0.85)
        ctx.rectangle(0, y0 + ph - 3.5, size, 3.5)
        ctx.fill()
        ctx.set_source_rgba(c_hi[0] * 1.15, c_hi[1] * 1.15, c_hi[2] * 1.1, 0.45)
        ctx.rectangle(0, y0 + 1, size, 2.0)
        ctx.fill()
        # Forged iron nail heads at board seams
        joint_x = ((p * 173 + 64) % (size - 40)) + 20
        ctx.set_source_rgba(0.10, 0.06, 0.03, 0.82)
        ctx.rectangle(joint_x, y0, 3.0, ph)
        ctx.fill()
        for nx_off in (-10, 12):
            for ny_off in (ph * 0.28, ph * 0.72):
                ctx.set_source_rgba(0.14, 0.14, 0.16, 0.90)
                ctx.arc(joint_x + nx_off, y0 + ny_off, 3.2, 0, math.tau)
                ctx.fill()
                ctx.set_source_rgba(0.55, 0.56, 0.62, 0.55)
                ctx.arc(joint_x + nx_off - 0.8, y0 + ny_off - 0.8, 1.2, 0, math.tau)
                ctx.fill()
    save_surf_rgb(surf, "wood_planks.png")


def make_mountain_rock(size=512):
    rng = np.random.default_rng(66)
    surf, ctx = new_canvas(size, size)
    # Dramatic Frazetta cool-slate & warm-ochre rock strata mesh
    palette = [
        [(0.34, 0.36, 0.42), (0.44, 0.43, 0.46), (0.28, 0.31, 0.38), (0.39, 0.38, 0.41)],
        [(0.42, 0.41, 0.44), (0.30, 0.33, 0.40), (0.46, 0.44, 0.45), (0.33, 0.35, 0.41)],
        [(0.27, 0.30, 0.37), (0.41, 0.40, 0.43), (0.35, 0.37, 0.42), (0.45, 0.43, 0.45)],
        [(0.38, 0.38, 0.42), (0.32, 0.34, 0.40), (0.43, 0.41, 0.44), (0.29, 0.32, 0.39)],
    ]
    fill_seamless_mesh_grid(ctx, size, palette)
    # Faceted directional cliff impasto brushstrokes (strong vertical/diagonal rock ribs)
    for _ in range(520):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        ang = math.pi * 0.5 + rng.uniform(-0.38, 0.38)
        r_pick = rng.random()
        if r_pick < 0.34:
            col = (0.58, 0.56, 0.54)  # warm sunlit ridge highlight
            a = 0.46
        elif r_pick < 0.68:
            col = (0.16, 0.19, 0.27)  # deep cool indigo fissure
            a = 0.54
        else:
            col = (0.36, 0.38, 0.43)
            a = 0.42
        wacom_stroke(ctx, x, y, ang, rng.uniform(26, 74), rng.uniform(6, 18),
                     col, alpha=a, curve=rng.uniform(-0.15, 0.15), bristles=4, wrap_size=size, rng=rng)
    # Subtle alpine lichen / moss streaks
    for _ in range(85):
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     math.pi * 0.5 + rng.uniform(-0.4, 0.4), rng.uniform(16, 38), rng.uniform(5, 11),
                     (0.24, 0.40, 0.17), alpha=0.28, bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "mountain_rock.png")


def make_tree_bark(size=512):
    rng = np.random.default_rng(77)
    surf, ctx = new_canvas(size, size)
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.30, 0.20, 0.12), (0.24, 0.15, 0.09),
                       (0.28, 0.18, 0.11), (0.22, 0.14, 0.08))
    # Deep vertical sinuous Wacom bark furrows
    for _ in range(460):
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        ang = math.pi * 0.5 + rng.uniform(-0.16, 0.16)
        r = rng.random()
        if r < 0.35:
            col = (0.44, 0.31, 0.19)  # warm bark ridge highlight
        elif r < 0.72:
            col = (0.11, 0.07, 0.05)  # deep dark fissure
        else:
            col = (0.28, 0.19, 0.11)
        wacom_stroke(ctx, x, y, ang, rng.uniform(34, 96), rng.uniform(3.5, 11.0),
                     col, alpha=0.58, curve=rng.uniform(-0.16, 0.16), bristles=3, wrap_size=size, rng=rng)
    # Subtle bark moss dabs
    for _ in range(55):
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(0, math.tau), rng.uniform(10, 22), rng.uniform(4, 9),
                     (0.22, 0.38, 0.14), alpha=0.34, bristles=2, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "tree_bark.png")


def make_foliage_pads(size=512):
    # Lush painterly oak moss/foliage texture + evergreen texture (for moss caps & backing)
    for fname, pal, seed in [
        ("foliage_oak.png", [(0.16, 0.42, 0.10), (0.34, 0.62, 0.16), (0.50, 0.74, 0.21), (0.09, 0.26, 0.07)], 88),
        ("foliage_pine.png", [(0.08, 0.26, 0.12), (0.14, 0.38, 0.17), (0.22, 0.50, 0.21), (0.04, 0.15, 0.08)], 89),
    ]:
        rng = np.random.default_rng(seed)
        surf, ctx = new_canvas(size, size)
        fill_mesh_gradient(ctx, 0, 0, size, size, pal[0], pal[1], pal[3], pal[0])
        for _ in range(720):
            c = pal[int(rng.integers(0, len(pal)))]
            wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                         rng.uniform(0, math.tau), rng.uniform(14, 34), rng.uniform(6, 14),
                         c, alpha=0.58, curve=rng.uniform(-0.3, 0.3), bristles=3, wrap_size=size, rng=rng)
        save_surf_rgb(surf, fname)


def make_metals_and_hero_textures(size=512):
    # 1. Burnished Gold Metal (gold_metal.png)
    rng = np.random.default_rng(91)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.96, 0.78, 0.24), (0.82, 0.58, 0.14), (0.98, 0.85, 0.34), (0.76, 0.52, 0.12)],
        [(0.84, 0.60, 0.15), (0.99, 0.88, 0.38), (0.78, 0.54, 0.13), (0.94, 0.75, 0.22)],
        [(0.95, 0.76, 0.23), (0.75, 0.50, 0.11), (0.97, 0.84, 0.32), (0.85, 0.62, 0.16)],
        [(0.80, 0.56, 0.14), (0.96, 0.80, 0.28), (0.82, 0.58, 0.14), (0.98, 0.86, 0.36)],
    ])
    for _ in range(360):
        col = (1.0, 0.94, 0.56) if rng.random() < 0.45 else (0.58, 0.36, 0.08)
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(-0.35, 0.35), rng.uniform(24, 72), rng.uniform(4, 12),
                     col, alpha=0.34, bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "gold_metal.png")

    # 2. Dark Obsidian/Battle-Worn Iron Armor (dark_iron_armor.png — Frazetta Death Dealer!)
    rng = np.random.default_rng(92)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.20, 0.22, 0.28), (0.32, 0.34, 0.42), (0.15, 0.17, 0.23), (0.27, 0.29, 0.36)],
        [(0.30, 0.32, 0.40), (0.16, 0.18, 0.24), (0.35, 0.36, 0.43), (0.21, 0.23, 0.30)],
        [(0.17, 0.19, 0.25), (0.29, 0.31, 0.38), (0.22, 0.24, 0.31), (0.33, 0.35, 0.42)],
        [(0.26, 0.28, 0.35), (0.18, 0.20, 0.26), (0.31, 0.33, 0.40), (0.19, 0.21, 0.27)],
    ])
    # Hammered forge dents & battle-scar metallic scratches
    for _ in range(420):
        r = rng.random()
        col = (0.64, 0.68, 0.78) if r < 0.30 else ((0.42, 0.34, 0.26) if r < 0.45 else (0.08, 0.09, 0.13))
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(0, math.tau), rng.uniform(14, 54), rng.uniform(2.0, 9.0),
                     col, alpha=0.42, bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "dark_iron_armor.png")

    # 3. Burnished Antique Bronze Filigree (bronze_filigree.png)
    rng = np.random.default_rng(93)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.64, 0.42, 0.19), (0.48, 0.30, 0.13), (0.72, 0.50, 0.23), (0.44, 0.27, 0.12)],
        [(0.50, 0.32, 0.14), (0.74, 0.52, 0.25), (0.46, 0.29, 0.13), (0.66, 0.44, 0.20)],
        [(0.68, 0.46, 0.21), (0.45, 0.28, 0.12), (0.70, 0.48, 0.22), (0.52, 0.33, 0.15)],
        [(0.47, 0.30, 0.13), (0.66, 0.45, 0.20), (0.49, 0.31, 0.14), (0.73, 0.51, 0.24)],
    ])
    for _ in range(300):
        col = (0.90, 0.72, 0.38) if rng.random() < 0.45 else (0.24, 0.14, 0.07)
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(0, math.tau), rng.uniform(18, 52), rng.uniform(3, 9),
                     col, alpha=0.38, bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "bronze_filigree.png")

    # 4. Vallejo/Frazetta Sun-Bronzed Oiled Hero Skin (hero_skin_oiled.png)
    rng = np.random.default_rng(94)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.78, 0.52, 0.35), (0.68, 0.43, 0.27), (0.83, 0.58, 0.40), (0.64, 0.39, 0.24)],
        [(0.70, 0.45, 0.29), (0.84, 0.59, 0.41), (0.67, 0.42, 0.27), (0.79, 0.53, 0.36)],
        [(0.81, 0.55, 0.38), (0.65, 0.40, 0.25), (0.80, 0.54, 0.37), (0.71, 0.46, 0.30)],
        [(0.66, 0.41, 0.26), (0.82, 0.56, 0.38), (0.69, 0.44, 0.28), (0.83, 0.58, 0.40)],
    ])
    for _ in range(280):
        col = (0.94, 0.72, 0.54) if rng.random() < 0.45 else (0.50, 0.26, 0.16)
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(0, math.tau), rng.uniform(22, 62), rng.uniform(8, 18),
                     col, alpha=0.22, bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "hero_skin_oiled.png")

    # 5. Shaggy Wolf-Mane Fur Pelt (wolf_fur_pelt.png)
    rng = np.random.default_rng(95)
    surf, ctx = new_canvas(size, size)
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.24, 0.21, 0.19), (0.18, 0.16, 0.15),
                       (0.14, 0.12, 0.11), (0.21, 0.18, 0.16))
    for _ in range(1100):
        r = rng.random()
        if r < 0.32:
            col = (0.68, 0.64, 0.58)
        elif r < 0.65:
            col = (0.38, 0.34, 0.30)
        else:
            col = (0.12, 0.10, 0.10)
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     math.pi * 0.5 + rng.uniform(-0.34, 0.34),
                     rng.uniform(22, 58), rng.uniform(2.5, 6.5),
                     col, alpha=0.68, curve=rng.uniform(-0.22, 0.22), bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "wolf_fur_pelt.png")

    # 6. Royal Blue Cloth & Crimson Battle Cloak
    for fname, pal, seed in [
        ("royal_blue_cloth.png", [(0.11, 0.26, 0.72), (0.18, 0.38, 0.86), (0.06, 0.14, 0.48), (0.24, 0.48, 0.94)], 96),
        ("crimson_cloak.png", [(0.58, 0.08, 0.10), (0.76, 0.14, 0.15), (0.34, 0.04, 0.06), (0.86, 0.22, 0.18)], 97),
    ]:
        rng = np.random.default_rng(seed)
        surf, ctx = new_canvas(size, size)
        fill_seamless_mesh_grid(ctx, size, [
            [pal[0], pal[1], pal[2], pal[0]],
            [pal[1], pal[2], pal[0], pal[1]],
            [pal[2], pal[0], pal[1], pal[2]],
            [pal[0], pal[1], pal[2], pal[0]],
        ])
        for _ in range(420):
            col = pal[3] if rng.random() < 0.38 else pal[2]
            wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                         math.pi * 0.5 + rng.uniform(-0.25, 0.25),
                         rng.uniform(24, 68), rng.uniform(4, 12),
                         col, alpha=0.28, bristles=3, wrap_size=size, rng=rng)
        save_surf_rgb(surf, fname)

    # 7. Windmill Sail Canvas (sail_canvas.png)
    rng = np.random.default_rng(98)
    surf, ctx = new_canvas(size, size)
    fill_mesh_gradient(ctx, 0, 0, size, size,
                       (0.95, 0.90, 0.78), (0.88, 0.81, 0.66),
                       (0.82, 0.73, 0.56), (0.91, 0.85, 0.72))
    for _ in range(360):
        col = (0.99, 0.96, 0.88) if rng.random() < 0.45 else (0.72, 0.63, 0.48)
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(-0.1, 0.1), rng.uniform(30, 90), rng.uniform(3, 8),
                     col, alpha=0.26, bristles=2, wrap_size=size, rng=rng)
    # Subtle stitched sailcloth grid
    ctx.set_source_rgba(0.50, 0.40, 0.28, 0.45)
    ctx.set_line_width(2.0)
    for k in range(0, size, 64):
        ctx.move_to(k, 0); ctx.line_to(k, size)
        ctx.move_to(0, k); ctx.line_to(size, k)
    ctx.stroke()
    save_surf_rgb(surf, "sail_canvas.png")

    # 8. Veined Classical Marble (marble_stone.png)
    rng = np.random.default_rng(99)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.92, 0.91, 0.87), (0.84, 0.85, 0.86), (0.95, 0.93, 0.89), (0.86, 0.87, 0.88)],
        [(0.85, 0.86, 0.87), (0.95, 0.94, 0.90), (0.83, 0.84, 0.86), (0.92, 0.91, 0.88)],
        [(0.93, 0.92, 0.88), (0.82, 0.84, 0.86), (0.94, 0.93, 0.89), (0.85, 0.86, 0.87)],
        [(0.86, 0.87, 0.88), (0.94, 0.93, 0.90), (0.84, 0.85, 0.87), (0.92, 0.91, 0.88)],
    ])
    for _ in range(110):
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     0.65 + rng.uniform(-0.35, 0.35), rng.uniform(45, 130), rng.uniform(2.5, 8.5),
                     (0.56, 0.60, 0.66), alpha=0.24, curve=rng.uniform(-0.35, 0.35), bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "marble_stone.png")

    # 9. Painterly Ocean Water (water_azure.png)
    rng = np.random.default_rng(100)
    surf, ctx = new_canvas(size, size)
    fill_seamless_mesh_grid(ctx, size, [
        [(0.12, 0.42, 0.68), (0.18, 0.52, 0.76), (0.10, 0.37, 0.62), (0.16, 0.48, 0.72)],
        [(0.17, 0.50, 0.74), (0.11, 0.39, 0.65), (0.20, 0.55, 0.79), (0.13, 0.44, 0.69)],
        [(0.10, 0.38, 0.64), (0.19, 0.53, 0.77), (0.14, 0.45, 0.70), (0.18, 0.51, 0.75)],
        [(0.16, 0.48, 0.73), (0.12, 0.41, 0.67), (0.17, 0.50, 0.75), (0.11, 0.39, 0.64)],
    ])
    for _ in range(440):
        r = rng.random()
        col = (0.46, 0.78, 0.95) if r < 0.35 else ((0.06, 0.24, 0.46) if r < 0.70 else (0.22, 0.58, 0.82))
        wacom_stroke(ctx, rng.uniform(0, size), rng.uniform(0, size),
                     rng.uniform(-0.18, 0.18), rng.uniform(26, 72), rng.uniform(3.5, 10.0),
                     col, alpha=0.32, curve=rng.uniform(-0.18, 0.18), bristles=3, wrap_size=size, rng=rng)
    save_surf_rgb(surf, "water_azure.png")


# ---------------------------------------------------------------------------
# 3. ISOMETRIC TERRAIN TILES & 12-FRAME SHIMMERING PAINTERLY OCEAN
# ---------------------------------------------------------------------------
def generate_isometric_terrain():
    """
    Generate crisp seamless 64x32 meadow tiles, painterly beveled cobblestone road,
    organic foaming grassy shorelines, and 12 smooth seamless looping frames of
    vibrant cerulean/turquoise ocean waves (ZERO repetitive diagonal zebra stripes!).
    """
    W, H = 64, 32
    yy, xx = np.mgrid[0:H, 0:W]
    dx = np.abs(xx - (W - 1) / 2.0) / (W / 2.0)
    dy = np.abs(yy - (H - 1) / 2.0) / (H / 2.0)
    diamond = (dx + dy) <= 1.028

    grass_tex = np.array(Image.open(os.path.join(TEX_DIR, "grass_meadow.png")).convert("RGB"), dtype=np.float32)
    cobble_tex = np.array(Image.open(os.path.join(TEX_DIR, "cobblestone.png")).convert("RGB"), dtype=np.float32)
    ts = grass_tex.shape[0]

    # 1. Four lush painted meadow grass tiles
    tints = [
        np.array([1.00, 1.01, 0.98]),
        np.array([0.96, 0.99, 0.96]),
        np.array([1.04, 1.03, 0.97]),
        np.array([0.98, 1.01, 1.00]),
    ]
    for i in range(4):
        ox = (i * 113) % ts
        oy = (i * 89) % ts
        patch = np.zeros((H, W, 4), dtype=np.uint8)
        for y in range(H):
            for x in range(W):
                if diamond[y, x]:
                    # 2:1 foreshortened sampling so grass strokes read crisply in isometry
                    px = grass_tex[(y * 4 + oy) % ts, (x * 2 + ox) % ts] * tints[i]
                    patch[y, x, :3] = np.clip(px, 0, 255)
                    patch[y, x, 3] = 255
        Image.fromarray(patch, "RGBA").save(os.path.join(TERRAIN_DIR, f"grass_{i}.png"), optimize=True)

    # 2. Painterly beveled cobblestone road overlay
    rng = np.random.default_rng(77)
    # Soft noise perturbation for natural mossy stone edge
    noise = tileable_fbm(64, octaves=3, base_freq=6, seed=77)[:H, :W] * 0.24 - 0.12
    road_dist = np.sqrt(((xx - 31.5) / 28.5) ** 2 + ((yy - 15.5) / 14.2) ** 2) + noise
    road_alpha = np.clip((1.04 - road_dist) * 4.2, 0.0, 1.0)
    road_img = np.zeros((H, W, 4), dtype=np.uint8)
    for y in range(H):
        for x in range(W):
            a = int(road_alpha[y, x] * 255)
            if a > 4:
                px = cobble_tex[(y * 4) % ts, (x * 4) % ts]
                # Slight darkening along road outer border to seat cobblestones into meadow
                border_ao = 0.84 + 0.16 * min(1.0, road_alpha[y, x] * 1.4)
                road_img[y, x, :3] = np.clip(px * border_ao, 0, 255)
                road_img[y, x, 3] = a
    Image.fromarray(road_img, "RGBA").save(os.path.join(TERRAIN_DIR, "road_overlay.png"), optimize=True)

    # 3. Organic grassy bank + shallow turquoise & white sea-foam coastal shorelines!
    nx_n = (xx - 31.5) / 32.0
    ny_n = (yy - 15.5) / 16.0
    u = nx_n + ny_n
    v = -nx_n + ny_n
    wob = np.sin(xx * 0.28 + yy * 0.24) * 0.11 + np.cos(xx * 0.17 - yy * 0.36) * 0.08
    sides = {
        "nw": (-u - 0.28 + wob),
        "se": ( u - 0.28 + wob),
        "ne": (-v - 0.28 + wob),
        "sw": ( v - 0.28 + wob),
    }
    for sname, val in sides.items():
        fringe = np.zeros((H, W, 4), dtype=np.uint8)
        for y in range(H):
            for x in range(W):
                if not diamond[y, x]:
                    continue
                d = val[y, x]
                if d > 0.06:
                    # Lush grassy bank edge
                    a = min(1.0, (d - 0.06) * 4.2)
                    px = grass_tex[(y * 4 + 40) % ts, (x * 2 + 40) % ts]
                    # Warm sandy earthen lip right near water
                    if d < 0.24:
                        t_sand = (0.24 - d) / 0.18
                        px = px * (1.0 - t_sand * 0.52) + np.array([178.0, 162.0, 114.0]) * (t_sand * 0.52)
                    fringe[y, x, :3] = np.clip(px, 0, 255)
                    fringe[y, x, 3] = int(a * 255)
                elif d > -0.14:
                    # Delicate shallow turquoise halo & frothy painterly white sea-foam!
                    t_foam = 1.0 - abs(d + 0.03) / 0.11
                    t_foam = max(0.0, t_foam)
                    foam_col = np.array([182.0, 232.0, 242.0]) * 0.65 + np.array([245.0, 252.0, 255.0]) * 0.35
                    fringe[y, x, :3] = np.clip(foam_col, 0, 255)
                    fringe[y, x, 3] = int(min(1.0, t_foam * 0.62) * 255)
        Image.fromarray(fringe, "RGBA").save(os.path.join(TERRAIN_DIR, f"shore_{sname}.png"), optimize=True)

    # 4. 12-FRAME SILKY-SMOOTH SEAMLESS PAINTERLY OCEAN BACKGROUND (256x128) + transparent water_0..11!
    # Clean any stale water_bg_*.png or water_*.png first
    for f in os.listdir(TERRAIN_DIR):
        if f.startswith("water_bg_") or f.startswith("water_"):
            os.remove(os.path.join(TERRAIN_DIR, f))

    BW, BH = 256, 128
    by, bx = np.mgrid[0:BH, 0:BW].astype(np.float32)
    u_x = bx / BW * math.tau
    v_y = by / BH * math.tau
    # Organic multi-octave noise field (strictly periodic on 256x128!)
    n1 = tileable_fbm(256, octaves=4, base_freq=4, seed=401)[:BH, :]
    n2 = tileable_fbm(256, octaves=4, base_freq=8, seed=402)[:BH, :]
    # Make n1/n2 periodic in Y too by sampling from a 128x256 periodic field
    n_y1 = np.repeat(tileable_fbm(128, octaves=4, base_freq=4, seed=403), 2, axis=1)
    n_y2 = np.roll(n_y1, 64, axis=1)

    # Build two seamless 256x128 organic cellular/fBm fields for non-striped shimmering water
    f_a = np.tile(tileable_fbm(128, octaves=4, base_freq=4, seed=411), (1, 2))
    f_b = np.tile(tileable_fbm(128, octaves=4, base_freq=6, seed=412), (1, 2))
    f_c = np.roll(np.tile(tileable_fbm(128, octaves=3, base_freq=8, seed=413), (1, 2)), 48, axis=1)
    N_WATER = 12
    for fi in range(N_WATER):
        phase = (fi / N_WATER) * math.tau
        # Drift smoothly in isometric horizontal ripples (short dappled painterly wavelets, ZERO stripes!)
        sh_x = int(round((fi / N_WATER) * 128))
        sh_y = int(round(math.sin(phase) * 4))
        fa = np.roll(np.roll(f_a, sh_x, axis=1), sh_y, axis=0)
        fb = np.roll(np.roll(f_b, -sh_x, axis=1), -sh_y, axis=0)
        fc = np.roll(f_c, sh_x // 2, axis=1)

        # Gentle horizontal-ish dappled sea swells + interfering wave crests
        ripple_a = np.sin(v_y * 4.0 + fa * 7.5 + phase) * np.cos(u_x * 2.0 + fb * 5.2 - phase)
        ripple_b = np.sin(v_y * 6.0 - u_x * 1.0 + fc * 8.0 - phase) * 0.55
        swell = 0.55 * (fa * 2.0 - 1.0) + 0.30 * ripple_a + 0.25 * ripple_b

        # Broken crescent sunlit water glints & delicate sparkling flecks
        crest = np.clip((ripple_a * 0.65 + ripple_b * 0.55 + (fb - 0.45) - 0.36) * 2.4, 0.0, 1.0) ** 1.9
        sparkle = np.clip((np.sin(v_y * 9.0 + fa * 10.0 + phase) * np.cos(u_x * 5.0 + fc * 9.0 - phase) - 0.68) * 3.8, 0.0, 1.0) ** 2.0

        # Lush HoMM3 / King's Bounty sunlit sapphire-to-turquoise ocean palette
        r = 24.0 + 24.0 * np.clip(swell * 0.5 + 0.5, 0, 1) + 32.0 * crest + 42.0 * sparkle
        g = 92.0 + 38.0 * np.clip(swell * 0.5 + 0.5, 0, 1) + 36.0 * crest + 36.0 * sparkle
        b = 148.0 + 36.0 * np.clip(swell * 0.5 + 0.5, 0, 1) + 28.0 * crest + 24.0 * sparkle

        rgb = np.stack([np.clip(r, 0, 255), np.clip(g, 0, 255), np.clip(b, 0, 255)], axis=-1).astype(np.uint8)
        Image.fromarray(rgb, "RGB").save(os.path.join(TERRAIN_DIR, f"water_bg_{fi}.png"), optimize=True)

        # Transparent 64x32 overlay diamond (kept tiny so renderer blends cleanly over water_bg)
        empty = np.zeros((H, W, 4), dtype=np.uint8)
        Image.fromarray(empty, "RGBA").save(os.path.join(TERRAIN_DIR, f"water_{fi}.png"), optimize=True)

    print(f"Generated ALL isometric terrain tiles + {N_WATER}-frame painterly ocean water!")


def main():
    print("=== Champions of Honor v0.02 Vector & Digital-Painting Texture Studio ===")
    make_leaf_oak_clusters(512)
    make_leaf_pine_bough(512)
    make_grass(512)
    make_cobblestone(512)
    make_stone_masonry(512, "castle_stone.png", dark_gothic=False)
    make_stone_masonry(512, "cemetery_stone.png", dark_gothic=True)
    make_thatch_and_slate(512)
    make_wood_planks(512)
    make_mountain_rock(512)
    make_tree_bark(512)
    make_foliage_pads(512)
    make_metals_and_hero_textures(512)
    generate_isometric_terrain()
    print("=== ALL VECTOR MESH-GRADIENT & WACOM BRUSH TEXTURES COMPLETE ===")


if __name__ == "__main__":
    main()
