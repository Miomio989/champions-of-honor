"""
Town screen for the Fortress of Valenhold (v0.05).

Rendered at a fixed logical 1280x720 and scaled to the real window (720p / 480p), exactly
like the battle screen.  The top half is a painted panorama on which every building you
raise appears (unbuilt ones show as ghostly foundations you can click); the bottom half
holds the building card, the Recruit / Market tabs and the visiting hero.

All rules live in game/town.py - this module only draws and routes clicks.
"""
import json
import math
import os
import random

import pygame

from game import skills as skilllib
from game.combat import load_creatures
from game.constants import SPRITES_DIR
from game.constants import (
    COL_WOOD_DARK, COL_WOOD_MID, COL_GOLD_BRIGHT, COL_GOLD_DIM, COL_GOLD_SHADOW,
    COL_INK_DARK, COL_TEXT_LIGHT, COL_TEXT_MUTED, COL_RED_ALERT, COL_GREEN_MP,
)
from game.town import buildings, build_order, RESOURCE_KEYS
from game.ui import draw_ornate_panel, draw_button, wrap_text

LW, LH = 1280, 720
PANO = pygame.Rect(0, 56, LW, 344)
ART_W, ART_H = 170, 150

# slot id -> (centre x, base y inside the panorama, scale, row)   row 0 = behind the castle
SLOTS = {
    "hart_glade": (190, 286, 0.80, 0), "mage_guild": (345, 290, 0.80, 0),
    "capitol": (935, 290, 0.80, 0), "town_hall": (1090, 286, 0.80, 0),
    "barracks": (100, 336, 1.0, 1), "archery_range": (260, 338, 1.0, 1), "griffin_roost": (420, 340, 1.0, 1),
    "village_hall": (860, 340, 1.0, 1), "marketplace": (1020, 338, 1.0, 1), "stables": (1180, 336, 1.0, 1),
}
ABILITY_NAMES = {"ranged": "Ranged", "flying": "Flying", "braced": "Braced Spear",
                 "double_strike": "Double Strike", "magic_resist": "Magic Resist"}
STATE_LABEL = {"built": ("BUILT", (120, 220, 130)), "ready": ("READY", COL_GOLD_BRIGHT),
               "poor": ("NEED RESOURCES", (240, 170, 90)), "today": ("TOMORROW", (240, 170, 90)),
               "locked": ("LOCKED", (230, 100, 90))}


# ---------------------------------------------------------------------- vector building art
def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def _box(s, x, y, w, h, col):
    r = pygame.Rect(x, y, w, h)
    pygame.draw.rect(s, col, r)
    pygame.draw.rect(s, _shade(col, 0.72), (x + int(w * 0.74), y, w - int(w * 0.74), h))
    pygame.draw.rect(s, _shade(col, 1.12), (x, y, int(w * 0.12), h))
    pygame.draw.rect(s, _shade(col, 0.42), r, 2)


