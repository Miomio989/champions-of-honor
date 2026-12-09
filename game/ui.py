"""
Ornate Medieval HoMM3/4-inspired Adventure UI for Champions of Honor.
Designed to remain crisp, uncluttered, and fully readable at both
720p (1280x720 default) and 480p (854x480 PS2-era compatibility mode).
"""
import pygame
from game import skills as skilllib
from game import uikit
from game import mines as mineslib
from game.constants import (
    GAME_TITLE, GAME_VERSION,
    TERRAIN_WATER, TERRAIN_ROAD,
    COL_WOOD_DARK, COL_WOOD_MID, COL_WOOD_LIGHT,
    COL_GOLD_BRIGHT, COL_GOLD_DIM, COL_GOLD_SHADOW,
    COL_PARCHMENT, COL_PARCHMENT_DARK, COL_INK_DARK,
    COL_TEXT_LIGHT, COL_TEXT_MUTED, COL_BLUE_ROYAL,
    COL_GREEN_MP, COL_BLUE_MANA, grid_to_world
)


def draw_ornate_panel(surf, rect, fill=COL_WOOD_DARK, border_outer=COL_GOLD_SHADOW,
                      border_inner=COL_GOLD_DIM, highlight=COL_GOLD_BRIGHT):
    # v0.11: asset-driven frame (gold bezel, ruby bosses, tooled leather) from assets/sprites/ui_kit
    kit = uikit.panel(rect.w, rect.h, fill) if uikit.available() else None
    if kit is not None:
        surf.blit(kit, rect.topleft)
        return
    pygame.draw.rect(surf, fill, rect)
    pygame.draw.rect(surf, border_outer, rect, 3)
    inner = rect.inflate(-4, -4)
    pygame.draw.rect(surf, border_inner, inner, 1)
    # Corner gold rivets
    for cx, cy in [(rect.left + 4, rect.top + 4), (rect.right - 5, rect.top + 4),
                   (rect.left + 4, rect.bottom - 5), (rect.right - 5, rect.bottom - 5)]:
        pygame.draw.circle(surf, highlight, (cx, cy), 2)


def draw_button(surf, rect, label, font, hovered=False, active=False, accent=False, disabled=False):
    kit_ok = uikit.available()
    if kit_ok:
        state = "disabled" if disabled else "accent" if accent else "active" if active else "hover" if hovered else "normal"
        img = uikit.button(rect.w, rect.h, state)
        if img is not None:
            if hovered and state in ("accent", "active"):
                img = img.copy()
                img.fill((34, 34, 30, 0), special_flags=pygame.BLEND_RGB_ADD)
            surf.blit(img, rect.topleft)
            if label:
                col = (150, 142, 130) if disabled else (255, 240, 205)
                txt = font.render(label, True, col)
                sh = font.render(label, True, (24, 10, 6))
                tx = rect.centerx - txt.get_width() // 2
                ty = rect.centery - txt.get_height() // 2 - 1
                surf.blit(sh, (tx + 1, ty + 2))
                surf.blit(txt, (tx, ty))
            return
    if accent:
        bg = (96, 62, 24) if not hovered else (132, 88, 32)
        b_col = COL_GOLD_BRIGHT
    elif active:
        bg = (42, 68, 128) if not hovered else (56, 88, 160)
        b_col = COL_GOLD_BRIGHT
    else:
        bg = COL_WOOD_MID if not hovered else COL_WOOD_LIGHT
        b_col = COL_GOLD_BRIGHT if hovered else COL_GOLD_DIM

    pygame.draw.rect(surf, bg, rect)
    pygame.draw.rect(surf, COL_GOLD_SHADOW, rect, 2)
    pygame.draw.rect(surf, b_col, rect.inflate(-2, -2), 1)
    txt = font.render(label, True, COL_TEXT_LIGHT)
    sh = font.render(label, True, (18, 12, 6))
    tx = rect.centerx - txt.get_width() // 2
    ty = rect.centery - txt.get_height() // 2
    surf.blit(sh, (tx + 1, ty + 1))
    surf.blit(txt, (tx, ty))


