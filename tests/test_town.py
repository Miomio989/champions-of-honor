"""Headless rules tests for the v0.05 town + Mending Light.  Run:  python3 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.combat import Battle, SPELLS, load_creatures  # noqa: E402
from game.hero import Hero  # noqa: E402
from game.town import Town, buildings, build_order  # noqa: E402


def rich():
    return {"gold": 50000, "wood": 50, "sulfur": 20, "gems": 20, "crystal": 20}


class TownRules(unittest.TestCase):
    def test_data_is_consistent(self):
        cr = load_creatures()
        for bid in build_order():
            b = buildings()[bid]
            for r in b.get("requires", []):
                self.assertIn(r, buildings())
            if "recruit" in b:
                self.assertIn(b["recruit"], cr)
            if "spell" in b:
                self.assertIn(b["spell"], SPELLS)

    def test_start_state(self):
        t = Town()
        self.assertEqual(t.built, {"village_hall", "barracks"})
        self.assertEqual(t.income(), 250)
        self.assertEqual(t.dwellings(), [("barracks", "levy_spearman", 12, 12)])

    def test_prerequisites_and_cost(self):
        t, res = Town(), rich()
        self.assertEqual(t.build_status("hart_glade", res)[0], "locked")
        gold = res["gold"]
        ok, _ = t.build("archery_range", res)
        self.assertTrue(ok)
        self.assertEqual(res["gold"], gold - 1000)
        self.assertEqual(res["wood"], 45)
        self.assertEqual(dict((d[0], d[2]) for d in t.dwellings())["archery_range"], 8)

    def test_one_building_per_day(self):
        t, res = Town(), rich()
        self.assertTrue(t.build("marketplace", res)[0])
        self.assertEqual(t.build_status("stables", res)[0], "today")
        self.assertFalse(t.build("stables", res)[0])
        t.new_day()
        self.assertTrue(t.build("stables", res)[0])

    def test_cannot_afford(self):
        t = Town()
        res = {"gold": 100, "wood": 0, "sulfur": 0, "gems": 0, "crystal": 0}
        st, why = t.build_status("town_hall", res)
        self.assertEqual(st, "poor")
        self.assertIn("Gold", why)
        self.assertEqual(res["gold"], 100)

    def test_income_takes_highest_hall(self):
        t, res = Town(), rich()
        t.build("town_hall", res); t.new_day()
        self.assertEqual(t.income(), 500)
        t.build("marketplace", res); t.new_day()
        t.build("capitol", res)
        self.assertEqual(t.income(), 1000)

    def test_recruit_and_weekly_growth(self):
        t, h = Town(), Hero()
        res = {"gold": 1000, "wood": 0, "sulfur": 0, "gems": 0, "crystal": 0}
        n, _ = t.recruit("barracks", 5, res, h)
        self.assertEqual(n, 5)
        self.assertEqual(res["gold"], 700)
        self.assertEqual(h.army[0], ["levy_spearman", 17])
        self.assertEqual(t.avail["barracks"], 7)
        for _ in range(5):
            t.new_week()
        self.assertEqual(t.avail["barracks"], 36)       # capped at 3 weeks of growth

    def test_recruit_limited_by_gold_and_slots(self):
        t, h, res = Town(), Hero(), rich()
        for b in ("archery_range",):
            t.build(b, res); t.new_day()
        res["gold"] = 250
        n, _ = t.recruit("archery_range", 99, res, h)
        self.assertEqual(n, 2)                            # 2 x 100g
        h.army = [["levy_spearman", 1], ["nomad_spearman", 1], ["sand_imp", 1], ["dune_jackal", 1], ["carrion_vulture", 1]]
        res["gold"] = 5000
        n, msg = t.recruit("archery_range", 3, res, h)
        self.assertEqual((n, res["gold"]), (0, 5000))
        self.assertIn("full", msg)

    def test_market(self):
        t, res = Town(), rich()
        self.assertFalse(t.market_buy("wood", res)[0])
        t.build("marketplace", res)
        self.assertEqual(t.market_buy_cost("wood"), 188)   # 150 * 1.25 rounded
        self.assertEqual(t.market_sell_value("gems"), 200)
        g = res["gold"]
        self.assertTrue(t.market_sell("gems", res, 2)[0])
        self.assertEqual((res["gems"], res["gold"]), (18, g + 400))
        self.assertTrue(t.market_buy("crystal", res)[0])
        self.assertEqual(res["crystal"], 21)
        res["gems"] = 0
        self.assertFalse(t.market_sell("gems", res)[0])

    def test_visit_effects(self):
        t, h, res = Town(), Hero(), rich()
        h.mana = 0
        t.visit(h)
        self.assertEqual(h.mana, 10)                      # courtyard well
        t.build("mage_guild", res); t.new_day()
        t.build("stables", res)
        mp = h.mp
        msgs = t.visit(h)
        self.assertEqual(h.mana, h.max_mana)
        self.assertIn("mend", h.spells)
        self.assertEqual(h.mp, mp + 400)
        self.assertTrue(any("Stables" in m for m in msgs))
        t.visit(h)
        self.assertEqual(h.mp, mp + 400)                  # stables only once per week
        t.new_week()
        t.visit(h)
        self.assertEqual(h.mp, mp + 800)

    def test_persistence(self):
        t, res = Town(), rich()
        t.build("archery_range", res); t.avail["barracks"] = 3
        d = t.to_dict()
        t2 = Town(); t2.from_dict(d)
        self.assertEqual(t2.built, t.built)
        self.assertEqual(t2.avail, t.avail)
        self.assertTrue(t2.built_today)
        t3 = Town(); t3.from_dict({})
        self.assertEqual(t3.built, {"village_hall", "barracks"})


class MendingLight(unittest.TestCase):
    def _battle(self, spells):
        h = Hero()
        h.spells = list(spells)
        h.mana = 30
        return Battle([("levy_spearman", 12)], [("sand_imp", 3)], hero=h, seed=1), h

    def test_unlearned_spell_cannot_be_cast(self):
        b, _ = self._battle(["lance", "ward"])
        self.assertFalse(b.can_cast("mend"))

    def test_mend_heals_and_raises_fallen_but_not_beyond_start(self):
        b, _ = self._battle(["lance", "ward", "mend"])
        levy = next(s for s in b.stacks if s.ukey == "levy_spearman")
        levy.take_damage(70)                              # 108 HP -> 38 HP
        self.assertEqual(levy.count, 5)
        while not (b.current and b.current.is_hero):
            b.current_end = b.act_defend()
        mana = b.mana
        self.assertTrue(b.act_spell("mend", levy.uid))
        self.assertEqual(b.mana, mana - SPELLS["mend"]["cost"])
        self.assertEqual(levy.total_hp, 38 + 25 + 12 * b.spell_power)
        self.assertGreater(levy.count, 5)
        levy.heal(10 ** 6)
        self.assertEqual((levy.count, levy.top_hp), (12, 9))

    def test_cannot_mend_enemy(self):
        b, _ = self._battle(["lance", "ward", "mend"])
        imp = next(s for s in b.stacks if s.side == "E")
        while not (b.current and b.current.is_hero):
            b.act_defend()
        self.assertFalse(b.act_spell("mend", imp.uid))


if __name__ == "__main__":
    unittest.main()
