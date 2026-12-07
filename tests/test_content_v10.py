"""v0.10 content: four new neutral creatures, three new adventure buildings, hero roster."""
import json
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from game import mapgen                   # noqa: E402
from game.map_data import GameMap         # noqa: E402

NEW_CREATURES = ("bramble_treant", "cinder_hound", "dusk_harrier", "sunbaked_colossus")
NEW_BUILDINGS = ("scholar_tower", "stables", "war_memorial")


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class TestNewCreatures(unittest.TestCase):
    def test_data_sprites_lore(self):
        cr = load("data/creatures.json")
        meta = load("assets/sprites/creatures/creatures_meta.json")
        lore = load("data/objects_lore.json")
        for k in NEW_CREATURES:
            self.assertIn(k, cr)
            for field in ("attack", "defense", "min_dmg", "max_dmg", "hp", "speed", "initiative", "cost", "xp", "gold_drop", "desc"):
                self.assertIn(field, cr[k], (k, field))
            self.assertLessEqual(cr[k]["min_dmg"], cr[k]["max_dmg"])
            self.assertIn(cr[k]["sprite"], meta)
            self.assertTrue(os.path.exists(os.path.join("assets", "sprites", "creatures", meta[cr[k]["sprite"]]["file"])))
            self.assertIn("creature_" + k, lore)
            self.assertIn(k, mapgen.CREATURE_BIOMES)

    def test_power_ordering_follows_tier(self):
        self.assertLess(mapgen.unit_power("cinder_hound"), mapgen.unit_power("bramble_treant"))
        self.assertLess(mapgen.unit_power("bramble_treant"), mapgen.unit_power("sunbaked_colossus"))

    def test_new_creatures_show_up_as_guards(self):
        seen = set()
        for seed in range(1, 13):
            for biome in mapgen.BIOMES:
                for o in GameMap("random", {"seed": seed, "size": "small", "biome": biome}).objects:
                    if o.obj_type.startswith("creature_"):
                        seen.add(o.payload["ukey"])
        for k in NEW_CREATURES:
            self.assertIn(k, seen, k)

    def test_biome_rules_hold(self):
        for seed in range(1, 6):
            for o in GameMap("random", {"seed": seed, "size": "medium", "biome": "desert"}).objects:
                if o.obj_type.startswith("creature_"):
                    self.assertIn("desert", mapgen.CREATURE_BIOMES[o.payload["ukey"]])


class TestNewBuildings(unittest.TestCase):
    def test_assets_and_lore(self):
        meta = load("assets/sprites/structures/structures_meta.json")
        lore = load("data/objects_lore.json")
        for k in NEW_BUILDINGS:
            self.assertIn(k, meta)
            self.assertTrue(os.path.exists(os.path.join("assets", "sprites", "structures", meta[k]["file"])))
            self.assertIn(k, lore)
            self.assertIn(k, mapgen.FOOTPRINTS)
            self.assertIn(k, mapgen.ROAD_TYPES)

    def test_placement(self):
        for seed in (1, 2, 3):
            kinds = [o.obj_type for o in GameMap("random", {"seed": seed, "size": "medium", "biome": "meadow"}).objects]
            for k in NEW_BUILDINGS:
                self.assertIn(k, kinds, (seed, k))

    def test_stables_in_home_zone(self):
        for seed in (1, 2, 3):
            gm = GameMap("random", {"seed": seed, "size": "medium", "biome": "mixed"})
            self.assertTrue(any(o.obj_type == "stables" and o.payload["zone"] == 0 for o in gm.objects), seed)


try:
    import pygame  # noqa: F401
except ImportError:      # pragma: no cover
    pygame = None


@unittest.skipIf(pygame is None, "pygame not installed")
class TestEngineBuildings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.engine import ChampionsEngine
        cls.e = ChampionsEngine(stage="random", map_spec={"seed": 5, "size": "medium", "biome": "mixed"}, show_setup=False)

    def find(self, otype):
        o = next(o for o in self.e.game_map.objects if o.obj_type == otype)
        o.payload.pop("guard", None)          # the guard is tested elsewhere
        o.visited = False
        return o

    def visit(self, o):
        self.e._trigger_arrival(o.trigger_tiles[0])
        self.assertIsNotNone(self.e.ui.modal)
        self.e.ui.close_modal()

    def test_scholar_teaches_once(self):
        e = self.e
        o = self.find("scholar_tower")
        e.hero.skills = {}
        self.visit(o)
        self.assertEqual(sum(e.hero.skills.values()), 1)
        self.visit(o)
        self.assertEqual(sum(e.hero.skills.values()), 1)

    def test_scholar_with_everything_expert(self):
        from game import skills
        e = self.e
        o = self.find("scholar_tower")
        e.hero.skills = {k: 3 for k in skills.skill_keys()}
        self.visit(o)
        self.assertFalse(o.visited)

    def test_stables_weekly(self):
        e = self.e
        o = self.find("stables")
        e.hero.mp = 100
        self.visit(o)
        self.assertEqual(e.hero.mp, 100 + e.STABLES_BONUS)
        self.visit(o)
        self.assertEqual(e.hero.mp, 100 + e.STABLES_BONUS)
        e.calendar["day"] = 7
        e._end_turn()
        self.assertFalse(o.visited)

    def test_memorial_gives_xp_once(self):
        e = self.e
        o = self.find("war_memorial")
        xp = e.hero.xp
        self.visit(o)
        gain = e.MEMORIAL_XP[o.payload["zone"]]
        self.assertEqual(e.hero.xp, xp + gain)
        self.visit(o)
        self.assertEqual(e.hero.xp, xp + gain)

    def test_guarded_building_refuses(self):
        e = self.e
        for o in e.game_map.objects:
            if o.obj_type in NEW_BUILDINGS and o.payload.get("guard"):
                o.visited = False
                e._trigger_arrival(o.trigger_tiles[0])
                self.assertFalse(o.visited)
                self.assertEqual(e.ui.modal["subtitle"], "Guarded")
                e.ui.close_modal()
                return
        self.skipTest("no guarded new building on this seed")

    def test_renders_with_new_sprites(self):
        self.e.render()


if __name__ == "__main__":
    unittest.main()
