"""
"New Adventure" setup screen (v0.09): choose the random-map settings and the hero, see a live preview of the map
that the seed will produce, then ride out.  Rendered at a fixed 1280x720 and scaled like the town / inventory screens.

Keys: digits / Backspace edit the seed, R = new random seed, Enter = start, Esc = cancel.
"""
import random

import pygame

from game import heroes as herolib
from game import mapgen
from game.constants import (COL_GOLD_BRIGHT, COL_GOLD_DIM, COL_TEXT_LIGHT, COL_TEXT_MUTED, TERRAIN_GRASS, TERRAIN_ROAD,
                            TERRAIN_SAND, TERRAIN_WATER)
from game.ui import draw_ornate_panel, draw_button, wrap_text

LW, LH = 1280, 720
OPTIONS = (
    ("size", "Map size", (("small", "Small 36"), ("medium", "Medium 48"), ("large", "Large 64"))),
    ("biome", "Terrain", (("meadow", "Meadow"), ("desert", "Desert"), ("mixed", "Mixed"))),
    ("water", "Sea level", (("low", "Wide land"), ("normal", "Balanced"), ("high", "Islands"))),
    ("difficulty", "Neutral hosts", (("easy", "Easy"), ("normal", "Normal"), ("hard", "Hard"))),
)
ZONE_COLORS = ((90, 200, 110), (232, 200, 80), (222, 90, 70))


