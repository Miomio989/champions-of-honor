"""
Top-down overview drawing of a generated map (v0.10) - used by the New Adventure screen and by the
`coh.py --render-map-previews` hook.  Pure pygame surface drawing, no display needed.
"""
import pygame

from game.constants import TERRAIN_GRASS, TERRAIN_ROAD, TERRAIN_SAND, TERRAIN_WATER

ZONE_COLORS = ((90, 200, 110), (232, 200, 80), (222, 90, 70))
RELIC_TYPES = ("relic_cache", "golden_armor", "plate_cuirass", "archmage_robe", "clover_of_fortune", "lion_shield")
BOOST_TYPES = ("drill_yard", "bulwark_monument", "observatory", "scholar_tower", "war_memorial")


def render_overview(gm, max_px=372, min_cell=3):
    """Returns (surface, counts).  counts summarises mines / guarded prizes / relics / stacks / dwellings / boosts."""
    from game import mapgen
    from game import mines as mineslib
    n = gm.width
    S = max(min_cell, max_px // n)
    surf = pygame.Surface((n * S, gm.height * S))
    cols = {TERRAIN_WATER: (44, 98, 150), TERRAIN_GRASS: (84, 138, 58), TERRAIN_ROAD: (172, 166, 156),
            TERRAIN_SAND: (222, 190, 124)}
    for y in range(gm.height):
        for x in range(n):
            surf.fill(cols[gm.terrain[y][x]], (x * S, y * S, S, S))
    counts = {"mines": 0, "guarded": 0, "relics": 0, "stacks": 0, "dwell": 0, "boost": 0, "visit": 0}
    for o in gm.objects:
        t = o.obj_type
        if o.sprite_cat == "nature":
            col = (34, 78, 34) if t in ("pine", "oak", "palm") else (112, 112, 112)
            for bx, by in o.blocked_tiles:
                surf.fill(col, (bx * S, by * S, S, S))
            continue
        tiles = o.trigger_tiles or o.blocked_tiles
        if not tiles:
            continue
        tx, ty = tiles[0]
        if t == "castle":
            r = (tx * S - 4 * S, ty * S - 2 * S, 5 * S, 5 * S)
            pygame.draw.rect(surf, (60, 110, 240), r)
            pygame.draw.rect(surf, (255, 255, 255), r, 1)
            continue
        if t.startswith("creature_"):
            counts["stacks"] += 1
            r = (tx * S - 1, ty * S - 1, S + 2, S + 2)
            pygame.draw.rect(surf, ZONE_COLORS[o.payload.get("zone", 0)], r)
            pygame.draw.rect(surf, (30, 10, 10), r, 1)
            continue
        if mineslib.is_mine(t):
            counts["mines"] += 1
            r = (tx * S - 1, ty * S - 1, S + 3, S + 3)
            pygame.draw.rect(surf, (255, 150, 40), r)
            pygame.draw.rect(surf, (40, 20, 6), r, 1)
        else:
            if t in RELIC_TYPES:
                counts["relics"] += 1
            if t in mapgen.DWELLINGS:
                counts["dwell"] += 1
            if t in BOOST_TYPES:
                counts["boost"] += 1
            col = (255, 238, 80) if o.sprite_cat == "pickups" else (250, 250, 250)
            surf.fill(col, (tx * S, ty * S, S, S))
        if o.payload.get("guard"):
            counts["guarded"] += 1
    sx, sy = gm.hero_start
    pygame.draw.circle(surf, (255, 255, 255), (sx * S + S // 2, sy * S + S // 2), max(3, S))
    return surf, counts
