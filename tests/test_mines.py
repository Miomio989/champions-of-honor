"""v0.07 resource mines: data, placement / reachability, guards, income and persistence (headless)."""
import json
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game import mines as M
from game.map_data import GameMap
from game.pathfinding import find_path

try:
    import pygame
except ImportError:  # pragma: no cover
    pygame = None


class MineData(unittest.TestCase):
    def test_every_mine_has_art_lore_and_a_valid_resource(self):
        with open(os.path.join(ROOT, "assets", "sprites", "structures", "structures_meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        with open(os.path.join(ROOT, "data", "objects_lore.json"), encoding="utf-8") as f:
            lore = json.load(f)
        for key, info in M.load_mines().items():
            self.assertIn(key, meta, key)
            self.assertTrue(os.path.exists(os.path.join(ROOT, "assets", "sprites", "structures", meta[key]["file"])))
            self.assertIn(key, lore, key)
            self.assertIn(info["resource"], M.RES_ORDER)
            self.assertGreater(info["daily"], 0)

    def test_mine_types_cover_every_resource(self):
        self.assertEqual({v["resource"] for v in M.load_mines().values()}, set(M.RES_ORDER))


class MinePlacement(unittest.TestCase):
    def check_stage(self, stage):
        gm = GameMap(stage)
        found = [o for o in gm.objects if M.is_mine(o.obj_type)]
        self.assertGreaterEqual(len(found), 4)
        kinds = {o.obj_type for o in found}
        self.assertTrue({"sawmill", "sulfur_pit", "gem_quarry", "crystal_cavern"} <= kinds)
        start = tuple(gm.hero_start)
        for o in found:
            self.assertTrue(o.trigger_tiles, o.obj_id)
            tile = o.trigger_tiles[0]
            self.assertTrue(gm.is_walkable(*tile), f"{o.obj_id}: trigger tile {tile} is not walkable")
            self.assertTrue(find_path(gm, start, tile), f"{o.obj_id}: unreachable from the hero start")
            gid = o.payload.get("guard")
            if gid:
                self.assertTrue(any(c.obj_id == gid for c in gm.objects), f"{o.obj_id}: missing guard {gid}")
        ids = [o.obj_id for o in gm.objects]
        self.assertEqual(len(ids), len(set(ids)))

    def test_meadow(self):
        self.check_stage("valenhold")

    def test_desert(self):
        self.check_stage("desert")

    def test_desert_far_mines_are_guarded(self):
        gm = GameMap("desert")
        guarded = [o for o in gm.objects if M.is_mine(o.obj_type) and o.payload.get("guard")]
        self.assertGreaterEqual(len(guarded), 3)


class MineRules(unittest.TestCase):
    def setUp(self):
        self.gm = GameMap("desert")
        self.by_id = {o.obj_id: o for o in self.gm.objects}

    def test_unclaimed_mines_pay_nothing(self):
        self.assertEqual(sum(M.mine_income(self.gm.objects).values()), 0)

    def test_claim_free_mine_and_income(self):
        saw = self.by_id["sawmill_d"]
        self.assertEqual(M.claim(self.gm, saw), "claimed")
        self.assertEqual(M.claim(self.gm, saw), "owned")
        inc = M.mine_income(self.gm.objects)
        self.assertEqual(inc["wood"], 2)
        self.assertEqual(inc["gold"], 0)

    def test_guard_blocks_claim_until_defeated(self):
        mine = self.by_id["gem_quarry_d"]
        self.assertEqual(M.claim(self.gm, mine), "guarded")
        self.assertFalse(mine.claimed)
        self.assertIsNotNone(M.guard_of(self.gm, mine))
        self.by_id["creature_dune_brute"].collected = True       # the stack was destroyed
        self.assertEqual(M.claim(self.gm, mine), "claimed")
        self.assertEqual(M.mine_income(self.gm.objects)["gems"], 1)

    def test_gold_mine_payload_override_and_total(self):
        gold = self.by_id["gold_mine_d"]
        self.by_id["creature_sand_squid"].collected = True
        M.claim(self.gm, gold)
        self.assertEqual(M.mine_income(self.gm.objects)["gold"], 1000)
        gold.payload["daily_gold"] = 1500
        self.assertEqual(M.mine_income(self.gm.objects)["gold"], 1500)
        total, rows = M.kingdom_income(self.gm.objects)
        self.assertEqual(total["gold"], 1500)
        self.assertEqual(rows, [("Gold Mine", "gold", 1500)])

    def test_format_income(self):
        self.assertEqual(M.format_income({"gold": 1000, "wood": 2, "gems": 0}), "+1,000 Gold, +2 Wood")


@unittest.skipIf(pygame is None, "pygame not installed")
class EngineMines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.engine import ChampionsEngine
        cls.engine = ChampionsEngine()

    def setUp(self):
        self.e = self.engine
        self.e.set_stage("desert")
        self.by_id = {o.obj_id: o for o in self.e.game_map.objects}

    def tearDown(self):
        self.e.set_stage("valenhold")
        from game.save_load import QUICKSAVE_FILE
        if os.path.exists(QUICKSAVE_FILE):
            os.remove(QUICKSAVE_FILE)

    def test_visit_claim_and_dawn_income(self):
        e = self.e
        saw = self.by_id["sawmill_d"]
        e._trigger_arrival(saw.trigger_tiles[0])
        self.assertTrue(saw.claimed)
        self.assertIsNotNone(e.ui.modal)
        e.ui.close_modal()
        wood = e.resources["wood"]
        e._end_turn()
        self.assertEqual(e.resources["wood"], wood + 2)
        e._end_turn()
        self.assertEqual(e.resources["wood"], wood + 4)
        e.render()

    def test_guarded_mine_refuses_the_banner(self):
        e = self.e
        mine = self.by_id["sulfur_pit_d"]
        e._trigger_arrival(mine.trigger_tiles[0])
        self.assertFalse(mine.claimed)
        self.assertEqual(e.ui.modal["subtitle"], "Guarded Mine")
        e.ui.close_modal()
        e._inspect_tile(mine.trigger_tiles[0])
        self.assertIn("Guarded", e.ui.inspect_info[1])
        sulfur = e.resources["sulfur"]
        e._end_turn()
        self.assertEqual(e.resources["sulfur"], sulfur)

    def test_all_mines_income_and_save_load(self):
        e = self.e
        for oid in ("creature_sand_squid", "creature_dune_brute", "creature_emerald_basilisk", "creature_prism_unicorn"):
            self.by_id[oid].collected = True
        e.game_map.rebuild_index()
        for o in self.by_id.values():
            if M.is_mine(o.obj_type):
                e._trigger_arrival(o.trigger_tiles[0])
                e.ui.close_modal()
                self.assertTrue(o.claimed, o.obj_id)
        before = dict(e.resources)
        e._end_turn()
        self.assertEqual(e.resources["gold"] - before["gold"], 1000)
        for k in ("wood", "sulfur", "gems", "crystal"):
            self.assertGreater(e.resources[k], before[k], k)
        e._handle_ui_action("quicksave")
        for o in self.by_id.values():
            o.claimed = False
        e._handle_ui_action("quickload")
        self.assertTrue(self.by_id["sawmill_d"].claimed)
        self.assertTrue(self.by_id["crystal_cavern_d"].claimed)
        e.render()

    def test_flag_offsets_loaded_from_meta(self):
        sp = self.e.assets.get_sprite("structures", "sawmill")
        self.assertEqual((sp.flag_x, sp.flag_y), (-30, 104))
        gm = self.e.assets.get_sprite("structures", "gold_mine")
        self.assertEqual((gm.flag_x, gm.flag_y), (-4, 96))

    def test_kingdom_overview_hotkey_and_hud_income(self):
        e = self.e
        self.by_id["sawmill_d"].claimed = True
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_o, mod=0))
        e.handle_events()
        self.assertIsNotNone(e.ui.modal)
        self.assertTrue(e.ui.modal["title"].startswith("Kingdom Overview"))
        self.assertIn("+2 Wood", e.ui.modal["subtitle"])
        self.assertIn("Sawmill", e.ui.modal["body"])
        self.assertIn("[!] Gem Quarry", e.ui.modal["body"])       # guarded mine is listed with its guard
        e.render()
        self.assertEqual(e.ui.income["wood"], 2)
        e.ui.close_modal()

    def test_overview_text_counts_flagged_mines(self):
        gm = GameMap("desert")
        txt = M.overview_text(gm)
        self.assertIn("0 of 5 flagged", txt)
        self.assertIn("no income yet", txt)
        next(o for o in gm.objects if o.obj_id == "sawmill_d").claimed = True
        self.assertIn("1 of 5 flagged", M.overview_text(gm))


if __name__ == "__main__":
    unittest.main()
