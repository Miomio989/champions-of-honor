"""
v0.10 hero art: Lady Isolde Wren, the Marchwarden Ranger.  The knight's 8-direction idle / move sheets and portrait are
re-dyed (royal-blue cloth -> Greenmarch forest green, with a warmer leather tone), so she shares his animation set.

Usage:  python3 assets_src/scripts/build_v10_heroes.py
"""
import json
import os
import shutil

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
SPR = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "sprites"))


def dye(r, g, b):
    """Blue cloth (b clearly above r and g) becomes forest green; metal, skin and gold are left alone."""
    if b > r + 18 and b >= g - 4:
        k = b / 255.0
        return (int(r * 0.55 + g * 0.1), min(255, int(b * 0.78 + g * 0.12)), int(r * 0.35 + g * 0.2))
    return (r, g, b)


def recolor(src, dst):
    im = pygame.image.load(src).convert_alpha()
    out = pygame.Surface(im.get_size(), pygame.SRCALPHA)
    w, h = im.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = im.get_at((x, y))
            if a:
                out.set_at((x, y), dye(r, g, b) + (a,))
    pygame.image.save(out, dst)


def main():
    pygame.init()
    pygame.display.set_mode((16, 16))
    src, dst = os.path.join(SPR, "hero"), os.path.join(SPR, "ranger")
    os.makedirs(dst, exist_ok=True)
    for name in ("idle_sheet", "move_sheet", "portrait"):
        recolor(os.path.join(src, f"hero_{name}.png"), os.path.join(dst, f"ranger_{name}.png"))
        print("built ranger", name)
    with open(os.path.join(src, "hero_meta.json"), "r", encoding="utf-8") as f:
        meta = json.load(f)
    for an in meta["animations"].values():
        an["sheet"] = an["sheet"].replace("hero_", "ranger_")
    with open(os.path.join(dst, "ranger_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    main()
