"""
Isometric battle screen for Champions of Honor (v0.04).

Renders a Battle (game/combat.py) at a fixed logical 1280x720 and scales to the actual
window (720p / 480p), so the layout is identical in both resolutions.  Battle actions
mutate rules state immediately; this screen replays the resulting events as animations
(march, lunge, projectile, spell flare, fade-out) while keeping displayed counts in sync.
"""
import math
from collections import deque

import pygame

from game.combat import GRID_W, GRID_H, SPELLS
from game.constants import (
    COL_WOOD_DARK, COL_WOOD_MID, COL_WOOD_LIGHT, COL_GOLD_BRIGHT, COL_GOLD_DIM,
    COL_GOLD_SHADOW, COL_PARCHMENT, COL_INK_DARK, COL_TEXT_LIGHT, COL_TEXT_MUTED,
    COL_RED_ALERT, COL_BLUE_ROYAL,
)
from game.ui import draw_ornate_panel, draw_button, wrap_text

LW, LH = 1280, 720
# v0.11 hex battlefield: pointy-top regular hexes, orthographic side view (no foreshortening), odd rows shifted right
HW, HP, HH = 50, 43, 58                      # hex width, row pitch, hex height
SQ3 = math.sqrt(3.0)
HEX_S = HW / SQ3                             # hex circumradius
OX = (LW - (GRID_W * HW + HW // 2)) // 2 + HW // 2
OY = 188 + HH // 2 + 0
HORIZON = 172
HLX, HLY = HW // 2 + 1, HH // 2 + 1
SPR_SCALE = 0.62
SIDE_COL = {"P": (74, 132, 255), "E": (222, 74, 62)}
SPELL_KEYS = ("lance", "ward", "mend")   # hotkeys 1 / 2 / 3


def _row_shift(r):
    """Piece-wise linear x shift in half-hex units for (possibly fractional) rows - smooth march animation."""
    return abs(((r + 1.0) % 2.0) - 1.0)


def cell_to_screen(c, r):
    return int(OX + c * HW + _row_shift(r) * (HW / 2.0)), int(OY + r * HP)


def screen_to_cell(x, y):
    px, py = x - OX, y - OY
    q = (SQ3 / 3.0 * px - py / 3.0) / HEX_S
    r = (2.0 / 3.0 * py) / HEX_S
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = round(cx), round(cy), round(cz)
    dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy > dz:
        ry = -rx - rz
    else:
        rz = -rx - ry
    rz = int(rz)
    return int(rx + (rz - (rz & 1)) // 2), rz


def hex_points(cx, cy, inset=0.0):
    s = HEX_S - inset
    return [(cx + s * math.cos(math.radians(60 * i - 30)), cy + s * math.sin(math.radians(60 * i - 30))) for i in range(6)]


def _hexsurf(color, alpha, outline=None, width=2):
    surf = pygame.Surface((HW + 2, HH + 2), pygame.SRCALPHA)
    pts = hex_points(HW / 2.0 + 1, HH / 2.0 + 1, 1.0)
    pygame.draw.polygon(surf, (*color, alpha), pts)
    if outline:
        pygame.draw.polygon(surf, (*outline, 235), pts, width)
    return surf


class CombatScreen:
    def __init__(self, assets, audio, battle, theme="meadow", enemy_title="Enemy Host", seed_phase=0.0):
        self.assets = assets
        self.audio = audio
        self.battle = battle
        self.theme = theme
        self.enemy_title = enemy_title
        self.done = False
        self.result = None
        self.auto = False
        self.t = seed_phase
        self.spell_mode = None
        self.flee_confirm = 0.0
        self.mouse = (0, 0)
        self.info_uid = None
        self.floaters = []
        self.projectiles = []
        self.fx = []
        self.timeline = deque()
        self.anim = None
        self.think = 0.6
        self.end_winner = None
        self.show_result = False
        self.active_uid = None
        self._reach_key = None
        self._reach = {}
        self._thumbs = {}
        self._sprite_cache = {}
        self._scaled = {}
        self._rock_cache = {}

        f_serif = "georgia,timesnewroman,serif"
        f_sans = "dejavusans,verdana,arial,sans-serif"
        self.f_title = pygame.font.SysFont(f_serif, 26, bold=True)
        self.f_head = pygame.font.SysFont(f_serif, 18, bold=True)
        self.f_body = pygame.font.SysFont(f_sans, 14)
        self.f_small = pygame.font.SysFont(f_sans, 12)
        self.f_btn = pygame.font.SysFont(f_serif, 15, bold=True)
        self.f_num = pygame.font.SysFont(f_sans, 15, bold=True)
        self.f_float = pygame.font.SysFont(f_sans, 20, bold=True)

        self.vis = {}
        for s in battle.stacks:
            self.vis[s.uid] = {"c": float(s.c), "r": float(s.r), "count": s.count, "face": 1 if s.side == "P" else -1,
                               "dead_t": None, "flash": 0.0, "shake": 0.0, "lunge": (0.0, 0.0)}

        self._build_board()
        self._build_buttons()
        self.hl = {
            "move": _hexsurf((70, 220, 110), 38, (140, 255, 170), 1),
            "attack": _hexsurf((230, 60, 50), 80, (255, 120, 100)),
            "hover": _hexsurf((255, 230, 140), 55, COL_GOLD_BRIGHT),
            "active": _hexsurf((255, 214, 90), 40, COL_GOLD_BRIGHT, 3),
            "ally": _hexsurf((90, 160, 255), 70, (170, 210, 255)),
        }
        self.audio.play_sfx("battle_horn", 0.7)
        self._drain_events()

    # ------------------------------------------------------------------ static art
    def _build_board(self):
        """Painted backdrop (sky, horizon, ground) + hex lattice overlay baked into one surface."""
        theme = self.theme
        bg = None
        try:
            import os
            from game.constants import SPRITES_DIR
            path = os.path.join(SPRITES_DIR, "combat", "bg_%s.png" % ("meadow" if theme == "meadow" else "desert"))
            bg = pygame.image.load(path)
            bg = bg.convert() if pygame.display.get_surface() else bg
        except (pygame.error, FileNotFoundError, OSError):
            bg = None
        if bg is None:
            bg = pygame.Surface((LW, LH))
            top, bot = ((90, 140, 210), (60, 110, 50)) if theme == "meadow" else ((120, 150, 200), (190, 150, 90))
            for y in range(LH):
                k = min(1.0, y / float(HORIZON + 1))
                c = tuple(int(top[i] + (bot[i] - top[i]) * (1.0 if y > HORIZON else k)) for i in range(3))
                bg.fill(c, (0, y, LW, 1))
        ov = pygame.Surface((LW, LH), pygame.SRCALPHA)
        zone = pygame.Surface((LW, LH), pygame.SRCALPHA)
        for r in range(GRID_H):
            for cc in range(GRID_W):
                x, y = cell_to_screen(cc, r)
                pts = hex_points(x, y, 0.5)
                if (cc + r) % 2:
                    pygame.draw.polygon(ov, (0, 0, 0, 20), pts)
                if cc in (0, 1):
                    pygame.draw.polygon(zone, (*SIDE_COL["P"], 30), pts)
                elif cc in (GRID_W - 1, GRID_W - 2):
                    pygame.draw.polygon(zone, (*SIDE_COL["E"], 30), pts)
                pygame.draw.polygon(ov, (0, 0, 0, 92), pts, 2)                      # engraved groove
                pygame.draw.polygon(ov, (255, 255, 235, 40), hex_points(x, y, 2.4), 1)  # lit inner lip
        bg.blit(zone, (0, 0))
        bg.blit(ov, (0, 0))
        self.board = bg

    def _build_buttons(self):
        self.buttons = {}
        bx, by = 760, 602
        known = [k for k in SPELLS if k in self.battle.known_spells()]
        order = [("wait", "Wait [W]"), ("defend", "Defend [D]"), ("auto", "Auto [A]")]
        order += [(k, f"{SPELLS[k]['name'].split()[0]} [{SPELL_KEYS.index(k) + 1}]") for k in known]
        order += [("flee", "Retreat [R]")]
        # 3 columns for up to 6 buttons (v0.04 layout); a third spell (Mage Guild) widens it to 4 columns
        cols = 3 if len(order) <= 6 else 4
        bw, bh, gap = (150, 40, 10) if cols == 3 else (120, 40, 8)
        for i, (k, lbl) in enumerate(order):
            col, row = i % cols, i // cols
            self.buttons[k] = (pygame.Rect(bx + col * (bw + gap), by + row * (bh + gap), bw, bh), lbl)
        self.continue_rect = pygame.Rect(LW // 2 - 110, 392, 220, 44)

    # ------------------------------------------------------------------ sprites
    def _sprite(self, stack, face):
        """Sprite scaled to the hex battlefield: (surface, anchor_x, anchor_y)."""
        img, ax, ay = self._sprite_raw(stack, face)
        hit = self._scaled.get(id(img))
        if hit is None or hit[3] is not img:
            k = SPR_SCALE * (1.12 if stack.is_hero else 1.0)
            w, h = img.get_size()
            sc = pygame.transform.smoothscale(img, (max(1, int(w * k)), max(1, int(h * k))))
            hit = (sc, ax * k, ay * k, img)
            self._scaled[id(img)] = hit
        return hit[0], hit[1], hit[2]

    def _sprite_raw(self, stack, face):
        """Return (surface, anchor_x, anchor_y) for the stack's current idle frame."""
        st = stack.stats
        if stack.is_hero:
            meta = self.assets.hero_meta
            frames = self.assets.hero_anims["idle"]["E" if face > 0 else "W"]
            idx = int((self.t + stack.uid * 0.21) * 10.0) % len(frames)
            return frames[idx], meta["anchor_x"], meta["anchor_y"]
        anim = self.assets.creatures[st["sprite"]]
        idx = int((self.t + stack.uid * 0.37) * anim.fps) % len(anim.frames)
        key = (stack.ukey, idx, face)
        surf = self._sprite_cache.get(key)
        if surf is None:
            surf = anim.frames[idx]
            tint = st.get("tint")
            if tint:
                surf = surf.copy()
                surf.fill(tuple(tint), special_flags=pygame.BLEND_RGB_MULT)
            if face < 0:
                surf = pygame.transform.flip(surf, True, False)
            self._sprite_cache[key] = surf
        ax = anim.anchor_x if face > 0 else surf.get_width() - anim.anchor_x
        return surf, ax, anim.anchor_y

    def _thumb(self, stack):
        key = stack.ukey
        th = self._thumbs.get(key)
        if th is None:
            surf, _, _ = self._sprite(stack, 1)
            rect = surf.get_bounding_rect()
            sub = surf.subsurface(rect).copy()
            k = min(40.0 / max(1, sub.get_width()), 40.0 / max(1, sub.get_height()))
            th = pygame.transform.smoothscale(sub, (max(1, int(sub.get_width() * k)), max(1, int(sub.get_height() * k))))
            self._thumbs[key] = th
        return th

    # ------------------------------------------------------------------ events -> animation
    def _drain_events(self):
        for ev in self.battle.events:
            self.timeline.append(ev)
        self.battle.events.clear()

    def _stack_pos(self, uid):
        v = self.vis[uid]
        x, y = cell_to_screen(v["c"], v["r"])
        return x, y

    def _face_towards(self, uid, tx):
        x, _ = self._stack_pos(uid)
        if abs(tx - x) > 4:
            self.vis[uid]["face"] = 1 if tx > x else -1

    def _start_event(self, ev):
        """Begin an animation for one event. Returns an anim dict (or None for instant events)."""
        typ = ev["type"]
        spd = 2.2 if self.auto else 1.0
        if typ == "turn":
            self.active_uid = ev["uid"]
            return None
        if typ == "end":
            self.end_winner = ev["winner"]
            return None
        if typ == "move":
            path = ev["path"]
            dur = (0.5 if ev["fly"] else max(0.28, (len(path) - 1) * 0.15)) / spd
            return {"type": "move", "t": 0.0, "dur": dur, "uid": ev["uid"], "path": path, "fly": ev["fly"]}
        if typ == "strike":
            tx, ty = self._stack_pos(ev["tgt"])
            self._face_towards(ev["att"], tx)
            if ev["ranged"]:
                self.audio.play_sfx("arrow_shot", 0.6)
                return {"type": "shoot", "t": 0.0, "dur": 0.38 / spd, "att": ev["att"], "tgt": ev["tgt"]}
            return {"type": "lunge", "t": 0.0, "dur": 0.40 / spd, "att": ev["att"], "tgt": ev["tgt"]}
        if typ == "hit":
            v = self.vis[ev["tgt"]]
            v["count"] = ev["count_after"]
            v["flash"] = 0.28
            v["shake"] = 0.3
            x, y = self._stack_pos(ev["tgt"])
            col = (255, 226, 120) if ev.get("lucky") else (255, 244, 220)
            txt = f"-{ev['dmg']}" + ("  LUCKY!" if ev.get("lucky") else "")
            self.floaters.append({"x": x, "y": y - 100, "text": txt, "color": col, "t": 0.0, "dur": 1.2})
            if ev["killed"]:
                self.floaters.append({"x": x, "y": y - 78, "text": f"{ev['killed']} slain", "color": (255, 120, 100), "t": 0.0, "dur": 1.3})
            if ev["kind"] != "spell":
                self.audio.play_sfx("sword_hit", 0.55)
            if ev["count_after"] <= 0:
                v["dead_t"] = 0.0
                self.audio.play_sfx("unit_fall", 0.6)
            return {"type": "wait", "t": 0.0, "dur": 0.30 / spd}
        if typ == "cast":
            tx, ty = self._stack_pos(ev["tgt"])
            self._face_towards(ev["att"], tx)
            self.audio.play_sfx("spell_lance" if ev["spell"] == "lance" else "spell_ward", 0.7)
            return {"type": "cast", "t": 0.0, "dur": 0.75 / spd, "att": ev["att"], "tgt": ev["tgt"], "spell": ev["spell"]}
        if typ == "heal":
            v = self.vis[ev["tgt"]]
            v["count"] = ev["count_after"]
            x, y = self._stack_pos(ev["tgt"])
            self.floaters.append({"x": x, "y": y - 100, "text": f"+{ev['amount']} HP", "color": (150, 255, 170), "t": 0.0, "dur": 1.2})
            return {"type": "wait", "t": 0.0, "dur": 0.3 / spd}
        if typ == "buff":
            x, y = self._stack_pos(ev["tgt"])
            self.floaters.append({"x": x, "y": y - 100, "text": ev["text"], "color": (150, 210, 255), "t": 0.0, "dur": 1.1})
            return {"type": "wait", "t": 0.0, "dur": 0.2 / spd}
        return None

    def _advance_anim(self, dt):
        a = self.anim
        a["t"] += dt
        k = min(1.0, a["t"] / a["dur"])
        typ = a["type"]
        if typ == "move":
            path = a["path"]
            if a["fly"]:
                p0, p1 = path[0], path[-1]
                pos_c = p0[0] + (p1[0] - p0[0]) * k
                pos_r = p0[1] + (p1[1] - p0[1]) * k
            else:
                seg = k * (len(path) - 1)
                i = min(len(path) - 2, int(seg))
                f = seg - i
                pos_c = path[i][0] + (path[i + 1][0] - path[i][0]) * f
                pos_r = path[i][1] + (path[i + 1][1] - path[i][1]) * f
            v = self.vis[a["uid"]]
            dx = (pos_c - pos_r) - (v["c"] - v["r"])
            if abs(dx) > 1e-3:
                v["face"] = 1 if dx > 0 else -1
            v["c"], v["r"] = pos_c, pos_r
            if k >= 1.0:
                v["c"], v["r"] = float(path[-1][0]), float(path[-1][1])
        elif typ == "lunge":
            ax, ay = self._stack_pos(a["att"])
            tx, ty = self._stack_pos(a["tgt"])
            amt = math.sin(min(1.0, k * 1.1) * math.pi) * 0.42
            self.vis[a["att"]]["lunge"] = ((tx - ax) * amt, (ty - ay) * amt)
            if k >= 1.0:
                self.vis[a["att"]]["lunge"] = (0.0, 0.0)
        elif typ == "shoot":
            ax, ay = self._stack_pos(a["att"])
            tx, ty = self._stack_pos(a["tgt"])
            self.projectiles = [{"x": ax + (tx - ax) * k, "y": ay - 54 + (ty - 46 - ay + 54) * k - math.sin(k * math.pi) * 36,
                                 "kind": self.battle.get(a["att"]).ukey}]
            if k >= 1.0:
                self.projectiles = []
        elif typ == "cast":
            a["k"] = k
        if a["t"] >= a["dur"]:
            self.anim = None

    # ------------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        if self.flee_confirm > 0:
            self.flee_confirm = max(0.0, self.flee_confirm - dt)
        for v in self.vis.values():
            v["flash"] = max(0.0, v["flash"] - dt)
            v["shake"] = max(0.0, v["shake"] - dt)
            if v["dead_t"] is not None:
                v["dead_t"] += dt
        for f in self.floaters:
            f["t"] += dt
        self.floaters = [f for f in self.floaters if f["t"] < f["dur"]]

        if self.show_result:
            return
        if self.anim is not None:
            self._advance_anim(dt)
            return
        # Next queued event
        guard = 0
        while self.anim is None and self.timeline and guard < 64:
            guard += 1
            self.anim = self._start_event(self.timeline.popleft())
        if self.anim is not None or self.timeline:
            return
        if self.end_winner is not None or self.battle.winner:
            self._finish()
            return
        # Idle: AI / auto turns
        cur = self.battle.current
        if cur is None:
            return
        if cur.side == "E" or self.auto:
            self.think -= dt
            if self.think <= 0:
                self.think = 0.12 if self.auto else 0.32
                if cur.side == "E":
                    self.battle.ai_act()
                else:
                    self.battle.auto_step()
                self._drain_events()

    def _finish(self):
        self.show_result = True
        self.result = self.battle.result()
        w = self.result["winner"]
        self.audio.play_sfx("victory_fanfare" if w == "P" else "defeat_knell", 0.75)

    def skip_to_end(self):
        """Resolve instantly (used by auto-resolve key and the headless previews)."""
        self.battle.auto_resolve()
        self.timeline.clear()
        self.anim = None
        for s in self.battle.stacks:
            v = self.vis[s.uid]
            v["count"] = s.count
            v["c"], v["r"] = float(s.c), float(s.r)
            if not s.alive:
                v["dead_t"] = 5.0
        self.end_winner = self.battle.winner
        self._finish()

    # ------------------------------------------------------------------ input
    def _player_turn(self):
        b = self.battle
        return (not self.show_result and self.anim is None and not self.timeline and not self.auto
                and b.winner is None and b.current is not None and b.current.side == "P")

    def _reach_cells(self):
        b = self.battle
        cur = b.current
        key = (cur.uid, cur.c, cur.r, b.round)
        if key != self._reach_key:
            self._reach_key = key
            self._reach = b.reachable(cur)
            self._targets = b.valid_targets(cur)
        return self._reach, self._targets

    def _to_logical(self, pos, scale):
        return int(pos[0] * scale), int(pos[1] * scale)

    def handle_event(self, ev, scale=1.0):
        b = self.battle
        if ev.type == pygame.MOUSEMOTION:
            self.mouse = self._to_logical(ev.pos, scale)
            return
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 3:
            self.info_uid = None
            return
        if ev.type == pygame.KEYDOWN:
            if self.show_result:
                if ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_KP_ENTER):
                    self.done = True
                return
            if ev.key == pygame.K_a:
                self._click_button("auto")
            elif self._player_turn():
                m = {pygame.K_w: "wait", pygame.K_d: "defend", pygame.K_SPACE: "defend",
                     pygame.K_1: "lance", pygame.K_2: "ward", pygame.K_3: "mend", pygame.K_r: "flee"}
                if ev.key in m and (m[ev.key] not in SPELLS or m[ev.key] in self.buttons):
                    self._click_button(m[ev.key])
                elif ev.key == pygame.K_ESCAPE:
                    self.spell_mode = None
            return
        if ev.type != pygame.MOUSEBUTTONDOWN:
            return
        pos = self._to_logical(ev.pos, scale)
        self.mouse = pos
        if self.show_result:
            if ev.button == 1 and self.continue_rect.collidepoint(pos):
                self.done = True
            return
        if ev.button == 3:
            cx, cy = screen_to_cell(*pos)
            s = b.stack_at(cx, cy)
            if self.spell_mode:
                self.spell_mode = None
            elif s is not None:
                self.info_uid = s.uid
            return
        if ev.button != 1:
            return
        for k, (rect, _) in self.buttons.items():
            if rect.collidepoint(pos):
                self._click_button(k)
                return
        if not self._player_turn():
            return
        cur = b.current
        cx, cy = screen_to_cell(*pos)
        target = b.stack_at(cx, cy)
        reach, targets = self._reach_cells()
        if self.spell_mode:
            sp = SPELLS[self.spell_mode]
            ok = target is not None and ((sp["target"] == "enemy") == (target.side != cur.side))
            if ok and b.act_spell(self.spell_mode, target.uid):
                self.spell_mode = None
                self._drain_events()
            else:
                self.audio.play_sfx("ui_denied", 0.5)
            return
        if target is not None and target.side != cur.side:
            if target.uid in targets:
                origin = None
                if not b.can_shoot(cur):
                    origins = targets[target.uid]
                    origin = min(origins, key=lambda o: (cell_to_screen(*o)[0] - pos[0]) ** 2 + (cell_to_screen(*o)[1] - pos[1]) ** 2)
                if b.act_attack(target.uid, origin):
                    self._drain_events()
            else:
                self.audio.play_sfx("ui_denied", 0.5)
            return
        if target is None and (cx, cy) in reach and (cx, cy) != (cur.c, cur.r):
            if b.act_move((cx, cy)):
                self._drain_events()

    def _click_button(self, key):
        b = self.battle
        self.audio.play_sfx("ui_click", 0.5)
        if key == "auto":
            if self.show_result:
                return
            self.auto = not self.auto
            self.spell_mode = None
            self.think = 0.05
            return
        if not self._player_turn():
            return
        if key == "wait":
            if not b.act_wait():
                self.audio.play_sfx("ui_denied", 0.5)
        elif key == "defend":
            b.act_defend()
        elif key in SPELLS:
            if b.can_cast(key):
                self.spell_mode = None if self.spell_mode == key else key
            else:
                self.audio.play_sfx("ui_denied", 0.5)
        elif key == "flee":
            if self.flee_confirm > 0:
                b.act_flee()
                self.flee_confirm = 0.0
            else:
                self.flee_confirm = 2.6
        self._drain_events()

    # ------------------------------------------------------------------ drawing
    def _draw_unit(self, surf, s):
        v = self.vis[s.uid]
        if v["dead_t"] is not None and v["dead_t"] > 0.7:
            return
        cx, cy = cell_to_screen(v["c"], v["r"])
        cx += v["lunge"][0]
        cy += v["lunge"][1]
        if v["shake"] > 0:
            cx += math.sin(self.t * 70) * 4 * (v["shake"] / 0.3)
        # shadow ellipse
        sh = pygame.Surface((46, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 84), sh.get_rect())
        surf.blit(sh, (cx - 23, cy - 2))
        img, ax, ay = self._sprite(s, v["face"])
        if v["flash"] > 0 or v["dead_t"] is not None:
            img = img.copy()
            if v["flash"] > 0:
                add = int(110 * v["flash"] / 0.28)
                img.fill((add, add, add), special_flags=pygame.BLEND_RGB_ADD)
            if v["dead_t"] is not None:
                img.set_alpha(max(0, int(255 * (1.0 - v["dead_t"] / 0.7))))
        surf.blit(img, (cx - ax, cy - ay + 8))
        if v["dead_t"] is None or v["dead_t"] < 0.2:
            self._draw_count_badge(surf, s, cx, cy, v["count"])

    def _draw_count_badge(self, surf, s, cx, cy, count):
        txt = self.f_num.render(str(count), True, COL_TEXT_LIGHT)
        w = max(26, txt.get_width() + 12)
        rect = pygame.Rect(cx + 8, cy + 6, w, 18)
        pygame.draw.rect(surf, (18, 14, 10), rect, border_radius=4)
        pygame.draw.rect(surf, SIDE_COL[s.side], rect, 2, border_radius=4)
        surf.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))
        if s.ward > 0:
            pygame.draw.circle(surf, (150, 210, 255), (rect.left - 8, rect.centery), 6)
            pygame.draw.circle(surf, (255, 255, 255), (rect.left - 8, rect.centery), 6, 1)

    def _draw_rock(self, surf, c, r):
        keys = ["rock_1", "rock_2"] if self.theme == "meadow" else ["sandrock_1", "sandrock_2"]
        anim = self.assets.nature.get(keys[(c * 3 + r) % 2])
        x, y = cell_to_screen(c, r)
        if anim is None:
            pygame.draw.ellipse(surf, (90, 90, 90), (x - 24, y - 20, 48, 30))
            return
        key = (keys[(c * 3 + r) % 2],)
        hit = self._rock_cache.get(key)
        if hit is None:
            k = 0.5
            f0 = anim.frames[0]
            hit = pygame.transform.smoothscale(f0, (max(1, int(f0.get_width() * k)), max(1, int(f0.get_height() * k))))
            self._rock_cache[key] = hit
        surf.blit(hit, (x - int(anim.anchor_x * 0.5), y - int(anim.anchor_y * 0.5) + 6))

    def render(self, surf):
        b = self.battle
        surf.blit(self.board, (0, 0))
        cur = b.current if (not self.show_result) else None
        pt = self._player_turn()
        reach, targets = ({}, {})
        if pt:
            reach, targets = self._reach_cells()
        hover_cell = screen_to_cell(*self.mouse)
        hov_stack = b.stack_at(*hover_cell) if b.in_grid(*hover_cell) else None

        # highlight layer
        if pt and not self.spell_mode:
            for (c, r) in reach:
                if (c, r) == (cur.c, cur.r):
                    continue
                x, y = cell_to_screen(c, r)
                surf.blit(self.hl["move"], (x - HLX, y - HLY))
        if pt and self.spell_mode:
            sp = SPELLS[self.spell_mode]
            for s in b.alive_stacks():
                if (sp["target"] == "enemy") == (s.side != cur.side):
                    x, y = cell_to_screen(s.c, s.r)
                    surf.blit(self.hl["attack" if sp["target"] == "enemy" else "ally"], (x - HLX, y - HLY))
        elif pt:
            for uid in targets:
                s = b.get(uid)
                x, y = cell_to_screen(s.c, s.r)
                surf.blit(self.hl["attack"], (x - HLX, y - HLY))
        if cur is not None and cur.alive:
            v = self.vis[cur.uid]
            x, y = cell_to_screen(v["c"], v["r"])
            pulse = 0.5 + 0.5 * math.sin(self.t * 5)
            img = self.hl["active"].copy()
            img.set_alpha(int(150 + 105 * pulse))
            surf.blit(img, (x - HLX, y - HLY))
        if pt and b.in_grid(*hover_cell):
            ok = (hover_cell in reach) or (hov_stack is not None and hov_stack.uid in targets) or self.spell_mode
            if ok:
                x, y = cell_to_screen(*hover_cell)
                surf.blit(self.hl["hover"], (x - HLX, y - HLY))

        # depth-sorted props + units
        items = [(r, 0, ("rock", c, r)) for (c, r) in b.obstacles]
        for s in b.stacks:
            v = self.vis[s.uid]
            if v["dead_t"] is not None and v["dead_t"] > 0.7:
                continue
            items.append((v["r"], 1 if v["dead_t"] is None else 0, ("unit", s)))
        items.sort(key=lambda it: (it[0], it[1]))
        for _, _, it in items:
            if it[0] == "rock":
                self._draw_rock(surf, it[1], it[2])
            else:
                self._draw_unit(surf, it[1])

        self._draw_fx(surf)
        self._draw_floaters(surf)
        self._draw_top_bar(surf)
        self._draw_bottom(surf, hov_stack, targets, pt)
        if self.info_uid is not None:
            s = b.get(self.info_uid)
            if s is not None:
                self._draw_info(surf, s)
        if self.show_result:
            self._draw_result(surf)

    def _draw_fx(self, surf):
        for p in self.projectiles:
            col = (255, 200, 90) if p["kind"] != "sand_squid" else (150, 90, 40)
            pygame.draw.circle(surf, (*col,), (int(p["x"]), int(p["y"])), 7)
            pygame.draw.circle(surf, (255, 245, 210), (int(p["x"]), int(p["y"])), 3)
        a = self.anim
        if a and a["type"] == "cast":
            tx, ty = self._stack_pos(a["tgt"])
            k = a["k"]
            if a["spell"] == "lance":
                top = ty - 330
                w = int(18 * (1.0 - abs(k - 0.5) * 1.4)) + 3
                pygame.draw.line(surf, (255, 240, 170), (tx, top), (tx, ty - 20), max(2, w))
                pygame.draw.line(surf, (255, 255, 255), (tx, top), (tx, ty - 20), max(1, w // 3))
                rad = int(18 + 60 * k)
                ring = pygame.Surface((rad * 2, rad), pygame.SRCALPHA)
                pygame.draw.ellipse(ring, (255, 230, 140, int(220 * (1 - k))), ring.get_rect(), 4)
                surf.blit(ring, (tx - rad, ty - rad // 2))
            elif a["spell"] == "mend":
                # rising motes of warm green-gold light around the healed stack
                for i in range(9):
                    ang = i * 0.7 + k * 3.0
                    px = tx + int(math.cos(ang) * (26 + 8 * (i % 3)))
                    py = ty - 10 - int(k * 70) - (i % 4) * 9
                    pygame.draw.circle(surf, (190, 255, 170), (px, py), 3)
                    pygame.draw.circle(surf, (255, 255, 230), (px, py), 1)
                rad = int(18 + 40 * k)
                ring = pygame.Surface((rad * 2, rad), pygame.SRCALPHA)
                pygame.draw.ellipse(ring, (170, 255, 170, int(220 * (1 - k))), ring.get_rect(), 4)
                surf.blit(ring, (tx - rad, ty - rad // 2 + 6))
            else:
                rad = int(20 + 56 * k)
                ring = pygame.Surface((rad * 2, rad), pygame.SRCALPHA)
                pygame.draw.ellipse(ring, (150, 210, 255, int(230 * (1 - k))), ring.get_rect(), 5)
                surf.blit(ring, (tx - rad, ty - rad // 2 + 6))

    def _draw_floaters(self, surf):
        for f in self.floaters:
            k = f["t"] / f["dur"]
            txt = self.f_float.render(f["text"], True, f["color"])
            sh = self.f_float.render(f["text"], True, (20, 12, 8))
            x = int(f["x"] - txt.get_width() / 2)
            y = int(f["y"] - 40 * k)
            surf.blit(sh, (x + 2, y + 2))
            txt.set_alpha(int(255 * min(1.0, (1 - k) * 2.2)))
            surf.blit(txt, (x, y))

    def _draw_top_bar(self, surf):
        b = self.battle
        bar = pygame.Rect(0, 0, LW, 58)
        pygame.draw.rect(surf, COL_WOOD_DARK, bar)
        pygame.draw.line(surf, COL_GOLD_DIM, (0, 57), (LW, 57), 2)
        pygame.draw.line(surf, COL_GOLD_SHADOW, (0, 59), (LW, 59), 2)
        t = self.f_head.render(f"Round {b.round}", True, COL_GOLD_BRIGHT)
        surf.blit(t, (22, 8))
        t2 = self.f_small.render(f"vs {self.enemy_title}", True, COL_TEXT_MUTED)
        surf.blit(t2, (22, 32))
        # turn order strip
        order = []
        if b.current is not None:
            order.append(b.current)
        order += [s for s in b.queue if s.alive]
        order += [s for s in reversed(b.wait_queue) if s.alive and not b.wait_phase]
        x = 210
        for i, s in enumerate(order[:14]):
            r = pygame.Rect(x, 6, 48, 46)
            pygame.draw.rect(surf, (28, 20, 14), r)
            pygame.draw.rect(surf, COL_GOLD_BRIGHT if i == 0 else SIDE_COL[s.side], r, 3 if i == 0 else 2)
            th = self._thumb(s)
            surf.blit(th, (r.centerx - th.get_width() // 2, r.centery - th.get_height() // 2 - 2))
            cnt = self.f_small.render(str(self.vis[s.uid]["count"]), True, COL_TEXT_LIGHT)
            pygame.draw.rect(surf, (18, 14, 10), (r.right - cnt.get_width() - 5, r.bottom - 15, cnt.get_width() + 4, 14))
            surf.blit(cnt, (r.right - cnt.get_width() - 3, r.bottom - 15))
            x += 54

    def _draw_bottom(self, surf, hov_stack, targets, pt):
        b = self.battle
        panel = pygame.Rect(0, 590, LW, 130)
        draw_ornate_panel(surf, panel)
        # combat log
        log_rect = pygame.Rect(16, 600, 470, 110)
        pygame.draw.rect(surf, (22, 16, 10), log_rect)
        pygame.draw.rect(surf, COL_GOLD_SHADOW, log_rect, 2)
        y = log_rect.y + 6
        for ln in b.log[-6:]:
            col = COL_GOLD_BRIGHT if ln.startswith("—") else COL_TEXT_LIGHT
            surf.blit(self.f_small.render(ln[:76], True, col), (log_rect.x + 8, y))
            y += 17
        # active stack plate
        cur = b.current
        plate = pygame.Rect(496, 600, 250, 110)
        pygame.draw.rect(surf, (36, 26, 18), plate)
        pygame.draw.rect(surf, COL_GOLD_SHADOW, plate, 2)
        s = hov_stack if (hov_stack is not None and hov_stack.alive) else cur
        if s is not None:
            surf.blit(self.f_head.render(s.name, True, COL_GOLD_BRIGHT), (plate.x + 10, plate.y + 6))
            st = s.stats
            lines = [
                f"Count {self.vis[s.uid]['count']}   HP {s.top_hp}/{s.max_hp}",
                f"Attack {s.attack}   Defense {s.defense}",
                f"Damage {st['min_dmg']}-{st['max_dmg']}   Speed {s.speed}",
            ]
            if s.ranged:
                lines.append(f"Shots {s.shots}")
            elif b.hero is not None and s.is_hero:
                lines.append(f"Mana {b.mana}/{b.hero.max_mana}   Luck {b.hero.total_luck:+d}")
            for i, ln in enumerate(lines):
                surf.blit(self.f_body.render(ln, True, COL_TEXT_LIGHT), (plate.x + 10, plate.y + 32 + i * 19))
        # buttons
        mp = self.mouse
        for k, (rect, lbl) in self.buttons.items():
            disabled = False
            active = False
            if k == "auto":
                active = self.auto
            elif k in SPELLS:
                disabled = not b.can_cast(k)
                active = (self.spell_mode == k)
                lbl = f"{SPELLS[k]['name'].split()[0]} [{SPELL_KEYS.index(k) + 1}] {SPELLS[k]['cost']}mp"
            elif k == "wait":
                disabled = b.wait_phase or (cur is not None and cur.waited)
            elif k == "flee" and self.flee_confirm > 0:
                lbl = "Click to confirm!"
            if not pt and k != "auto":
                disabled = True
            if disabled:
                pygame.draw.rect(surf, (30, 24, 18), rect)
                pygame.draw.rect(surf, (70, 56, 36), rect, 2)
                t = self.f_btn.render(lbl, True, (110, 98, 80))
                surf.blit(t, (rect.centerx - t.get_width() // 2, rect.centery - t.get_height() // 2))
            else:
                draw_button(surf, rect, lbl, self.f_btn, hovered=rect.collidepoint(mp), active=active,
                            accent=(k == "flee" and self.flee_confirm > 0))
        # hint line
        hint = ""
        if self.show_result:
            hint = ""
        elif self.auto:
            hint = "Auto-battle running — press [A] to take back command."
        elif self.spell_mode:
            hint = f"{SPELLS[self.spell_mode]['name']}: choose a highlighted target (right-click cancels)."
        elif pt:
            hint = "Click a green cell to move, a red-marked enemy to attack. Right-click a unit for details."
        else:
            hint = "..."
        surf.blit(self.f_small.render(hint, True, COL_TEXT_MUTED), (760, 698))

    def _draw_info(self, surf, s):
        rect = pygame.Rect(880, 90, 360, 250)
        draw_ornate_panel(surf, rect, border_inner=COL_GOLD_BRIGHT)
        parch = rect.inflate(-14, -14)
        pygame.draw.rect(surf, COL_PARCHMENT, parch)
        pygame.draw.rect(surf, COL_GOLD_DIM, parch, 2)
        st = s.stats
        surf.blit(self.f_head.render(s.name, True, COL_INK_DARK), (parch.x + 12, parch.y + 8))
        side = "Your army" if s.side == "P" else "Hostile"
        surf.blit(self.f_small.render(f"{side} — Tier {st['tier']}" if st["tier"] else f"{side} — Hero", True, (108, 66, 22)), (parch.x + 12, parch.y + 32))
        lines = [
            f"Attack {s.attack}    Defense {s.defense}",
            f"Damage {st['min_dmg']}-{st['max_dmg']}    HP {s.max_hp}    Speed {s.speed}",
            f"Stack {self.vis[s.uid]['count']} (top unit {s.top_hp} HP)",
        ]
        if s.ranged:
            lines.append(f"Shots left: {s.shots}")
        y = parch.y + 54
        for ln in lines:
            surf.blit(self.f_body.render(ln, True, COL_INK_DARK), (parch.x + 12, y))
            y += 19
        for ln in wrap_text(st.get("desc", ""), self.f_small, parch.w - 24)[:5]:
            surf.blit(self.f_small.render(ln, True, (60, 40, 20)), (parch.x + 12, y + 4))
            y += 16

    def _draw_result(self, surf):
        scrim = pygame.Surface((LW, LH), pygame.SRCALPHA)
        scrim.fill((8, 6, 4, 170))
        surf.blit(scrim, (0, 0))
        res = self.result
        rect = pygame.Rect(LW // 2 - 280, 150, 560, 300)
        draw_ornate_panel(surf, rect, border_inner=COL_GOLD_BRIGHT)
        parch = rect.inflate(-18, -18)
        pygame.draw.rect(surf, COL_PARCHMENT, parch)
        pygame.draw.rect(surf, COL_GOLD_DIM, parch, 2)
        if res["winner"] == "P":
            title, col = "VICTORY!", (40, 110, 40)
        elif res["fled"]:
            title, col = "RETREAT", (140, 90, 20)
        else:
            title, col = "DEFEAT", (150, 40, 30)
        t = self.f_title.render(title, True, col)
        surf.blit(t, (rect.centerx - t.get_width() // 2, parch.y + 14))
        lines = [f"The battle lasted {res['rounds']} round{'s' if res['rounds'] != 1 else ''}."]
        if res["kills"]:
            k = ", ".join(f"{n} {self.battle.creatures[u]['name']}" for u, n in res["kills"].items() if n)
            if k:
                lines.append(f"Slain: {k}.")
        if res["losses"]:
            lo = ", ".join(f"{n} {self.battle.creatures[u]['name']}" for u, n in res["losses"].items())
            lines.append(f"Your losses: {lo}.")
        else:
            lines.append("Your losses: none.")
        if res["winner"] == "P":
            lines.append(f"Reward: {res['xp']:,} Experience, {res['gold']:,} Gold.")
        if not res["hero_alive"]:
            lines.append("Your champion fell in battle and will need time to recover.")
        y = parch.y + 62
        for ln in lines:
            for w in wrap_text(ln, self.f_body, parch.w - 40):
                surf.blit(self.f_body.render(w, True, COL_INK_DARK), (parch.x + 20, y))
                y += 22
            y += 4
        draw_button(surf, self.continue_rect, "Continue", self.f_btn, hovered=self.continue_rect.collidepoint(self.mouse), accent=True)

    def draw(self, screen):
        """Render to the real window, scaling the 1280x720 logical canvas if needed."""
        if screen.get_size() == (LW, LH):
            self.render(screen)
        else:
            if not hasattr(self, "_canvas"):
                self._canvas = pygame.Surface((LW, LH))
            self.render(self._canvas)
            pygame.transform.smoothscale(self._canvas, screen.get_size(), screen)
