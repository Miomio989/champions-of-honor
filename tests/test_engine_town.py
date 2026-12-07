"""End-to-end headless test: ride into the Fortress, build, recruit, end the day, save/load.
Skipped automatically when pygame is not installed."""
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import pygame
except ImportError:  # pragma: no cover
    pygame = None


@unittest.skipIf(pygame is None, "pygame not installed")
class EngineTown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.engine import ChampionsEngine
        cls.engine = ChampionsEngine()

    def setUp(self):
        self.e = self.engine
        self.e.reset_world()
        self.castle = next(o for o in self.e.game_map.objects if o.obj_type == "castle")

    def click(self, rect):
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
        self.e.handle_events()

    def hot(self, kind, *args):
        return next(r for r, a in self.e.town_screen._hot if a[:1 + len(args)] == (kind,) + args)

    def test_full_town_flow(self):
        e = self.e
        e.hero.mana = 0
        e._trigger_arrival(self.castle.trigger_tiles[0])
        self.assertIsNotNone(e.town_screen)
        self.assertEqual(e.hero.mana, 10)
        e.render()
        e.town_screen.render(pygame.Surface((1280, 720)))
        # build the Marchwarden Range through the UI
        e.town_screen.do(("select", "archery_range"))
        e.render()
        gold = e.resources["gold"]
        self.click(self.hot("build", "archery_range"))
        self.assertTrue(e.town_screen.town.has("archery_range"))
        self.assertEqual(e.resources["gold"], gold - 1000)
        # recruit all archers via the UI button
        e.render()
        self.click(self.hot("recruit", "archery_range", 8))
        self.assertIn(["marchwarden_archer", 8], e.hero.army)
        self.assertEqual(e.resources["gold"], gold - 1000 - 800)
        # leave with Escape
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0))
        e.handle_events()
        self.assertIsNone(e.town_screen)

    def test_income_and_weekly_growth(self):
        e = self.e
        town = e.towns[self.castle.obj_id]
        town.avail["barracks"] = 0
        g = e.resources["gold"]
        for _ in range(7):
            e._end_turn()
        self.assertEqual(e.resources["gold"], g + 250 * 7 + sum(
            int(o.payload.get("daily_gold", 1000)) for o in e.game_map.objects if o.claimed and o.obj_type == "gold_mine") * 7)
        self.assertEqual(town.avail["barracks"], 12)
        self.assertFalse(town.built_today)

    def test_save_load_roundtrip(self):
        e = self.e
        town = e.towns[self.castle.obj_id]
        e.resources.update(gold=20000, wood=30, crystal=10)
        town.build("mage_guild", e.resources)
        e.hero.spells.append("mend")
        e._handle_ui_action("quicksave")
        town.built.discard("mage_guild")
        e.hero.spells.remove("mend")
        e._handle_ui_action("quickload")
        self.assertTrue(town.has("mage_guild"))
        self.assertIn("mend", e.hero.spells)
        os.remove(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saves", "quicksave.json"))


if __name__ == "__main__":
    unittest.main()
