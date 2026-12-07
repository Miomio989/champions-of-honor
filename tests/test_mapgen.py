"""Random map generator tests (v0.10): determinism, reachability, zone balance, fairness of the start."""
import os
import sys
import unittest
from collections import deque

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from game import mapgen                                       # noqa: E402
from game.constants import NEIGHBORS_8, TERRAIN_WATER        # noqa: E402
from game.map_data import GameMap                            # noqa: E402

_CACHE = {}


def build(seed=1, size="small", biome="meadow", water="normal", difficulty="normal"):
    key = (seed, size, biome, water, difficulty)
    if key not in _CACHE:
        _CACHE[key] = GameMap("random", {"seed": seed, "size": size, "biome": biome, "water": water, "difficulty": difficulty})
    return _CACHE[key]


def reachable(gm):
    """Hero flood fill with the engine's rules: creatures are beatable, pickups are dead ends."""
    seen = {gm.hero_start}
    dq = deque([gm.hero_start])

    def ok(x, y):
        if not gm.in_bounds(x, y) or gm.is_water(x, y):
            return False
        o = gm.blocked_map.get((x, y))
        return o is None or o.obj_type.startswith("creature_")
    while dq:
        cx, cy = dq.popleft()
        for dx, dy in NEIGHBORS_8:
            q = (cx + dx, cy + dy)
            if q in seen or not ok(*q):
                continue
            if dx and dy and not ok(cx + dx, cy) and not ok(cx, cy + dy):
                continue
            seen.add(q)
            dq.append(q)
    return seen


def guards(gm):
    return [o for o in gm.objects if o.obj_type.startswith("creature_") and o.payload.get("neutral")]


class TestDeterminism(unittest.TestCase):
    def sig(self, gm):
        return (gm.width, gm.name, tuple(map(tuple, gm.terrain)),
                tuple((o.obj_id, o.obj_type, tuple(o.blocked_tiles), tuple(o.trigger_tiles), repr(sorted(o.payload.items())))
                      for o in gm.objects))

    def test_same_seed_same_map(self):
        a = GameMap("random", {"seed": 4242, "size": "small", "biome": "mixed"})
        b = GameMap("random", {"seed": 4242, "size": "small", "biome": "mixed"})
        self.assertEqual(self.sig(a), self.sig(b))

    def test_different_seeds_differ(self):
        self.assertNotEqual(self.sig(build(1)), self.sig(build(2)))

    def test_sizes(self):
        for size, n in mapgen.MAP_SIZES.items():
            self.assertEqual(build(3, size).width, n)

    def test_land_fraction_follows_sea_level(self):
        fr = {}
        for w in ("low", "normal", "high"):
            gm = build(5, "small", "meadow", w)
            land = sum(1 for row in gm.terrain for t in row if t != TERRAIN_WATER)
            fr[w] = land / float(gm.width * gm.height)
        self.assertGreater(fr["low"], fr["normal"])
        self.assertGreater(fr["normal"], fr["high"])


class TestSoundness(unittest.TestCase):
    CASES = [(s, sz, bi) for s in (1, 2, 3, 4) for sz in ("small", "medium") for bi in mapgen.BIOMES]

    def test_everything_reachable_and_on_land(self):
        for seed, size, biome in self.CASES:
            gm = build(seed, size, biome)
            seen = reachable(gm)
            self.assertTrue(gm.is_walkable(*gm.hero_start))
            for o in gm.objects:
                for t in o.blocked_tiles + o.trigger_tiles:
                    self.assertFalse(gm.is_water(*t), (seed, size, biome, o.obj_type, t))
                if o.obj_type.startswith("creature_"):
                    t = o.blocked_tiles[0]
                    self.assertTrue(any((t[0] + dx, t[1] + dy) in seen for dx, dy in NEIGHBORS_8), (seed, size, biome, o.obj_id))
                elif o.trigger_tiles and o.sprite_cat != "nature":
                    self.assertIn(o.trigger_tiles[0], seen, (seed, size, biome, o.obj_type))

    def test_no_overlapping_blocked_tiles(self):
        for seed, size, biome in self.CASES[:12]:
            gm = build(seed, size, biome)
            seen = {}
            for o in gm.objects:
                for t in o.blocked_tiles:
                    self.assertNotIn(t, seen, (seed, size, biome, o.obj_type, seen.get(t)))
                    seen[t] = o.obj_type

    def test_unique_ids_and_valid_sprites(self):
        import json
        for cat, meta in (("structures", "structures_meta.json"), ("pickups", "pickups_meta.json"),
                          ("creatures", "creatures_meta.json")):
            self.assertTrue(os.path.exists(os.path.join("assets", "sprites", cat, meta)))
        metas = {}
        for cat in ("structures", "pickups", "creatures", "nature"):
            with open(os.path.join("assets", "sprites", cat, cat + "_meta.json")) as f:
                metas[cat] = json.load(f)
        for seed, size, biome in self.CASES[:9]:
            gm = build(seed, size, biome)
            ids = [o.obj_id for o in gm.objects]
            self.assertEqual(len(ids), len(set(ids)))
            for o in gm.objects:
                if o.sprite_cat in metas:
                    self.assertIn(o.sprite_key, metas[o.sprite_cat], (o.obj_type, o.sprite_key))

    def test_castle_gate_and_start(self):
        for seed, size, biome in self.CASES[:8]:
            gm = build(seed, size, biome)
            castle = [o for o in gm.objects if o.obj_type == "castle"]
            self.assertEqual(len(castle), 1)
            self.assertTrue(any(t in reachable(gm) for t in castle[0].trigger_tiles))

    def test_guard_links_point_to_real_stacks(self):
        gm = build(7, "medium", "mixed")
        ids = {o.obj_id for o in gm.objects}
        for o in gm.objects:
            if o.payload.get("guard"):
                self.assertIn(o.payload["guard"], ids)

    def test_waystones_come_in_pairs(self):
        for seed in (1, 2, 3, 4):
            gm = build(seed, "medium", "meadow")
            stones = [o for o in gm.objects if o.obj_type == "waystone"]
            self.assertIn(len(stones), (0, 2))
            for o in stones:
                twin = [x for x in stones if x.obj_id == o.payload.get("pair")]
                self.assertEqual(len(twin), 1)