def wrap_text(text, font, max_w):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.size(test)[0] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class GameUI:
    def __init__(self, assets, screen_w, screen_h):
        self.assets = assets
        self.buttons = {}
        self.modal = None          # dict describing active modal dialog
        self.modal_buttons = []    # list of (Rect, action_key, label)
        self.inspect_info = None   # right-click inspector tuple (title, subtitle, body)
        self.status_msg = "Click a tile to preview path; click again (or Space) to ride. Right-click to inspect."
        self.status_timer = 0.0
        self.minimap_surf = None
        self.income = {}           # daily income per resource (set by the engine) shown in the resource bar
        self.resize(screen_w, screen_h)

    def resize(self, screen_w, screen_h):
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.compact = (screen_h <= 520)

        self.sidebar_w = 176 if self.compact else 216
        self.resbar_h = 32 if self.compact else 38

        self.viewport_rect = pygame.Rect(0, 0, screen_w - self.sidebar_w, screen_h - self.resbar_h)
        self.sidebar_rect = pygame.Rect(screen_w - self.sidebar_w, 0, self.sidebar_w, screen_h)
        self.resbar_rect = pygame.Rect(0, screen_h - self.resbar_h, screen_w - self.sidebar_w, self.resbar_h)

        # Fonts tailored for 720p AND sharp legibility at 480p
        f_serif = "georgia,timesnewroman,serif"
        f_sans = "dejavusans,verdana,arial,sans-serif"
        self.f_title = pygame.font.SysFont(f_serif, 16 if self.compact else 20, bold=True)
        self.f_head = pygame.font.SysFont(f_serif, 13 if self.compact else 15, bold=True)
        self.f_body = pygame.font.SysFont(f_sans, 11 if self.compact else 13)
        self.f_small = pygame.font.SysFont(f_sans, 10 if self.compact else 11)
        self.f_btn = pygame.font.SysFont(f_serif, 11 if self.compact else 13, bold=True)

        # Sidebar interior rectangles
        pad = 8 if self.compact else 10
        inner_w = self.sidebar_w - pad * 2
        sx = self.sidebar_rect.x + pad
        y = pad

        # 1. Minimap box
        mm_h = 102 if self.compact else 156
        self.minimap_rect = pygame.Rect(sx, y, inner_w, mm_h)
        y += mm_h + (6 if self.compact else 10)

        # 2. Hero Card box
        hero_h = 172 if self.compact else 232
        self.hero_rect = pygame.Rect(sx, y, inner_w, hero_h)
        y += hero_h + (6 if self.compact else 10)

        # 3. Action Buttons Grid
        self.buttons = {}
        btn_h = 22 if self.compact else 30
        gap = 4 if self.compact else 7
        half_w = (inner_w - gap) // 2

        # Big prominent End Turn button (HoMM iconic!)
        et_h = 26 if self.compact else 38
        self.buttons["end_turn"] = (pygame.Rect(sx, y, inner_w, et_h), "End Turn [Enter]")
        y += et_h + gap

        third_w = (inner_w - gap * 2) // 3
        self.buttons["center_hero"] = (pygame.Rect(sx, y, third_w, btn_h), "Hero")
        self.buttons["inventory"] = (pygame.Rect(sx + third_w + gap, y, third_w, btn_h), "Gear")
        self.buttons["toggle_grid"] = (pygame.Rect(sx + (third_w + gap) * 2, y, inner_w - (third_w + gap) * 2, btn_h), "Grid")
        y += btn_h + gap

        self.buttons["toggle_music"] = (pygame.Rect(sx, y, half_w, btn_h), "OST [M]")
        self.buttons["next_track"] = (pygame.Rect(sx + half_w + gap, y, half_w, btn_h), "Track [N]")
        y += btn_h + gap

        self.buttons["quicksave"] = (pygame.Rect(sx, y, half_w, btn_h), "Save [F5]")
        self.buttons["quickload"] = (pygame.Rect(sx + half_w + gap, y, half_w, btn_h), "Load [F9]")
        y += btn_h + gap

        self.buttons["toggle_res"] = (pygame.Rect(sx, y, half_w, btn_h), "480p" if not self.compact else "720p")
        self.buttons["menu"] = (pygame.Rect(sx + half_w + gap, y, half_w, btn_h), "Menu [Esc]")

        # 4. Calendar Plaque pinned cleanly to bottom of sidebar
        cal_h = 44 if self.compact else 56
        self.calendar_rect = pygame.Rect(sx, screen_h - cal_h - pad, inner_w, cal_h)

        self.minimap_surf = None  # force minimap rebuild at new size

    def set_status(self, msg, duration=4.5):
        self.status_msg = msg
        self.status_timer = duration

    def update(self, dt):
        if self.status_timer > 0:
            self.status_timer = max(0.0, self.status_timer - dt)

    def open_info_modal(self, title, body, subtitle=""):
        self.modal = {
            "kind": "info",
            "title": title,
            "subtitle": subtitle,
            "body": body,
            "choices": [("ok", "Continue")],
        }

    def open_choice_modal(self, title, body, subtitle, choices, kind="choice", **extra):
        self.modal = {"kind": kind, "title": title, "subtitle": subtitle, "body": body, "choices": choices}
        self.modal.update(extra)

    def army_thumb(self, ukey):
        """Small cached portrait of a troop type for the army strip."""
        cache = self.__dict__.setdefault("_army_thumbs", {})
        th = cache.get(ukey)
        if th is None:
            from game.combat import load_creatures
            st = load_creatures()[ukey]
            frame = self.assets.creatures[st["sprite"]].frames[0]
            if st.get("tint"):
                frame = frame.copy()
                frame.fill(tuple(st["tint"]), special_flags=pygame.BLEND_RGB_MULT)
            rect = frame.get_bounding_rect()
            sub = frame.subsurface(rect).copy()
            k = min(30.0 / max(1, sub.get_width()), 30.0 / max(1, sub.get_height()))
            th = pygame.transform.smoothscale(sub, (max(1, int(sub.get_width() * k)), max(1, int(sub.get_height() * k))))
            cache[ukey] = th
        return th

    def _draw_army_strip(self, surf, hero, x, y, w):
        slots = hero.MAX_ARMY_SLOTS
        gap = 3
        sw = (w - gap * (slots - 1)) // slots
        sh = 28 if self.compact else 38
        for i in range(slots):
            r = pygame.Rect(x + i * (sw + gap), y, sw, sh)
            pygame.draw.rect(surf, (24, 18, 12), r)
            pygame.draw.rect(surf, COL_GOLD_SHADOW, r, 1)
            if i < len(hero.army) and hero.army[i][1] > 0:
                th = self.army_thumb(hero.army[i][0])
                surf.blit(th, (r.centerx - th.get_width() // 2, r.y + 1 + (sh - 12 - th.get_height()) // 2))
                cnt = self.f_small.render(str(hero.army[i][1]), True, COL_TEXT_LIGHT)
                surf.blit(cnt, (r.centerx - cnt.get_width() // 2, r.bottom - cnt.get_height() - 1))

    def open_chest_modal(self, gold_amt, xp_amt, obj_id):
        self.modal = {
            "kind": "chest",
            "title": "Treasure Chest Discovered!",
            "subtitle": "Choose Your Reward",
            "body": (
                f"You open the iron-bound oak chest and uncover {gold_amt:,} gleaming Gold sovereigns. "
                f"Claim the gold for your treasury, or distribute it to local villagers for {xp_amt:,} Experience?"
            ),
            "obj_id": obj_id,
            "gold": gold_amt,
            "xp": xp_amt,
            "choices": [
                ("chest_gold", f"+{gold_amt:,} Gold"),
                ("chest_xp", f"+{xp_amt:,} Experience"),
            ],
        }

    def open_pause_modal(self, track_title, is_compact):
        self.modal = {
            "kind": "pause",
            "title": f"{GAME_TITLE} ({GAME_VERSION})",
            "subtitle": f"Now Playing (MIDI): {track_title}",
            "body": (
                "Controls: Left-Click tile to plot path, Left-Click again (or Space) to ride. "
                "Right-Click any object or terrain to inspect. Arrow keys / WASD / Middle-Drag to scroll camera. "
                "Click a monster stack to ride up and fight it (battle: click cells to move/attack, W wait, D defend, 1/2/3 spells, A auto, R retreat). "
                "Ride into the Fortress of Valenhold to build, recruit and trade (B = build in town, Esc = leave). "
                "I = Inventory (artifacts and equipment), K = Hero Sheet (Disciplines), H = Centre on Hero, O = Kingdom Overview (income and mines), G = Grid, Tab = Walkability Map, Enter = End Turn, M = Mute OST, F2 = Cycle Map (random / Valenhold / Sunscorch), F3 = New Random Map, F5/F9 = Save/Load, F11 = 720p/480p."
            ),
            "choices": [
                ("ok", "Resume Adventure"),
                ("toggle_res", "Switch to 720p" if is_compact else "Switch to 480p"),
                ("new_random", "New Random Map [F3]"),
                ("new_game", "Restart Map"),
                ("quit", "Quit Game"),
            ],
        }

    def close_modal(self):
        self.modal = None
        self.modal_buttons = []

    def _rebuild_minimap_base(self, game_map):
        mw, mh = self.minimap_rect.w - 6, self.minimap_rect.h - 6
        surf = pygame.Surface((mw, mh))
        surf.fill((36, 86, 134))
        # Project diamond map cleanly inside minimap rect
        cx = mw * 0.5
        cy = 8.0
        scale_x = (mw - 12.0) / float(game_map.width + game_map.height)
        scale_y = (mh - 16.0) / float(game_map.width + game_map.height)
        for gy in range(game_map.height):
            for gx in range(game_map.width):
                px = int(cx + (gx - gy) * scale_x)
                py = int(cy + (gx + gy) * scale_y)
                t = game_map.terrain[gy][gx]
                if t == TERRAIN_WATER:
                    col = (44, 102, 152)
                elif t == TERRAIN_ROAD:
                    col = (146, 142, 154)
                elif t == 3:
                    col = (214, 178, 112)
                else:
                    col = (74, 132, 48)
                if (gx, gy) in game_map.blocked_map:
                    obj = game_map.blocked_map[(gx, gy)]
                    if obj.obj_type == "castle":
                        col = (182, 166, 138)
                    elif obj.obj_type == "mountain":
                        col = (94, 102, 96)
                    elif obj.obj_type in ("pine", "oak"):
                        col = (42, 88, 36)
                    else:
                        col = (158, 128, 86)
                pygame.draw.rect(surf, col, (px - 1, py - 1, 3, 2))
        self.minimap_surf = surf
        self._mm_params = (cx, cy, scale_x, scale_y)

    def minimap_pos_to_world(self, pos, game_map):
        if not self.minimap_rect.collidepoint(pos) or self.minimap_surf is None:
            return None
        cx, cy, sx, sy = self._mm_params
        lx = pos[0] - (self.minimap_rect.x + 3)
        ly = pos[1] - (self.minimap_rect.y + 3)
        u = (lx - cx) / max(0.001, sx)
        v = (ly - cy) / max(0.001, sy)
        gx = (u + v) * 0.5
        gy = (v - u) * 0.5
        gx = max(1.0, min(game_map.width - 2.0, gx))
        gy = max(1.0, min(game_map.height - 2.0, gy))
        return grid_to_world(gx, gy)

    def draw(self, surf, game_map, hero, resources, calendar, cam_x, cam_y,
             mouse_pos, elapsed, show_grid, audio):
        # 1. Right Sidebar Frame
        draw_ornate_panel(surf, self.sidebar_rect, fill=COL_WOOD_DARK)

        # 2. Live Interactive Minimap
        draw_ornate_panel(surf, self.minimap_rect, fill=(24, 52, 84))
        if self.minimap_surf is None:
            self._rebuild_minimap_base(game_map)
        mm_x = self.minimap_rect.x + 3
        mm_y = self.minimap_rect.y + 3
        surf.blit(self.minimap_surf, (mm_x, mm_y))

        cx, cy, sx, sy = self._mm_params
        # Draw uncollected interactive yellow dots on minimap
        for obj in game_map.objects:
            if not obj.collected and obj.trigger_tiles:
                tx, ty = obj.trigger_tiles[0]
                px = mm_x + int(cx + (tx - ty) * sx)
                py = mm_y + int(cy + (tx + ty) * sy)
                col = (95, 168, 255) if obj.claimed else (248, 218, 62)
                if mineslib.is_mine(obj.obj_type):      # mines are drawn as larger diamonds-in-a-box markers
                    pygame.draw.rect(surf, (20, 14, 8), (px - 3, py - 3, 7, 7))
                    pygame.draw.rect(surf, col if obj.claimed else (255, 150, 52), (px - 2, py - 2, 5, 5))
                else:
                    pygame.draw.rect(surf, col, (px - 1, py - 1, 3, 3))
            elif not obj.collected and obj.obj_type.startswith("creature_") and obj.blocked_tiles:
                tx, ty = obj.blocked_tiles[0]
                px = mm_x + int(cx + (tx - ty) * sx)
                py = mm_y + int(cy + (tx + ty) * sy)
                pygame.draw.rect(surf, (226, 62, 52), (px - 1, py - 1, 3, 3))

        # Draw blinking Hero Royal Blue dot on minimap
        hpx = mm_x + int(cx + (hero.vis_gx - hero.vis_gy) * sx)
        hpy = mm_y + int(cy + (hero.vis_gx + hero.vis_gy) * sy)
        blink = (int(elapsed * 3.0) % 2) == 0
        pygame.draw.circle(surf, (255, 255, 255) if blink else COL_BLUE_ROYAL, (hpx, hpy), 3)
        pygame.draw.circle(surf, (16, 36, 98), (hpx, hpy), 4, 1)

        # Draw white camera viewport rectangle on minimap
        from game.constants import world_to_grid
        cgx, cgy = world_to_grid(cam_x, cam_y)
        vcx = mm_x + int(cx + (cgx - cgy) * sx)
        vcy = mm_y + int(cy + (cgx + cgy) * sy)
        vw = max(14, int((self.viewport_rect.w / 64.0) * sx * 1.45))
        vh = max(10, int((self.viewport_rect.h / 32.0) * sy * 1.45))
        vrect = pygame.Rect(vcx - vw // 2, vcy - vh // 2, vw, vh).clip(self.minimap_rect.inflate(-6, -6))
        pygame.draw.rect(surf, (250, 245, 228), vrect, 1)

        # 3. Hero Portrait & Stats Card
        draw_ornate_panel(surf, self.hero_rect, fill=COL_WOOD_MID)
        hx = self.hero_rect.x + 8
        hy = self.hero_rect.y + 8
        psize = 48 if self.compact else 64
        p_rect = pygame.Rect(hx, hy, psize, psize)
        if self.assets.hero_portrait is not None:
            scaled = pygame.transform.smoothscale(self.assets.hero_portrait, (psize, psize))
            surf.blit(scaled, p_rect.topleft)
        pygame.draw.rect(surf, COL_GOLD_BRIGHT, p_rect, 2)

        nx = hx + psize + 8
        surf.blit(self.f_head.render(hero.name, True, COL_GOLD_BRIGHT), (nx, hy))
        surf.blit(self.f_small.render(f"Lv.{hero.level} Paladin", True, COL_TEXT_LIGHT), (nx, hy + (16 if self.compact else 20)))
        surf.blit(self.f_small.render(f"XP: {hero.xp}/{hero.xp_next}", True, COL_TEXT_MUTED), (nx, hy + (29 if self.compact else 36)))
        if not self.compact:
            surf.blit(self.f_small.render(f"Morale +{hero.morale}  Luck +{hero.total_luck}", True, (186, 224, 152)), (nx, hy + 51))

        # Movement Points Bar
        by = hy + psize + (6 if self.compact else 6)
        bw = self.hero_rect.w - 16
        bh = 11 if self.compact else 14
        mp_ratio = max(0.0, min(1.0, hero.mp / float(hero.max_mp)))
        pygame.draw.rect(surf, (22, 18, 12), (hx, by, bw, bh))
        pygame.draw.rect(surf, COL_GREEN_MP, (hx + 1, by + 1, int((bw - 2) * mp_ratio), bh - 2))
        pygame.draw.rect(surf, COL_GOLD_DIM, (hx, by, bw, bh), 1)
        mp_txt = self.f_small.render(f"Move: {hero.mp}/{hero.max_mp}", True, (255, 255, 245))
        surf.blit(mp_txt, (hx + bw // 2 - mp_txt.get_width() // 2, by - 1))

        # Mana Bar
        by += bh + (4 if self.compact else 6)
        mn_ratio = max(0.0, min(1.0, hero.mana / float(max(1, hero.max_mana))))
        pygame.draw.rect(surf, (16, 18, 28), (hx, by, bw, bh))
        pygame.draw.rect(surf, COL_BLUE_MANA, (hx + 1, by + 1, int((bw - 2) * mn_ratio), bh - 2))
        pygame.draw.rect(surf, COL_GOLD_DIM, (hx, by, bw, bh), 1)
        mn_txt = self.f_small.render(f"Mana: {hero.mana}/{hero.max_mana}", True, (245, 248, 255))
        surf.blit(mn_txt, (hx + bw // 2 - mn_txt.get_width() // 2, by - 1))

        # 4 Primary Stats Grid (ATK / DEF / PWR / KNW)
        sy_st = by + bh + (6 if self.compact else 6)
        stats = [("ATK", hero.total_attack), ("DEF", hero.total_defense), ("PWR", hero.total_spell_power), ("KNW", hero.total_knowledge)]
        col_w = bw // 4
        for idx, (lbl, val) in enumerate(stats):
            sx_c = hx + idx * col_w
            t_lbl = self.f_small.render(lbl, True, COL_TEXT_MUTED)
            t_val = self.f_head.render(str(val), True, COL_GOLD_BRIGHT)
            surf.blit(t_lbl, (sx_c + col_w // 2 - t_lbl.get_width() // 2, sy_st))
            surf.blit(t_val, (sx_c + col_w // 2 - t_val.get_width() // 2, sy_st + (13 if self.compact else 15)))

        # Artifact Strip
        ay = sy_st + (30 if self.compact else 38)
        n_worn, n_pack = len(hero.equipment), len(hero.backpack)
        if n_worn + n_pack:
            art_str = f"Artifacts: {n_worn} worn" + (f", {n_pack} in pack" if n_pack else "") + " [I]"
        else:
            art_str = "Artifacts: None [I]"
        surf.blit(self.f_small.render(art_str, True, (238, 206, 118) if (n_worn + n_pack) else COL_TEXT_MUTED), (hx, ay))

        # v0.06 Disciplines line (only when it fits above the army strip)
        sk_y = ay + (12 if self.compact else 15)
        army_top = self.hero_rect.bottom - (28 if self.compact else 38) - 8
        if sk_y + 12 <= army_top:
            if hero.pending_picks > 0:
                sk_txt, sk_col = "Level-up: choose a Discipline!", (255, 226, 120)
            else:
                sk_txt = skilllib.short_line(hero.skills, 26 if self.compact else 40) or "Disciplines: None [K]"
                sk_col = (170, 214, 255) if hero.skills else COL_TEXT_MUTED
            surf.blit(self.f_small.render(sk_txt, True, sk_col), (hx, sk_y))

        # Army strip (up to 5 troop stacks that fight beside the hero)
        army_h = 28 if self.compact else 38
        self._draw_army_strip(surf, hero, hx, self.hero_rect.bottom - army_h - 8, bw)

        # 4. Control Buttons
        for key, (rect, label) in self.buttons.items():
            hov = (self.modal is None) and rect.collidepoint(mouse_pos)
            act = (key == "toggle_grid" and show_grid) or (key == "toggle_music" and not audio.muted)
            disp = label
            if key == "toggle_music":
                disp = "OST: On" if not audio.muted else "OST: Off"
            draw_button(surf, rect, disp, self.f_btn, hovered=hov, active=act, accent=(key == "end_turn"))

        # 5. Calendar Plaque
        draw_ornate_panel(surf, self.calendar_rect, fill=COL_WOOD_MID)
        cal_line1 = f"Month {calendar['month']}, Week {calendar['week']}, Day {calendar['day']}"
        t1 = self.f_head.render(cal_line1, True, COL_GOLD_BRIGHT)
        surf.blit(t1, (self.calendar_rect.centerx - t1.get_width() // 2, self.calendar_rect.y + (6 if self.compact else 9)))
        t2_str = f"OST: {audio.current_track_title}" if not audio.muted else "Audio Muted [M]"
        t2 = self.f_small.render(t2_str, True, COL_TEXT_MUTED)
        surf.blit(t2, (self.calendar_rect.centerx - t2.get_width() // 2, self.calendar_rect.y + (24 if self.compact else 31)))

        # 6. Bottom Resource Bar
        draw_ornate_panel(surf, self.resbar_rect, fill=COL_WOOD_DARK)
        res_order = [
            ("gold", "Gold"),
            ("wood", "Wood"),
            ("sulfur", "Sulfur"),
            ("gems", "Gems"),
            ("crystal", "Crystal"),
        ]
        rx = self.resbar_rect.x + 12
        ry = self.resbar_rect.centery
        step_x = 86 if self.compact else 112
        for rkey, _ in res_order:
            ico = self.assets.ui.get(f"icon_{rkey}")
            if ico is not None:
                isize = 20 if self.compact else 24
                sc = pygame.transform.smoothscale(ico, (isize, isize))
                surf.blit(sc, (rx, ry - isize // 2))
                tx_x = rx + isize + 5
            else:
                tx_x = rx
            val_txt = self.f_head.render(f"{resources[rkey]:,}", True, COL_TEXT_LIGHT)
            surf.blit(val_txt, (tx_x, ry - val_txt.get_height() // 2))
            inc = self.income.get(rkey, 0)
            if inc:
                it = self.f_small.render(f"+{inc:,}", True, (150, 226, 140))
                ix = tx_x + val_txt.get_width() + 4
                if ix + it.get_width() < rx + step_x - 2:
                    surf.blit(it, (ix, ry - it.get_height() // 2 + 1))
            rx += step_x

        # Status Hint on right side of bottom resource bar
        avail_w = self.resbar_rect.right - rx - 10
        if avail_w > 110 and self.status_msg:
            msg = self.status_msg
            while self.f_small.size(msg)[0] > avail_w and len(msg) > 12:
                msg = msg[:-4] + "..."
            st_surf = self.f_small.render(msg, True, COL_GOLD_BRIGHT if self.status_timer > 0 else COL_TEXT_MUTED)
            surf.blit(st_surf, (self.resbar_rect.right - st_surf.get_width() - 10, ry - st_surf.get_height() // 2))

        # 7. Right-Click Inspection Popup Card
        if self.inspect_info is not None and self.modal is None:
            self._draw_inspect_popup(surf, mouse_pos)

        # 8. Modal Dialog (Treasure Choice / Landmark Visit / Pause Menu)
        if self.modal is not None:
            self._draw_modal(surf, mouse_pos)

    def _draw_inspect_popup(self, surf, mouse_pos):
        title, subtitle, body = self.inspect_info
        pw = 250 if self.compact else 300
        lines = wrap_text(body, self.f_body, pw - 24)
        ph = 52 + len(lines) * (15 if self.compact else 18) + 12
        px = min(self.viewport_rect.right - pw - 8, max(8, mouse_pos[0] + 16))
        py = min(self.viewport_rect.bottom - ph - 8, max(8, mouse_pos[1] - ph // 2))
        rect = pygame.Rect(px, py, pw, ph)
        draw_ornate_panel(surf, rect, fill=(32, 24, 18), border_inner=COL_GOLD_BRIGHT)
        surf.blit(self.f_head.render(title, True, COL_GOLD_BRIGHT), (rect.x + 12, rect.y + 10))
        surf.blit(self.f_small.render(subtitle, True, (164, 212, 138)), (rect.x + 12, rect.y + 28))
        y = rect.y + 46
        for ln in lines:
            surf.blit(self.f_body.render(ln, True, COL_TEXT_LIGHT), (rect.x + 12, y))
            y += 15 if self.compact else 18

    def _draw_modal(self, surf, mouse_pos):
        # Soft dark scrim over game viewport
        scrim = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
        scrim.fill((10, 8, 6, 155))
        surf.blit(scrim, (0, 0))

        mw = 420 if self.compact else 520
        lines = wrap_text(self.modal["body"], self.f_body, mw - 44)
        line_h = 16 if self.compact else 20
        choices = self.modal["choices"]
        mcols = self.modal.get("cols", 2 if len(choices) >= 2 else 1)
        btn_rows = max(1, -(-len(choices) // mcols))
        btn_h = 30 if self.compact else 36
        mh = 84 + len(lines) * line_h + btn_rows * (btn_h + 10) + 22
        rect = pygame.Rect(
            (self.screen_w - mw) // 2,
            (self.screen_h - mh) // 2,
            mw, mh,
        )

        # Classic Parchment-and-Gold HoMM Dialog Frame!
        draw_ornate_panel(surf, rect, fill=COL_WOOD_DARK, border_inner=COL_GOLD_BRIGHT)
        parch = rect.inflate(-16, -16)
        pygame.draw.rect(surf, COL_PARCHMENT, parch)
        pygame.draw.rect(surf, COL_GOLD_DIM, parch, 2)

        t_title = self.f_title.render(self.modal["title"], True, COL_INK_DARK)
        surf.blit(t_title, (rect.centerx - t_title.get_width() // 2, parch.y + 12))
        y = parch.y + (36 if self.compact else 42)

        if self.modal.get("subtitle"):
            t_sub = self.f_small.render(self.modal["subtitle"], True, (108, 66, 22))
            surf.blit(t_sub, (rect.centerx - t_sub.get_width() // 2, y))
            y += 18

        pygame.draw.line(surf, COL_GOLD_DIM, (parch.x + 18, y), (parch.right - 18, y), 1)
        y += 10

        for ln in lines:
            tl = self.f_body.render(ln, True, COL_INK_DARK)
            surf.blit(tl, (parch.x + 18, y))
            y += line_h

        # Lay out Choice Buttons
        self.modal_buttons = []
        y += 10
        cols = mcols
        gap = 12
        bw = (parch.w - 36 - (cols - 1) * gap) // cols
        for idx, (act_key, lbl) in enumerate(choices):
            row = idx // cols
            col = idx % cols
            bx = parch.x + 18 + col * (bw + gap)
            by = y + row * (btn_h + 8)
            brect = pygame.Rect(bx, by, bw, btn_h)
            self.modal_buttons.append((brect, act_key, lbl))
            draw_button(surf, brect, lbl, self.f_btn, hovered=brect.collidepoint(mouse_pos), accent=(idx == 0))
