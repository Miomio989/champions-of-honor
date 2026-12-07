"""
Inventory screen (v0.08): the hero's paper-doll with eight artifact slots, the backpack, an item card
and the set bonuses.

Rendered at a fixed logical 1280x720 and scaled to the real window (720p / 480p) exactly like the town and
battle screens.  All rules live in game/artifacts.py / game/hero.py - this module only draws and routes clicks.

Artifact icons are vector-drawn (4x supersampled, then smooth-scaled) from a glyph per slot and a two-colour
style per artifact, so every item is recognisable without any bitmap assets.
"""
import pygame

from game import artifacts as artlib
from game.constants import (
    COL_GOLD_BRIGHT, COL_GOLD_DIM, COL_GOLD_SHADOW, COL_TEXT_LIGHT, COL_TEXT_MUTED, COL_RED_ALERT,
)
from game.ui import draw_ornate_panel, draw_button, wrap_text

LW, LH = 1280, 720
SLOT = 84
GOOD = (150, 232, 150)
BAD = (240, 140, 120)

# aid -> (main colour, accent colour)
STYLE = {
    "lionheart_cuirass": ((226, 178, 72), (200, 54, 44)), "resolve_plate": ((176, 184, 198), (84, 108, 156)),
    "starweave_robe": ((112, 72, 190), (250, 214, 100)), "fortune_clover": ((72, 184, 92), (214, 220, 230)),
    "lion_shield": ((192, 52, 50), (240, 196, 80)), "ironbrow_helm": ((150, 152, 164), (140, 84, 48)),
    "clear_thought_circlet": ((208, 212, 228), (120, 204, 255)), "oathkeeper_blade": ((204, 212, 226), (232, 188, 78)),
    "tusk_mace": ((228, 216, 182), (132, 92, 60)), "basilisk_staff": ((134, 94, 58), (84, 236, 164)),
    "dawn_orb_pendant": ((232, 190, 84), (255, 124, 168)), "warden_signet": ((236, 192, 78), (214, 40, 56)),
    "swift_hours_ring": ((126, 126, 138), (244, 224, 124)), "courier_boots": ((174, 124, 72), (234, 204, 124)),
    "mirage_veil": ((112, 204, 214), (232, 164, 244)),
}
GENERIC = ((170, 164, 150), (120, 112, 96))
OUTLINE = (28, 20, 14)


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


# ------------------------------------------------------------------------- icon glyphs (256 x 256 canvas)
def _poly(s, pts, col, w=6):
    pygame.draw.polygon(s, col, pts)
    pygame.draw.polygon(s, OUTLINE, pts, w)


def _ell(s, rect, col, w=6):
    pygame.draw.ellipse(s, col, rect)
    pygame.draw.ellipse(s, OUTLINE, rect, w)


def _rect(s, rect, col, w=6, r=10):
    pygame.draw.rect(s, col, rect, border_radius=r)
    pygame.draw.rect(s, OUTLINE, rect, w, border_radius=r)


