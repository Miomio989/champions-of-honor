"""Tests for the v0.08 artifacts / equipment system (rules, hero totals, save migration, engine run)."""
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game import artifacts as art
from game.hero import Hero


class TestArtifactData(unittest.TestCase):
    def test_data_is_consistent(self):
        data = art.load()
        slots = set(data["slots"])
        self.assertEqual(set(art.slot_order()), slots)
        for aid, a in data["artifacts"].items():
            self.assertIn(a["slot"], slots, aid)
            self.assertIn(a["rarity"], art.RARITY_COLORS, aid)
            self.assertTrue(a["mods"], aid)
            for k in a["mods"]:
                self.assertIn(k, art.MOD_LABELS, aid)
        for sid, s in data["sets"].items():
            for p in s["pieces"]:
                self.assertTrue(art.exists(p), sid)

    def test_every_artifact_has_an_icon(self):
        from game.inventory_ui import STYLE, GLYPHS
        for aid in art.all_ids():
            self.assertIn(aid, STYLE)
            self.assertIn(art.get(aid)["slot"], GLYPHS)


class TestRelicCaches(unittest.TestCase):
    def test_caches_are_reachable_and_valid_on_both_stages(self):
        from game.map_data import GameMap
        from game.pathfinding import find_path
        for stage in ("valenhold", "desert"):
            gm = GameMap(stage)
            caches = [o for o in gm.objects if o.obj_type == "relic_cache"]
            self.assertGreaterEqual(len(caches), 2, stage)
            for o in caches:
                self.assertTrue(art.exists(o.payload["artifact_id"]), o.obj_id)
                self.assertTrue(find_path(gm, gm.hero_start, o.trigger_tiles[0]), f"{stage}:{o.obj_id} unreachable")

    def test_every_artifact_can_be_found(self):
        """Every artifact is placed somewhere: a map pickup, a relic cache or a monster drop."""
        from game.map_data import GameMap
        found = set()
        for stage in ("valenhold", "desert"):
            for o in GameMap(stage).objects:
                for k in ("artifact_id", "drop"):
                    if k in o.payload:
                        found.add(o.payload[k])
        self.assertEqual(found, set(art.all_ids()))


class TestEquipRules(unittest.TestCase):
    def test_acquire_equip_swap_unequip(self):
        eq, bp = {}, []
        self.assertEqual(art.acquire(eq, bp, "ironbrow_helm"), "worn")
        self.assertEqual(art.acquire(eq, bp, "clear_thought_circlet"), "pack")
        ok, _ = art.equip(eq, bp, "clear_thought_circlet")
        self.assertTrue(ok)
        self.assertEqual(eq["helm"], "clear_thought_circlet")
        self.assertEqual(bp, ["ironbrow_helm"])
        ok, _ = art.unequip(eq, bp, "helm")
        self.assertTrue(ok)
        self.assertNotIn("helm", eq)
        self.assertFalse(art.unequip(eq, bp, "helm")[0])

    def test_full_backpack(self):
        eq, bp = {"helm": "ironbrow_helm"}, ["tusk_mace"] * art.backpack_size()
        self.assertEqual(art.acquire(eq, bp, "clear_thought_circlet"), "full")
        self.assertFalse(art.unequip(eq, bp, "helm")[0])
        self.assertEqual(art.acquire(eq, bp, "courier_boots"), "worn")   # free slot: no pack space needed

    def test_set_bonus_tiers(self):
        eq = {"armor": "lionheart_cuirass"}
        self.assertEqual(art.bonuses(eq), {"attack": 1, "defense": 2})
        eq["shield"] = "lion_shield"
        self.assertEqual(art.bonuses(eq)["defense"], 2 + 3 + 1)            # two pieces: +1 Defense
        eq["helm"] = "ironbrow_helm"
        b = art.bonuses(eq)
        self.assertEqual((b["attack"], b["defense"]), (1 + 2, 2 + 3 + 2 + 2))  # full set replaces the 2-piece tier


