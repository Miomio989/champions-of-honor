"""
Main Adventure Game Engine Loop for Champions of Honor.
Handles PC mouse & keyboard controls (no mobile/touch controls), camera panning,
classic HoMM two-click pathfinding & riding, landmark interactions, calendar
progression, quicksave/load, and 720p/480p resolution toggling.
"""
import os
import sys
import pygame
from game.constants import (
    GAME_TITLE, GAME_VERSION, RES_720P, RES_480P, FPS_CAP,
    TERRAIN_WATER, TERRAIN_ROAD, grid_to_world, world_to_grid
)
from game.assets_loader import AssetManager
from game.map_data import GameMap
from game.hero import Hero
from game.audio import AudioManager
from game.renderer import WorldRenderer
from game.ui import GameUI
from game.pathfinding import resolve_click_target, find_path, compute_path_costs
from game.save_load import save_game, load_game


class ChampionsEngine:
    def __init__(self, start_res=RES_720P, stage="valenhold"):
        self.stage = stage
        pygame.init()
        pygame.display.set_caption(f"{GAME_TITLE} — {GAME_VERSION}")
        self.screen_size = start_res
        self.screen = pygame.display.set_mode(self.screen_size)
        self.clock = pygame.time.Clock()

        self.assets = AssetManager()
        self.assets.load_all()

        self.audio = AudioManager()
        self.audio.init()

        self.renderer = WorldRenderer(self.assets)
        self.ui = GameUI(self.assets, self.screen_size[0], self.screen_size[1])

        self.running = True
        self.elapsed = 0.0
        self.show_grid = False
        self.show_walkability = False
        self._dragging_cam = False
        self._dragging_minimap = False
        self._drag_last = (0, 0)

        self.reset_world()

    def reset_world(self):
        self.game_map = GameMap(self.stage)
        sx, sy = self.game_map.hero_start
        self.hero = Hero(sx, sy, self.game_map.hero_start_dir)
        self.resources = {
            "gold": 2500,
            "wood": 10,
            "sulfur": 2,
            "gems": 2,
            "crystal": 2,
        }
        self.calendar = {"month": 1, "week": 1, "day": 1}

        # Path preview state (classic HoMM 2-click confirm)
        self.preview_goal = None
        self.preview_path = []
        self.preview_costs = []
        self.hover_tile = None

        # Center camera on island center matching champions.jpg framing!
        cx, cy = grid_to_world(*self.game_map.cam_center)
        self.cam_x = float(cx)
        self.cam_y = float(cy)
        self.ui.minimap_surf = None
        self.ui.close_modal()
        self.ui.set_status(f"Welcome to {self.game_map.name}! Click a tile to plot path; click again to ride.", 6.0)

    def set_stage(self, stage):
        self.stage = stage
        self.reset_world()

    def _switch_stage(self):
        self.set_stage("desert" if self.stage == "valenhold" else "valenhold")

    def _center_camera_on_hero(self):
        wx, wy = grid_to_world(self.hero.vis_gx, self.hero.vis_gy)
        self.cam_x = float(wx)
        self.cam_y = float(wy)

    def _clamp_camera(self):
        # Keep camera comfortably within the Valenhold island peninsula bounds
        min_x, max_x = -620.0, 620.0
        min_y, max_y = 140.0, 620.0
        self.cam_x = max(min_x, min(max_x, self.cam_x))
        self.cam_y = max(min_y, min(max_y, self.cam_y))

    def _screen_to_tile(self, pos):
        vp = self.ui.viewport_rect
        if not vp.collidepoint(pos):
            return None
        wx = pos[0] - (vp.x + vp.w // 2) + self.cam_x
        wy = pos[1] - (vp.y + vp.h // 2) + self.cam_y
        gx, gy = world_to_grid(wx, wy)
        if self.game_map.in_bounds(gx, gy):
            return (gx, gy)
        return None

    def _toggle_resolution(self):
        self.screen_size = RES_480P if self.screen_size == RES_720P else RES_720P
        self.screen = pygame.display.set_mode(self.screen_size)
        self.ui.resize(self.screen_size[0], self.screen_size[1])
        res_name = "480p (854x480)" if self.screen_size == RES_480P else "720p (1280x720)"
        self.ui.set_status(f"Switched display resolution to {res_name}.", 3.5)

    def _end_turn(self):
        if self.hero.moving:
            return
        self.audio.play_sfx("end_turn", 0.65)
        self.calendar["day"] += 1
        new_week = False
        if self.calendar["day"] > 7:
            self.calendar["day"] = 1
            self.calendar["week"] += 1
            new_week = True
            if self.calendar["week"] > 4:
                self.calendar["week"] = 1
                self.calendar["month"] += 1

        self.hero.new_day()

        # Daily claimed Gold Mine income
        daily_gold = 0
        for obj in self.game_map.objects:
            if obj.claimed and obj.obj_type == "gold_mine":
                daily_gold += int(obj.payload.get("daily_gold", 1000))
            if new_week and obj.obj_type in ("windmill", "fountain", "fairy_ring", "magic_well"):
                obj.visited = False
        if daily_gold > 0:
            self.resources["gold"] += daily_gold
            self.renderer.add_floater(f"+{daily_gold:,} Gold (Mine)", self.hero.gx, self.hero.gy, (255, 224, 72))

        if new_week:
            self.hero.morale = 0
            self.hero.luck = 0
            self.ui.set_status(f"A new week dawns! Weekly shrines and Windmill refreshed.", 5.0)
        else:
            msg = f"Day {self.calendar['day']} begins. Hero Movement restored!"
            if daily_gold:
                msg += f" (+{daily_gold:,} Gold from Mine)"
            self.ui.set_status(msg, 4.0)

        # Recompute preview path costs with fresh MP
        if self.preview_path:
            self.preview_costs = compute_path_costs(self.game_map, (self.hero.gx, self.hero.gy), self.preview_path)

    def _trigger_arrival(self, tile):
        obj = self.game_map.trigger_map.get(tile)
        if obj is None or obj.collected:
            return
        lore = self.assets.lore.get(obj.obj_type, {})
        title = lore.get("name", obj.obj_type.title())
        visit_txt = lore.get("visit_text", lore.get("lore", ""))

        # 1. Direct Resource Piles (Wood, Gold, Sulfur, Gems, Crystal)
        if obj.obj_type in ("wood_pile", "gold_pile", "sulfur_pile", "gems_pile", "crystal_cluster"):
            rkey = obj.payload.get("resource", "gold")
            amt = int(obj.payload.get("amount", 5))
            self.resources[rkey] += amt
            obj.collected = True
            self.game_map.rebuild_index()
            self.audio.play_sfx("pickup_gold" if rkey == "gold" else "pickup_resource")
            self.renderer.add_floater(f"+{amt:,} {rkey.title()}", tile[0], tile[1])
            self.ui.set_status(f"Collected {amt:,} {rkey.title()}!", 3.5)
            return

        # 2. Treasure Chest (Classic Gold vs XP Choice Modal!)
        if obj.obj_type == "treasure_chest":
            self.hero.stop_movement()
            self.audio.play_sfx("pickup_artifact")
            self.ui.open_chest_modal(
                int(obj.payload.get("gold", 1000)),
                int(obj.payload.get("xp", 500)),
                obj.obj_id,
            )
            return

        # 3. Golden Cuirass Artifact
        if obj.obj_type in ("golden_armor", "plate_cuirass", "archmage_robe", "clover_of_fortune", "lion_shield"):
            self.hero.stop_movement()
            art = obj.payload.get("artifact", "Cuirass of the Lionheart")
            self.hero.artifacts.append(art)
            self.hero.attack += int(obj.payload.get("attack", 1))
            self.hero.defense += int(obj.payload.get("defense", 2))
            obj.collected = True
            self.game_map.rebuild_index()
            self.audio.play_sfx("pickup_artifact")
            self.renderer.add_floater(f"Equipped {art}!", tile[0], tile[1], (255, 220, 96))
            self.ui.open_info_modal(title, visit_txt, "Legendary Artifact Acquired")
            return

        # 4. Campfire Pickup
        if obj.obj_type == "campfire":
            self.hero.stop_movement()
            g = int(obj.payload.get("gold", 500))
            rkey = obj.payload.get("resource", "wood")
            amt = int(obj.payload.get("amount", 5))
            self.resources["gold"] += g
            self.resources[rkey] += amt
            obj.collected = True
            self.game_map.rebuild_index()
            self.audio.play_sfx("pickup_gold")
            self.renderer.add_floater(f"+{g} Gold, +{amt} {rkey.title()}", tile[0], tile[1])
            self.ui.open_info_modal(title, f"{visit_txt} You recover {g:,} Gold and {amt} {rkey.title()}!", "Wayside Cache")
            return

        # 5. Witch's Cauldron
        if obj.obj_type == "cauldron":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                self.hero.spell_power += int(obj.payload.get("spell_power", 1))
                self.audio.play_sfx("shrine_magic")
                self.renderer.add_floater("+1 Spell Power!", tile[0], tile[1], (182, 232, 255))
                self.ui.open_info_modal(title, visit_txt, "Arcane Elixir")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The bubbling cauldron has already bestowed its arcane blessing upon Sir Aldric.", "Already Visited")
            return

        # 6. Gold Mine (Claimable!)
        if obj.obj_type == "gold_mine":
            self.hero.stop_movement()
            if not obj.claimed:
                obj.claimed = True
                obj.visited = True
                self.audio.play_sfx("pickup_artifact")
                self.renderer.add_floater("Gold Mine Claimed!", tile[0], tile[1], (118, 186, 255))
                self.ui.open_info_modal(title, visit_txt, "Mine Flagged — +1,000 Gold / Day")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "Your royal blue banner flies high over Valenhold Gold Mine. It delivers +1,000 Gold each dawn.", "Owned by Player")
            return

        # 7. Old Post Windmill (Weekly Resource Gift)
        if obj.obj_type == "windmill":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                gift_cycle = [("wood", 8), ("gems", 4), ("sulfur", 4), ("crystal", 4)]
                rkey, amt = gift_cycle[(self.calendar["week"] - 1) % len(gift_cycle)]
                self.resources[rkey] += amt
                self.audio.play_sfx("pickup_resource")
                self.renderer.add_floater(f"+{amt} {rkey.title()}", tile[0], tile[1])
                self.ui.open_info_modal(title, f"{visit_txt} You receive +{amt} {rkey.title()}!", "Weekly Harvest")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The miller apologizes politely — this week's harvest has already been claimed. Return next week!", "Visited This Week")
            return

        # 8. Fountain of Youth
        if obj.obj_type == "fountain":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                self.hero.mp += 400
                self.hero.morale += 1
                self.audio.play_sfx("shrine_magic")
                self.renderer.add_floater("+400 Move, +1 Morale!", tile[0], tile[1], (125, 224, 255))
                self.ui.open_info_modal(title, visit_txt, "Weekly Blessing")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "You have already drunk from the Fountain of Youth this week.", "Visited This Week")
            return

        # 9. Fairy Ring
        if obj.obj_type == "fairy_ring":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                self.hero.luck += 1
                self.hero.mp += 100
                self.audio.play_sfx("shrine_magic")
                self.renderer.add_floater("+1 Luck!", tile[0], tile[1], (148, 255, 186))
                self.ui.open_info_modal(title, visit_txt, "Woodland Fae Blessing")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The woodland fae giggle softly among the glowing caps. Their blessing already shines on you this week.", "Visited This Week")
            return

        # 10. Arcane Magic Well
        if obj.obj_type == "magic_well":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                if not obj.payload.get("first_done"):
                    obj.payload["first_done"] = True
                    self.hero.knowledge += 1
                self.hero.mana = self.hero.max_mana
                self.audio.play_sfx("shrine_magic")
                self.renderer.add_floater("Mana Restored!", tile[0], tile[1], (110, 198, 255))
                self.ui.open_info_modal(title, visit_txt, "Arcane Wellspring")
            else:
                self.hero.mana = self.hero.max_mana
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The emerald crystal hums warmly, keeping your Mana pool brimming.", "Arcane Wellspring")
            return

        # 11. Silent Crypts / Cemetery
        if obj.obj_type == "cemetery":
            self.hero.stop_movement()
            if not obj.visited:
                obj.visited = True
                g = int(obj.payload.get("gold", 500))
                self.resources["gold"] += g
                self.audio.play_sfx("pickup_gold")
                self.renderer.add_floater(f"+{g} Gold", tile[0], tile[1])
                self.ui.open_info_modal(title, visit_txt, "Ancient Crypt")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "Only wind rustles through the wrought-iron gates. Nothing more remains inside the crypts.", "Already Searched")
            return

        # 12. Castle Fortress Gate
        if obj.obj_type in ("ziggurat", "crystal_tower", "nomad_manor", "sun_temple", "oasis"):
            self.hero.stop_movement()
            obj.visited = True
            self.audio.play_sfx("shrine_magic", 0.6)
            self.ui.open_info_modal(title, visit_txt, "Landmark Visited")
            return

        if obj.obj_type == "castle":
            self.hero.stop_movement()
            self.hero.mana = min(self.hero.max_mana, self.hero.mana + 10)
            self.audio.play_sfx("ui_click")
            self.ui.open_info_modal(title, visit_txt, "Pre-Alpha Garrison Gate")

    def _handle_ui_action(self, action):
        self.audio.play_sfx("ui_click", 0.55)
        if action == "ok":
            self.ui.close_modal()
        elif action == "chest_gold":
            m = self.ui.modal
            self.resources["gold"] += m["gold"]
            self._consume_object(m["obj_id"])
            self.renderer.add_floater(f"+{m['gold']:,} Gold!", self.hero.gx, self.hero.gy)
            self.ui.close_modal()
        elif action == "chest_xp":
            m = self.ui.modal
            leveled = self.hero.gain_xp(m["xp"])
            self._consume_object(m["obj_id"])
            self.renderer.add_floater(f"+{m['xp']:,} XP!", self.hero.gx, self.hero.gy, (160, 232, 255))
            self.ui.close_modal()
            if leveled:
                self.audio.play_sfx("pickup_artifact")
                self.ui.open_info_modal(
                    f"Level Up! (Level {self.hero.level})",
                    f"Sir Aldric has risen to Level {self.hero.level}! Your martial prowess grows stronger.",
                    f"Attack: {self.hero.attack}  |  Defense: {self.hero.defense}",
                )
        elif action == "end_turn":
            self._end_turn()
        elif action == "center_hero":
            self._center_camera_on_hero()
        elif action == "toggle_grid":
            self.show_grid = not self.show_grid
            self.ui.set_status(f"Isometric grid overlay {'enabled' if self.show_grid else 'hidden'}.", 2.5)
        elif action == "toggle_music":
            self.audio.toggle_mute()
            self.ui.set_status("Soundtrack muted." if self.audio.muted else f"Playing MIDI: {self.audio.current_track_title}", 3.0)
        elif action == "next_track":
            self.audio.next_track()
            self.ui.set_status(f"Switched MIDI OST to: {self.audio.current_track_title}", 3.5)
        elif action == "quicksave":
            save_game(self.hero, self.game_map, self.resources, self.calendar, self.cam_x, self.cam_y)
            self.ui.set_status("Adventure saved to ./saves/quicksave.json", 3.5)
        elif action == "quickload":
            res = load_game(self.hero, self.game_map, self.resources, self.calendar)
            if res is not None:
                self.cam_x, self.cam_y = res
                self.preview_path = []
                self.preview_costs = []
                self.preview_goal = None
                self.ui.minimap_surf = None
                self.ui.set_status("Loaded ./saves/quicksave.json!", 3.5)
            else:
                self.audio.play_sfx("ui_denied")
                self.ui.set_status("No quicksave found in ./saves/ yet.", 3.5)
        elif action == "toggle_res":
            self.ui.close_modal()
            self._toggle_resolution()
        elif action == "menu":
            self.ui.open_pause_modal(self.audio.current_track_title, self.ui.compact)
        elif action == "new_game":
            self.reset_world()
        elif action == "quit":
            self.running = False

    def _consume_object(self, obj_id):
        for o in self.game_map.objects:
            if o.obj_id == obj_id:
                o.collected = True
                break
        self.game_map.rebuild_index()

    def _inspect_tile(self, tile):
        if tile is None:
            self.ui.inspect_info = None
            return
        gx, gy = tile
        obj = self.game_map.get_object_at(gx, gy)
        if obj is not None:
            lore = self.assets.lore.get(obj.obj_type, {})
            title = lore.get("name", obj.obj_type.title())
            cat = lore.get("category", "Landmark")
            status = ""
            if obj.claimed:
                status = " — Owned (+1,000 Gold/day)"
            elif obj.visited:
                status = " — Visited"
            elif obj.trigger_tiles:
                status = " — Interactive"
            self.ui.inspect_info = (title, f"{cat}{status}", lore.get("lore", ""))
        else:
            t = self.game_map.get_terrain(gx, gy)
            if t == TERRAIN_WATER:
                self.ui.inspect_info = ("Coastal Waters", "Impassable Sea", "Deep sunlit waters surrounding Valenhold Meadow.")
            elif t == TERRAIN_ROAD:
                self.ui.inspect_info = ("King's Cobblestone Road", "Walkable — Road Speed Bonus", "Well-laid stone road reducing hero movement cost by 25%.")
            else:
                self.ui.inspect_info = ("Valenhold Grasslands", "Walkable Meadow", "Verdant clover meadow easy for mounted knights to traverse.")

    def _handle_map_left_click(self, pos):
        if self.hero.moving:
            self.hero.stop_movement()
            return
        tile = self._screen_to_tile(pos)
        if tile is None:
            return
        start = (self.hero.gx, self.hero.gy)
        target = resolve_click_target(self.game_map, start, tile)
        if target is None:
            self.audio.play_sfx("ui_denied", 0.5)
            self.ui.set_status("That terrain is impassable.", 2.0)
            return

        # Clicking the Hero's current tile re-interacts with any trigger beneath him
        if target == start:
            self._trigger_arrival(start)
            return

        # Classic HoMM 2-click movement: 2nd click on plotted destination rides immediately!
        if self.preview_goal == target and self.preview_path:
            self.hero.start_path(self.preview_path)
            self.preview_goal = None
            self.preview_path = []
            self.preview_costs = []
            return

        path = find_path(self.game_map, start, target)
        if not path:
            self.audio.play_sfx("ui_denied", 0.5)
            self.ui.set_status("No navigable path to that location.", 2.2)
            return

        self.audio.play_sfx("ui_click", 0.40)
        self.preview_goal = target
        self.preview_path = path
        self.preview_costs = compute_path_costs(self.game_map, start, path)

    def handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False

            elif ev.type == pygame.KEYDOWN:
                if self.ui.modal is not None:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                        if self.ui.modal["kind"] != "chest":
                            self._handle_ui_action("ok")
                    continue

                if ev.key == pygame.K_ESCAPE:
                    self._handle_ui_action("menu")
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):
                    self._handle_ui_action("end_turn")
                elif ev.key == pygame.K_SPACE:
                    if self.preview_path and not self.hero.moving:
                        self.hero.start_path(self.preview_path)
                        self.preview_goal = None
                        self.preview_path = []
                        self.preview_costs = []
                    elif not self.hero.moving:
                        self._trigger_arrival((self.hero.gx, self.hero.gy))
                elif ev.key == pygame.K_g:
                    self._handle_ui_action("toggle_grid")
                elif ev.key == pygame.K_w and (ev.mod & pygame.KMOD_CTRL):
                    self.show_walkability = not self.show_walkability
                elif ev.key == pygame.K_TAB:
                    self.show_walkability = not self.show_walkability
                    self.ui.set_status(f"Walkability overlay {'enabled' if self.show_walkability else 'hidden'}.", 2.5)
                elif ev.key == pygame.K_h:
                    self._handle_ui_action("center_hero")
                elif ev.key == pygame.K_m:
                    self._handle_ui_action("toggle_music")
                elif ev.key == pygame.K_n:
                    self._handle_ui_action("next_track")
                elif ev.key == pygame.K_F5:
                    self._handle_ui_action("quicksave")
                elif ev.key == pygame.K_F9:
                    self._handle_ui_action("quickload")
                if event.key == pygame.K_F2:
                    self._switch_stage()
                    continue
                elif ev.key == pygame.K_F11:
                    self._handle_ui_action("toggle_res")

            elif ev.type == pygame.MOUSEBUTTONDOWN:
                pos = ev.pos
                if self.ui.modal is not None:
                    if ev.button == 1:
                        for brect, act_key, _ in self.ui.modal_buttons:
                            if brect.collidepoint(pos):
                                self._handle_ui_action(act_key)
                                break
                    continue

                if ev.button == 1:
                    # Check Minimap jump
                    if self.ui.minimap_rect.collidepoint(pos):
                        wpos = self.ui.minimap_pos_to_world(pos, self.game_map)
                        if wpos:
                            self.cam_x, self.cam_y = wpos
                            self._clamp_camera()
                            self._dragging_minimap = True
                        continue
                    # Check Sidebar buttons
                    clicked_btn = False
                    for key, (rect, _) in self.ui.buttons.items():
                        if rect.collidepoint(pos):
                            self._handle_ui_action(key)
                            clicked_btn = True
                            break
                    if not clicked_btn:
                        self._handle_map_left_click(pos)

                elif ev.button == 2:
                    if self.ui.viewport_rect.collidepoint(pos):
                        self._dragging_cam = True
                        self._drag_last = pos

                elif ev.button == 3:
                    # Classic HoMM Right-Click inspection!
                    tile = self._screen_to_tile(pos)
                    self._inspect_tile(tile)

            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    self._dragging_minimap = False
                elif ev.button == 2:
                    self._dragging_cam = False
                elif ev.button == 3:
                    self.ui.inspect_info = None

            elif ev.type == pygame.MOUSEMOTION:
                if self._dragging_cam:
                    dx = ev.pos[0] - self._drag_last[0]
                    dy = ev.pos[1] - self._drag_last[1]
                    self.cam_x -= dx
                    self.cam_y -= dy
                    self._clamp_camera()
                    self._drag_last = ev.pos
                elif self._dragging_minimap:
                    wpos = self.ui.minimap_pos_to_world(ev.pos, self.game_map)
                    if wpos:
                        self.cam_x, self.cam_y = wpos
                        self._clamp_camera()
                elif self.ui.inspect_info is not None:
                    self._inspect_tile(self._screen_to_tile(ev.pos))

    def update(self, dt):
        self.elapsed += dt
        self.ui.update(dt)
        self.renderer.update(dt)

        # Keyboard camera scrolling (WASD / Arrow keys — pure PC controls!)
        if self.ui.modal is None:
            keys = pygame.key.get_pressed()
            pan = 420.0 * dt
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                self.cam_x -= pan
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                self.cam_x += pan
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                self.cam_y -= pan
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                self.cam_y += pan
            self._clamp_camera()

            # Update hover tile
            self.hover_tile = self._screen_to_tile(pygame.mouse.get_pos())

            # Update Hero smooth tile-by-tile movement
            arrived, out_of_mp = self.hero.update(dt, self.game_map, self.audio)
            if arrived is not None:
                self._trigger_arrival(arrived)
                # Gently keep Hero inside camera view while riding
                hx, hy = grid_to_world(self.hero.vis_gx, self.hero.vis_gy)
                if abs(hx - self.cam_x) > self.ui.viewport_rect.w * 0.36:
                    self.cam_x += (hx - self.cam_x) * 0.14
                if abs(hy - self.cam_y) > self.ui.viewport_rect.h * 0.36:
                    self.cam_y += (hy - self.cam_y) * 0.14
                self._clamp_camera()
            if out_of_mp:
                self.audio.play_sfx("ui_denied", 0.45)
                self.ui.set_status("Sir Aldric is out of movement points! Press [Enter] to End Turn.", 4.5)

    def render(self):
        self.renderer.render_world(
            self.screen, self.ui.viewport_rect, self.game_map, self.hero,
            self.cam_x, self.cam_y, self.elapsed,
            hover_tile=self.hover_tile,
            preview_path=self.preview_path,
            preview_costs=self.preview_costs,
            show_grid=self.show_grid,
            show_walkability=self.show_walkability,
        )
        self.ui.draw(
            self.screen, self.game_map, self.hero, self.resources, self.calendar,
            self.cam_x, self.cam_y, pygame.mouse.get_pos(), self.elapsed,
            self.show_grid, self.audio,
        )
        pygame.display.flip()

    def render_stage_preview_image(self, out_path, width=1024, height=640):
        """Render clean full isometric stage image (as rendered in-game) for ./visuals-preview."""
        surf = pygame.Surface((width, height))
        cx, cy = grid_to_world(*self.game_map.cam_center)
        self.renderer.render_world(
            surf, pygame.Rect(0, 0, width, height),
            self.game_map, self.hero, cx, cy, elapsed=0.0,
            hover_tile=None, preview_path=None, preview_costs=None,
            show_grid=False, show_walkability=False,
        )
        pygame.image.save(surf, out_path)

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(FPS_CAP) / 1000.0)
            self.handle_events()
            self.update(dt)
            self.render()
        pygame.quit()