def _gem(s, cx, cy, r, col):
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    _poly(s, pts, col, 5)
    pygame.draw.polygon(s, _shade(col, 1.5), [(cx, cy - r + 6), (cx + r // 2, cy), (cx, cy - 2), (cx - r // 2, cy)])


def g_helm(s, a, b, aid):
    if aid == "clear_thought_circlet":
        pygame.draw.arc(s, OUTLINE, (50, 80, 156, 120), 3.4, 6.0, 26)
        pygame.draw.arc(s, a, (54, 84, 148, 112), 3.4, 6.0, 16)
        _poly(s, [(128, 52), (146, 80), (128, 108), (110, 80)], b, 6)
        pygame.draw.circle(s, (255, 255, 255), (122, 74), 6)
        for x in (60, 196):
            pygame.draw.circle(s, a, (x, 130), 10)
        return
    _ell(s, (54, 44, 148, 150), a)
    _rect(s, (54, 120, 148, 78), a, 6, 6)
    _poly(s, [(54, 150), (84, 150), (96, 214), (62, 196)], _shade(a, 0.82))
    _poly(s, [(202, 150), (172, 150), (160, 214), (194, 196)], _shade(a, 0.7))
    _rect(s, (82, 118, 92, 20), (26, 20, 20), 5, 6)
    pygame.draw.line(s, OUTLINE, (128, 138), (128, 190), 6)
    _poly(s, [(128, 14), (156, 54), (100, 54)], b, 5)
    pygame.draw.arc(s, _shade(a, 1.45), (70, 58, 90, 80), 1.6, 2.9, 7)


def g_neck(s, a, b, aid):
    pygame.draw.arc(s, OUTLINE, (40, 6, 176, 170), 3.5, 5.9, 18)
    pygame.draw.arc(s, a, (44, 10, 168, 160), 3.5, 5.9, 8)
    if aid == "fortune_clover":
        for dx, dy in ((-26, 0), (26, 0), (0, -26), (0, 26)):
            _ell(s, (128 + dx - 24, 172 + dy - 24, 48, 48), a, 5)
        pygame.draw.circle(s, b, (128, 172), 7)
        return
    _poly(s, [(128, 150), (170, 190), (128, 244), (86, 190)], b, 6)
    pygame.draw.polygon(s, _shade(b, 1.5), [(128, 160), (152, 190), (128, 204), (108, 190)])
    pygame.draw.circle(s, a, (128, 150), 10)
    pygame.draw.circle(s, OUTLINE, (128, 150), 10, 4)


def g_cloak(s, a, b, aid):
    _poly(s, [(86, 24), (170, 24), (226, 230), (30, 230)], a, 6)
    _poly(s, [(86, 24), (128, 70), (170, 24)], _shade(a, 0.7), 6)
    for x in (80, 128, 176):
        pygame.draw.line(s, _shade(a, 0.7), (128 + (x - 128) * 0.35, 80), (128 + (x - 128) * 1.25, 226), 5)
    pygame.draw.circle(s, b, (128, 56), 12)
    pygame.draw.circle(s, OUTLINE, (128, 56), 12, 4)
    if aid == "starweave_robe":
        for (x, y) in ((100, 150), (160, 120), (140, 196), (86, 206)):
            pygame.draw.circle(s, b, (x, y), 7)
    if aid == "mirage_veil":
        for y in (110, 160, 205):
            pygame.draw.arc(s, b, (60, y, 136, 26), 3.3, 6.1, 5)


def g_weapon(s, a, b, aid):
    if aid == "tusk_mace":
        pygame.draw.line(s, OUTLINE, (70, 226), (170, 90), 22)
        pygame.draw.line(s, b, (70, 226), (170, 90), 12)
        _poly(s, [(150, 40), (214, 76), (206, 140), (150, 150), (122, 100)], a, 6)
        for p in ((160, 50), (208, 70), (122, 110)):
            pygame.draw.circle(s, _shade(a, 1.2), p, 7)
    elif aid == "basilisk_staff":
        pygame.draw.line(s, OUTLINE, (66, 238), (172, 70), 22)
        pygame.draw.line(s, a, (66, 238), (172, 70), 12)
        _poly(s, [(176, 22), (214, 62), (176, 106), (140, 62)], b, 6)
        pygame.draw.polygon(s, _shade(b, 1.6), [(176, 34), (198, 62), (176, 80), (158, 62)])
    else:
        _poly(s, [(176, 20), (198, 42), (96, 168), (74, 146)], a, 6)
        pygame.draw.line(s, _shade(a, 1.4), (178, 34), (84, 150), 4)
        _poly(s, [(58, 128), (100, 170), (84, 188), (40, 144)], b, 6)
        pygame.draw.line(s, OUTLINE, (66, 180), (30, 226), 22)
        pygame.draw.line(s, _shade(b, 0.7), (66, 180), (30, 226), 12)
        pygame.draw.circle(s, b, (24, 232), 13)
        pygame.draw.circle(s, OUTLINE, (24, 232), 13, 4)


def g_armor(s, a, b, aid):
    _poly(s, [(62, 40), (194, 40), (222, 90), (200, 230), (56, 230), (34, 90)], a, 6)
    _poly(s, [(30, 60), (82, 40), (88, 100), (34, 110)], _shade(a, 0.82), 6)
    _poly(s, [(226, 60), (174, 40), (168, 100), (222, 110)], _shade(a, 0.7), 6)
    _poly(s, [(100, 40), (156, 40), (146, 70), (110, 70)], _shade(a, 0.6), 5)
    pygame.draw.line(s, OUTLINE, (128, 70), (128, 228), 5)
    if aid == "lionheart_cuirass":
        _ell(s, (92, 100, 72, 72), b, 5)
        pygame.draw.circle(s, a, (128, 136), 20)
    else:
        for y in (130, 168, 204):
            pygame.draw.line(s, _shade(a, 0.6), (60, y), (196, y), 4)
        pygame.draw.circle(s, b, (128, 106), 11)
    pygame.draw.arc(s, _shade(a, 1.5), (60, 72, 90, 110), 1.6, 3.0, 7)


def g_shield(s, a, b, aid):
    pts = [(40, 30), (216, 30), (216, 120), (128, 238), (40, 120)]
    _poly(s, pts, a, 7)
    _poly(s, [(58, 46), (198, 46), (198, 116), (128, 214), (58, 116)], _shade(a, 0.85), 4)
    # rampant lion (simplified): body, head, mane, tail
    pygame.draw.ellipse(s, b, (92, 96, 72, 70))
    pygame.draw.circle(s, b, (136, 82), 22)
    pygame.draw.circle(s, _shade(b, 0.7), (136, 82), 22, 6)
    pygame.draw.line(s, b, (100, 160), (88, 192), 12)
    pygame.draw.line(s, b, (150, 160), (160, 192), 12)
    pygame.draw.arc(s, b, (66, 80, 40, 70), 3.1, 5.6, 8)
    pygame.draw.circle(s, OUTLINE, (143, 78), 4)


def g_ring(s, a, b, aid):
    pygame.draw.circle(s, OUTLINE, (128, 148), 74)
    pygame.draw.circle(s, a, (128, 148), 68)
    pygame.draw.circle(s, OUTLINE, (128, 148), 44)
    pygame.draw.circle(s, (30, 24, 18), (128, 148), 38)
    pygame.draw.circle(s, _shade(a, 0.7), (128, 148), 38, 5)
    if aid == "warden_signet":
        _rect(s, (92, 28, 72, 54), a, 6, 14)
        _gem(s, 128, 55, 20, b)
    elif aid == "swift_hours_ring":
        _poly(s, [(106, 40), (150, 40), (128, 70)], b, 5)
        _poly(s, [(106, 100), (150, 100), (128, 70)], b, 5)
    else:
        _gem(s, 128, 62, 26, b)
    pygame.draw.arc(s, _shade(a, 1.5), (68, 88, 120, 120), 2.2, 3.4, 7)


def g_boots(s, a, b, aid):
    _poly(s, [(86, 24), (150, 24), (150, 128), (226, 168), (226, 222), (66, 222), (66, 128), (86, 128)], a, 7)
    _rect(s, (80, 20, 78, 30), b, 6, 8)
    _poly(s, [(66, 200), (226, 200), (226, 226), (66, 226)], _shade(a, 0.6), 5)
    pygame.draw.line(s, b, (100, 76), (140, 90), 6)
    pygame.draw.line(s, b, (100, 100), (140, 114), 6)
    pygame.draw.arc(s, _shade(a, 1.5), (92, 40, 40, 90), 1.6, 3.0, 6)


GLYPHS = {"helm": g_helm, "neck": g_neck, "cloak": g_cloak, "weapon": g_weapon,
          "armor": g_armor, "shield": g_shield, "ring": g_ring, "boots": g_boots}


def make_icon(aid=None, slot=None, size=64, ghost=False):
    """Vector icon of artifact ``aid`` (or the empty-slot silhouette for ``slot``) at size x size."""
    if aid is not None:
        slot = artlib.get(aid)["slot"]
    a, b = STYLE.get(aid, GENERIC)
    if ghost:
        a, b = (92, 82, 66), (70, 62, 50)
    big = pygame.Surface((256, 256), pygame.SRCALPHA)
    GLYPHS[slot](big, a, b, aid)
    if ghost:
        big.fill((255, 255, 255, 60), special_flags=pygame.BLEND_RGBA_MULT)
    return pygame.transform.smoothscale(big, (size, size))


# ------------------------------------------------------------------------------------------ the screen
class InventoryScreen:
    LEFT_SLOTS = ("helm", "neck", "cloak", "weapon")
    RIGHT_SLOTS = ("armor", "shield", "ring", "boots")
    PORTRAIT = pygame.Rect(250, 124, 188, 290)
    PACK_COLS = 6
    PACK_X, PACK_Y = 652, 124

    def __init__(self, assets, audio, hero):
        self.assets = assets
        self.audio = audio
        self.hero = hero
        self.done = False
        self.t = 0.0
        self.mouse = (0, 0)
        self.sel = None                       # ("slot", slot) | ("pack", index)
        self.toast = ["Click an artifact to inspect it; click it again (or press E) to wear / take it off.", 8.0, COL_TEXT_LIGHT]
        self._hot = []
        self._icons = {}
        self._canvas = None
        f_serif = "georgia,timesnewroman,serif"
        f_sans = "dejavusans,verdana,arial,sans-serif"
        self.f_title = pygame.font.SysFont(f_serif, 26, bold=True)
        self.f_head = pygame.font.SysFont(f_serif, 18, bold=True)
        self.f_body = pygame.font.SysFont(f_sans, 14)
        self.f_small = pygame.font.SysFont(f_sans, 12)
        self.f_btn = pygame.font.SysFont(f_serif, 15, bold=True)
        self.f_num = pygame.font.SysFont(f_sans, 15, bold=True)
        for i, aid in enumerate(self.hero.backpack):
            self.sel = ("pack", i)
            break

    # ---------------------------------------------------------------- geometry
    def slot_rect(self, slot):
        col = self.LEFT_SLOTS if slot in self.LEFT_SLOTS else self.RIGHT_SLOTS
        i = col.index(slot)
        x = 48 if col is self.LEFT_SLOTS else 490
        return pygame.Rect(x, 126 + i * (SLOT + 12), SLOT, SLOT)

    def pack_rect(self, i):
        return pygame.Rect(self.PACK_X + (i % self.PACK_COLS) * (SLOT + 10), self.PACK_Y + (i // self.PACK_COLS) * (SLOT + 10), SLOT, SLOT)

    def icon(self, aid=None, slot=None, size=64, ghost=False):
        key = (aid, slot, size, ghost)
        if key not in self._icons:
            self._icons[key] = make_icon(aid, slot, size, ghost)
        return self._icons[key]

    def selected_aid(self):
        if self.sel is None:
            return None
        kind, v = self.sel
        if kind == "slot":
            return self.hero.equipment.get(v)
        return self.hero.backpack[v] if 0 <= v < len(self.hero.backpack) else None

    def say(self, text, color=COL_TEXT_LIGHT, dur=4.5):
        self.toast = [text, dur, color]

    # ---------------------------------------------------------------- actions
    def do(self, act):
        h = self.hero
        kind = act[0]
        if kind == "close":
            self.audio.play_sfx("ui_click", 0.5)
            self.done = True
        elif kind == "select":
            self.audio.play_sfx("ui_click", 0.4)
            if self.sel == act[1]:
                self.do(("toggle",))      # clicking the selected item again wears / removes it
            else:
                self.sel = act[1]
        elif kind == "toggle":
            aid = self.selected_aid()
            if aid is None:
                return
            if self.sel[0] == "pack":
                ok, msg = h.equip_artifact(aid)
                if ok:
                    self.sel = ("slot", artlib.get(aid)["slot"])
            else:
                ok, msg = h.unequip_artifact(self.sel[1])
                if ok:
                    self.sel = ("pack", len(h.backpack) - 1)
            self.audio.play_sfx("pickup_artifact" if ok else "ui_denied", 0.5)
            self.say(msg, GOOD if ok else BAD)

    # ---------------------------------------------------------------- input
    def _to_logical(self, pos, scale):
        return int(pos[0] * scale), int(pos[1] * scale)

    def _hit(self, pos):
        for rect, act in reversed(self._hot):
            if rect.collidepoint(pos):
                return act
        return None

    def handle_event(self, ev, scale=1.0):
        if ev.type == pygame.MOUSEMOTION:
            self.mouse = self._to_logical(ev.pos, scale)
        elif ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_ESCAPE, pygame.K_i, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.do(("close",))
            elif ev.key == pygame.K_e:
                self.do(("toggle",))
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.mouse = self._to_logical(ev.pos, scale)
            act = self._hit(self.mouse)
            if act is not None:
                self.do(act)

    def update(self, dt):
        self.t += dt
        if self.toast[1] > 0:
            self.toast[1] = max(0.0, self.toast[1] - dt)

    # ---------------------------------------------------------------- drawing
    def _panel(self, surf, rect, title=None):
        draw_ornate_panel(surf, rect, fill=(44, 30, 20), border_inner=COL_GOLD_DIM)
        if title:
            surf.blit(self.f_head.render(title, True, COL_GOLD_BRIGHT), (rect.x + 14, rect.y + 8))

    def _draw_cell(self, surf, rect, aid, slot, action, selected):
        hov = rect.collidepoint(self.mouse)
        pygame.draw.rect(surf, (26, 18, 12), rect)
        glow = (255, 232, 130) if selected else (COL_GOLD_BRIGHT if hov else COL_GOLD_SHADOW)
        if aid is not None:
            rc = artlib.RARITY_COLORS[artlib.get(aid)["rarity"]]
            pygame.draw.rect(surf, _shade(rc, 0.28), rect.inflate(-6, -6))
            ic = self.icon(aid=aid, size=rect.w - 14)
        else:
            ic = self.icon(slot=slot, size=rect.w - 14, ghost=True)
        surf.blit(ic, (rect.x + 7, rect.y + 7))
        pygame.draw.rect(surf, glow, rect, 3 if selected else 2)
        if aid is not None:
            rc = artlib.RARITY_COLORS[artlib.get(aid)["rarity"]]
            pygame.draw.rect(surf, rc, rect.inflate(-6, -6), 1)
        if aid is not None and artlib.set_of(aid):
            pygame.draw.polygon(surf, (120, 220, 130), [(rect.right - 4, rect.y + 4), (rect.right - 18, rect.y + 4), (rect.right - 4, rect.y + 18)])
        self._hot.append((rect, action))

    def _draw_stats(self, surf, rect):
        h = self.hero
        self._panel(surf, rect, "Attributes")
        bonus = artlib.bonuses(h.equipment)
        rows = [
            ("Attack", h.attack, bonus.get("attack", 0)), ("Defense", h.defense, bonus.get("defense", 0)),
            ("Spell Power", h.spell_power, bonus.get("spell_power", 0)), ("Knowledge", h.knowledge, bonus.get("knowledge", 0)),
        ]
        y = rect.y + 38
        for i, (lab, base, add) in enumerate(rows):
            x = rect.x + 16 + (i % 2) * 280
            yy = y + (i // 2) * 24
            surf.blit(self.f_body.render(lab, True, COL_TEXT_MUTED), (x, yy))
            val = self.f_num.render(str(base + add), True, COL_GOLD_BRIGHT)
            surf.blit(val, (x + 110, yy - 1))
            if add:
                surf.blit(self.f_small.render(f"({add:+d})", True, GOOD if add > 0 else BAD), (x + 110 + val.get_width() + 4, yy + 1))
        extra = []
        if h.total_luck:
            extra.append(f"Luck {h.total_luck:+d}")
        if bonus.get("movement"):
            extra.append(f"Movement {h.max_mp:,} ({bonus['movement']:+d})")
        if bonus.get("max_mana"):
            extra.append(f"Max Mana {h.max_mana} ({bonus['max_mana']:+d})")
        if h.daily_gold_bonus:
            extra.append(f"Gold per day from your hero: +{h.daily_gold_bonus:,}")
        yy = y + 52
        for line in extra[:3]:
            surf.blit(self.f_small.render(line, True, (186, 224, 152)), (rect.x + 16, yy))
            yy += 16

    def _draw_sets(self, surf, rect):
        self._panel(surf, rect, "Artifact Sets")
        worn = set(self.hero.equipment.values())
        packed = set(self.hero.backpack)
        y = rect.y + 38
        for sid, s_ in artlib.load()["sets"].items():
            n = sum(1 for p in s_["pieces"] if p in worn)
            surf.blit(self.f_small.render(f"{s_['name']}  ({n}/{len(s_['pieces'])})", True, GOOD if n >= 2 else COL_GOLD_BRIGHT), (rect.x + 14, y))
            y += 18
            for p in s_["pieces"]:
                if p in worn:
                    mark, col = "[x]", GOOD
                elif p in packed:
                    mark, col = "[ ]", (230, 200, 110)
                else:
                    mark, col = "[ ]", (130, 118, 98)
                nm = artlib.name(p)
                if self.f_small.size(f"{mark} {nm}")[0] > rect.w - 36:
                    nm = nm[:24] + "..."
                surf.blit(self.f_small.render(f"{mark} {nm}", True, col), (rect.x + 22, y))
                y += 15
            for tier, b in sorted(s_["bonus_at"].items()):
                col = GOOD if n >= int(tier) else (150, 138, 116)
                for ln in wrap_text(f"{tier} pieces: {artlib.format_mods(b)}", self.f_small, rect.w - 36)[:2]:
                    surf.blit(self.f_small.render(ln, True, col), (rect.x + 22, y))
                    y += 15
            y += 12

    def _draw_card(self, surf, rect):
        self._panel(surf, rect)
        aid = self.selected_aid()
        if aid is None:
            msg = "Your backpack is empty." if not self.hero.backpack and not self.hero.equipment else "Select an artifact."
            surf.blit(self.f_body.render(msg, True, COL_TEXT_MUTED), (rect.x + 16, rect.y + 16))
            surf.blit(self.f_small.render("Artifacts are found on the map, in relic caches and in the spoils of routed monsters.", True, COL_TEXT_MUTED), (rect.x + 16, rect.y + 40))
            return
        a = artlib.get(aid)
        rc = artlib.RARITY_COLORS[a["rarity"]]
        surf.blit(self.icon(aid=aid, size=72), (rect.x + 14, rect.y + 14))
        pygame.draw.rect(surf, rc, (rect.x + 14, rect.y + 14, 72, 72), 2)
        surf.blit(self.f_head.render(a["name"], True, rc), (rect.x + 100, rect.y + 14))
        sub = f"{a['rarity'].title()} {artlib.slot_name(a['slot'])}"
        sid = artlib.set_of(aid)
        if sid:
            sub += f"  -  {artlib.load()['sets'][sid]['name']}"
        surf.blit(self.f_small.render(sub, True, COL_TEXT_MUTED), (rect.x + 100, rect.y + 38))
        surf.blit(self.f_num.render(artlib.format_mods(a["mods"]), True, GOOD), (rect.x + 100, rect.y + 58))
        y = rect.y + 98
        for ln in wrap_text(a["desc"], self.f_small, rect.w - 32)[:4]:
            surf.blit(self.f_small.render(ln, True, COL_TEXT_LIGHT), (rect.x + 16, y))
            y += 15
        # comparison with what is worn in that slot
        if self.sel[0] == "pack":
            cur = self.hero.equipment.get(a["slot"])
            if cur:
                diff = {}
                for k, v in a["mods"].items():
                    diff[k] = diff.get(k, 0) + v
                for k, v in artlib.get(cur)["mods"].items():
                    diff[k] = diff.get(k, 0) - v
                diff = {k: v for k, v in diff.items() if v}
                txt = f"Replaces {artlib.name(cur)}: " + (artlib.format_mods(diff) if diff else "no change")
            else:
                txt = "The slot is free."
            surf.blit(self.f_small.render(txt, True, (230, 210, 140)), (rect.x + 16, rect.bottom - 56))
            label, enabled = "Wear  [E]", True
        else:
            full = len(self.hero.backpack) >= artlib.backpack_size()
            label, enabled = ("Take off  [E]" if not full else "Backpack full"), (not full)
        br = pygame.Rect(rect.right - 150, rect.bottom - 40, 134, 28)
        draw_button(surf, br, label, self.f_btn, hovered=enabled and br.collidepoint(self.mouse), accent=enabled)
        if enabled:
            self._hot.append((br, ("toggle",)))

    def render(self, surf):
        self._hot = []
        surf.fill((18, 12, 8))
        for y in range(0, LH, 4):                      # warm vertical banding behind the panels
            k = y / float(LH)
            surf.fill((int(30 + 22 * (1 - k)), int(20 + 14 * (1 - k)), int(14 + 8 * (1 - k))), (0, y, LW, 4))
        h = self.hero
        # header
        pygame.draw.rect(surf, (28, 18, 12), (0, 0, LW, 64))
        pygame.draw.line(surf, COL_GOLD_DIM, (0, 64), (LW, 64), 2)
        surf.blit(self.f_title.render("Inventory", True, COL_GOLD_BRIGHT), (24, 14))
        surf.blit(self.f_body.render(f"{h.name}, {h.title}  -  Level {h.level}", True, COL_TEXT_MUTED), (190, 24))
        n = len(h.backpack)
        cnt = self.f_body.render(f"Backpack {n}/{artlib.backpack_size()}", True, COL_TEXT_LIGHT if n < artlib.backpack_size() else BAD)
        surf.blit(cnt, (LW - 330 - cnt.get_width(), 24))
        cb = pygame.Rect(LW - 300, 14, 276, 36)
        draw_button(surf, cb, "Close  [Esc / I]", self.f_btn, hovered=cb.collidepoint(self.mouse))
        self._hot.append((cb, ("close",)))

        # paper-doll
        self._panel(surf, pygame.Rect(24, 84, 570, 440), "Equipment")
        pr = self.PORTRAIT
        side = pr.w
        pygame.draw.rect(surf, (20, 14, 10), (pr.x, pr.y, side, side))
        if self.assets.hero_portrait is not None:
            p = pygame.transform.smoothscale(self.assets.hero_portrait, (side - 6, side - 6))
            surf.blit(p, (pr.x + 3, pr.y + 3))
        pygame.draw.rect(surf, COL_GOLD_BRIGHT, (pr.x, pr.y, side, side), 2)
        nm = self.f_head.render(h.name, True, COL_GOLD_BRIGHT)
        surf.blit(nm, (pr.centerx - nm.get_width() // 2, pr.y + side + 8))
        sub = self.f_small.render(f"Level {h.level} - {h.title}", True, COL_TEXT_MUTED)
        surf.blit(sub, (pr.centerx - sub.get_width() // 2, pr.y + side + 32))
        worn_n = self.f_small.render(f"{len(h.equipment)} of {len(artlib.slot_order())} slots filled", True, COL_TEXT_MUTED)
        surf.blit(worn_n, (pr.centerx - worn_n.get_width() // 2, pr.y + side + 50))
        for slot in self.LEFT_SLOTS + self.RIGHT_SLOTS:
            r = self.slot_rect(slot)
            aid = h.equipment.get(slot)
            self._draw_cell(surf, r, aid, slot, ("select", ("slot", slot)), self.sel == ("slot", slot))
            lab = self.f_small.render(artlib.slot_name(slot), True, COL_TEXT_MUTED)
            lx = r.right + 8 if slot in self.LEFT_SLOTS else r.x - 8 - lab.get_width()
            surf.blit(lab, (lx, r.y + 4))

        # backpack
        pk = pygame.Rect(612, 84, 644, 36 + 2 * (SLOT + 10) + 24)
        self._panel(surf, pk, "Backpack")
        for i in range(artlib.backpack_size()):
            r = self.pack_rect(i)
            aid = h.backpack[i] if i < len(h.backpack) else None
            if aid is not None:
                self._draw_cell(surf, r, aid, None, ("select", ("pack", i)), self.sel == ("pack", i))
            else:
                pygame.draw.rect(surf, (24, 17, 11), r)
                pygame.draw.rect(surf, (70, 52, 32), r, 2)

        # lower row: attributes, item card, sets
        self._draw_stats(surf, pygame.Rect(24, 536, 570, 160))
        self._draw_card(surf, pygame.Rect(612, pk.bottom + 12, 400, 696 - pk.bottom - 12))
        self._draw_sets(surf, pygame.Rect(1024, pk.bottom + 12, 232, 696 - pk.bottom - 12))
        # hover tooltip
        tip = None
        for rect, act in reversed(self._hot):
            if act[0] == "select" and rect.collidepoint(self.mouse):
                kind, v = act[1]
                tip = h.equipment.get(v) if kind == "slot" else (h.backpack[v] if v < len(h.backpack) else None)
                break
        if tip:
            art = artlib.get(tip)
            l1 = self.f_body.render(art["name"], True, artlib.RARITY_COLORS[art["rarity"]])
            l2 = self.f_small.render(artlib.format_mods(art["mods"]), True, GOOD)
            tw = max(l1.get_width(), l2.get_width()) + 20
            tr = pygame.Rect(min(self.mouse[0] + 16, LW - tw - 8), min(self.mouse[1] + 18, LH - 60), tw, 44)
            pygame.draw.rect(surf, (20, 14, 8), tr)
            pygame.draw.rect(surf, COL_GOLD_DIM, tr, 1)
            surf.blit(l1, (tr.x + 10, tr.y + 4))
            surf.blit(l2, (tr.x + 10, tr.y + 24))
        # toast
        if self.toast[1] > 0 and self.toast[0]:
            txt = self.f_body.render(self.toast[0], True, self.toast[2])
            tw = txt.get_width() + 28
            tr = pygame.Rect(LW // 2 - tw // 2, LH - 24, tw, 22)
            pygame.draw.rect(surf, (20, 14, 8), tr)
            pygame.draw.rect(surf, COL_GOLD_DIM, tr, 1)
            surf.blit(txt, (tr.x + 14, tr.y + 3))

    def draw(self, screen):
        if screen.get_size() == (LW, LH):
            self.render(screen)
        else:
            if self._canvas is None:
                self._canvas = pygame.Surface((LW, LH))
            self.render(self._canvas)
            pygame.transform.smoothscale(self._canvas, screen.get_size(), screen)
