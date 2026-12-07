"""
Isometric World Renderer for Champions of Honor.
Renders viewport-culled seamless terrain, animated water & organic coastlines,
cobblestone roads, optional technical grid & walkability overlays, depth-sorted
3D pre-rendered structures/pickups/nature/Hero, HoMM movement path arrows,
and floating resource pickup popups.
"""
import math
import pygame
from game.constants import TERRAIN_SAND
from game.constants import (
    TILE_W, TILE_H, HALF_W, HALF_H,
    TERRAIN_WATER, TERRAIN_GRASS, TERRAIN_ROAD,
    DELTA_TO_DIR, COL_BG_WATER, COL_GOLD_BRIGHT, grid_to_world
)


class FloatingText:
    def __init__(self, text, wx, wy, color=(255, 238, 125), duration=1.5):
        self.text = text
        self.wx = wx
        self.wy = wy
        self.color = color
        self.age = 0.0
        self.duration = duration

    @property
    def alive(self):
        return self.age < self.duration


class WorldRenderer:
    def __init__(self, assets):
        self.assets = assets
        self.floaters = []
        self._font_float = None

    def _get_float_font(self):
        if self._font_float is None:
            self._font_float = pygame.font.SysFont("georgia,serif", 16, bold=True)
        return self._font_float

    def add_floater(self, text, gx, gy, color=(255, 238, 125)):
        wx, wy = grid_to_world(gx, gy)
        self.floaters.append(FloatingText(text, wx, wy - 44, color=color))

    def update(self, dt):
        for fl in self.floaters:
            fl.age += dt
            fl.wy -= 24.0 * dt
        self.floaters = [fl for fl in self.floaters if fl.alive]

    def render_world(self, surface, viewport_rect, game_map, hero, cam_x, cam_y,
                     elapsed, hover_tile=None, preview_path=None, preview_costs=None,
                     show_grid=False, show_walkability=False):
        """Render the complete isometric map inside viewport_rect."""
        prev_clip = surface.get_clip()
        surface.set_clip(viewport_rect)
        # Tile seamless world-locked shimmering ocean across the entire viewport!
        wbg = self.assets.terrain.get("water_bg")
        if getattr(game_map, "theme", "") == "desert":
            wbg = self.assets.terrain.get("sand_bg")
        if wbg:
            wf_bg = wbg[int(elapsed * 6.5) % len(wbg)]
            bw, bh = wf_bg.get_width(), wf_bg.get_height()
            start_x = viewport_rect.x - ((int(cam_x) - viewport_rect.w // 2) % bw) - bw
            start_y = viewport_rect.y - ((int(cam_y) - viewport_rect.h // 2) % bh) - bh
            for ty in range(start_y, viewport_rect.bottom + bh, bh):
                for tx in range(start_x, viewport_rect.right + bw, bw):
                    surface.blit(wf_bg, (tx, ty))
        else:
            surface.fill(COL_BG_WATER, viewport_rect)

        ox = viewport_rect.x + viewport_rect.w // 2 - int(cam_x)
        oy = viewport_rect.y + viewport_rect.h // 2 - int(cam_y)

        grass_tiles = self.assets.terrain["grass"]
        water_tiles = self.assets.terrain["water"]
        road_ov = self.assets.terrain["road"]
        shores = self.assets.terrain["shore"]
        water_frame = int(elapsed * 6.5) % max(1, len(water_tiles))

        # ------------------------------------------------------------
        # 1. TERRAIN LAYER (Water + Organic Shorelines + Grass + Roads)
        # ------------------------------------------------------------
        min_x = viewport_rect.x - TILE_W
        max_x = viewport_rect.right + TILE_W
        min_y = viewport_rect.y - TILE_H
        max_y = viewport_rect.bottom + TILE_H

        gx0, gx1, gy0, gy1 = self._visible_range(viewport_rect, game_map, ox, oy)
        sand_roads = getattr(game_map, "sand_roads", ())
        for gy in range(gy0, gy1):
            for gx in range(gx0, gx1):
                wx, wy = grid_to_world(gx, gy)
                sx = ox + wx - HALF_W
                sy = oy + wy - HALF_H
                if sx < min_x or sx > max_x or sy < min_y or sy > max_y:
                    continue

                t = game_map.terrain[gy][gx]
                if t == TERRAIN_WATER:
                    surface.blit(water_tiles[(water_frame + ((gx + gy) & 1)) % len(water_tiles)], (sx, sy))
                    # Paint smooth grassy coastal fringe on any edge touching land!
                    if not game_map.is_water(gx - 1, gy):
                        surface.blit(shores["nw"], (sx, sy))
                    if not game_map.is_water(gx + 1, gy):
                        surface.blit(shores["se"], (sx, sy))
                    if not game_map.is_water(gx, gy - 1):
                        surface.blit(shores["ne"], (sx, sy))
                    if not game_map.is_water(gx, gy + 1):
                        surface.blit(shores["sw"], (sx, sy))
                else:
                    on_sand = t == TERRAIN_SAND or (t == TERRAIN_ROAD and (gx, gy) in sand_roads)
                    if on_sand:
                        surface.blit(self.assets.terrain["sand"][game_map.grass_variant[gy][gx] % len(self.assets.terrain["sand"])], (sx, sy))
                    else:
                        surface.blit(grass_tiles[game_map.grass_variant[gy][gx]], (sx, sy))
                    if t == TERRAIN_ROAD:
                        surface.blit(road_ov, (sx, sy))
                        # Fill diagonal gaps between consecutive road tiles smoothly!
                        if game_map.get_terrain(gx + 1, gy) == TERRAIN_ROAD:
                            surface.blit(road_ov, (sx + HALF_W // 2, sy + HALF_H // 2))
                        if game_map.get_terrain(gx, gy + 1) == TERRAIN_ROAD:
                            surface.blit(road_ov, (sx - HALF_W // 2, sy + HALF_H // 2))

        # ------------------------------------------------------------
        # 2. OPTIONAL GRID & WALKABILITY TECHNICAL OVERLAYS (G / W keys)
        # ------------------------------------------------------------
        if show_walkability:
            self._draw_walkability(surface, viewport_rect, game_map, ox, oy)
        if show_grid:
            self._draw_grid(surface, viewport_rect, game_map, ox, oy)

        # ------------------------------------------------------------
        # 3. HOVER TILE & INTERACTIVE HIGHLIGHT
        # ------------------------------------------------------------
        if hover_tile is not None and game_map.in_bounds(hover_tile[0], hover_tile[1]):
            hgx, hgy = hover_tile
            wx, wy = grid_to_world(hgx, hgy)
            cx, cy = ox + wx, oy + wy
            pts = [(cx, cy - HALF_H), (cx + HALF_W, cy), (cx, cy + HALF_H), (cx - HALF_W, cy)]
            if (hgx, hgy) in game_map.trigger_map:
                col = (255, 224, 72)
                w = 2
            elif game_map.is_walkable(hgx, hgy):
                col = (195, 248, 162)
                w = 1
            else:
                col = (210, 74, 62)
                w = 1
            pygame.draw.polygon(surface, col, pts, w)

        # ------------------------------------------------------------
        # 4. HOMM MOVEMENT PATH ARROWS (Drawn beneath objects & hero)
        # ------------------------------------------------------------
        if preview_path and preview_costs:
            self._draw_path_arrows(surface, ox, oy, (hero.gx, hero.gy), preview_path, preview_costs, hero.mp)

        # ------------------------------------------------------------
        # 5. DEPTH-SORTED 3D OBJECTS & ANIMATED HERO
        # ------------------------------------------------------------
        render_queue = []
        for obj in game_map.objects:
            if obj.collected:
                continue
            render_queue.append((obj.depth_key, 0, obj))
        # Hero depth key based on interpolated position
        render_queue.append((hero.vis_gx + hero.vis_gy + 0.12, 1, hero))
        render_queue.sort(key=lambda item: (item[0], item[1]))

        hmeta = self.assets.hero_meta
        h_ax, h_ay = hmeta["anchor_x"], hmeta["anchor_y"]

        for _, kind, ent in render_queue:
            if kind == 0:
                sp = self.assets.get_sprite(ent.sprite_cat, ent.sprite_key)
                fr = sp.get_frame(elapsed, ent.phase_offset)
                wx, wy = grid_to_world(ent.anchor_gx, ent.anchor_gy)
                dx = ox + int(wx) - sp.anchor_x
                dy = oy + int(wy) - sp.anchor_y
                if dx + fr.get_width() < viewport_rect.x or dx > viewport_rect.right:
                    continue
                if dy + fr.get_height() < viewport_rect.y or dy > viewport_rect.bottom:
                    continue
                surface.blit(fr, (dx, dy))
                if ent.obj_type.startswith("creature_") and ent.payload.get("count"):
                    self._draw_stack_badge(surface, ox + int(wx), oy + int(wy), ent.payload["count"])
                # Flagged mines fly our Royal Blue banner proudly (offset per sprite via the meta file)
                if ent.claimed and "flag_blue" in self.assets.ui:
                    flag = self.assets.ui["flag_blue"]
                    surface.blit(flag, (ox + int(wx) + sp.flag_x, oy + int(wy) - sp.flag_y))
            else:
                # Render Hero animated 8-dir sprite
                anim_key = "move" if (hero.moving or hero.move_queue) else "idle"
                fps = hmeta["animations"][anim_key]["fps"]
                frames = self.assets.hero_anims[anim_key][hero.direction]
                fr = frames[int(hero.anim_time * fps) % len(frames)]
                wx, wy = grid_to_world(hero.vis_gx, hero.vis_gy)
                dx = ox + int(wx) - h_ax
                dy = oy + int(wy) - h_ay
                surface.blit(fr, (dx, dy))

        # ------------------------------------------------------------
        # 5b. SUBTLE CINEMATIC SUNLIT MEADOW POLLEN / FIREFLY MOTES
        # ------------------------------------------------------------
        mote_gx = math.floor(((cam_x / HALF_W) + (cam_y / HALF_H)) * 0.5 / 12.0) * 12.0 - 6.0
        mote_gy = math.floor(((cam_y / HALF_H) - (cam_x / HALF_W)) * 0.5 / 12.0) * 12.0 - 6.0
        for mi in range(0 if getattr(game_map, "theme", "") == "desert" else 26):
            phase_m = elapsed * (0.35 + (mi % 5) * 0.08) + mi * 1.9
            mgx = mote_gx + (mi * 3.7) % 14.0 + math.sin(phase_m) * 0.45
            mgy = mote_gy + (mi * 5.3) % 14.0 + math.cos(phase_m * 0.85) * 0.45
            mwx, mwy = grid_to_world(mgx, mgy)
            msx = ox + int(mwx)
            msy = oy + int(mwy) - 24 - int(12.0 * math.sin(phase_m * 1.4))
            if viewport_rect.collidepoint(msx, msy):
                glow = 0.5 + 0.5 * math.sin(elapsed * 2.6 + mi * 2.1)
                if glow > 0.35:
                    col_m = (255, 244, 172) if mi % 3 != 0 else (188, 255, 198)
                    rad_m = 2 if glow > 0.78 else 1
                    pygame.draw.circle(surface, col_m, (msx, msy), rad_m)

        # ------------------------------------------------------------
        # 6. FLOATING PICKUP POPUPS
        # ------------------------------------------------------------
        if self.floaters:
            fnt = self._get_float_font()
            for fl in self.floaters:
                alpha = int(255 * max(0.0, 1.0 - (fl.age / fl.duration) ** 2))
                sh = fnt.render(fl.text, True, (16, 12, 8))
                tx = fnt.render(fl.text, True, fl.color)
                sh.set_alpha(alpha)
                tx.set_alpha(alpha)
                sx = ox + int(fl.wx) - tx.get_width() // 2
                sy = oy + int(fl.wy)
                surface.blit(sh, (sx + 1, sy + 1))
                surface.blit(tx, (sx, sy))

        surface.set_clip(prev_clip)

    @staticmethod
    def _visible_range(viewport_rect, game_map, ox, oy):
        """Grid bounds (gx0, gx1, gy0, gy1) of the tiles that can touch the viewport (inverse iso projection)."""
        gxs, gys = [], []
        for px, py in ((viewport_rect.x, viewport_rect.y), (viewport_rect.right, viewport_rect.y),
                       (viewport_rect.x, viewport_rect.bottom), (viewport_rect.right, viewport_rect.bottom)):
            u, v = (px - ox) / float(HALF_W), (py - oy) / float(HALF_H)
            gxs.append((u + v) * 0.5)
            gys.append((v - u) * 0.5)
        return (max(0, int(min(gxs)) - 3), min(game_map.width, int(max(gxs)) + 4),
                max(0, int(min(gys)) - 3), min(game_map.height, int(max(gys)) + 4))

    def _draw_stack_badge(self, surface, x, y, count):
        """HoMM-style red-rimmed stack size plate under a neutral creature on the adventure map."""
        if not hasattr(self, "_badge_font"):
            self._badge_font = pygame.font.SysFont("dejavusans,verdana,arial,sans-serif", 12, bold=True)
        txt = self._badge_font.render(str(count), True, (244, 234, 206))
        rect = pygame.Rect(0, 0, max(24, txt.get_width() + 10), 17)
        rect.center = (x + 20, y + 12)
        pygame.draw.rect(surface, (22, 14, 10), rect, border_radius=4)
        pygame.draw.rect(surface, (212, 62, 52), rect, 2, border_radius=4)
        surface.blit(txt, (rect.centerx - txt.get_width() // 2, rect.centery - txt.get_height() // 2))

    def _draw_grid(self, surface, viewport_rect, game_map, ox, oy):
        col = (18, 22, 14)
        for gy in range(game_map.height):
            for gx in range(game_map.width):
                wx, wy = grid_to_world(gx, gy)
                cx, cy = ox + wx, oy + wy
                if cx < viewport_rect.x - TILE_W or cx > viewport_rect.right + TILE_W:
                    continue
                if cy < viewport_rect.y - TILE_H or cy > viewport_rect.bottom + TILE_H:
                    continue
                pts = [(cx, cy - HALF_H), (cx + HALF_W, cy), (cx, cy + HALF_H), (cx - HALF_W, cy)]
                pygame.draw.polygon(surface, col, pts, 1)

    def _draw_walkability(self, surface, viewport_rect, game_map, ox, oy):
        ov = pygame.Surface((TILE_W, TILE_H), pygame.SRCALPHA)
        poly = [(HALF_W, 0), (TILE_W, HALF_H), (HALF_W, TILE_H), (0, HALF_H)]
        for gy in range(game_map.height):
            for gx in range(game_map.width):
                wx, wy = grid_to_world(gx, gy)
                sx, sy = ox + wx - HALF_W, oy + wy - HALF_H
                if sx < viewport_rect.x - TILE_W or sx > viewport_rect.right + TILE_W:
                    continue
                if sy < viewport_rect.y - TILE_H or sy > viewport_rect.bottom + TILE_H:
                    continue
                if game_map.is_water(gx, gy):
                    col = (24, 62, 220, 125)
                elif (gx, gy) in game_map.trigger_map:
                    col = (245, 228, 38, 140)
                elif (gx, gy) in game_map.blocked_map:
                    col = (212, 36, 30, 130)
                else:
                    continue
                ov.fill((0, 0, 0, 0))
                pygame.draw.polygon(ov, col, poly)
                surface.blit(ov, (sx, sy))

    def _draw_path_arrows(self, surface, ox, oy, start, path, costs, hero_mp):
        n = len(path)
        for i, tile in enumerate(path):
            wx, wy = grid_to_world(tile[0], tile[1])
            cx, cy = ox + wx, oy + wy
            reachable_today = costs[i] <= hero_mp
            color_tag = "green" if reachable_today else "amber"
            if i == n - 1:
                icon = self.assets.ui.get(f"target_{color_tag}")
            else:
                nxt = path[i + 1]
                d = DELTA_TO_DIR.get((nxt[0] - tile[0], nxt[1] - tile[1]), "E")
                icon = self.assets.ui.get(f"arrow_{color_tag}_{d}")
            if icon is not None:
                surface.blit(icon, (cx - icon.get_width() // 2, cy - icon.get_height() // 2))