def _roof(s, x, y, w, h, col, over=8):
    pts = [(x - over, y), (x + w // 2, y - h), (x + w + over, y)]
    pygame.draw.polygon(s, col, pts)
    pygame.draw.polygon(s, _shade(col, 0.72), [(x + w // 2, y - h), (x + w + over, y), (x + w // 2 + 2, y)])
    pygame.draw.polygon(s, _shade(col, 0.4), pts, 2)


def _win(s, x, y, w, h, lit=True):
    pygame.draw.rect(s, (255, 214, 120) if lit else (40, 52, 70), (x, y, w, h))
    pygame.draw.rect(s, (70, 44, 24), (x, y, w, h), 2)
    pygame.draw.line(s, (70, 44, 24), (x + w // 2, y), (x + w // 2, y + h), 1)


def _door(s, x, y, w, h):
    pygame.draw.rect(s, (84, 52, 28), (x, y, w, h))
    pygame.draw.circle(s, (84, 52, 28), (x + w // 2, y), w // 2)
    pygame.draw.rect(s, (40, 24, 12), (x, y, w, h), 2)
    pygame.draw.circle(s, COL_GOLD_BRIGHT, (x + w - 4, y + h // 2), 1)


def _flag(s, x, y, col=(52, 110, 230)):
    pygame.draw.line(s, (60, 40, 24), (x, y), (x, y - 26), 2)
    pygame.draw.polygon(s, col, [(x + 1, y - 26), (x + 17, y - 21), (x + 1, y - 15)])


def _stripes(s, x, y, w, h, a, b):
    n = 6
    for i in range(n):
        pygame.draw.rect(s, a if i % 2 == 0 else b, (x + i * w // n, y, w // n + 1, h))
    pygame.draw.rect(s, (60, 40, 24), (x, y, w, h), 1)


def _tree(s, x, base, h, col=(236, 240, 236)):
    pygame.draw.rect(s, (200, 196, 184), (x - 2, base - h // 2, 5, h // 2))
    pygame.draw.circle(s, col, (x, base - h // 2 - 6), h // 3 + 4)
    pygame.draw.circle(s, _shade(col, 0.82), (x + 5, base - h // 2 - 2), h // 4)
    pygame.draw.circle(s, _shade(col, 1.0), (x - 6, base - h // 2 - 10), h // 5)


def build_art(bid):
    """Draw one finished building on a transparent ART_W x ART_H surface (base centre = (85, 144))."""
    s = pygame.Surface((ART_W, ART_H), pygame.SRCALPHA)
    cx, base = ART_W // 2, 144
    sh = pygame.Surface((ART_W, ART_H), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 70), (12, base - 12, ART_W - 24, 24))
    s.blit(sh, (0, 0))
    stone, plaster, timber = (176, 168, 150), (226, 206, 160), (120, 84, 50)
    red, blue, gold = (170, 74, 52), (52, 100, 196), COL_GOLD_BRIGHT
    if bid == "village_hall":
        _box(s, 30, 70, 110, 70, plaster); _roof(s, 30, 70, 110, 42, red)
        _door(s, 77, 106, 16, 34); _win(s, 44, 90, 16, 18); _win(s, 110, 90, 16, 18); _flag(s, 135, 70)
    elif bid == "town_hall":
        _box(s, 22, 82, 126, 58, plaster); _roof(s, 22, 82, 126, 34, red)
        _box(s, 70, 30, 30, 70, stone); _roof(s, 70, 30, 30, 30, blue, 4)
        pygame.draw.circle(s, gold, (cx, 56), 6); pygame.draw.circle(s, (120, 90, 30), (cx, 56), 6, 1)
        _door(s, 77, 108, 16, 32); _win(s, 34, 98, 14, 16); _win(s, 120, 98, 14, 16); _flag(s, cx, 0 + 28)
    elif bid == "capitol":
        _box(s, 18, 86, 134, 54, stone)
        for i in range(5):
            pygame.draw.rect(s, (236, 230, 214), (28 + i * 26, 92, 8, 48))
        pygame.draw.rect(s, _shade(stone, 1.15), (14, 80, 142, 10))
        _box(s, 58, 46, 54, 40, plaster)
        pygame.draw.ellipse(s, blue, (52, 12, 66, 60)); pygame.draw.ellipse(s, _shade(blue, 1.3), (62, 18, 22, 22))
        pygame.draw.rect(s, (60, 40, 24), (52, 42, 66, 30), 0); pygame.draw.rect(s, plaster, (52, 42, 66, 6))
        pygame.draw.ellipse(s, blue, (52, 12, 66, 60), 2)
        pygame.draw.line(s, gold, (cx, 14), (cx, 2), 3); pygame.draw.circle(s, gold, (cx, 2), 3)
        _door(s, 78, 108, 14, 32)
    elif bid == "marketplace":
        for i, (x, a) in enumerate([(14, blue), (62, red), (110, (60, 150, 90))]):
            pygame.draw.rect(s, timber, (x + 2, 90, 4, 50)); pygame.draw.rect(s, timber, (x + 40, 90, 4, 50))
            _stripes(s, x, 74 + (i == 1) * -6, 46, 20, a, (240, 232, 210))
            pygame.draw.rect(s, (150, 104, 60), (x + 4, 118, 38, 16)); pygame.draw.rect(s, (80, 52, 28), (x + 4, 118, 38, 16), 2)
            pygame.draw.circle(s, gold if i != 1 else (200, 60, 50), (x + 14, 114), 5)
            pygame.draw.circle(s, (230, 190, 90), (x + 30, 114), 5)
    elif bid == "stables":
        _box(s, 18, 84, 134, 56, (150, 104, 62)); _roof(s, 18, 84, 134, 30, (110, 76, 50), 10)
        pygame.draw.rect(s, (40, 26, 16), (66, 104, 40, 36)); pygame.draw.rect(s, (90, 60, 34), (66, 104, 40, 36), 3)
        pygame.draw.line(s, (90, 60, 34), (86, 104), (86, 140), 2)
        pygame.draw.polygon(s, (230, 226, 214), [(cx - 8, 70), (cx - 2, 58), (cx + 6, 56), (cx + 10, 62), (cx + 4, 66), (cx + 2, 74), (cx - 4, 74)])
        pygame.draw.circle(s, (40, 30, 20), (cx + 4, 61), 1); _flag(s, 140, 84, red)
    elif bid == "mage_guild":
        _box(s, 52, 62, 66, 80, (150, 160, 190)); _roof(s, 52, 62, 66, 52, (60, 70, 150), 12)
        pygame.draw.circle(s, (210, 230, 255), (cx, 24), 5)
        pygame.draw.polygon(s, (255, 244, 170), [(cx, 12), (cx + 2, 20), (cx + 10, 22), (cx + 3, 26), (cx + 5, 34), (cx, 29), (cx - 5, 34), (cx - 3, 26), (cx - 10, 22), (cx - 2, 20)])
        _win(s, 76, 80, 16, 22); _win(s, 62, 112, 10, 14); _door(s, 80, 116, 14, 26)
        _box(s, 20, 108, 34, 32, (150, 160, 190)); _roof(s, 20, 108, 34, 20, (60, 70, 150), 4)
        for i, (px, py) in enumerate([(34, 80), (128, 96), (140, 70)]):
            pygame.draw.circle(s, (170, 220, 255), (px, py), 2)
    elif bid == "barracks":
        _box(s, 14, 82, 142, 58, (170, 150, 120)); _roof(s, 14, 82, 142, 32, (60, 96, 170), 8)
        _door(s, 78, 108, 16, 32)
        for x in (30, 128):
            _win(s, x, 98, 14, 16)
        for i in range(5):
            pygame.draw.line(s, (200, 190, 170), (28 + i * 7, 140), (30 + i * 7, 112), 2)
            pygame.draw.polygon(s, (220, 220, 230), [(28 + i * 7 - 2, 114), (30 + i * 7 + 1, 106), (30 + i * 7 + 3, 114)])
        _flag(s, 40, 82); _flag(s, 130, 82)
    elif bid == "archery_range":
        pygame.draw.rect(s, (120, 84, 50), (20, 96, 6, 44)); pygame.draw.rect(s, (120, 84, 50), (70, 96, 6, 44))
        pygame.draw.rect(s, (150, 104, 60), (14, 90, 70, 10)); pygame.draw.rect(s, (80, 52, 28), (14, 90, 70, 10), 2)
        for x in (112, 144):
            pygame.draw.rect(s, (110, 76, 44), (x - 2, 96, 5, 46))
            for r, c in ((22, (236, 230, 214)), (17, (200, 60, 50)), (12, (236, 230, 214)), (7, (200, 60, 50)), (3, gold)):
                pygame.draw.circle(s, c, (x, 88), r)
            pygame.draw.circle(s, (60, 40, 24), (x, 88), 22, 2)
        pygame.draw.line(s, (200, 190, 150), (46, 124), (46, 84), 2); pygame.draw.arc(s, (120, 84, 50), (36, 90, 20, 30), -1.6, 1.6, 3)
        pygame.draw.line(s, (240, 240, 240), (118, 88), (150, 85), 2)
    elif bid == "griffin_roost":
        pygame.draw.polygon(s, (130, 124, 112), [(40, 142), (62, 50), (108, 50), (132, 142)])
        pygame.draw.polygon(s, (96, 90, 82), [(108, 50), (132, 142), (96, 142), (92, 50)])
        pygame.draw.ellipse(s, (150, 112, 60), (46, 36, 78, 28)); pygame.draw.ellipse(s, (210, 170, 90), (56, 38, 58, 16))
        pygame.draw.polygon(s, gold, [(cx, 8), (cx + 22, 30), (cx + 6, 28), (cx, 36), (cx - 6, 28), (cx - 22, 30)])
        pygame.draw.polygon(s, (120, 80, 20), [(cx, 8), (cx + 22, 30), (cx + 6, 28), (cx, 36), (cx - 6, 28), (cx - 22, 30)], 1)
        pygame.draw.rect(s, timber, (28, 118, 30, 6)); pygame.draw.rect(s, timber, (114, 100, 34, 6))
        _flag(s, 64, 52, blue)
    elif bid == "hart_glade":
        pygame.draw.ellipse(s, (120, 170, 100), (12, 112, 146, 34))
        pygame.draw.ellipse(s, (170, 214, 150), (30, 118, 110, 22))
        for x, h in ((22, 70), (50, 90), (120, 90), (148, 70)):
            _tree(s, x, 138, h)
        pygame.draw.arc(s, (240, 244, 236), (50, 40, 70, 100), 0, math.pi, 6)
        pygame.draw.arc(s, (255, 232, 150), (56, 46, 58, 88), 0, math.pi, 2)
        pygame.draw.circle(s, (255, 244, 190), (cx, 112), 9); pygame.draw.circle(s, (255, 255, 255), (cx, 112), 4)
        pygame.draw.polygon(s, (255, 244, 220), [(cx - 5, 96), (cx - 12, 82), (cx - 6, 86), (cx - 4, 76), (cx, 90), (cx + 4, 76), (cx + 6, 86), (cx + 12, 82), (cx + 5, 96)])
    return s


class TownScreen:
    def __init__(self, assets, audio, town, hero, resources, calendar, intro=None):
        self.assets = assets
        self.audio = audio
        self.town = town
        self.hero = hero
        self.resources = resources
        self.calendar = calendar
        self.done = False
        self.t = 0.0
        self.mouse = (0, 0)
        self.tab = "recruit"
        self.toast = [intro or "", 7.0 if intro else 0.0, COL_TEXT_LIGHT]
        self._hot = []              # (Rect, action tuple) rebuilt every frame
        self._thumbs = {}
        self._art = {}
        self._pano = None
        self._canvas = None
        self._L = None

        f_serif = "georgia,timesnewroman,serif"
        f_sans = "dejavusans,verdana,arial,sans-serif"
        self.f_title = pygame.font.SysFont(f_serif, 26, bold=True)
        self.f_head = pygame.font.SysFont(f_serif, 18, bold=True)
        self.f_body = pygame.font.SysFont(f_sans, 14)
        self.f_small = pygame.font.SysFont(f_sans, 12)
        self.f_btn = pygame.font.SysFont(f_serif, 15, bold=True)
        self.f_num = pygame.font.SysFont(f_sans, 15, bold=True)

        self.sel = self._default_selection()
        if self.sel in dict((d[0], d) for d in self.town.dwellings()):
            self.tab = "recruit"

    # ------------------------------------------------------------------ helpers
    def _default_selection(self):
        for bid in build_order():
            if self.town.build_status(bid, self.resources)[0] == "ready":
                return bid
        return build_order()[0]

    def say(self, text, color=COL_TEXT_LIGHT, dur=4.5):
        self.toast = [text, dur, color]

    def art(self, bid):
        if bid not in self._art:
            self._art[bid] = build_art(bid)
        return self._art[bid]

    def thumb(self, ukey, size=44):
        key = (ukey, size)
        if key not in self._thumbs:
            st = load_creatures()[ukey]
            frame = self.assets.creatures[st["sprite"]].frames[0]
            if st.get("tint"):
                frame = frame.copy()
                frame.fill(tuple(st["tint"]), special_flags=pygame.BLEND_RGB_MULT)
            sub = frame.subsurface(frame.get_bounding_rect()).copy()
            k = min(size / max(1.0, sub.get_width()), size / max(1.0, sub.get_height()))
            self._thumbs[key] = pygame.transform.smoothscale(sub, (max(1, int(sub.get_width() * k)), max(1, int(sub.get_height() * k))))
        return self._thumbs[key]

    # ------------------------------------------------------------------ v0.11 3D panorama layers
    def _load_layers(self):
        """Load the Blender-rendered layered panorama (assets/sprites/town).  Returns True when usable."""
        if getattr(self, "_L", None) is not None:
            return bool(self._L)
        self._L = {}
        try:
            d = os.path.join(SPRITES_DIR, "town")
            with open(os.path.join(d, "layout.json")) as fh:
                lay = json.load(fh)
            need = ["pano_base"] + ["b_" + b for b in SLOTS]
            if any(n not in lay for n in need):
                return False
            for name, info in lay.items():
                img = pygame.image.load(os.path.join(d, info["file"]))
                img = img.convert() if name == "pano_base" else img.convert_alpha()
                tight = None
                if name != "pano_base":
                    rects = pygame.mask.from_surface(img, 120).get_bounding_rects()
                    if rects:
                        tight = rects[0].unionall(rects[1:])
                self._L[name] = {"img": img, "x": info["x"], "y": info["y"], "tight": tight}
        except (OSError, pygame.error, ValueError, KeyError):
            self._L = {}
        return bool(self._L)

    def _layer_variant(self, bid, state):
        key = ("L", bid, state)
        if key not in self._art:
            img = self._L["b_" + bid]["img"]
            if state == "built":
                out = img
            else:                                            # blueprint ghost: cool, desaturated, translucent
                out = img.copy()
                try:
                    out = pygame.transform.grayscale(out)
                except AttributeError:
                    pass
                out.fill((150, 200, 255) if state == "ghost" else (120, 120, 130), special_flags=pygame.BLEND_RGB_MULT)
                out.fill((60, 70, 90), special_flags=pygame.BLEND_RGB_ADD)
                out.set_alpha(120 if state == "ghost" else 56)
            self._art[key] = out
        return self._art[key]

    def _layer_rect(self, bid):
        L = self._L["b_" + bid]
        t = L["tight"] or L["img"].get_rect()
        return pygame.Rect(L["x"] + t.x, PANO.y + L["y"] + t.y, t.w, t.h)

    def _draw_layer_slot(self, surf, bid, hovered):
        town = self.town
        built = town.has(bid)
        state = "built" if built else ("locked" if town.missing_requirements(bid) else "ghost")
        L = self._L["b_" + bid]
        pos = (L["x"], PANO.y + L["y"])
        img = self._layer_variant(bid, state)
        selected = (bid == self.sel)
        surf.blit(img, pos)
        rect = self._layer_rect(bid)
        if selected or hovered:
            pulse = 0.5 + 0.5 * math.sin(self.t * 4.0)
            glow = img.copy()
            glow.fill((38, 34, 20) if built else (30, 30, 30), special_flags=pygame.BLEND_RGB_ADD)
            surf.blit(glow, pos)
            key = ("mask", bid)
            if key not in self._art:
                self._art[key] = pygame.mask.from_surface(L["img"], 120).outline(3)
            pts = [(px + pos[0], py + pos[1]) for px, py in self._art[key]]
            if len(pts) > 2:
                col = (255, 224, 120) if selected else (255, 255, 255)
                pygame.draw.lines(surf, col, True, pts, 2 if selected else 1)
            name = buildings()[bid]["name"]
            tag = self.f_small.render(name, True, COL_TEXT_LIGHT)
            tr = pygame.Rect(0, 0, tag.get_width() + 14, 20)
            tr.midbottom = (rect.centerx, rect.y - 2)
            tr.clamp_ip(pygame.Rect(0, PANO.y, LW, PANO.h))
            pygame.draw.rect(surf, (28, 20, 12), tr, border_radius=3)
            pygame.draw.rect(surf, COL_GOLD_BRIGHT if selected else COL_GOLD_DIM, tr, 1, border_radius=3)
            surf.blit(tag, (tr.x + 7, tr.y + 3))
        if state == "locked":
            lx, ly = rect.centerx, rect.centery
            pygame.draw.rect(surf, (222, 196, 110), (lx - 8, ly - 2, 16, 12))
            pygame.draw.arc(surf, (222, 196, 110), (lx - 6, ly - 12, 12, 16), 0, math.pi, 3)
            pygame.draw.rect(surf, (80, 56, 20), (lx - 8, ly - 2, 16, 12), 1)
        self._add_hot(rect, ("select", bid))

    def slot_rect(self, bid):
        if self._load_layers():
            return self._layer_rect(bid)
        x, base, sc, _row = SLOTS[bid]
        w, h = int(ART_W * sc), int(ART_H * sc)
        return pygame.Rect(x - w // 2, PANO.y + base - int(144 * sc), w, h)

    def _hit(self, pos):
        for rect, act in reversed(self._hot):
            if rect.collidepoint(pos):
                return act
        return None

    def _add_hot(self, rect, action):
        self._hot.append((rect, action))

    # ------------------------------------------------------------------ actions
    def do(self, act):
        kind = act[0]
        town, res = self.town, self.resources
        if kind == "leave":
            self.audio.play_sfx("ui_click", 0.5)
            self.done = True
        elif kind == "select":
            self.audio.play_sfx("ui_click", 0.4)
            self.sel = act[1]
            b = buildings()[act[1]]
            if act[1] == "marketplace" and town.has("marketplace"):
                self.tab = "market"
            elif "recruit" in b and town.has(act[1]):
                self.tab = "recruit"
        elif kind == "tab":
            self.audio.play_sfx("ui_click", 0.4)
            self.tab = act[1]
        elif kind == "build":
            ok, msg = town.build(act[1], res)
            self.audio.play_sfx("pickup_artifact" if ok else "ui_denied", 0.6)
            self.say(msg, (150, 255, 160) if ok else (255, 150, 120))
            if ok:
                if act[1] == "marketplace":
                    self.tab = "market"
                elif "recruit" in buildings()[act[1]]:
                    self.tab = "recruit"
        elif kind == "recruit":
            n, msg = town.recruit(act[1], act[2], res, self.hero)
            self.audio.play_sfx("pickup_gold" if n else "ui_denied", 0.6)
            self.say(msg, (150, 230, 255) if n else (255, 150, 120))
        elif kind in ("buy", "sell"):
            fn = town.market_buy if kind == "buy" else town.market_sell
            ok, msg = fn(act[1], res, act[2])
            self.audio.play_sfx("pickup_gold" if ok else "ui_denied", 0.5)
            self.say(msg, (255, 232, 130) if ok else (255, 150, 120))

    # ------------------------------------------------------------------ input
    def _to_logical(self, pos, scale):
        return int(pos[0] * scale), int(pos[1] * scale)

    def handle_event(self, ev, scale=1.0):
        if ev.type == pygame.MOUSEMOTION:
            self.mouse = self._to_logical(ev.pos, scale)
        elif ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.do(("leave",))
            elif ev.key == pygame.K_b and self.town.build_status(self.sel, self.resources)[0] == "ready":
                self.do(("build", self.sel))
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.mouse = self._to_logical(ev.pos, scale)
            act = self._hit(self.mouse)
            if act is not None:
                self.do(act)

    def update(self, dt):
        self.t += dt
        if self.toast[1] > 0:
            self.toast[1] = max(0.0, self.toast[1] - dt)

    # ------------------------------------------------------------------ drawing
    def _build_panorama(self):
        if self._load_layers():
            self._pano = self._L["pano_base"]["img"]
            return
        W, H = PANO.w, PANO.h
        s = pygame.Surface((W, H))
        rnd = random.Random(7)
        hor = 214
        for y in range(hor):
            k = y / float(hor)
            s.fill((int(88 + 164 * k ** 1.5), int(142 + 74 * k), int(212 - 52 * k)), (0, y, W, 1))
        glow = pygame.Surface((W, H), pygame.SRCALPHA)
        for r, a in ((260, 18), (170, 26), (100, 40), (46, 90)):
            pygame.draw.circle(glow, (255, 232, 160, a), (1000, 150), r)
        s.blit(glow, (0, 0))
        for _ in range(9):
            cx, cy = rnd.randint(0, W), rnd.randint(20, 120)
            cl = pygame.Surface((220, 60), pygame.SRCALPHA)
            for i in range(5):
                pygame.draw.ellipse(cl, (255, 248, 236, 70), (i * 30, 14 + rnd.randint(-6, 8), 80, 30))
            s.blit(cl, (cx - 110, cy))
        # far sea
        pygame.draw.rect(s, (74, 132, 176), (0, hor - 26, W, 30))
        for _ in range(60):
            x = rnd.randint(0, W)
            pygame.draw.line(s, (170, 214, 232), (x, hor - 22 + rnd.randint(0, 22)), (x + rnd.randint(8, 30), hor - 22 + rnd.randint(0, 22)), 1)
        # hills
        for col, base, amp, ph in (((92, 124, 104), hor - 8, 38, 0.0), ((66, 104, 66), hor + 6, 26, 1.7)):
            pts = [(0, H)]
            for x in range(0, W + 20, 20):
                pts.append((x, base - int(amp * (0.5 + 0.5 * math.sin(x * 0.006 + ph)) + 10 * math.sin(x * 0.021 + ph))))
            pts.append((W, H))
            pygame.draw.polygon(s, col, pts)
        for y in range(hor, H):
            k = (y - hor) / float(H - hor)
            s.fill((int(104 - 44 * k), int(158 - 56 * k), int(72 - 26 * k)), (0, y, W, 1))
        # cobbled courtyard road
        road = [(560, H), (730, H), (700, 262), (600, 262)]
        pygame.draw.polygon(s, (170, 150, 112), road)
        pygame.draw.polygon(s, (120, 100, 70), road, 3)
        for _ in range(110):
            y = rnd.randint(264, H - 2)
            half = 50 + (y - 262) * 0.9
            x = 650 + rnd.randint(-int(half), int(half))
            pygame.draw.ellipse(s, (146 + rnd.randint(-14, 14), 128 + rnd.randint(-12, 12), 96), (x, y, 10, 5), 1)
        for _ in range(520):
            x, y = rnd.randint(0, W), rnd.randint(hor + 4, H - 1)
            if 560 < x < 740 and y > 262:
                continue
            c = (60 + rnd.randint(0, 50), 120 + rnd.randint(0, 50), 50 + rnd.randint(0, 30))
            pygame.draw.line(s, c, (x, y), (x + rnd.randint(-2, 2), y - rnd.randint(3, 7)), 1)
        self._pano = s
        # the Fortress itself
        castle = self.assets.structures["castle"].frames[0]
        k = 0.95
        c2 = pygame.transform.smoothscale(castle, (int(castle.get_width() * k), int(castle.get_height() * k)))
        self._castle = c2
        self._castle_pos = (640 - int(236 * k), 246 - int(200 * k))

    def render(self, surf):
        if self._pano is None:
            self._build_panorama()
        self._hot = []
        surf.fill((18, 12, 8))
        surf.blit(self._pano, PANO.topleft)
        town = self.town
        hover_bid = None
        for bid in SLOTS:
            if self.slot_rect(bid).collidepoint(self.mouse):
                hover_bid = bid
        if self._L:
            for bid, (x, base, sc, r) in SLOTS.items():
                if r == 0:
                    self._draw_layer_slot(surf, bid, bid == hover_bid)
            if "keep" in self._L:
                K = self._L["keep"]
                surf.blit(K["img"], (K["x"], PANO.y + K["y"]))
            for bid, (x, base, sc, r) in SLOTS.items():
                if r == 1:
                    self._draw_layer_slot(surf, bid, bid == hover_bid)
            if "fg" in self._L:
                F = self._L["fg"]
                surf.blit(F["img"], (F["x"], PANO.y + F["y"]))
        # back row, castle, front row (legacy vector panorama fallback)
        for row in (0, 1) if not self._L else ():
            if row == 1:
                surf.blit(self._castle, (self._castle_pos[0], PANO.y + self._castle_pos[1]))
            for bid, (x, base, sc, r) in SLOTS.items():
                if r == row:
                    self._draw_slot(surf, bid, bid == hover_bid)
        self._draw_header(surf)
        self._draw_toast(surf)
        self._draw_card(surf, pygame.Rect(16, 410, 400, 296))
        self._draw_tabs(surf, pygame.Rect(430, 410, 500, 296))
        self._draw_hero(surf, pygame.Rect(944, 410, 320, 296))

    def draw(self, screen):
        if screen.get_size() == (LW, LH):
            self.render(screen)
        else:
            if self._canvas is None:
                self._canvas = pygame.Surface((LW, LH))
            self.render(self._canvas)
            pygame.transform.smoothscale(self._canvas, screen.get_size(), screen)

    def _slot_surface(self, bid, state):
        key = (bid, state)
        if key not in self._art:
            base = self.art(bid)
            sc = SLOTS[bid][2]
            surf = pygame.transform.smoothscale(base, (int(ART_W * sc), int(ART_H * sc)))
            if state != "built":
                surf = surf.copy()
                surf.set_alpha(88 if state != "locked" else 40)
            self._art[key] = surf
        return self._art[key]

    def _draw_slot(self, surf, bid, hovered):
        town = self.town
        built = town.has(bid)
        state = "built" if built else ("locked" if town.missing_requirements(bid) else "ghost")
        rect = self.slot_rect(bid)
        x, base, sc, _ = SLOTS[bid]
        cx, by = x, PANO.y + base
        selected = (bid == self.sel)
        if not built:  # dashed foundation
            fw = int(ART_W * sc * 0.72)
            for i in range(0, fw, 10):
                pygame.draw.line(surf, (236, 224, 180) if state == "ghost" else (150, 140, 120),
                                 (cx - fw // 2 + i, by + 2), (cx - fw // 2 + i + 5, by + 2), 2)
        surf.blit(self._slot_surface(bid, state), rect.topleft)
        if state == "locked":
            lx, ly = cx, by - int(40 * sc)
            pygame.draw.rect(surf, (222, 196, 110), (lx - 8, ly - 2, 16, 12))
            pygame.draw.arc(surf, (222, 196, 110), (lx - 6, ly - 12, 12, 16), 0, math.pi, 3)
            pygame.draw.rect(surf, (80, 56, 20), (lx - 8, ly - 2, 16, 12), 1)
        if selected or hovered:
            pulse = 0.5 + 0.5 * math.sin(self.t * 4.0)
            ell = pygame.Surface((rect.w + 30, 34), pygame.SRCALPHA)
            col = (255, 224, 120, int(110 + 90 * pulse)) if selected else (255, 255, 255, 90)
            pygame.draw.ellipse(ell, col, ell.get_rect(), 3)
            surf.blit(ell, (rect.centerx - ell.get_width() // 2, by - 14))
            name = buildings()[bid]["name"]
            tag = self.f_small.render(name, True, COL_TEXT_LIGHT)
            tr = pygame.Rect(0, 0, tag.get_width() + 14, 20)
            tr.midbottom = (cx, rect.y + 6)
            pygame.draw.rect(surf, (28, 20, 12), tr)
            pygame.draw.rect(surf, COL_GOLD_BRIGHT if selected else COL_GOLD_DIM, tr, 1)
            surf.blit(tag, (tr.x + 7, tr.y + 3))
        self._add_hot(rect.inflate(-6, -6), ("select", bid))

    def _draw_header(self, surf):
        bar = pygame.Rect(0, 0, LW, 56)
        draw_ornate_panel(surf, bar, fill=COL_WOOD_DARK)
        t = self.f_title.render(self.town.name, True, COL_GOLD_BRIGHT)
        surf.blit(self.f_title.render(self.town.name, True, (30, 20, 8)), (41, 7))
        surf.blit(t, (40, 6))
        c = self.calendar
        sub = (f"Day {c['day']}  Week {c['week']}  Month {c['month']}   -   Income +{self.town.income():,} Gold/day"
               + ("   -   a building was raised today" if self.town.built_today else ""))
        surf.blit(self.f_small.render(sub, True, COL_TEXT_MUTED), (42, 36))
        x = 640
        for rk in RESOURCE_KEYS:
            ic = self.assets.ui.get(f"icon_{rk}")
            if ic:
                surf.blit(ic, (x, 14))
            v = self.f_num.render(f"{self.resources.get(rk, 0):,}", True, COL_TEXT_LIGHT)
            surf.blit(v, (x + 32, 17))
            x += 88 if rk != "gold" else 104
        r = pygame.Rect(1110, 10, 154, 36)
        draw_button(surf, r, "Leave Town [Esc]", self.f_btn, hovered=r.collidepoint(self.mouse))
        self._add_hot(r, ("leave",))

    def _draw_toast(self, surf):
        text, tm, col = self.toast
        if tm <= 0 or not text:
            return
        txt = self.f_body.render(text, True, col)
        r = pygame.Rect(0, 0, txt.get_width() + 34, 30)
        r.midbottom = (LW // 2, PANO.bottom - 8)
        a = min(1.0, tm / 0.6)
        pill = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(pill, (20, 14, 8, int(215 * a)), pill.get_rect(), border_radius=8)
        pygame.draw.rect(pill, (*COL_GOLD_DIM, int(255 * a)), pill.get_rect(), 2, border_radius=8)
        surf.blit(pill, r.topleft)
        txt.set_alpha(int(255 * a))
        surf.blit(txt, (r.x + 17, r.y + 6))

    # --- cost row
    def _draw_cost(self, surf, x, y, cost):
        if not cost:
            surf.blit(self.f_body.render("No cost", True, COL_TEXT_MUTED), (x, y + 4))
            return
        for rk, v in cost.items():
            ic = self.assets.ui.get(f"icon_{rk}")
            if ic:
                surf.blit(ic, (x, y))
            have = self.resources.get(rk, 0)
            col = COL_TEXT_LIGHT if have >= v else (255, 120, 100)
            lab = self.f_num.render(f"{v:,}", True, col)
            surf.blit(lab, (x + 30, y + 4))
            x += 36 + lab.get_width() + 14

    def _panel(self, surf, rect, title=None):
        draw_ornate_panel(surf, rect, fill=(44, 30, 20), border_inner=COL_GOLD_DIM)
        if title:
            surf.blit(self.f_head.render(title, True, COL_GOLD_BRIGHT), (rect.x + 38, rect.y + 11))

    def _small_btn(self, surf, rect, l1, l2, act, enabled, accent=False):
        hov = enabled and rect.collidepoint(self.mouse)
        if enabled:
            draw_button(surf, rect, "", self.f_small, hovered=hov, accent=accent)
        else:
            pygame.draw.rect(surf, (30, 24, 18), rect)
            pygame.draw.rect(surf, (70, 56, 36), rect, 2)
        col = COL_TEXT_LIGHT if enabled else (110, 98, 80)
        a = self.f_small.render(l1, True, col)
        if l2:
            b = self.f_small.render(l2, True, (255, 226, 130) if enabled else (100, 90, 74))
            surf.blit(a, (rect.centerx - a.get_width() // 2, rect.y + 4))
            surf.blit(b, (rect.centerx - b.get_width() // 2, rect.y + rect.h - b.get_height() - 3))
        else:
            surf.blit(a, (rect.centerx - a.get_width() // 2, rect.centery - a.get_height() // 2))
        if enabled:
            self._add_hot(rect, act)

    # --- building card
    def _draw_card(self, surf, rect):
        self._panel(surf, rect)
        bid = self.sel
        b = buildings()[bid]
        state, reason = self.town.build_status(bid, self.resources)
        surf.blit(self.f_head.render(b["name"], True, COL_GOLD_BRIGHT), (rect.x + 14, rect.y + 10))
        lab, col = STATE_LABEL[state]
        chip = self.f_small.render(lab, True, col)
        surf.blit(chip, (rect.right - chip.get_width() - 16, rect.y + 14))
        surf.blit(self.f_small.render(b["cat"], True, (164, 212, 138)), (rect.x + 14, rect.y + 34))
        y = rect.y + 54
        for ln in wrap_text(b["desc"], self.f_body, rect.w - 28)[:5]:
            surf.blit(self.f_body.render(ln, True, COL_TEXT_LIGHT), (rect.x + 14, y))
            y += 19
        y = rect.y + 160
        reqs = b.get("requires", [])
        if reqs:
            x = rect.x + 14
            surf.blit(self.f_small.render("Requires:", True, COL_TEXT_MUTED), (x, y + 2))
            x += 62
            for r in reqs:
                ok = self.town.has(r)
                txt = self.f_small.render(("+ " if ok else "x ") + buildings()[r]["name"], True, (130, 224, 140) if ok else (240, 110, 96))
                surf.blit(txt, (x, y + 2))
                x += txt.get_width() + 14
            y += 22
        if state != "built":
            surf.blit(self.f_small.render("Cost:", True, COL_TEXT_MUTED), (rect.x + 14, y + 6))
            self._draw_cost(surf, rect.x + 62, y, self.town.cost_of(bid))
            y += 32
            if state != "ready":
                for ln in wrap_text(reason, self.f_small, rect.w - 28)[:2]:
                    surf.blit(self.f_small.render(ln, True, (240, 170, 90)), (rect.x + 14, y))
                    y += 15
        else:
            extra = ""
            if "income" in b:
                extra = f"Current daily income: {self.town.income():,} Gold."
            elif bid == "stables":
                extra = "Weekly +400 movement bonus: " + ("used this week." if self.town.stables_used else "ready for the next visit.")
            elif bid == "mage_guild":
                extra = "Teaches: Mending Light. Hero's Mana refills on every visit."
            surf.blit(self.f_small.render(extra, True, (130, 224, 140)), (rect.x + 14, y + 4))
        btn = pygame.Rect(rect.x + 14, rect.bottom - 54, rect.w - 28, 40)
        if state == "ready":
            draw_button(surf, btn, f"Build {b['name']} [B]", self.f_btn, hovered=btn.collidepoint(self.mouse), accent=True)
            self._add_hot(btn, ("build", bid))
        else:
            pygame.draw.rect(surf, (30, 24, 18), btn)
            pygame.draw.rect(surf, (70, 56, 36), btn, 2)
            lab2 = "Already built" if state == "built" else ("One building per day" if state == "today" else "Cannot build yet")
            t = self.f_btn.render(lab2, True, (130, 224, 140) if state == "built" else (120, 106, 86))
            surf.blit(t, (btn.centerx - t.get_width() // 2, btn.centery - t.get_height() // 2))

    # --- recruit / market tabs
    def _draw_tabs(self, surf, rect):
        self._panel(surf, rect)
        has_market = self.town.has("marketplace")
        tabs = [("recruit", "Recruit Troops", True), ("market", "Marketplace", has_market)]
        x = rect.x + 12
        for key, lbl, ok in tabs:
            r = pygame.Rect(x, rect.y + 8, 150, 28)
            if ok:
                draw_button(surf, r, lbl, self.f_btn, hovered=r.collidepoint(self.mouse), active=(self.tab == key))
                self._add_hot(r, ("tab", key))
            else:
                pygame.draw.rect(surf, (30, 24, 18), r)
                pygame.draw.rect(surf, (70, 56, 36), r, 2)
                t = self.f_btn.render(lbl + " (not built)" if False else lbl, True, (110, 98, 80))
                surf.blit(t, (r.centerx - t.get_width() // 2, r.centery - t.get_height() // 2))
            x += 158
        if self.tab == "market" and not has_market:
            self.tab = "recruit"
        if self.tab == "recruit":
            self._draw_recruit(surf, rect)
        else:
            self._draw_market(surf, rect)

    def _draw_recruit(self, surf, rect):
        dw = self.town.dwellings()
        creatures = load_creatures()
        if not dw:
            surf.blit(self.f_body.render("No dwellings stand yet.", True, COL_TEXT_MUTED), (rect.x + 16, rect.y + 56))
            return
        y = rect.y + 44
        for bid, ukey, avail, weekly in dw:
            cr = creatures[ukey]
            row = pygame.Rect(rect.x + 8, y, rect.w - 16, 56)
            pygame.draw.rect(surf, (58, 40, 26) if bid != self.sel else (82, 58, 34), row)
            pygame.draw.rect(surf, COL_GOLD_BRIGHT if bid == self.sel else COL_GOLD_SHADOW, row, 1)
            self._add_hot(row, ("select", bid))
            th = self.thumb(ukey, 46)
            surf.blit(th, (row.x + 6 + (46 - th.get_width()) // 2, row.y + 5 + (46 - th.get_height()) // 2))
            surf.blit(self.f_head.render(f"{cr['name']}", True, COL_TEXT_LIGHT), (row.x + 60, row.y + 3))
            stats = f"Atk {cr['attack']}  Def {cr['defense']}  HP {cr['hp']}  Dmg {cr['min_dmg']}-{cr['max_dmg']}  Spd {cr['speed']}"
            surf.blit(self.f_small.render(stats, True, COL_TEXT_MUTED), (row.x + 60, row.y + 25))
            ab = ", ".join(ABILITY_NAMES.get(a, a) for a in cr.get("abilities", [])) or "No special abilities"
            surf.blit(self.f_small.render(f"Ready {avail}/wk {weekly}  -  {cr['cost']} Gold each  -  {ab}", True, (164, 212, 138)), (row.x + 60, row.y + 39))
            maxn = self.town.max_recruitable(bid, self.resources)
            bx = row.right - 3 * 58 - 4
            for i, (lbl, n) in enumerate((("+1", 1), ("+10", 10), ("All", max(1, avail)))):
                r = pygame.Rect(bx + i * 58, row.y + 14, 54, 28)
                cost = min(n, avail) * cr["cost"]
                self._small_btn(surf, r, lbl if lbl != "All" else f"All {avail}", None if lbl == "+1" else None,
                                ("recruit", bid, n), enabled=(maxn > 0), accent=(lbl == "All"))
            y += 60

    def _draw_market(self, surf, rect):
        surf.blit(self.f_small.render("Buy at 125% of base value, sell at 50%.  (Gold is not tradable.)", True, COL_TEXT_MUTED), (rect.x + 14, rect.y + 44))
        y = rect.y + 64
        for rk in ("wood", "sulfur", "gems", "crystal"):
            row = pygame.Rect(rect.x + 8, y, rect.w - 16, 54)
            pygame.draw.rect(surf, (58, 40, 26), row)
            pygame.draw.rect(surf, COL_GOLD_SHADOW, row, 1)
            ic = self.assets.ui.get(f"icon_{rk}")
            if ic:
                surf.blit(ic, (row.x + 8, row.y + 13))
            surf.blit(self.f_head.render(rk.title(), True, COL_TEXT_LIGHT), (row.x + 44, row.y + 6))
            surf.blit(self.f_small.render(f"You have {self.resources.get(rk, 0)}", True, COL_TEXT_MUTED), (row.x + 44, row.y + 30))
            buy, sell = self.town.market_buy_cost(rk), self.town.market_sell_value(rk)
            bx = row.x + 150
            for i, (kind, q) in enumerate((("buy", 1), ("buy", 5), ("sell", 1), ("sell", 5))):
                r = pygame.Rect(bx + i * 80, row.y + 7, 76, 40)
                if kind == "buy":
                    ok = self.resources["gold"] >= buy * q
                    self._small_btn(surf, r, f"Buy {q}", f"-{buy * q:,}g", ("buy", rk, q), ok)
                else:
                    ok = self.resources.get(rk, 0) >= q
                    self._small_btn(surf, r, f"Sell {q}", f"+{sell * q:,}g", ("sell", rk, q), ok)
            y += 58

    # --- hero
    def _draw_hero(self, surf, rect):
        self._panel(surf, rect)
        h = self.hero
        portrait = self.assets.hero_portrait
        if portrait is not None:
            p = pygame.transform.smoothscale(portrait, (92, 92))
            surf.blit(p, (rect.x + 14, rect.y + 14))
            pygame.draw.rect(surf, COL_GOLD_BRIGHT, (rect.x + 14, rect.y + 14, 92, 92), 2)
        x = rect.x + 118
        surf.blit(self.f_head.render(h.name, True, COL_GOLD_BRIGHT), (x, rect.y + 10))
        surf.blit(self.f_small.render(f"{h.title}  -  Level {h.level}", True, (164, 212, 138)), (x, rect.y + 32))
        lines = [f"Attack {h.total_attack}   Defense {h.total_defense}", f"Spell Power {h.total_spell_power}   Knowledge {h.total_knowledge}",
                 f"Mana {h.mana}/{h.max_mana}   Movement {h.mp:,}/{h.max_mp:,}",
                 "Disciplines: " + (skilllib.short_line(h.skills, 34) or "None")]
        for i, ln in enumerate(lines):
            surf.blit(self.f_small.render(ln, True, COL_TEXT_LIGHT), (x, rect.y + 54 + i * 16))
        from game.combat import SPELLS
        y = rect.y + 118
        surf.blit(self.f_small.render("Spellbook", True, COL_TEXT_MUTED), (rect.x + 14, y))
        sx = rect.x + 82
        for sp in h.spells:
            lab = self.f_small.render(f"{SPELLS[sp]['name']} ({SPELLS[sp]['cost']})", True, (170, 210, 255))
            if sx + lab.get_width() > rect.right - 10:
                sx = rect.x + 82
                y += 15
            surf.blit(lab, (sx, y))
            sx += lab.get_width() + 12
        y = rect.y + 160
        surf.blit(self.f_small.render("Army (5 stacks max)", True, COL_TEXT_MUTED), (rect.x + 14, y))
        gap = 6
        sw = (rect.w - 28 - gap * 4) // 5
        for i in range(5):
            r = pygame.Rect(rect.x + 14 + i * (sw + gap), y + 20, sw, 84)
            pygame.draw.rect(surf, (24, 18, 12), r)
            pygame.draw.rect(surf, COL_GOLD_SHADOW, r, 1)
            if i < len(h.army) and h.army[i][1] > 0:
                th = self.thumb(h.army[i][0], 48)
                surf.blit(th, (r.centerx - th.get_width() // 2, r.y + 6 + (50 - th.get_height()) // 2))
                cnt = self.f_num.render(str(h.army[i][1]), True, COL_TEXT_LIGHT)
                surf.blit(cnt, (r.centerx - cnt.get_width() // 2, r.y + 58))
                nm = load_creatures()[h.army[i][0]]["name"].split()[-1]
                n2 = self.f_small.render(nm[:9], True, COL_TEXT_MUTED)
                surf.blit(n2, (r.centerx - n2.get_width() // 2, r.y + 68))
        surf.blit(self.f_small.render("Recruited troops join the visiting hero.", True, COL_TEXT_MUTED), (rect.x + 14, rect.bottom - 26))
