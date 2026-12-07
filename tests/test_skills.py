"""v0.06 Hero Disciplines: rules (headless) + engine flow (needs pygame, skipped otherwise)."""
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game import skills as sk
from game.hero import Hero
from game.combat import Battle

try:
    import pygame
except ImportError:  # pragma: no cover
    pygame = None


class SkillRules(unittest.TestCase):
    def test_offer_is_distinct_stable_and_excludes_expert(self):
        h = Hero()
        o = sk.offer(h.skills, "x")
        self.assertEqual(len(o), 3)
        self.assertEqual(len(set(o)), 3)
        self.assertEqual(o, sk.offer(h.skills, "x"))
        h.skills = {k: 3 for k in sk.skill_keys()}
        self.assertEqual(sk.offer(h.skills, "x"), [])
        h.skills["fortune"] = 2
        self.assertEqual(sk.offer(h.skills, "x"), ["fortune"])

    def test_level_up_grants_picks_and_ranks_cap_at_expert(self):
        h = Hero()
        self.assertEqual(h.pending_picks, 0)
        self.assertEqual(h.learn_skill("swordcraft"), 0)          # no pick, no skill
        h.gain_xp(h.xp_next)                                      # level 2
        self.assertEqual((h.level, h.pending_picks), (2, 1))
        self.assertEqual(h.learn_skill("swordcraft"), 1)
        self.assertEqual(h.pending_picks, 0)
        h.pending_picks = 5
        self.assertEqual([h.learn_skill("swordcraft") for _ in range(3)], [2, 3, 0])
        self.assertEqual(h.pending_picks, 3)                      # the refused pick is not spent

    def test_non_combat_effects(self):
        h = Hero()
        base_mp, base_mana = h.max_mp, h.max_mana
        h.skills = {"pathfinding": 2, "arcana": 3, "fortune": 1, "stewardship": 2}
        self.assertEqual(h.max_mp, int(base_mp * 1.2))
        self.assertEqual(h.max_mana, base_mana + 30)
        self.assertEqual(h.total_luck, 1)
        self.assertEqual(h.daily_gold_bonus, 250)
        h.new_day()
        self.assertEqual(h.mp, h.max_mp)

    def test_persistence_keeps_base_movement(self):
        h = Hero()
        base = h.max_mp
        h.skills = {"pathfinding": 3, "swordcraft": 1}
        h.pending_picks = 2
        d = h.to_dict()
        self.assertEqual(d["max_mp"], base)                       # base value, not the boosted one
        h2 = Hero()
        h2.from_dict(d)
        self.assertEqual((h2.skills, h2.pending_picks, h2.max_mp), (h.skills, 2, h.max_mp))
        h3 = Hero()
        h3.from_dict({"level": 3})                                # pre-0.06 saves still load
        self.assertEqual((h3.skills, h3.pending_picks), ({}, 0))

    def test_combat_effects(self):
        def battle(skills):
            h = Hero()
            h.skills = skills
            return Battle([("levy_spearman", 10)], [("nomad_spearman", 10)], hero=h, seed=5)
        b0, b1 = battle({}), battle({"swordcraft": 3, "bulwark": 3})
        mine0 = next(s for s in b0.stacks if s.side == "P" and not s.is_hero)
        foe0 = next(s for s in b0.stacks if s.side == "E")
        mine1 = next(s for s in b1.stacks if s.side == "P" and not s.is_hero)
        foe1 = next(s for s in b1.stacks if s.side == "E")
        # Swordcraft (+30%) lifts the player's melee, Bulwark (-24%) softens the foe's
        self.assertAlmostEqual(b1.expected_damage(mine1, foe1) / b0.expected_damage(mine0, foe0), 1.3, places=2)
        self.assertAlmostEqual(b1.expected_damage(foe1, mine1) / b0.expected_damage(foe0, mine0), 0.76, places=2)


@unittest.skipIf(pygame is None, "pygame not installed")
class EngineSkills(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.engine import ChampionsEngine
        cls.engine = ChampionsEngine()

    def setUp(self):
        self.e = self.engine
        self.e.reset_world()

    def key(self, k):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""))
        self.e.handle_events()

    def test_level_up_dialog_flow(self):
        e = self.e
        e.hero.gain_xp(e.hero.xp_next)
        e.update(0.05)
        m = e.ui.modal
        self.assertEqual(m["kind"], "skill")
        self.assertEqual(len(m["choices"]), 3)
        e.render()
        self.key(pygame.K_ESCAPE)                                  # cannot be dismissed
        self.assertEqual(e.ui.modal["kind"], "skill")
        chosen = m["choices"][1][0].split(":")[1]
        self.key(pygame.K_2)
        self.assertIsNone(e.ui.modal)
        self.assertEqual(e.hero.skills, {chosen: 1})
        self.assertEqual(e.hero.pending_picks, 0)
        e.update(0.05)
        self.assertIsNone(e.ui.modal)

    def test_hero_sheet_and_stewardship_income(self):
        e = self.e
        self.key(pygame.K_k)
        self.assertEqual(e.ui.modal["subtitle"], "Hero Sheet")
        e.render()
        self.key(pygame.K_RETURN)
        gold = e.resources["gold"]
        e._end_turn()
        plain = e.resources["gold"] - gold                         # town income only
        e.hero.skills = {"stewardship": 3}
        gold = e.resources["gold"]
        e._end_turn()
        self.assertEqual(e.resources["gold"] - gold, plain + 375)

    def test_save_load_roundtrip(self):
        e = self.e
        e.hero.skills = {"arcana": 2}
        e.hero.pending_picks = 1
        e._handle_ui_action("quicksave")
        e.hero.skills = {}
        e.hero.pending_picks = 0
        e._handle_ui_action("quickload")
        self.assertEqual((e.hero.skills, e.hero.pending_picks), ({"arcana": 2}, 1))
        os.remove(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saves", "quicksave.json"))


if __name__ == "__main__":
    unittest.main()