class TestBalance(unittest.TestCase):
    def test_guard_strength_grows_with_zone(self):
        mean = {0: [], 1: [], 2: []}
        for seed in (1, 2, 3, 4, 5):
            for g in guards(build(seed, "medium", "mixed")):
                mean[g.payload["zone"]].append(mapgen.unit_power(g.payload["ukey"]) * g.payload["count"])
        avg = {z: sum(v) / len(v) for z, v in mean.items()}
        self.assertLess(avg[0], avg[1])
        self.assertLess(avg[1], avg[2])

    def test_guards_respect_zone_budget(self):
        for seed in (1, 2, 3):
            for g in guards(build(seed, "medium", "meadow")):
                z = g.payload["zone"]
                power = mapgen.unit_power(g.payload["ukey"]) * g.payload["count"]
                self.assertLessEqual(power, mapgen.ZONE_BUDGET[z] * 1.8 * 1.15 * 1.3 + mapgen.unit_power(g.payload["ukey"]) + 1)

    def test_difficulty_scales_guards(self):
        def total(d):
            return sum(mapgen.unit_power(g.payload["ukey"]) * g.payload["count"] for g in guards(build(11, "small", "meadow", "normal", d)))
        self.assertLess(total("easy"), total("normal"))
        self.assertLess(total("normal"), total("hard"))

    def test_home_guards_are_beatable_early(self):
        # the hero starts with at most ~720 power (12 levies); Home guards must stay within a first-week reach
        start = 12 * mapgen.unit_power("levy_spearman")
        for seed in (1, 2, 3, 4, 5, 6):
            for g in guards(build(seed, "medium", "meadow")):
                if g.payload["zone"] == 0:
                    power = mapgen.unit_power(g.payload["ukey"]) * g.payload["count"]
                    self.assertLess(power, start * 2.0, (seed, g.payload))

    def test_start_has_a_working_economy(self):
        for seed in (1, 2, 3, 4):
            for biome in mapgen.BIOMES:
                gm = build(seed, "small", biome)
                home = [o for o in gm.objects if o.payload.get("zone") == 0 and o.sprite_cat == "structures"]
                kinds = {o.obj_type for o in home}
                self.assertIn("sawmill", kinds, (seed, biome))
                self.assertIn("gold_mine", kinds, (seed, biome))
                self.assertTrue(kinds & {"archer_lodge", "nomad_manor"}, (seed, biome))

    def test_every_resource_mine_exists_on_medium(self):
        for seed in (1, 2, 3):
            kinds = {o.obj_type for o in build(seed, "medium", "meadow").objects}
            for need in ("gold_mine", "sawmill", "sulfur_pit", "gem_quarry", "crystal_cavern"):
                self.assertIn(need, kinds, (seed, need))

    def test_artifacts_never_duplicated(self):
        for seed in (1, 2, 3):
            gm = build(seed, "large", "mixed")
            ids = [o.payload["artifact_id"] for o in gm.objects if "artifact_id" in o.payload]
            ids += [g.payload["drop"] for g in gm.objects if g.payload.get("drop")]
            self.assertEqual(len(ids), len(set(ids)))

    def test_rewards_scale_with_zone(self):
        for seed in (1, 2, 3):
            chests = {}
            for o in build(seed, "medium", "meadow").objects:
                if o.obj_type == "treasure_chest":
                    chests.setdefault(o.payload["zone"], []).append(o.payload["gold"])
            if 0 in chests and 2 in chests:
                self.assertLess(max(chests[0]), min(chests[2]))


class TestSpecHandling(unittest.TestCase):
    def test_normalize_rejects_garbage(self):
        s = mapgen.normalize_spec({"seed": "12", "size": "gigantic", "biome": "lava", "water": "x", "difficulty": "??"})
        self.assertEqual(s["seed"], 12)
        self.assertEqual(s["size"], "medium")
        self.assertEqual(s["biome"], "meadow")

    def test_map_names_are_stable(self):
        s = mapgen.normalize_spec({"seed": 9})
        self.assertEqual(mapgen.map_name(s), mapgen.map_name(s))

    def test_stress_many_seeds_never_fail(self):
        for seed in range(100, 124):
            GameMap("random", {"seed": seed, "size": "small", "biome": mapgen.BIOMES[seed % 3]})


if __name__ == "__main__":
    unittest.main()
