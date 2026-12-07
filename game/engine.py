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
from game.save_load import save_game, load_game, peek_save
from game.combat import Battle, load_creatures, estimate_threat, threat_label
from game.combat_ui import CombatScreen, LW
from game.town import Town
from game.town_ui import TownScreen
from game.inventory_ui import InventoryScreen
from game.newgame_ui import NewGameScreen
from game import heroes as herolib
from game import mapgen
from game import skills as skilllib
from game import mines as mineslib
from game import artifacts as artlib


class ChampionsEngine:
    def __init__(self, start_res=RES_720P, stage="valenhold", map_spec=None, hero_kind="knight", show_setup=False):
        self.stage = stage
        self.map_spec = map_spec
        self.hero_kind = hero_kind
        self.newgame_screen = None
        self.combat = None
        self.combat_obj = None
        self.pending_attack = None
        self.preview_attack = None
        self._threat_cache = {}
        self.town_screen = None
        self.inventory_screen = None
        self.towns = {}
        pygame.init()
        pygame.display.set_caption(f"{GAME_TITLE} — {GAME_VERSION}")
        self.screen_size = start_res
        self.screen = pygame.display.set_mode(self.screen_size)
        self.clock = pygame.time.Clock()

        self.assets = AssetManager()
        self.assets.load_all()

        self.audio = AudioManager()
        self.audio.init()
        if stage == "desert" or (stage == "random" and (map_spec or {}).get("biome") == "desert"):
            self.audio.set_stage_playlist("desert")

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
        if show_setup:
            self.open_setup(can_cancel=False)

    def reset_world(self):
        self.game_map = GameMap(self.stage, self.map_spec)
        if self.stage == "random":
            self.map_spec = self.game_map.spec
        self.assets.set_hero(self.hero_kind)
        sx, sy = self.game_map.hero_start
        self.hero = Hero(sx, sy, self.game_map.hero_start_dir, self.hero_kind)
        self.resources = {
            "gold": 2500,
            "wood": 10,
            "sulfur": 2,
            "gems": 2,
            "crystal": 2,
        }
        self.calendar = {"month": 1, "week": 1, "day": 1}
        self.town_screen = None
        self.inventory_screen = None
        self.combat = None
        self.combat_obj = None
        self.pending_attack = None
        self.preview_attack = None
        self._threat_cache = {}
        self._init_dwellings()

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
        extra = f" (seed {self.map_spec['seed']})" if self.stage == "random" else ""
        self.ui.set_status(f"Welcome to {self.game_map.name}{extra}! Click a tile to plot path; click again to ride.", 6.0)

    def set_stage(self, stage, spec=None):
        self.stage = stage
        if spec is not None:
            self.map_spec = spec
        self.reset_world()
        self.audio.set_stage_playlist("desert" if self.game_map.theme == "desert" else "valenhold")

    # ------------------------------------------------------------------ v0.09: new adventure setup
    def open_setup(self, can_cancel=True):
        self.hero.stop_movement()
        spec = dict(self.map_spec) if self.stage == "random" and self.map_spec else None
        if spec:
            spec["seed"] = spec["seed"] + 1
        self.newgame_screen = NewGameScreen(self.assets, self.audio, spec, self.hero_kind, can_cancel=can_cancel)

    def _finish_setup(self):
        scr, self.newgame_screen = self.newgame_screen, None
        if scr.cancelled or scr.result is None:
            return
        spec, kind = scr.result
        self.hero_kind = kind
        self.set_stage("random", spec)

    # ------------------------------------------------------------------ v0.04: dwellings
    def _init_dwellings(self):
        """Recruitment sites: weekly troop growth bought with gold. The Fortress is a full Town (v0.05);
        the Nomad Manor stays a simple one-click dwelling."""
        self.towns = {}
        for o in self.game_map.objects:
            if o.obj_type == "castle":
                self.towns[o.obj_id] = Town(o.obj_id, "Fortress of Valenhold")
            elif o.obj_type == "nomad_manor" and "recruit" not in o.payload:
                o.payload.update(recruit="nomad_spearman", available=8, weekly=8)

    def _visit_dwelling(self, obj, title, lore_txt):
        self.hero.stop_movement()
        ukey = obj.payload["recruit"]
        cr = load_creatures()[ukey]
        avail = int(obj.payload.get("available", 0))
        cost = cr["cost"]
        n = min(avail, self.resources["gold"] // cost)
        self.audio.play_sfx("ui_click")
        if avail <= 0:
            self.ui.open_info_modal(title, f"{lore_txt} No {cr['name']} remain to be hired this week; more will arrive when the new week dawns.", "Recruitment")
        elif n <= 0:
            self.ui.open_info_modal(title, f"{lore_txt} {avail} {cr['name']} are ready, but you cannot afford even one ({cost} Gold each).", "Recruitment")
        else:
            self.ui.open_choice_modal(
                title, f"{lore_txt} {avail} {cr['name']} stand ready to join your banner at {cost} Gold each.",
                "Recruitment", [("recruit", f"Recruit {n} ({n * cost:,} Gold)"), ("ok", "Leave")],
                kind="dwelling", obj_id=obj.obj_id)

    def _recruit(self, obj_id):
        obj = next((o for o in self.game_map.objects if o.obj_id == obj_id), None)
        if obj is None:
            return
        ukey = obj.payload["recruit"]
        cr = load_creatures()[ukey]
        n = min(int(obj.payload.get("available", 0)), self.resources["gold"] // cr["cost"])
        if n <= 0:
            return
        added = self.hero.add_troops(ukey, n)
        if added <= 0:
            self.audio.play_sfx("ui_denied")
            self.ui.set_status("Your army is full (5 stacks) — no free slot for new troop types.", 4.0)
            return
        self.resources["gold"] -= n * cr["cost"]
        obj.payload["available"] = int(obj.payload["available"]) - n
        self.audio.play_sfx("pickup_gold")
        self.renderer.add_floater(f"+{n} {cr['name']}", self.hero.gx, self.hero.gy, (160, 232, 255))
        self.ui.set_status(f"Recruited {n} {cr['name']} for {n * cr['cost']:,} Gold.", 4.0)

    # ------------------------------------------------------------------ v0.05: towns
    def _enter_town(self, obj):
        town = self.towns.get(obj.obj_id)
        if town is None:
            return
        self.hero.stop_movement()
        self.preview_path, self.preview_costs, self.preview_goal, self.preview_attack = [], [], None, None
        msgs = town.visit(self.hero)
        self.audio.play_sfx("ui_click")
        intro = " ".join(msgs) if msgs else f"Welcome to the {town.name}, {self.hero.name}."
        self.town_screen = TownScreen(self.assets, self.audio, town, self.hero, self.resources, self.calendar, intro=intro)

    def _close_town(self):
        self.town_screen = None
        self.ui.minimap_surf = None
        self.ui.set_status("You ride out of the Fortress. (Ride back in, or press Space on its gate, to manage the town.)", 5.0)

    # ------------------------------------------------------------------ v0.04: battles
    @property
    def theme_name(self):
        return "desert" if self.game_map.theme == "desert" else "meadow"

    def _creature_at(self, tile):
        obj = self.game_map.blocked_map.get(tile)
        if obj is not None and obj.obj_type.startswith("creature_") and not obj.collected:
            return obj
        return None

    def _threat_for(self, obj):
        key = (obj.obj_id, obj.payload["count"], tuple(map(tuple, self.hero.army)), self.hero.level,
               self.hero.total_attack, self.hero.total_defense, self.hero.total_spell_power)
        if key not in self._threat_cache:
            p = estimate_threat(self.hero.army_units(), [(obj.payload["ukey"], obj.payload["count"])], self.hero)
            self._threat_cache[key] = threat_label(p)
        return self._threat_cache[key]

    def _click_creature(self, obj):
        h = self.hero
        tx, ty = obj.blocked_tiles[0]
        if max(abs(h.gx - tx), abs(h.gy - ty)) <= 1:
            self._offer_battle(obj)
            return
        if self.preview_attack is obj and self.preview_path:
            self._ride_preview()
            return
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                c = (tx + dx, ty + dy)
                if (dx or dy) and self.game_map.is_walkable(*c):
                    p = find_path(self.game_map, (h.gx, h.gy), c)
                    if p and (best is None or len(p) < len(best[1])):
                        best = (c, p)
        if best is None:
            self.audio.play_sfx("ui_denied", 0.5)
            self.ui.set_status("No navigable path to that creature.", 2.2)
            return
        self.audio.play_sfx("ui_click", 0.4)
        self.preview_goal, self.preview_path = best
        self.preview_costs = compute_path_costs(self.game_map, (h.gx, h.gy), best[1])
        self.preview_attack = obj
        name = load_creatures()[obj.payload["ukey"]]["name"]
        self.ui.set_status(f"Click {name} again to ride up and attack (threat: {self._threat_for(obj)}).", 4.0)

    def _ride_preview(self):
        self.hero.start_path(self.preview_path)
        self.pending_attack = self.preview_attack
        self.preview_goal = None
        self.preview_path = []
        self.preview_costs = []
        self.preview_attack = None

    def _offer_battle(self, obj):
        self.hero.stop_movement()
        self.pending_attack = None
        ukey, count = obj.payload["ukey"], obj.payload["count"]
        cr = load_creatures()[ukey]
        lore = self.assets.lore.get(obj.obj_type, {})
        body = (f"{lore.get('lore', '')} {count} {cr['name']} bar the way. "
                f"Threat assessment: {self._threat_for(obj)}.")
        self.audio.play_sfx("ui_click")
        self.ui.open_choice_modal(
            f"{count} x {cr['name']}", body, "Hostile Neutral Creatures",
            [("fight", "Fight!"), ("auto_fight", "Auto-Resolve"), ("leave", "Withdraw")],
            kind="encounter", obj_id=obj.obj_id)

    def _start_combat(self, obj_id, auto=False):
        obj = next((o for o in self.game_map.objects if o.obj_id == obj_id), None)
        if obj is None or obj.collected:
            return
        ukey, count = obj.payload["ukey"], obj.payload["count"]
        cr = load_creatures()[ukey]
        self.hero.stop_movement()
        self.preview_path, self.preview_costs, self.preview_goal, self.preview_attack = [], [], None, None
        battle = Battle(self.hero.army_units(), [(ukey, count)], hero=self.hero, theme=self.theme_name)
        if auto:
            battle.auto_resolve()
            self._apply_battle_result(obj, battle.result())
            return
        self.combat = CombatScreen(self.assets, self.audio, battle, self.theme_name,
                                   f"{count} {cr['name']}", seed_phase=self.elapsed)
        self.combat_obj = obj
        self.audio.start_battle_music()

    def _end_combat(self):
        res = self.combat.result
        obj = self.combat_obj
        self.combat = None
        self.combat_obj = None
        self.audio.end_battle_music()
        self._apply_battle_result(obj, res)

    def _apply_battle_result(self, obj, res):
        h = self.hero
        names = load_creatures()
        h.set_army(res["troops"])
        h.mana = res["mana"]
        lines = []
        if res["losses"]:
            lines.append("Losses: " + ", ".join(f"{n} {names[u]['name']}" for u, n in res["losses"].items()) + ".")
        if res["winner"] == "P":
            obj.collected = True
            self.game_map.rebuild_index()
            self.resources["gold"] += res["gold"]
            leveled = h.gain_xp(res["xp"])
            self.renderer.add_floater(f"+{res['xp']:,} XP  +{res['gold']:,} Gold", h.gx, h.gy, (255, 232, 130))
            lines.insert(0, f"The {names[obj.payload['ukey']]['name']} are routed! You gain {res['xp']:,} Experience and loot {res['gold']:,} Gold.")
            if not res["hero_alive"]:
                h.mp = 0
                h.mana = 0
                h.wounded = True
                lines.append(f"{h.name} was struck down in the melee: wounded, he cannot ride or cast until the next dawn.")
            if leveled:
                lines.append(f"LEVEL UP! {h.name} reaches Level {h.level} (Attack {h.total_attack}, Defense {h.total_defense}, Power {h.total_spell_power}, Knowledge {h.total_knowledge}).")
            self._claim_drop(obj, lines)
            self.audio.play_sfx("pickup_artifact", 0.6)
            self.ui.open_info_modal("Victory!", " ".join(lines), "Battle Won")
        else:
            obj.payload["count"] = max(1, sum(n for _, n in res["enemy_left"]))
            sx, sy = self.game_map.hero_start
            h.gx, h.gy, h.vis_gx, h.vis_gy = sx, sy, float(sx), float(sy)
            h.mp = 0
            h.wounded = True
            self._center_camera_on_hero()
            head = "You sound the retreat." if res["fled"] else "Your host is broken."
            lines.insert(0, f"{head} {h.name} withdraws to his starting camp to lick his wounds ({obj.payload['count']} foes remain).")
            if not h.army_units():
                lines.append("No troops survived: recruit more before challenging them again.")
            self.ui.open_info_modal("Retreat" if res["fled"] else "Defeat", " ".join(lines), "Battle Lost")
        self.ui.minimap_surf = None

    def _switch_stage(self):
        order = ("random", "valenhold", "desert")
        self.set_stage(order[(order.index(self.stage) + 1) % 3])

    def _center_camera_on_hero(self):
        wx, wy = grid_to_world(self.hero.vis_gx, self.hero.vis_gy)
        self.cam_x = float(wx)
        self.cam_y = float(wy)

    def _clamp_camera(self):
        # keep the camera inside the map (for the 26-tile premade island this is the old -620..620 / 140..620 box)
        gm = self.game_map
        min_x, max_x = -(gm.height - 1) * 32.0 + 180.0, (gm.width - 1) * 32.0 - 180.0
        min_y, max_y = 140.0, (gm.width + gm.height - 2) * 16.0 - 180.0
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
        self.hero.wounded = False

        # Daily income: towns, Stewardship and every flagged mine
        daily_gold = 0
        for town in self.towns.values():
            daily_gold += town.new_day()
            if new_week:
                town.new_week()
        stew = self.hero.daily_gold_bonus
        if stew:
            daily_gold += stew
        mine_inc = mineslib.mine_income(self.game_map.objects)
        daily_gold += mine_inc["gold"]
        for obj in self.game_map.objects:
            if new_week and obj.obj_type in ("windmill", "fountain", "fairy_ring", "magic_well", "stables"):
                obj.visited = False
            if new_week and "weekly" in obj.payload:
                obj.payload["available"] = min(obj.payload["weekly"] * 3, obj.payload.get("available", 0) + obj.payload["weekly"])
        extra = {k: v for k, v in mine_inc.items() if k != "gold" and v}
        for rkey, amt in extra.items():
            self.resources[rkey] += amt
        if daily_gold > 0:
            self.resources["gold"] += daily_gold
            self.renderer.add_floater(f"+{daily_gold:,} Gold (Income)", self.hero.gx, self.hero.gy, (255, 224, 72))
        if extra:
            self.renderer.add_floater(mineslib.format_income(extra) + " (Mines)", self.hero.gx, self.hero.gy + 0.8, (176, 232, 255))

        if new_week:
            self.hero.morale = 0
            self.hero.luck = 0
            self.ui.set_status(f"A new week dawns! Weekly shrines and Windmill refreshed.", 5.0)
        else:
            msg = f"Day {self.calendar['day']} begins. Hero Movement restored!"
            inc_txt = mineslib.format_income({**extra, "gold": daily_gold})
            if inc_txt:
                msg += f" ({inc_txt})"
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

        # 0. v0.09: any prize may be guarded by a neutral stack (mines have their own message below)
        if obj.payload.get("guard") and not mineslib.is_mine(obj.obj_type):
            g = mineslib.guard_of(self.game_map, obj)
            if g is not None:
                self.hero.stop_movement()
                cr = load_creatures()[g.payload["ukey"]]
                self.audio.play_sfx("ui_denied")
                self.ui.open_info_modal(title, f"{g.payload['count']} {cr['name']} stand guard over it and will not let you take it. "
                                               f"Defeat them first (threat: {self._threat_for(g)}), then return.", "Guarded")
                return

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

        # 3. Artifacts (v0.08): worn at once when the slot is free, otherwise carried in the backpack
        if obj.obj_type in ("golden_armor", "plate_cuirass", "archmage_robe", "clover_of_fortune", "lion_shield", "relic_cache"):
            self.hero.stop_movement()
            aid = obj.payload.get("artifact_id") or artlib.legacy_id(obj.payload.get("artifact", ""))
            if not aid or not artlib.exists(aid):
                return
            self._pick_up_artifact_object(obj, aid, tile, title, visit_txt)
            return

        # 4. Campfire / merchant wagon pickup
        if obj.obj_type in ("campfire", "merchant_wagon"):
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
                self.ui.open_info_modal(title, f"The bubbling cauldron has already bestowed its arcane blessing upon {self.hero.name}.", "Already Visited")
            return

        # 6. Resource mines (Gold Mine, Sawmill, Brimstone Pit, Gem Quarry, Crystal Cavern)
        if mineslib.is_mine(obj.obj_type):
            self.hero.stop_movement()
            info = mineslib.mine_info(obj)
            amt_txt = f"+{info['daily']:,} {mineslib.RES_NAMES[info['resource']]} / Day"
            outcome = mineslib.claim(self.game_map, obj)
            if outcome == "claimed":
                self.audio.play_sfx("pickup_artifact")
                self.renderer.add_floater(info["flag"], tile[0], tile[1], (118, 186, 255))
                self.ui.open_info_modal(title, visit_txt, f"Mine Flagged - {amt_txt}")
            elif outcome == "guarded":
                g = mineslib.guard_of(self.game_map, obj)
                gname = self.assets.lore.get(g.obj_type, {}).get("name", "monsters")
                self.audio.play_sfx("ui_denied")
                n = g.payload.get("count", 0)
                self.ui.open_info_modal(title, f"A pack of {n} {gname} lairs around the workings and will not let you raise your banner. "
                                               f"Defeat them first, then return to claim the mine ({amt_txt}).", "Guarded Mine")
            else:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, f"Your royal blue banner flies high over the {info['name']}. It delivers {amt_txt.replace(' / Day', '')} each dawn.", "Owned by Player")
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

        # 12a. Recruitment dwellings (Fortress of Valenhold / Nomad Manor)
        if obj.obj_type == "castle":
            self._enter_town(obj)
            return
        if obj.payload.get("recruit"):
            self._visit_dwelling(obj, title, lore.get("lore", visit_txt))
            return

        # 12b. v0.09: stat buildings, waystones and the trading post
        if obj.obj_type in ("drill_yard", "bulwark_monument", "observatory"):
            self._visit_stat_building(obj, tile, title, visit_txt)
            return
        if obj.obj_type == "waystone":
            self._use_waystone(obj, title, visit_txt)
            return
        if obj.obj_type in ("scholar_tower", "stables", "war_memorial"):
            self._visit_v10_building(obj, tile, title, visit_txt)
            return
        if obj.obj_type == "trading_post":
            self.hero.stop_movement()
            self.audio.play_sfx("ui_click")
            self._open_trading_post(title, visit_txt)
            return

        # 12. Landmarks
        if obj.obj_type in ("ziggurat", "crystal_tower", "sun_temple", "oasis"):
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
        if action == "ok" or action == "leave":
            self.ui.close_modal()
        elif action in ("fight", "auto_fight"):
            oid = self.ui.modal.get("obj_id")
            self.ui.close_modal()
            self._start_combat(oid, auto=(action == "auto_fight"))
        elif action == "recruit":
            oid = self.ui.modal.get("obj_id")
            self.ui.close_modal()
            self._recruit(oid)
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
                    f"{self.hero.name} has risen to Level {self.hero.level}! Your prowess grows stronger.",
                    f"Attack: {self.hero.total_attack}  |  Defense: {self.hero.total_defense}",
                )
        elif action.startswith("skill:"):
            key = action.split(":", 1)[1]
            rank = self.hero.learn_skill(key)
            self.ui.close_modal()
            if rank:
                self.audio.play_sfx("shrine_magic", 0.6)
                self.renderer.add_floater(f"{skilllib.skill_name(key)}: {skilllib.rank_name(rank)}!", self.hero.gx, self.hero.gy, (182, 232, 255))
                self.ui.set_status(f"{self.hero.name} learns {skilllib.skill_name(key)} ({skilllib.rank_name(rank)}).", 4.0)
        elif action.startswith("trade:"):
            _, mode, r = action.split(":")
            self._trade(mode, r)
        elif action == "inventory":
            self.ui.close_modal()
            self._open_inventory()
        elif action == "new_random":
            self.ui.close_modal()
            self.open_setup()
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
            save_game(self.hero, self.game_map, self.resources, self.calendar, self.cam_x, self.cam_y, self.towns,
                      map_info={"stage": self.stage, "spec": self.map_spec, "hero_kind": self.hero_kind})
            self.ui.set_status("Adventure saved to ./saves/quicksave.json", 3.5)
        elif action == "quickload":
            info = peek_save()
            if info and (info.get("stage", self.stage) != self.stage or
                         (info.get("stage") == "random" and info.get("spec") != self.map_spec)):
                self.stage, self.map_spec = info["stage"], info.get("spec")
                self.hero_kind = info.get("hero_kind", self.hero_kind)
                self.reset_world()
            res = load_game(self.hero, self.game_map, self.resources, self.calendar, self.towns)
            if res is not None:
                self.cam_x, self.cam_y = res
                self.hero_kind = self.hero.kind
                self.assets.set_hero(self.hero_kind)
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

    # ------------------------------------------------------------------ v0.09: new adventure objects
    STAT_LABELS = {"attack": "Attack", "defense": "Defense", "knowledge": "Knowledge", "spell_power": "Spell Power"}

    def _visit_stat_building(self, obj, tile, title, visit_txt):
        self.hero.stop_movement()
        stat = obj.payload.get("stat", {"drill_yard": "attack", "bulwark_monument": "defense", "observatory": "knowledge"}[obj.obj_type])
        label = self.STAT_LABELS[stat]
        if not obj.visited:
            obj.visited = True
            setattr(self.hero, stat, getattr(self.hero, stat) + 1)
            self.audio.play_sfx("shrine_magic")
            self.renderer.add_floater(f"+1 {label}!", tile[0], tile[1], (255, 232, 130))
            self.ui.open_info_modal(title, visit_txt, f"+1 {label} (permanent)")
        else:
            self.audio.play_sfx("ui_click")
            self.ui.open_info_modal(title, f"{self.hero.name} has already learned all this place can teach. Its lessons are given once.", "Already Visited")

    STABLES_BONUS = 300
    MEMORIAL_XP = (900, 2000, 4000)

    def _visit_v10_building(self, obj, tile, title, visit_txt):
        """v0.10 buildings: Scholar's Tower (a free Discipline lesson), Wayfarer's Stables (weekly movement) and
        Warriors' Barrow (experience).  Each gives its gift once (the Stables once per week)."""
        self.hero.stop_movement()
        done_txt = f"{self.hero.name} has already received everything this place can give."
        if obj.obj_type == "scholar_tower":
            if obj.visited:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The scholars bow politely, but every lesson they had to give has been given.", "Already Visited")
                return
            choice = skilllib.offer(self.hero.skills, obj.obj_id, 1)
            if not choice:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The scholars smile: there is nothing left that they could teach a master of every Discipline.", "Nothing to Learn")
                return
            key = choice[0]
            rank = skilllib.learn(self.hero.skills, key)
            if key == "arcana":
                self.hero.mana += 10
            obj.visited = True
            self.audio.play_sfx("shrine_magic")
            self.renderer.add_floater(f"{skilllib.skill_name(key)}: {skilllib.rank_name(rank)}!", tile[0], tile[1], (182, 232, 255))
            self.ui.open_info_modal(title, visit_txt, f"{skilllib.skill_name(key)} -> {skilllib.rank_name(rank)}")
        elif obj.obj_type == "stables":
            if obj.visited:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "The grooms have no fresh mounts left until next week's caravan arrives.", "Already Visited")
                return
            obj.visited = True
            self.hero.mp = max(self.hero.mp, 0) + self.STABLES_BONUS
            self.audio.play_sfx("hoof_step")
            self.renderer.add_floater(f"+{self.STABLES_BONUS} Movement", tile[0], tile[1], (200, 255, 200))
            self.ui.open_info_modal(title, visit_txt, f"+{self.STABLES_BONUS} Movement today (weekly)")
            if self.preview_path:
                self.preview_costs = compute_path_costs(self.game_map, (self.hero.gx, self.hero.gy), self.preview_path)
        else:
            if obj.visited:
                self.audio.play_sfx("ui_click")
                self.ui.open_info_modal(title, "Only pennants snap in the wind. The barrow has given up its glory already.", "Already Visited")
                return
            xp = int(obj.payload.get("xp", self.MEMORIAL_XP[max(0, min(2, int(obj.payload.get("zone", 1))))]))
            obj.visited = True
            leveled = self.hero.gain_xp(xp)
            self.audio.play_sfx("shrine_magic")
            self.renderer.add_floater(f"+{xp:,} XP!", tile[0], tile[1], (160, 232, 255))
            self.ui.open_info_modal(title, visit_txt, f"+{xp:,} Experience" + (f"  -  Level {self.hero.level}!" if leveled else ""))

    def _use_waystone(self, obj, title, visit_txt):
        self.hero.stop_movement()
        twin = next((o for o in self.game_map.objects if o.obj_id == obj.payload.get("pair")), None)
        if twin is None or not twin.trigger_tiles:
            self.audio.play_sfx("ui_denied")
            self.ui.open_info_modal(title, "The runes flicker and die: this stone has lost its twin.", "Dormant Waystone")
            return
        tx, ty = twin.trigger_tiles[0]
        h = self.hero
        h.gx, h.gy, h.vis_gx, h.vis_gy = tx, ty, float(tx), float(ty)
        h.mp = max(0, h.mp - 200)
        self.preview_path, self.preview_costs, self.preview_goal, self.preview_attack = [], [], None, None
        self._center_camera_on_hero()
        self._clamp_camera()
        self.audio.play_sfx("shrine_magic")
        self.renderer.add_floater("Waystone!", tx, ty, (150, 232, 255))
        self.ui.open_info_modal(title, visit_txt + " The passage costs 200 movement points.", "Teleported")

    TRADE_PRICE = {"wood": 125, "sulfur": 400, "gems": 400, "crystal": 400}
    TRADE_LOT = {"wood": 5, "sulfur": 2, "gems": 2, "crystal": 2}

    def _open_trading_post(self, title=None, text=None):
        lore = self.assets.lore.get("trading_post", {})
        title = title or lore.get("name", "Trading Post")
        body = (text or lore.get("lore", "")) + f"  You hold {self.resources['gold']:,} Gold. Buy at full price, sell at half."
        choices = []
        for r in ("wood", "sulfur", "gems", "crystal"):
            n, pr = self.TRADE_LOT[r], self.TRADE_PRICE[r]
            choices.append((f"trade:buy:{r}", f"Buy {n} {r.title()} ({n * pr:,}g)"))
        for r in ("wood", "sulfur", "gems", "crystal"):
            n, pr = self.TRADE_LOT[r], self.TRADE_PRICE[r]
            choices.append((f"trade:sell:{r}", f"Sell {n} {r.title()} (+{n * pr // 2:,}g)"))
        choices.append(("ok", "Leave"))
        self.ui.open_choice_modal(title, body, "Marketplace", choices, kind="trade", cols=3)

    def _trade(self, mode, r):
        n, pr = self.TRADE_LOT[r], self.TRADE_PRICE[r]
        if mode == "buy":
            if self.resources["gold"] < n * pr:
                self.audio.play_sfx("ui_denied")
                self.ui.set_status("Not enough Gold for that purchase.", 3.0)
                return
            self.resources["gold"] -= n * pr
            self.resources[r] += n
            self.ui.set_status(f"Bought {n} {r.title()} for {n * pr:,} Gold.", 3.0)
        else:
            if self.resources[r] < n:
                self.audio.play_sfx("ui_denied")
                self.ui.set_status(f"You have fewer than {n} {r.title()} to sell.", 3.0)
                return
            self.resources[r] -= n
            self.resources["gold"] += n * pr // 2
            self.ui.set_status(f"Sold {n} {r.title()} for {n * pr // 2:,} Gold.", 3.0)
        self.audio.play_sfx("pickup_gold")
        self._open_trading_post()

    def _open_skill_modal(self):
        """Level-up dialog: pick one of three Disciplines (Basic -> Advanced -> Expert)."""
        h = self.hero
        offer = h.skill_offer()
        if not offer:                      # everything is Expert already: the pick is forfeited
            h.pending_picks = 0
            return
        self.audio.play_sfx("pickup_artifact", 0.5)
        lines, choices = [], []
        for i, key in enumerate(offer, 1):
            nxt = h.skill_rank(key) + 1
            lines.append(f"[{i}] {skilllib.skill_name(key)} ({skilllib.rank_name(nxt)}): {skilllib.describe(key, nxt)}")
            choices.append((f"skill:{key}", f"{i}. {skilllib.skill_name(key)} - {skilllib.rank_name(nxt)}"))
        self.ui.open_choice_modal(
            f"Level {h.level}: Choose a Discipline",
            " ".join(lines),
            f"{h.name} - Attack {h.total_attack}, Defense {h.total_defense}, Power {h.total_spell_power}, Knowledge {h.total_knowledge}",
            choices, kind="skill")

    def _open_kingdom_overview(self):
        total, _rows = mineslib.kingdom_income(self.game_map.objects, self.towns, self.hero)
        self.audio.play_sfx("ui_click", 0.55)
        self.ui.open_info_modal(
            f"Kingdom Overview - Month {self.calendar['month']}, Week {self.calendar['week']}, Day {self.calendar['day']}",
            mineslib.overview_text(self.game_map, self.towns, self.hero, self.assets.lore),
            "Daily income: " + (mineslib.format_income(total) or "none"))

    def _open_hero_sheet(self):
        h = self.hero
        lines = skilllib.sheet_lines(h.skills)
        body = (" ".join(lines) if lines else "No Disciplines learned yet: every new level grants a choice of three.")
        self.ui.open_info_modal(
            f"{h.name}, {h.title}",
            f"Level {h.level} ({h.xp:,}/{h.xp_next:,} XP). Attack {h.total_attack}, Defense {h.total_defense}, Spell Power {h.total_spell_power}, "
            f"Knowledge {h.total_knowledge}, Luck {h.total_luck:+d}. Disciplines: {body}  Artifacts: "
            + (", ".join(h.artifacts) if h.artifacts else "none") + " ([I] opens the Inventory).",
            "Hero Sheet")

    def _pick_up_artifact_object(self, obj, aid, tile, title, visit_txt):
        art = artlib.get(aid)
        if not artlib.can_carry(self.hero.equipment, self.hero.backpack, aid):
            self.audio.play_sfx("ui_denied")
            self.ui.open_info_modal(art["name"], f"Your backpack is full ({artlib.backpack_size()} artifacts). "
                                    "Open the Inventory [I], take something off... or leave something behind, then come back for it.",
                                    "Backpack Full")
            return
        result = self.hero.pick_up_artifact(aid)
        obj.collected = True
        self.game_map.rebuild_index()
        self.audio.play_sfx("pickup_artifact")
        verb = "Equipped" if result == "worn" else "Packed"
        self.renderer.add_floater(f"{verb} {art['name']}!", tile[0], tile[1], (255, 220, 96))
        where = ("It is worn at once." if result == "worn" else
                 f"Your {artlib.slot_name(art['slot']).lower()} slot is taken, so it goes into the backpack. Press [I] to change gear.")
        self.ui.open_info_modal(art["name"], f"{visit_txt} {where} ({artlib.format_mods(art['mods'])})",
                                "Artifact Acquired - " + art["rarity"].title())

    def _claim_drop(self, obj, lines):
        """A routed neutral stack may drop an artifact (payload 'drop' = artifact id)."""
        aid = obj.payload.get("drop")
        if not aid or not artlib.exists(aid):
            return None
        art = artlib.get(aid)
        if not artlib.can_carry(self.hero.equipment, self.hero.backpack, aid):
            lines.append(f"Among the spoils lies the {art['name']}, but your backpack is full and you must leave it.")
            return None
        result = self.hero.pick_up_artifact(aid)
        lines.append(f"Among the spoils you find the {art['name']} ({artlib.format_mods(art['mods'])})! "
                     + ("You put it on at once." if result == "worn" else "It goes into your backpack."))
        self.renderer.add_floater(f"{art['name']}!", self.hero.gx, self.hero.gy, (255, 220, 96))
        return aid

    def _open_inventory(self):
        self.hero.stop_movement()
        self.audio.play_sfx("ui_click", 0.55)
        self.inventory_screen = InventoryScreen(self.assets, self.audio, self.hero)

    def _close_inventory(self):
        self.inventory_screen = None
        self.ui.set_status("Gear updated. [I] reopens the Inventory.", 3.0)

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
            if obj.obj_type.startswith("creature_") and obj.payload.get("count"):
                status = f" — {obj.payload['count']} in the pack — Threat: {self._threat_for(obj)}"
            elif obj.obj_type == "castle" and obj.obj_id in self.towns:
                tw = self.towns[obj.obj_id]
                status = f" — {len(tw.built)} buildings, +{tw.income():,} Gold/day — ride in to manage"
            elif mineslib.is_mine(obj.obj_type):
                state, txt = mineslib.mine_status(self.game_map, obj, self.assets.lore)
                status = f" — {state.title()} ({txt})"
            elif obj.visited:
                status = " — Visited"
            elif obj.trigger_tiles:
                status = " — Interactive"
            self.ui.inspect_info = (title, f"{cat}{status}", lore.get("lore", ""))
        else:
            t = self.game_map.get_terrain(gx, gy)
            if t == TERRAIN_WATER:
                self.ui.inspect_info = ("Coastal Waters", "Impassable Sea", f"Deep sunlit waters surrounding the {self.game_map.name}.")
            elif t == TERRAIN_ROAD:
                self.ui.inspect_info = ("King's Cobblestone Road", "Walkable — Road Speed Bonus", "Well-laid stone road reducing hero movement cost by 25%.")
            elif t == 3:
                self.ui.inspect_info = ("Sunscorch Sands", "Walkable Desert", "Wind-rippled dunes: slow going for foot-soldiers, but passable for any rider.")
            else:
                self.ui.inspect_info = ("Valenhold Grasslands", "Walkable Meadow", "Verdant clover meadow easy for mounted knights to traverse.")

    def _handle_map_left_click(self, pos):
        if self.hero.moving:
            self.hero.stop_movement()
            return
        tile = self._screen_to_tile(pos)
        if tile is None:
            return
        creature = self._creature_at(tile)
        if creature is not None:
            self._click_creature(creature)
            return
        self.pending_attack = None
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
            self._ride_preview()
            return

        path = find_path(self.game_map, start, target)
        if not path:
            self.audio.play_sfx("ui_denied", 0.5)
            self.ui.set_status("No navigable path to that location.", 2.2)
            return

        self.audio.play_sfx("ui_click", 0.40)
        self.preview_attack = None
        self.preview_goal = target
        self.preview_path = path
        self.preview_costs = compute_path_costs(self.game_map, start, path)

    def handle_events(self):
        if self.newgame_screen is not None:
            scale = LW / float(self.screen_size[0])
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                elif self.newgame_screen is not None:
                    self.newgame_screen.handle_event(ev, scale)
                    if self.newgame_screen.done:
                        self._finish_setup()
            return
        if self.inventory_screen is not None:
            scale = LW / float(self.screen_size[0])
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                else:
                    self.inventory_screen.handle_event(ev, scale)
                    if self.inventory_screen is not None and self.inventory_screen.done:
                        self._close_inventory()
            return
        if self.town_screen is not None:
            scale = LW / float(self.screen_size[0])
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                elif self.town_screen is not None:
                    self.town_screen.handle_event(ev, scale)
                    if self.town_screen.done:
                        self._close_town()
            return
        if self.combat is not None:
            scale = LW / float(self.screen_size[0])
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                else:
                    self.combat.handle_event(ev, scale)
            if self.combat is not None and self.combat.done:
                self._end_combat()
            return
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False

            elif ev.type == pygame.KEYDOWN:
                if self.ui.modal is not None:
                    if self.ui.modal["kind"] == "skill":
                        # number keys pick a discipline; the pick cannot be skipped
                        idx = ev.key - pygame.K_1
                        choices = self.ui.modal["choices"]
                        if 0 <= idx < len(choices):
                            self._handle_ui_action(choices[idx][0])
                    elif ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                        if self.ui.modal["kind"] != "chest":
                            self._handle_ui_action("ok")
                    continue

                if ev.key == pygame.K_ESCAPE:
                    self._handle_ui_action("menu")
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):
                    self._handle_ui_action("end_turn")
                elif ev.key == pygame.K_SPACE:
                    if self.preview_path and not self.hero.moving:
                        self._ride_preview()
                    elif not self.hero.moving:
                        self._trigger_arrival((self.hero.gx, self.hero.gy))
                elif ev.key == pygame.K_g:
                    self._handle_ui_action("toggle_grid")
                elif ev.key == pygame.K_w and (ev.mod & pygame.KMOD_CTRL):
                    self.show_walkability = not self.show_walkability
                elif ev.key == pygame.K_k:
                    self._open_hero_sheet()
                elif ev.key == pygame.K_i:
                    self._open_inventory()
                elif ev.key == pygame.K_o:
                    self._open_kingdom_overview()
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
                elif ev.key == pygame.K_F2:
                    self._switch_stage()
                elif ev.key == pygame.K_F3:
                    self.open_setup()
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
        if self.newgame_screen is not None:
            self.newgame_screen.update(dt)
            return
        if self.inventory_screen is not None:
            self.inventory_screen.update(dt)
            return
        if self.town_screen is not None:
            self.town_screen.update(dt)
            return
        if self.combat is not None:
            self.combat.update(dt)
            return
        self.ui.update(dt)
        self.renderer.update(dt)

        # v0.06: a pending level-up pick opens the Disciplines dialog as soon as no other dialog is up
        if self.ui.modal is None and self.hero.pending_picks > 0:
            self._open_skill_modal()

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
            # Ride-to-attack: engage the targeted monster once the hero has stopped beside it
            if self.pending_attack is not None and not self.hero.moving and not self.hero.move_queue:
                tgt, self.pending_attack = self.pending_attack, None
                tx, ty = tgt.blocked_tiles[0]
                if not tgt.collected and max(abs(self.hero.gx - tx), abs(self.hero.gy - ty)) <= 1:
                    self._offer_battle(tgt)
            if out_of_mp:
                self.audio.play_sfx("ui_denied", 0.45)
                self.ui.set_status(f"{self.hero.name} is out of movement points! Press [Enter] to End Turn.", 4.5)

    def render(self):
        if self.newgame_screen is not None:
            self.newgame_screen.draw(self.screen)
            pygame.display.flip()
            return
        if self.inventory_screen is not None:
            self.inventory_screen.draw(self.screen)
            pygame.display.flip()
            return
        if self.town_screen is not None:
            self.town_screen.draw(self.screen)
            pygame.display.flip()
            return
        if self.combat is not None:
            self.combat.draw(self.screen)
            pygame.display.flip()
            return
        self.renderer.render_world(
            self.screen, self.ui.viewport_rect, self.game_map, self.hero,
            self.cam_x, self.cam_y, self.elapsed,
            hover_tile=self.hover_tile,
            preview_path=self.preview_path,
            preview_costs=self.preview_costs,
            show_grid=self.show_grid,
            show_walkability=self.show_walkability,
        )
        self.ui.income = mineslib.kingdom_income(self.game_map.objects, self.towns, self.hero)[0]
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