class NewGameScreen:
    def __init__(self, assets, audio, spec=None, hero_kind="knight", can_cancel=True):
        self.assets = assets
        self.audio = audio
        self.spec = mapgen.normalize_spec(spec or {"seed": random.randint(1, 999999)})
        self.hero_kind = hero_kind if hero_kind in herolib.HEROES else "knight"
        self.can_cancel = can_cancel
        self.done = False
        self.cancelled = False
        self.result = None
        self.t = 0.0
        self.mouse = (0, 0)
        self._hot = []
        self._canvas = None
        self._preview = None
        self._info = None
        self._dirty = True
        self.seed_text = str(self.spec["seed"])
        f_serif = "georgia,timesnewroman,serif"
        f_sans = "dejavusans,verdana,arial,sans-serif"
        self.f_title = pygame.font.SysFont(f_serif, 34, bold=True)
        self.f_head = pygame.font.SysFont(f_serif, 19, bold=True)
        self.f_body = pygame.font.SysFont(f_sans, 14)
        self.f_small = pygame.font.SysFont(f_sans, 12)
        self.f_btn = pygame.font.SysFont(f_serif, 15, bold=True)
        self.f_big = pygame.font.SysFont(f_serif, 22, bold=True)

    # ---------------------------------------------------------------- state
    def set_seed(self, seed):
        self.spec["seed"] = max(0, int(seed))
        self.seed_text = str(self.spec["seed"])
        self._dirty = True

    def do(self, act):
        kind = act[0]
        if self.audio:
            self.audio.play_sfx("ui_click", 0.5)
        if kind == "opt":
            self.spec[act[1]] = act[2]
            self._dirty = True
        elif kind == "hero":
            self.hero_kind = act[1]
        elif kind == "seed_add":
            self.set_seed(self.spec["seed"] + act[1])
        elif kind == "reroll":
            self.set_seed(random.randint(1, 999999))
        elif kind == "start":
            self.result = (dict(self.spec), self.hero_kind)
            self.done = True
        elif kind == "cancel" and self.can_cancel:
            self.cancelled = True
            self.done = True

    def _refresh(self):
        """(Re)generate the preview map for the current settings."""
        from game.map_data import GameMap
        gm = GameMap("random", self.spec)
        n = gm.width
        S = max(3, 372 // n)
        surf = pygame.Surface((n * S, n * S))
        cols = {TERRAIN_WATER: (44, 98, 150), TERRAIN_GRASS: (84, 138, 58), TERRAIN_ROAD: (176, 170, 160), TERRAIN_SAND: (222, 190, 124)}
        for y in range(n):
            for x in range(n):
                c = cols[gm.terrain[y][x]]
                if gm.terrain[y][x] == TERRAIN_ROAD and (x, y) not in gm.sand_roads:
                    c = (172, 166, 156)
                surf.fill(c, (x * S, y * S, S, S))
        zone_of = getattr(gm, "zone_of_tile", None)
        counts = {"mines": 0, "guarded": 0, "relics": 0, "stacks": 0, "dwell": 0, "boost": 0}
        for o in gm.objects:
            t = o.obj_type
            if o.sprite_cat == "nature":
                if o.blocked_tiles:
                    col = (34, 78, 34) if t in ("pine", "oak", "palm") else (112, 112, 112)
                    for bx, by in o.blocked_tiles:
                        surf.fill(col, (bx * S, by * S, S, S))
                continue
            tiles = o.trigger_tiles or o.blocked_tiles
            if not tiles:
                continue
            tx, ty = tiles[0]
            if t == "castle":
                pygame.draw.rect(surf, (60, 110, 240), (tx * S - 4 * S, ty * S - 2 * S, 5 * S, 5 * S))
                pygame.draw.rect(surf, (255, 255, 255), (tx * S - 4 * S, ty * S - 2 * S, 5 * S, 5 * S), 1)
                continue
            if t.startswith("creature_"):
                counts["stacks"] += 1
                z = o.payload.get("zone", 0)
                pygame.draw.rect(surf, ZONE_COLORS[z], (tx * S - 1, ty * S - 1, S + 2, S + 2))
                pygame.draw.rect(surf, (30, 10, 10), (tx * S - 1, ty * S - 1, S + 2, S + 2), 1)
                continue
            from game import mines as mineslib
            if mineslib.is_mine(t):
                counts["mines"] += 1
                pygame.draw.rect(surf, (255, 150, 40), (tx * S - 1, ty * S - 1, S + 3, S + 3))
                pygame.draw.rect(surf, (40, 20, 6), (tx * S - 1, ty * S - 1, S + 3, S + 3), 1)
            else:
                if t in ("relic_cache", "golden_armor", "plate_cuirass", "archmage_robe", "clover_of_fortune", "lion_shield"):
                    counts["relics"] += 1
                if t in mapgen.DWELLINGS:
                    counts["dwell"] += 1
                if t in ("drill_yard", "bulwark_monument", "observatory"):
                    counts["boost"] += 1
                col = (255, 238, 80) if o.sprite_cat == "pickups" else (250, 250, 250)
                surf.fill(col, (tx * S, ty * S, S, S))
            if o.payload.get("guard"):
                counts["guarded"] += 1
        sx, sy = gm.hero_start
        pygame.draw.circle(surf, (255, 255, 255), (sx * S + S // 2, sy * S + S // 2), max(3, S))
        self._preview = surf
        self._info = {"name": gm.name, "land": mapgen.stats(gm)["land"], "size": n, **counts}
        self._dirty = False

    # ---------------------------------------------------------------- events
    def _to_logical(self, pos, scale):
        return int(pos[0] * scale), int(pos[1] * scale)

    def handle_event(self, ev, scale=1.0):
        if ev.type == pygame.MOUSEMOTION:
            self.mouse = self._to_logical(ev.pos, scale)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.mouse = self._to_logical(ev.pos, scale)
            for rect, act in reversed(self._hot):
                if rect.collidepoint(self.mouse):
                    self.do(act)
                    break
        elif ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.do(("cancel",))
            elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.do(("start",))
            elif ev.key == pygame.K_r:
                self.do(("reroll",))
            elif ev.key == pygame.K_BACKSPACE:
                self.seed_text = self.seed_text[:-1]
                self.set_seed(int(self.seed_text or "0"))
                self.seed_text = self.seed_text or "0"
            elif ev.unicode and ev.unicode.isdigit() and len(self.seed_text) < 9:
                self.seed_text = (self.seed_text.lstrip("0") + ev.unicode) if self.seed_text != "0" else ev.unicode
                self.set_seed(int(self.seed_text))

    def update(self, dt):
        self.t += dt

    # ---------------------------------------------------------------- drawing
    def _btn(self, surf, rect, label, act, active=False, accent=False):
        self._hot.append((rect, act))
        draw_button(surf, rect, label, self.f_btn, hovered=rect.collidepoint(self.mouse), active=active, accent=accent)

    def render(self, surf):
        if self._dirty:
            self._refresh()
        self._hot = []
        # backdrop: dusk gradient
        for y in range(LH):
            k = y / float(LH)
            surf.fill((int(22 + 30 * k), int(24 + 22 * k), int(46 - 10 * k)), (0, y, LW, 1))
        title = self.f_title.render("A New Adventure", True, COL_GOLD_BRIGHT)
        surf.blit(self.f_title.render("A New Adventure", True, (20, 12, 6)), (42, 22))
        surf.blit(title, (40, 20))
        sub = self.f_body.render("Every realm is grown from its seed: share the seed and a friend rides the very same map.", True, COL_TEXT_MUTED)
        surf.blit(sub, (42, 66))

        # ---- left: settings
        left = pygame.Rect(40, 100, 560, 536)
        draw_ornate_panel(surf, left, fill=(44, 30, 20), border_inner=COL_GOLD_DIM)
        y = left.y + 18
        for key, label, choices in OPTIONS:
            surf.blit(self.f_head.render(label, True, COL_GOLD_BRIGHT), (left.x + 20, y))
            bw = (left.w - 40 - 2 * 10) // 3
            for i, (val, txt) in enumerate(choices):
                r = pygame.Rect(left.x + 20 + i * (bw + 10), y + 26, bw, 34)
                self._btn(surf, r, txt, ("opt", key, val), active=self.spec[key] == val)
            y += 76
        # seed row
        surf.blit(self.f_head.render("Seed", True, COL_GOLD_BRIGHT), (left.x + 20, y))
        r = pygame.Rect(left.x + 20, y + 26, 44, 34)
        self._btn(surf, r, "-", ("seed_add", -1))
        box = pygame.Rect(r.right + 8, y + 26, 190, 34)
        pygame.draw.rect(surf, (20, 14, 8), box)
        pygame.draw.rect(surf, COL_GOLD_DIM, box, 2)
        cur = "_" if int(self.t * 2) % 2 == 0 else " "
        st = self.f_big.render(self.seed_text + cur, True, COL_TEXT_LIGHT)
        surf.blit(st, (box.x + 10, box.centery - st.get_height() // 2))
        r2 = pygame.Rect(box.right + 8, y + 26, 44, 34)
        self._btn(surf, r2, "+", ("seed_add", 1))
        r3 = pygame.Rect(r2.right + 10, y + 26, left.right - 20 - r2.right - 10, 34)
        self._btn(surf, r3, "Roll new seed [R]", ("reroll",))
        y += 76
        # hero row
        surf.blit(self.f_head.render("Hero", True, COL_GOLD_BRIGHT), (left.x + 20, y))
        hw = (left.w - 40 - 10) // 2
        for i, k in enumerate(herolib.ORDER):
            hd = herolib.HEROES[k]
            self._btn(surf, pygame.Rect(left.x + 20 + i * (hw + 10), y + 26, hw, 34), hd["name"], ("hero", k), active=self.hero_kind == k)
        hd = herolib.get(self.hero_kind)
        y += 68
        surf.blit(self.f_body.render(hd["title"] + "  -  " + hd["perks"], True, (164, 212, 138)), (left.x + 20, y))
        for i, ln in enumerate(wrap_text(hd["blurb"], self.f_body, left.w - 40)):
            surf.blit(self.f_body.render(ln, True, COL_TEXT_LIGHT), (left.x + 20, y + 20 + i * 18))

        # ---- right: preview
        right = pygame.Rect(630, 100, 610, 536)
        draw_ornate_panel(surf, right, fill=(44, 30, 20), border_inner=COL_GOLD_DIM)
        info = self._info
        surf.blit(self.f_head.render(info["name"], True, COL_GOLD_BRIGHT), (right.x + 18, right.y + 12))
        pv = self._preview
        px, py = right.x + 18, right.y + 46
        pygame.draw.rect(surf, (10, 8, 6), (px - 3, py - 3, pv.get_width() + 6, pv.get_height() + 6))
        surf.blit(pv, (px, py))
        pygame.draw.rect(surf, COL_GOLD_DIM, (px - 3, py - 3, pv.get_width() + 6, pv.get_height() + 6), 1)
        tx = px + max(pv.get_width(), 372) + 20
        lines = [
            (f"{info['size']} x {info['size']} tiles", COL_TEXT_LIGHT),
            (f"{info['land']:,} land tiles", COL_TEXT_LIGHT),
            (f"{info['mines']} resource mines", (255, 170, 70)),
            (f"{info['relics']} artifact caches", (255, 238, 120)),
            (f"{info['dwell']} dwellings", COL_TEXT_LIGHT),
            (f"{info['boost']} training sites", COL_TEXT_LIGHT),
            (f"{info['stacks']} neutral hosts", (230, 110, 96)),
            (f"{info['guarded']} guarded prizes", (230, 110, 96)),
        ]
        yy = py
        for txt, col in lines:
            surf.blit(self.f_body.render(txt, True, col), (tx, yy))
            yy += 22
        yy += 10
        surf.blit(self.f_head.render("Legend", True, COL_GOLD_BRIGHT), (tx, yy))
        yy += 26
        for col, txt in (((60, 110, 240), "Your Fortress"), ((255, 150, 40), "Mine"), ((255, 238, 80), "Pickup / chest"),
                         ((250, 250, 250), "Building / shrine"), (ZONE_COLORS[0], "Home guards"),
                         (ZONE_COLORS[1], "Frontier guards"), (ZONE_COLORS[2], "Wilds guards")):
            pygame.draw.rect(surf, col, (tx, yy + 3, 11, 11))
            surf.blit(self.f_small.render(txt, True, COL_TEXT_LIGHT), (tx + 18, yy))
            yy += 19
        # hero portrait
        por = self.assets.hero_sets[self.hero_kind][2] if hasattr(self.assets, "hero_sets") else None
        if por is not None:
            sz = 96
            pr = pygame.Rect(tx, right.bottom - sz - 22, sz, sz)
            surf.blit(pygame.transform.smoothscale(por, (sz, sz)), pr)
            pygame.draw.rect(surf, COL_GOLD_DIM, pr, 2)
            surf.blit(self.f_head.render(hd["name"], True, COL_GOLD_BRIGHT), (pr.x, pr.y - 22))

        # ---- bottom buttons
        self._btn(surf, pygame.Rect(LW - 40 - 300, 656, 300, 46), "Start Adventure [Enter]", ("start",), accent=True)
        if self.can_cancel:
            self._btn(surf, pygame.Rect(LW - 40 - 300 - 190, 656, 170, 46), "Back [Esc]", ("cancel",))

    def draw(self, screen):
        if screen.get_size() == (LW, LH):
            self.render(screen)
        else:
            if self._canvas is None:
                self._canvas = pygame.Surface((LW, LH))
            self.render(self._canvas)
            pygame.transform.smoothscale(self._canvas, screen.get_size(), screen)
