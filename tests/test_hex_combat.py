"""v0.11 hex battlefield tests.  Run:  python3 -m unittest discover -s tests"""
import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collections import deque  # noqa: E402

from game.combat import Battle, GRID_H, GRID_W, hex_dist, hex_neighbors  # noqa: E402


class HexGeometry(unittest.TestCase):
    def test_six_symmetric_neighbours(self):
        for r in range(GRID_H):
            for c in range(GRID_W):
                ns = hex_neighbors(c, r)
                self.assertEqual(len(set(ns)), 6)
                for n in ns:
                    self.assertIn((c, r), hex_neighbors(*n))
                    self.assertEqual(hex_dist((c, r), n), 1)

    def test_distance_matches_bfs(self):
        start = (3, 4)
        dist = {start: 0}
        dq = deque([start])
        while dq:
            cur = dq.popleft()
            for n in hex_neighbors(*cur):
                if 0 <= n[0] < GRID_W and 0 <= n[1] < GRID_H and n not in dist:
                    dist[n] = dist[cur] + 1
                    dq.append(n)
        for cell, d in dist.items():
            self.assertEqual(hex_dist(start, cell), d)

    def test_screen_roundtrip(self):
        from game.combat_ui import cell_to_screen, screen_to_cell
        for r in range(GRID_H):
            for c in range(GRID_W):
                x, y = cell_to_screen(c, r)
                self.assertEqual(screen_to_cell(x, y), (c, r))
                self.assertEqual(screen_to_cell(x + 6, y - 5), (c, r))

    def test_grid_fits_screen_below_horizon(self):
        from game.combat_ui import cell_to_screen, HORIZON, HH, HW
        x0, y0 = cell_to_screen(0, 0)
        x1, y1 = cell_to_screen(GRID_W - 1, GRID_H - 1)
        self.assertGreaterEqual(y0 - HH // 2, HORIZON)
        self.assertLessEqual(y1 + HH // 2, 592)
        self.assertGreater(x0 - HW // 2, 0)
        self.assertLess(x1 + HW, 1280)


class HexBattle(unittest.TestCase):
    def test_walkers_reach_only_hex_range(self):
        b = Battle([("levy_spearman", 10)], [("dune_jackal", 5)], seed=3)
        s = b.stacks[0]
        reach = b.reachable(s)
        for cell, (d, _prev) in reach.items():
            self.assertLessEqual(d, s.speed)
            self.assertGreaterEqual(hex_dist((s.c, s.r), cell), 0)
            if not s.flying:
                self.assertGreaterEqual(d, hex_dist((s.c, s.r), cell))

    def test_auto_battles_terminate(self):
        for seed in (1, 2, 3):
            b = Battle([("levy_spearman", 20), ("marchwarden_archer", 8)], [("dune_brute", 3), ("sand_squid", 6)], seed=seed)
            b.auto_resolve()
            self.assertIsNotNone(b.winner)


class TownLayers(unittest.TestCase):
    def test_layout_files_exist(self):
        import json
        from game.constants import SPRITES_DIR
        p = os.path.join(SPRITES_DIR, "town", "layout.json")
        if not os.path.exists(p):
            self.skipTest("town layers not rendered")
        lay = json.load(open(p))
        for name, info in lay.items():
            self.assertTrue(os.path.exists(os.path.join(SPRITES_DIR, "town", info["file"])), name)


if __name__ == "__main__":
    unittest.main()
