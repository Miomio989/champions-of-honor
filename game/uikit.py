"""
Asset-driven UI kit loader (v0.11).

Wraps the pre-rendered 9-slice art in assets/sprites/ui_kit/ (see assets_src/scripts/build_ui_kit.py):
ornate gold panel frames with ruby bosses over tooled leather, lacquered buttons in several states,
recessed slots, banner plates and filigree dividers.  Everything is cached per (size, tint) so the
per-frame cost is a single blit - friendly to 2010-era hardware.

Falls back gracefully (returns None) if the art folder is missing, so the old code-drawn look remains a
safety net and the game never crashes on a partial copy.
"""
import os

import pygame

from game.constants import SPRITES_DIR

KIT_DIR = os.path.join(SPRITES_DIR, "ui_kit")
_raw = {}
_cache = {}


def _load(name):
    if name not in _raw:
        path = os.path.join(KIT_DIR, name)
        try:
            img = pygame.image.load(path)
            try:
                img = img.convert_alpha() if pygame.display.get_surface() else img
            except pygame.error:
                pass
        except (pygame.error, FileNotFoundError, OSError):
            img = None
        _raw[name] = img
    return _raw[name]


def available():
    return _load("panel_frame.png") is not None and _load("panel_fill.png") is not None


def nine_slice(img, w, h, c, fill_center=False):
    """Compose a w x h surface from a 9-slice source with corner size c."""
    sw, sh = img.get_size()
    w, h = max(w, 2 * c), max(h, 2 * c)
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    sub = img.subsurface
    out.blit(sub((0, 0, c, c)), (0, 0))
    out.blit(sub((sw - c, 0, c, c)), (w - c, 0))
    out.blit(sub((0, sh - c, c, c)), (0, h - c))
    out.blit(sub((sw - c, sh - c, c, c)), (w - c, h - c))
    mw, mh = w - 2 * c, h - 2 * c
    if mw > 0:
        out.blit(pygame.transform.scale(sub((c, 0, sw - 2 * c, c)), (mw, c)), (c, 0))
        out.blit(pygame.transform.scale(sub((c, sh - c, sw - 2 * c, c)), (mw, c)), (c, h - c))
    if mh > 0:
        out.blit(pygame.transform.scale(sub((0, c, c, sh - 2 * c)), (c, mh)), (0, c))
        out.blit(pygame.transform.scale(sub((sw - c, c, c, sh - 2 * c)), (c, mh)), (w - c, c))
    if fill_center and mw > 0 and mh > 0:
        out.blit(pygame.transform.scale(sub((c, c, sw - 2 * c, sh - 2 * c)), (mw, mh)), (c, c))
    return out


def panel(w, h, fill=(62, 42, 28)):
    """Ornate framed leather panel, tinted by `fill` (the old flat-colour parameter)."""
    key = ("panel", w, h, tuple(fill))
    if key in _cache:
        return _cache[key]
    frame, tex = _load("panel_frame.png"), _load("panel_fill.png")
    if frame is None or tex is None:
        return None
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    tw, th = tex.get_size()
    inner = pygame.Surface((w, h))
    for y in range(0, h, th):
        for x in range(0, w, tw):
            inner.blit(tex, (x, y))
    k = [min(2.6, max(0.1, c / 118.0)) for c in fill]
    tint = pygame.Surface((w, h))
    tint.fill((min(255, int(255 * k[0])), min(255, int(255 * k[1])), min(255, int(255 * k[2]))))
    inner.blit(tint, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (3, 3, w - 6, h - 6), border_radius=3)
    inner = inner.convert_alpha()
    inner.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surf.blit(inner, (0, 0))
    surf.blit(nine_slice(frame, w, h, 34), (0, 0))
    _cache[key] = surf
    return surf


def button(w, h, state="normal"):
    key = ("btn", w, h, state)
    if key in _cache:
        return _cache[key]
    img = _load("btn_%s.png" % state)
    if img is None:
        return None
    surf = nine_slice(img, w, h, 14, fill_center=True)
    _cache[key] = surf
    return surf


def slot(w, h):
    key = ("slot", w, h)
    if key not in _cache:
        img = _load("slot.png")
        _cache[key] = nine_slice(img, w, h, 10) if img is not None else None
    return _cache[key]


def title_plate(w=256):
    key = ("plate", w)
    if key not in _cache:
        img = _load("title_plate.png")
        if img is None:
            _cache[key] = None
        else:
            cap = 44
            sw, sh = img.get_size()
            out = pygame.Surface((max(w, 2 * cap), sh), pygame.SRCALPHA)
            out.blit(img.subsurface((0, 0, cap, sh)), (0, 0))
            out.blit(img.subsurface((sw - cap, 0, cap, sh)), (out.get_width() - cap, 0))
            out.blit(pygame.transform.scale(img.subsurface((cap, 0, sw - 2 * cap, sh)), (out.get_width() - 2 * cap, sh)), (cap, 0))
            _cache[key] = out
    return _cache[key]


def divider():
    return _load("ornament_divider.png")