class TestHeroTotals(unittest.TestCase):
    def test_totals_and_movement(self):
        h = Hero()
        base_mp, base_atk = h.max_mp, h.attack
        h.pick_up_artifact("oathkeeper_blade")
        h.pick_up_artifact("courier_boots")
        h.pick_up_artifact("warden_signet")
        h.pick_up_artifact("dawn_orb_pendant")
        self.assertEqual(h.total_attack, base_atk + 2)
        self.assertEqual(h.attack, base_atk)               # base stays untouched
        self.assertEqual(h.max_mp, base_mp + 300)
        self.assertEqual(h.total_luck, 1)
        self.assertEqual(h.daily_gold_bonus, 250)
        self.assertEqual(h.max_mana, h.knowledge * 10 + 20)
        self.assertEqual(h.total_spell_power, h.spell_power + 1)

    def test_equipping_boots_grants_movement_today(self):
        h = Hero()
        h.pick_up_artifact("swift_hours_ring")
        h.unequip_artifact("ring")
        mp = h.mp
        h.equip_artifact("swift_hours_ring")
        self.assertEqual(h.mp, mp + 200)
        h.unequip_artifact("ring")
        self.assertEqual(h.mp, mp)

    def test_roundtrip_and_battle_stats(self):
        from game.combat import hero_battle_stats
        h = Hero()
        h.pick_up_artifact("lion_shield")
        h.pick_up_artifact("ironbrow_helm")
        h.pick_up_artifact("tusk_mace")
        h.equip_artifact("tusk_mace")
        d = h.to_dict()
        h2 = Hero()
        h2.from_dict(d)
        self.assertEqual(h2.equipment, h.equipment)
        self.assertEqual(h2.backpack, h.backpack)
        st = hero_battle_stats(h2)
        self.assertEqual(st["attack"], h2.attack + 3)
        self.assertEqual(st["defense"], h2.defense + 3 + 2 + 1)   # shield + helm + 2-piece Lionheart bonus

    def test_v07_save_migration(self):
        """An old save stored artifact names and had the stats baked into the base values."""
        h = Hero()
        h.from_dict({"attack": 3, "defense": 7, "artifacts": ["Cuirass of the Lionheart", "Lion Crest Shield", "Unknown Thing"]})
        self.assertEqual((h.attack, h.defense), (2, 2))            # the baked-in +1/+2 and +0/+3 are taken back out
        self.assertEqual(h.equipment, {"armor": "lionheart_cuirass", "shield": "lion_shield"})
        self.assertEqual(h.total_attack, 3)
        self.assertEqual(h.total_defense, 2 + 2 + 3 + 1)           # + the 2-piece Lionheart Regalia bonus


class TestEngineArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.engine import ChampionsEngine
        cls.engine = ChampionsEngine()

    def _obj(self, oid):
        return next(o for o in self.engine.game_map.objects if o.obj_id == oid)

    def test_meadow_artifact_pickup_and_inventory_screen(self):
        import pygame
        e = self.engine
        e.reset_world()
        o = self._obj("artifact_cuirass")
        e.hero.gx, e.hero.gy = o.trigger_tiles[0]
        e._trigger_arrival(o.trigger_tiles[0])
        self.assertTrue(o.collected)
        self.assertEqual(e.hero.equipment.get("armor"), "lionheart_cuirass")
        self.assertEqual(e.hero.attack, 2)                       # base unchanged, the cuirass is worn
        self.assertEqual(e.hero.total_attack, 3)
        e.ui.close_modal()
        e._handle_ui_action("inventory")
        self.assertIsNotNone(e.inventory_screen)
        e.inventory_screen.do(("select", ("slot", "armor")))
        e.inventory_screen.do(("toggle",))                       # take it off
        self.assertEqual(e.hero.backpack, ["lionheart_cuirass"])
        self.assertEqual(e.hero.total_attack, 2)
        e.inventory_screen.do(("toggle",))                       # selection followed it into the pack: wear again
        self.assertEqual(e.hero.equipment["armor"], "lionheart_cuirass")
        e.render()
        e.inventory_screen.do(("close",))
        e._close_inventory()
        self.assertIsNone(e.inventory_screen)

    def test_second_cuirass_goes_to_pack_and_full_pack_refuses(self):
        e = self.engine
        e.set_stage("desert")
        e.hero.pick_up_artifact("lionheart_cuirass")
        o = self._obj("art_cuirass")
        e._trigger_arrival(o.trigger_tiles[0])
        self.assertEqual(e.hero.backpack, ["resolve_plate"])
        e.ui.close_modal()
        e.hero.backpack = ["tusk_mace"] * art.backpack_size()
        o2 = self._obj("art_shield")
        e.hero.pick_up_artifact("ironbrow_helm")
        e.hero.equipment["shield"] = "lion_shield"
        e._trigger_arrival(o2.trigger_tiles[0])
        self.assertFalse(o2.collected)                           # nowhere to put it
        e.ui.close_modal()
        e.set_stage("valenhold")

    def test_monster_drop(self):
        e = self.engine
        e.reset_world()
        e.set_stage("desert")
        o = self._obj("creature_dune_brute")
        self.assertEqual(o.payload["drop"], "tusk_mace")
        lines = []
        self.assertEqual(e._claim_drop(o, lines), "tusk_mace")
        self.assertEqual(e.hero.equipment["weapon"], "tusk_mace")
        self.assertTrue(lines)
        e.set_stage("valenhold")

    def test_quicksave_keeps_gear(self):
        e = self.engine
        e.reset_world()
        e.hero.pick_up_artifact("courier_boots")
        e.hero.pick_up_artifact("ironbrow_helm")
        e._handle_ui_action("quicksave")
        e.hero.equipment.clear()
        e._handle_ui_action("quickload")
        self.assertEqual(set(e.hero.equipment.values()), {"courier_boots", "ironbrow_helm"})
        try:
            os.remove(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saves", "quicksave.json"))
        except OSError:
            pass


if __name__ == "__main__":
    unittest.main()
