"""
Random map generator for Champions of Honor (v0.09) - pure Python, seeded, headless-testable.

Pipeline (every step is deterministic for a given seed + settings):
  1. LAND      fractal value noise + a radial falloff give one landmass; the land fraction is hit exactly
               by picking the sea level from the sorted heights; tiny lakes / spits are smoothed away and
               only the largest 8-connected landmass is kept.
  2. BIOME     meadow (grass), desert (sand) or mixed (noise-patched grass and sand).
  3. HOME      the player's Fortress is put on the part of the coast that is farthest from the centre of
               the land, so the map opens up in front of it; the hero starts at the gate.
  4. ZONES     a walking-distance field from the gate splits the land into three rings: Home (safe, the
               starting economy), Frontier (mines, dwellings, shrines, the first relics) and Wilds (the
               richest rewards behind the strongest guards).
  5. SITES     objects are dropped zone by zone with spacing rules, a free approach tile and a guard
               budget.  A GUARD is a neutral stack placed next to the object whose strength is computed from
               the object's value, the zone and the difficulty (see ZONE_BUDGET / unit_power).
  6. ROADS     Prim-style Dijkstra roads connect the gate to the important sites (cobblestone, or a caravan
               road on sand).
  7. NATURE    mountain ridges, tree groves, boulders and dunes fill the rest while keeping every entrance
               clear.
  8. REPAIR    a flood fill (with the engine's own movement rules) proves that every object can be reached;
               anything walled off is freed by carving through mountains and trees, or dropped.

Nothing here imports pygame.
"""
import heapq
import json
import math
import os
import random
from collections import deque

from game.constants import (DATA_DIR, NEIGHBORS_8, TERRAIN_GRASS, TERRAIN_ROAD, TERRAIN_SAND, TERRAIN_WATER)
from game import artifacts as artlib

MAP_SIZES = {"small": 36, "medium": 48, "large": 64}
BIOMES = ("meadow", "desert", "mixed")
WATER_LEVELS = {"low": 0.78, "normal": 0.66, "high": 0.54}      # target land fraction
DIFFICULTY = {"easy": 0.75, "normal": 1.0, "hard": 1.3}
DEFAULT_SPEC = {"seed": 1, "size": "medium", "biome": "meadow", "water": "normal", "difficulty": "normal"}

# ---------------------------------------------------------------- guard balance
# Army "power" is measured in levy-equivalents of gold (a Valenhold Levy = 60), computed from the real combat
# stats rather than from the recruit price, because high tiers are cheap for what they do on the battlefield.
ZONE_BUDGET = (850.0, 3200.0, 9500.0)          # guard power at weight 1.0 for Home / Frontier / Wilds
ZONE_TIERS = ((1, 2), (2, 3, 4), (3, 4, 5))    # creature tiers allowed to stand guard in each zone
HOME_MIN_RADIUS = 13                           # walking distance the Home zone always covers
ZONE_NAMES = ("Home", "Frontier", "Wilds")
ZONE_EDGES = (0.30, 0.62)                      # share of the maximum walking distance

# creatures native to a biome (Realm troops such as the levy are never neutrals)
CREATURE_BIOMES = {
    "sand_imp": ("desert",), "dune_jackal": ("desert",), "nomad_spearman": ("desert", "meadow"),
    "carrion_vulture": ("desert", "meadow"), "sand_squid": ("desert",), "emerald_basilisk": ("desert", "meadow"),
    "dune_brute": ("desert",), "prism_unicorn": ("desert", "meadow"),
    "glimmer_wisp": ("meadow",), "greymane_wolf": ("meadow",), "thornback_boar": ("meadow",),
    "rockhide_golem": ("meadow", "desert"),
    # v0.10
    "bramble_treant": ("meadow",), "cinder_hound": ("desert",), "dusk_harrier": ("meadow", "desert"),
    "sunbaked_colossus": ("desert", "meadow"),
}

_CR = None


def creatures():
    global _CR
    if _CR is None:
        with open(os.path.join(DATA_DIR, "creatures.json"), "r", encoding="utf-8") as f:
            _CR = json.load(f)
    return _CR


def _raw_power(c):
    avg = (c["min_dmg"] + c["max_dmg"]) / 2.0
    p = c["hp"] * avg * (1.0 + 0.05 * (c["attack"] + c["defense"]))
    return p * (1.0 + 0.12 * len(set(c.get("abilities", [])) & {"flying", "ranged", "double_strike", "magic_resist", "braced"}))


def unit_power(ukey):
    """Gold-equivalent battlefield value of ONE creature (a Valenhold Levy = 60)."""
    return 60.0 * _raw_power(creatures()[ukey]) / _raw_power(creatures()["levy_spearman"])


def army_power(units):
    return sum(unit_power(k) * n for k, n in units)


# ---------------------------------------------------------------- noise
def _hash01(seed, ix, iy):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n ^= n >> 16
    return n / 4294967295.0


def _smooth(t):
    return t * t * (3.0 - 2.0 * t)


def value_noise(seed, x, y):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = _smooth(x - ix), _smooth(y - iy)
    a, b = _hash01(seed, ix, iy), _hash01(seed, ix + 1, iy)
    c, d = _hash01(seed, ix, iy + 1), _hash01(seed, ix + 1, iy + 1)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def fbm(seed, x, y, octaves=4):
    tot, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        tot += value_noise(seed + o * 101, x * freq, y * freq) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return tot / norm


# ---------------------------------------------------------------- footprints
# type -> (sprite_cat, function(x, y) -> (anchor_gx, anchor_gy, blocked, trigger, depth_bias))
def _L(x, y):
    return [(x, y), (x + 1, y), (x, y + 1)]


def _b2(dx, dy, bias):
    """Standard 2x2 'building' footprint of the v0.09 sprites (L-shaped body, entrance on the free corner)."""
    return ("structures", lambda x, y: (x + dx, y + dy, _L(x, y), [(x + 1, y + 1)], bias))


FOOTPRINTS = {
    "gold_mine": ("structures", lambda x, y: (x + 0.0, y + 0.2, _L(x, y), [(x + 1, y + 1)], 0.45)),
    "sawmill": ("structures", lambda x, y: (x + 0.6, y + 0.6, _L(x, y), [(x + 1, y + 1)], 0.45)),
    "sulfur_pit": ("structures", lambda x, y: (x + 0.4, y + 0.2, [(x, y), (x + 1, y)], [(x, y + 1)], 0.3)),
    "gem_quarry": ("structures", lambda x, y: (float(x), float(y), [(x, y), (x, y + 1)], [(x + 1, y + 1)], 0.45)),
    "crystal_cavern": ("structures", lambda x, y: (x + 0.4, y + 0.2, [(x, y), (x + 1, y)], [(x + 1, y + 1)], 0.45)),
    "windmill": ("structures", lambda x, y: (x + 0.8, y + 0.4, [(x, y), (x, y + 1), (x + 1, y + 1)], [(x + 1, y)], 0.45)),
    "fountain": ("structures", lambda x, y: (x + 0.8, y + 0.8, _L(x, y), [(x + 1, y + 1)], 0.4)),
    "fairy_ring": ("structures", lambda x, y: (float(x), y + 0.4, _L(x, y), [(x + 1, y + 1)], 0.35)),
    "magic_well": ("structures", lambda x, y: (x + 0.2, y + 0.6, [(x, y)], [(x, y + 1)], 0.35)),
    "cemetery": ("structures", lambda x, y: (x + 1.0, y + 1.0, [(x + i, y + j) for i in range(3) for j in range(3) if (i, j) != (2, 1)], [(x + 2, y + 1)], 0.65)),
    "castle": ("structures", lambda x, y: (float(x), float(y), [(x + i, y + j) for i in range(-2, 3) for j in range(-2, 3) if not (i == 2 and j in (-1, 0))], [(x + 2, y - 1), (x + 2, y)], 0.8)),
    "nomad_manor": ("structures", lambda x, y: (x + 0.5, y + 0.0, [(x - 1, y - 1), (x, y - 1), (x - 1, y), (x, y)], [(x + 2, y)], 0.5)),
    # v0.09 adventure objects (procedural sprites, assets_src/scripts/build_v09_objects.py)
    "drill_yard": _b2(0.35, 0.35, 0.4),
    "bulwark_monument": _b2(0.35, 0.35, 0.4),
    "observatory": _b2(0.35, 0.35, 0.5),
    "archer_lodge": _b2(0.35, 0.35, 0.45),
    "griffin_aerie": _b2(0.35, 0.35, 0.5),
    "trading_post": _b2(0.35, 0.35, 0.45),
    "scholar_tower": _b2(0.35, 0.35, 0.5),
    "stables": _b2(0.35, 0.35, 0.45),
    "war_memorial": _b2(0.35, 0.35, 0.45),
    "waystone": ("structures", lambda x, y: (float(x), y + 0.2, [(x, y)], [(x, y + 1)], 0.35)),
}
LEGACY_ARTIFACT_SPRITES = {"lionheart_cuirass": "golden_armor", "resolve_plate": "plate_cuirass",
                           "starweave_robe": "archmage_robe", "fortune_clover": "clover_of_fortune",
                           "lion_shield": "lion_shield"}
DWELLINGS = {   # obj_type -> (creature, weekly growth)
    "nomad_manor": ("nomad_spearman", 8),
    "archer_lodge": ("marchwarden_archer", 6),
    "griffin_aerie": ("skyrider_griffin", 3),
}
ROAD_TYPES = ("gold_mine", "sawmill", "sulfur_pit", "gem_quarry", "crystal_cavern", "windmill", "fountain", "fairy_ring",
              "magic_well", "archer_lodge", "griffin_aerie", "nomad_manor", "trading_post", "waystone", "drill_yard",
              "observatory", "bulwark_monument", "cemetery", "scholar_tower", "stables", "war_memorial")

# value of the reward behind a guard (a multiplier of ZONE_BUDGET)
WEIGHT = {"mine": 1.0, "gold_mine": 1.15, "dwelling": 0.9, "stat": 1.0, "common": 0.9, "rare": 1.3, "relic": 1.8,
          "chest": 0.8, "pile": 0.6, "roamer": 0.55, "shrine": 0.7}

_FLAT = {"mountain_1": 2, "mountain_2": 2, "mountain_3": 1}
CASTLE_BOX = (-4, 6, -4, 5)        # clearing around the castle centre: x0, x1, y0, y1 (inclusive)


class MapGenError(Exception):
    pass


class _Builder:
    def __init__(self, gm, spec):
        from game.map_data import MapObject
        self._MapObject = MapObject
        self.gm = gm
        self.spec = spec
        self.seed = int(spec["seed"])
        self.rng = random.Random(self.seed * 7919 + 17)
        self.n = MAP_SIZES[spec["size"]]
        self.diff = DIFFICULTY[spec["difficulty"]]
        self.biome = spec["biome"]
        self.scale = {"small": 0.62, "medium": 1.0, "large": 1.75}[spec["size"]]
        self.occ = set()          # tiles holding a blocked or trigger tile of an object
        self.blocked = set()      # blocked tiles of objects
        self.clear = set()        # tiles that must stay free (entrances, guard approaches)
        self.sites = []           # (x, y, type) for spacing
        self.counter = {}
        self.dist = {}
        self.maxd = 1
        self.edges = ZONE_EDGES
        self.land_cells = []
        self.land_set = set()
        self.castle = (0, 0)
        self.start = (0, 0)
        self.road_tiles = set()
        self.nature = []          # nature objects (removable by the repair step)
        self.road_sites = []      # (trigger tile, zone)

    # ---------------------------------------------------------------- helpers
    def land(self, x, y):
        return 0 <= x < self.n and 0 <= y < self.n and self.gm.terrain[y][x] != TERRAIN_WATER

    def oid(self, base):
        k = self.counter.get(base, 0) + 1
        self.counter[base] = k
        return f"{base}_{k}"

    def zone_of(self, tile):
        d = self.dist.get(tile)
        if d is None:
            return 2
        t = d / float(self.maxd)
        e0, e1 = self.edges
        return 0 if t < e0 else (1 if t < e1 else 2)

    def add(self, oid, otype, cat, skey, ax, ay, blocked=(), trigger=(), bias=0.0, payload=None, phase=0.0):
        o = self._MapObject(obj_id=oid, obj_type=otype, sprite_cat=cat, sprite_key=skey, anchor_gx=ax, anchor_gy=ay,
                            blocked_tiles=list(blocked), trigger_tiles=list(trigger), depth_bias=bias,
                            phase_offset=phase, payload=dict(payload or {}))
        self.gm.objects.append(o)
        return o

    def _plain(self, t):
        """True outside the castle clearing."""
        cx, cy = self.castle
        return not (cx + CASTLE_BOX[0] <= t[0] <= cx + CASTLE_BOX[1] and cy + CASTLE_BOX[2] <= t[1] <= cy + CASTLE_BOX[3])

    # ---------------------------------------------------------------- 1. land
    def make_land(self):
        n = self.n
        target = WATER_LEVELS[self.spec["water"]]
        land = set()
        for attempt in range(12):
            ns = self.seed * 31 + attempt * 977
            vals = {}
            c = (n - 1) / 2.0
            ox, oy = self.rng.uniform(0, 50), self.rng.uniform(0, 50)
            for y in range(n):
                for x in range(n):
                    nx, ny = (x - c) / (n / 2.0), (y - c) / (n / 2.0)
                    d = (abs(nx) ** 3 + abs(ny) ** 3) ** (1 / 3.0)
                    h = fbm(ns, ox + x * 5.0 / n, oy + y * 5.0 / n, 4)
                    vals[(x, y)] = h * 0.78 - d * 0.62
                    if min(x, y, n - 1 - x, n - 1 - y) < 2:
                        vals[(x, y)] = -9.0
            order = sorted(vals.values(), reverse=True)
            level = order[int(len(order) * target)]
            land = self._largest(self._smooth_land({t for t, v in vals.items() if v > level}))
            if len(land) >= 0.5 * target * n * n:
                break
        return land

    def _smooth_land(self, land):
        n = self.n
        for _ in range(2):
            new = set(land)
            for y in range(2, n - 2):
                for x in range(2, n - 2):
                    k = sum(((x + dx, y + dy) in land) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                    if (x, y) in land and k <= 1:
                        new.discard((x, y))
                    elif (x, y) not in land and k >= 3:
                        new.add((x, y))
            land = new
        return land

    def _largest(self, land):
        seen, best = set(), []
        for t in sorted(land):
            if t in seen:
                continue
            comp, dq = [t], deque([t])
            seen.add(t)
            while dq:
                cx, cy = dq.popleft()
                for dx, dy in NEIGHBORS_8:
                    q = (cx + dx, cy + dy)
                    if q in land and q not in seen:
                        seen.add(q)
                        comp.append(q)
                        dq.append(q)
            if len(comp) > len(best):
                best = comp
        return set(best)

    # ---------------------------------------------------------------- 2/3. biome + home
    def pick_start(self, land):
        n = self.n
        cx = sum(x for x, _ in land) / float(len(land))
        cy = sum(y for _, y in land) / float(len(land))
        best, best_s = None, -1e9
        for (x, y) in sorted(land):
            if not (5 <= x <= n - 8 and 5 <= y <= n - 8):
                continue
            win = [(x + i, y + j) for i in range(-3, 6) for j in range(-3, 5)]
            f = sum(t in land for t in win) / float(len(win))
            big = [(x + i, y + j) for i in range(-8, 9, 2) for j in range(-8, 9, 2)]
            fb = sum(t in land for t in big) / float(len(big))
            if f < 0.80 or fb < 0.50:
                continue
            s = math.hypot(x - cx, y - cy) + self.rng.uniform(0, 3.0) + 4.0 * fb
            if s > best_s:
                best, best_s = (x, y), s
        if best is None:        # tiny / odd island: take the roomiest tile and carve the clearing
            best = max(((x, y) for (x, y) in land if 5 <= x <= n - 8 and 5 <= y <= n - 8),
                       key=lambda t: sum((t[0] + i, t[1] + j) in land for i in range(-3, 6) for j in range(-3, 5)))
        return best

    def build_terrain(self):
        n, gm = self.n, self.gm
        land = self.make_land()
        cxy = self.pick_start(land)
        clearing = {(cxy[0] + i, cxy[1] + j) for i in range(-3, 6) for j in range(-3, 5)}
        land = self._largest(self._smooth_land(land | clearing) | clearing)
        gm.width = gm.height = n
        gm.terrain = [[TERRAIN_WATER] * n for _ in range(n)]
        gm.grass_variant = [[((x * 7 + y * 13 + (x ^ y) * 3) & 3) for x in range(n)] for y in range(n)]
        off = self.rng.uniform(0, 90)
        for (x, y) in land:
            if self.biome == "desert":
                sand = True
            elif self.biome == "meadow":
                sand = False
            else:
                sand = fbm(self.seed * 13 + 5, off + x * 3.2 / n, off + y * 3.2 / n, 3) > 0.52
            gm.terrain[y][x] = TERRAIN_SAND if sand else TERRAIN_GRASS
        if self.biome == "mixed":          # the home clearing is green
            for (x, y) in clearing:
                if (x, y) in land:
                    gm.terrain[y][x] = TERRAIN_GRASS
        self.land_cells = sorted(land)
        self.land_set = set(land)
        self.castle = cxy
        self.start = (cxy[0] + 4, cxy[1] + 1)

    def add_castle(self):
        cx, cy = self.castle
        cat, fn = FOOTPRINTS["castle"]
        ax, ay, blocked, trigger, bias = fn(cx, cy)
        self.add("castle_home", "castle", cat, "castle", ax, ay, blocked, trigger, bias)
        for t in blocked:
            self.occ.add(t)
            self.blocked.add(t)
        for t in trigger:
            self.occ.add(t)
        for i in range(-1, 6):                 # keep the gate yard open
            for j in range(-3, 4):
                self.clear.add((cx + i, cy + j))

    # ---------------------------------------------------------------- 4. zones
    def measure(self):
        d = {self.start: 0}
        dq = deque([self.start])
        while dq:
            cx, cy = dq.popleft()
            for dx, dy in NEIGHBORS_8:
                q = (cx + dx, cy + dy)
                if q in self.land_set and q not in d:
                    d[q] = d[(cx, cy)] + 1
                    dq.append(q)
        self.dist = d
        self.maxd = max(d.values())
        # v0.10: the Home ring must be wide enough to hold the starting economy even on small maps
        e0 = max(ZONE_EDGES[0], HOME_MIN_RADIUS / float(self.maxd))
        e1 = max(ZONE_EDGES[1], e0 + 0.26)
        self.edges = (min(e0, 0.45), min(e1, 0.78))

    # ---------------------------------------------------------------- 5. sites
    def _approach_ok(self, trig):
        free = 0
        for dx, dy in NEIGHBORS_8:
            t = (trig[0] + dx, trig[1] + dy)
            if self.land(*t) and t not in self.occ:
                free += 1
        return free >= 3

    def find_site(self, otype, zone, spacing=3, tries=900, widen=True):
        """An (x, y) base tile for the footprint in the zone (the zone widens after many failures)."""
        e0, e1 = self.edges
        lo, hi = ((0.04, e0), (e0, e1), (e1, 1.01))[zone]
        cells = self.land_cells
        widened = False
        for attempt in range(tries):
            if widen and attempt == tries // 2:
                lo, hi = max(0.0, lo - 0.12), min(1.01, hi + 0.2)
                widened = True
            x, y = cells[self.rng.randrange(len(cells))]
            d = self.dist.get((x, y))
            if d is None or not (lo <= d / float(self.maxd) < hi) or d < 6:
                continue
            if otype in FOOTPRINTS:
                _, ax, ay, blocked, trigger, bias = (None, *FOOTPRINTS[otype][1](x, y))
            else:
                blocked, trigger = [], [(x, y)]
            tiles = list(blocked) + list(trigger)
            if not widened and self.zone_of(trigger[0]) != zone:
                continue            # the entrance tile decides which ring the object belongs to
            if not all(self.land(*t) and t not in self.occ and self._plain(t) for t in tiles):
                continue
            if any(t in self.clear for t in blocked):
                continue
            if any(t in self.blocked for t in trigger):
                continue
            if any(abs(x - sx) < spacing and abs(y - sy) < spacing for sx, sy, _ in self.sites):
                continue
            if not self._approach_ok(trigger[0]):
                continue
            return x, y
        return None

    def commit(self, otype, x, y, payload=None, road=True):
        if otype in FOOTPRINTS:
            cat, fn = FOOTPRINTS[otype]
            ax, ay, blocked, trigger, bias = fn(x, y)
        else:
            cat, ax, ay, blocked, trigger, bias = "pickups", float(x), float(y), [], [(x, y)], 0.0
        o = self.add(self.oid(otype), otype, cat, otype, ax, ay, blocked, trigger, bias, payload)
        for t in blocked:
            self.occ.add(t)
            self.blocked.add(t)
        for t in trigger:
            self.occ.add(t)
            for dx, dy in NEIGHBORS_8 + [(0, 0)]:
                self.clear.add((t[0] + dx, t[1] + dy))
        self.sites.append((x, y, otype))
        if road and otype in ROAD_TYPES:
            self.road_sites.append((trigger[0], self.zone_of(trigger[0])))
        o.payload["zone"] = self.zone_of(trigger[0])
        return o

    def pick_creature(self, power, zone):
        biomes = ("meadow", "desert") if self.biome == "mixed" else (self.biome,)
        cr = creatures()
        pool = sorted(k for k, b in CREATURE_BIOMES.items()
                      if k in cr and cr[k]["tier"] in ZONE_TIERS[zone] and any(x in biomes for x in b))
        if not pool:
            pool = sorted(k for k, b in CREATURE_BIOMES.items() if k in cr and any(x in biomes for x in b))
        ok = [k for k in pool if unit_power(k) * 2 <= power * 1.15] or [min(pool, key=unit_power)]
        return self.rng.choice(ok)

    def _stack(self, zone, power):
        ukey = self.pick_creature(power, zone)
        return ukey, max(2, int(round(power / unit_power(ukey))))

    def _own_clear(self, tile):
        return {(tile[0] + dx, tile[1] + dy) for dx, dy in NEIGHBORS_8 + [(0, 0)]}

    def _guard_ok(self, t, anchor):
        """The guard may not seal the object: the anchor must keep >= 3 other free neighbours."""
        free = 0
        for dx, dy in NEIGHBORS_8:
            q = (anchor[0] + dx, anchor[1] + dy)
            if q != t and self.land(*q) and q not in self.occ:
                free += 1
        return free >= 3

    def make_guard(self, anchor, zone, weight):
        """Place a neutral stack next to the anchor tile.  Returns the creature MapObject (or None)."""
        power = ZONE_BUDGET[zone] * weight * self.diff * self.rng.uniform(0.85, 1.15)
        ukey, count = self._stack(zone, power)
        spots = []
        own = self._own_clear(anchor)
        for r in (1, 2):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r:
                        continue
                    t = (anchor[0] + dx, anchor[1] + dy)
                    if self.land(*t) and t not in self.occ and (t not in self.clear or t in own) \
                            and self._plain(t) and self._guard_ok(t, anchor):
                        spots.append(t)
            if spots:
                break
        if not spots:
            return None
        gx, gy = spots[self.rng.randrange(len(spots))]
        return self._creature(ukey, count, gx, gy, zone)

    def _creature(self, ukey, count, gx, gy, zone, extra=None):
        payload = {"neutral": True, "ukey": ukey, "count": count, "zone": zone}
        payload.update(extra or {})
        o = self.add(self.oid("creature_" + ukey), "creature_" + ukey, "creatures", ukey, gx, gy, [(gx, gy)], [], 0.15,
                     payload, phase=self.rng.random())
        self.occ.add((gx, gy))
        self.blocked.add((gx, gy))
        for dx, dy in NEIGHBORS_8:
            self.clear.add((gx + dx, gy + dy))
        return o

    def place(self, otype, zone, weight=None, payload=None, spacing=3, road=True, drop=None, must=False):
        """Find a site, commit the object and (when weight is given) a guard.  Returns the object or None.
        must=True (v0.10): a vital building - the spacing is relaxed step by step INSIDE the zone before the zone
        itself is ever widened, so the starting economy never ends up in the next ring."""
        pos = None
        if must:
            for sp in range(spacing, 1, -1):
                pos = self.find_site(otype, zone, sp, tries=500, widen=False)
                if pos is not None:
                    break
        if pos is None:
            pos = self.find_site(otype, zone, spacing)
        if pos is None:
            return None
        o = self.commit(otype, pos[0], pos[1], payload, road)
        if weight is not None:
            g = self.make_guard(o.trigger_tiles[0], zone, weight)
            if g is not None:
                o.payload["guard"] = g.obj_id
                if drop:
                    g.payload["drop"] = drop
        return o

    def roamer(self, zone, drop=None):
        pos = self.find_site("roamer", zone, spacing=3)
        if pos is None:
            return None
        power = ZONE_BUDGET[zone] * WEIGHT["roamer"] * self.diff * self.rng.uniform(0.8, 1.2)
        ukey, count = self._stack(zone, power)
        extra = {"roamer": True}
        if drop:
            extra["drop"] = drop
        self.sites.append((pos[0], pos[1], "roamer"))
        return self._creature(ukey, count, pos[0], pos[1], zone, extra)

    def n_of(self, base):
        return max(1, int(round(base * self.scale)))

    # ---------------------------------------------------------------- populate
    def populate(self):
        rng, gm = self.rng, self.gm
        by_rar = {"common": [], "rare": [], "relic": []}
        for aid in sorted(artlib.all_ids()):
            by_rar[artlib.get(aid)["rarity"]].append(aid)
        for v in by_rar.values():
            rng.shuffle(v)

        def take(*rars):
            for r in rars:
                if by_rar[r]:
                    return by_rar[r].pop()
            return None

        def artifact_obj(zone, rar):
            aid = take(rar, "rare", "common")
            if not aid:
                return
            otype = LEGACY_ARTIFACT_SPRITES.get(aid) if rng.random() < 0.7 else None
            self.place(otype or "relic_cache", zone, weight=WEIGHT[rar], payload={"artifact_id": aid}, spacing=4, road=False)

        def pile(zone, guarded=None):
            kind = rng.choice(["wood_pile", "wood_pile", "gold_pile", "gold_pile", "sulfur_pile", "gems_pile", "crystal_cluster"])
            amount = {"wood_pile": (6, 10, 14), "gold_pile": (500, 900, 1600), "sulfur_pile": (3, 5, 8),
                      "gems_pile": (3, 5, 8), "crystal_cluster": (3, 5, 8)}[kind][zone]
            res = {"wood_pile": "wood", "gold_pile": "gold", "sulfur_pile": "sulfur", "gems_pile": "gems",
                   "crystal_cluster": "crystal"}[kind]
            self.place(kind, zone, weight=guarded, payload={"resource": res, "amount": amount}, spacing=2, road=False)

        def chest(zone, guarded):
            self.place("treasure_chest", zone, weight=guarded,
                       payload={"gold": (900, 1800, 3500)[zone], "xp": (500, 1200, 2800)[zone]}, spacing=3, road=False)

        # --- Zone 0 / Home: the safe starting economy
        self.place("sawmill", 0, spacing=4, must=True)
        self.place("gold_mine", 0, weight=WEIGHT["gold_mine"], payload={"daily_gold": 1000}, spacing=4, must=True)
        self.place("archer_lodge", 0, weight=WEIGHT["dwelling"], payload={"recruit": "marchwarden_archer", "available": 6, "weekly": 6}, spacing=4, must=True)
        self.place("stables", 0, spacing=4, must=True)
        self.place("trading_post", 0, spacing=4)
        self.place("magic_well" if self.biome == "desert" else "windmill", 0, spacing=4)
        self.place("fountain", 0, spacing=4)
        for _ in range(self.n_of(4)):
            pile(0)
        for _ in range(self.n_of(2)):
            chest(0, None)
        self.place("merchant_wagon", 0, payload={"gold": 400, "resource": "wood", "amount": 4}, spacing=3, road=False)
        self.place("campfire", 0, payload={"gold": 500, "resource": "wood", "amount": 5}, spacing=3, road=False)
        for _ in range(self.n_of(2)):
            self.roamer(0)

        # --- Zone 1 / Frontier: the rest of the mines, dwellings, shrines and the first relics
        for mine in ("sulfur_pit", "gem_quarry", "crystal_cavern"):
            for _ in range(2 if (self.scale >= 1.5 and mine == "gem_quarry") else 1):
                self.place(mine, 1, weight=WEIGHT["mine"], spacing=4)
        self.place("sawmill", 1, spacing=4)
        for _ in range(self.n_of(1)):
            self.place("gold_mine", 1, weight=WEIGHT["gold_mine"], payload={"daily_gold": 1000}, spacing=4)
        self.place("griffin_aerie", 1, weight=WEIGHT["dwelling"], payload={"recruit": "skyrider_griffin", "available": 3, "weekly": 3}, spacing=4)
        if self.biome != "meadow":
            self.place("nomad_manor", 1, weight=WEIGHT["dwelling"], payload={"recruit": "nomad_spearman", "available": 8, "weekly": 8}, spacing=5)
        self.place("drill_yard", 1, weight=WEIGHT["stat"], payload={"stat": "attack"}, spacing=4)
        for _ in range(self.n_of(2)):
            artifact_obj(1, "common" if rng.random() < 0.6 else "rare")
        self.place("scholar_tower", 1, weight=WEIGHT["stat"], spacing=4)
        self.place("war_memorial", 1, weight=WEIGHT["shrine"] * 1.1, spacing=4)
        if self.scale >= 1.5:
            self.place("stables", 1, spacing=5)
        self.place("magic_well", 1, spacing=4)
        self.place("fairy_ring", 1, weight=WEIGHT["shrine"] * 0.5, spacing=4)
        self.place("cauldron", 1, weight=WEIGHT["shrine"], payload={"spell_power": 1}, spacing=3, road=False)
        self.place("cemetery", 1, weight=WEIGHT["shrine"], payload={"gold": 700}, spacing=5)
        self.place("waystone", 1, spacing=6)
        for _ in range(self.n_of(3)):
            pile(1, guarded=WEIGHT["pile"])
        for _ in range(self.n_of(2)):
            chest(1, WEIGHT["chest"])
        self.place("merchant_wagon", 1, payload={"gold": 800, "resource": "gems", "amount": 3}, spacing=3, road=False)
        for dr in (take("common"), take("rare"), take("common")):
            self.roamer(1, drop=dr)
        for _ in range(self.n_of(2)):
            self.roamer(1)

        # --- Zone 2 / Wilds: the richest rewards behind the strongest guards
        self.place("gold_mine", 2, weight=WEIGHT["gold_mine"], payload={"daily_gold": 1000}, spacing=4)
        self.place("crystal_cavern", 2, weight=WEIGHT["mine"], spacing=4)
        if self.scale >= 1.0:
            self.place("sulfur_pit", 2, weight=WEIGHT["mine"], spacing=4)
        if self.scale >= 1.0:
            self.place("scholar_tower", 2, weight=WEIGHT["stat"], spacing=4)
        self.place("war_memorial", 2, weight=WEIGHT["shrine"] * 1.3, spacing=4)
        self.place("bulwark_monument", 2, weight=WEIGHT["stat"], payload={"stat": "defense"}, spacing=4)
        self.place("observatory", 2, weight=WEIGHT["stat"], payload={"stat": "knowledge"}, spacing=4)
        if self.scale >= 1.0:
            self.place("drill_yard", 2, weight=WEIGHT["stat"], payload={"stat": "attack"}, spacing=4)
        for rar in ("rare", "relic", "relic" if self.scale >= 1.0 else "rare"):
            artifact_obj(2, rar)
        for _ in range(self.n_of(2)):
            chest(2, WEIGHT["chest"] * 1.1)
        for _ in range(self.n_of(2)):
            pile(2, guarded=WEIGHT["pile"])
        if self.biome != "desert":
            self.place("fairy_ring", 2, weight=WEIGHT["shrine"] * 0.6, spacing=4)
        self.place("waystone", 2, spacing=6) or self.place("waystone", 1, spacing=6)
        self.place("magic_well", 2, spacing=4)
        for dr in (take("relic"), take("rare")):
            self.roamer(2, drop=dr)
        for _ in range(self.n_of(2)):
            self.roamer(2)
        # the waystones are linked in a pair
        stones = [o for o in gm.objects if o.obj_type == "waystone"]
        if len(stones) >= 2:
            stones[0].payload["pair"] = stones[-1].obj_id
            stones[-1].payload["pair"] = stones[0].obj_id
        for o in stones[2:] if len(stones) >= 2 else stones:
            self.remove_object(o)

    # ---------------------------------------------------------------- 6. roads
    def make_roads(self):
        gm = self.gm
        cx, cy = self.castle
        gate = (cx + 2, cy)
        pickup_trig = set()
        for o in gm.objects:
            if o.sprite_cat == "pickups":
                pickup_trig.update(o.trigger_tiles)
        self.road_tiles = {gate, (cx + 3, cy), (cx + 4, cy), (cx + 4, cy + 1)}
        order = sorted(self.road_sites, key=lambda s: self.dist.get(s[0], 0))
        for trig, zone in order:
            if trig in self.road_tiles or (zone == 2 and self.rng.random() < 0.4):
                continue
            path = self._road_path(trig, set(self.blocked), pickup_trig - {trig})
            if path:
                self.road_tiles.update(path)
        for (x, y) in sorted(self.road_tiles):
            if self.land(x, y) and (x, y) not in self.blocked:
                if gm.terrain[y][x] == TERRAIN_SAND:
                    gm.sand_roads.add((x, y))
                gm.terrain[y][x] = TERRAIN_ROAD

    def _road_path(self, start, solid, avoid):
        pq = [(0.0, start)]
        best = {start: 0.0}
        prev = {}
        while pq:
            c, cur = heapq.heappop(pq)
            if cur in self.road_tiles and cur != start:
                path = [cur]
                while cur != start:
                    cur = prev[cur]
                    path.append(cur)
                return path
            if c > best.get(cur, 1e9):
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (cur[0] + dx, cur[1] + dy)
                if not self.land(*q) or q in solid or q in avoid:
                    continue
                step = (0.35 if q in self.road_tiles else 1.0) + 0.25 * _hash01(self.seed, q[0] * 3 + 1, q[1] * 5 + 2)
                nc = c + step
                if nc < best.get(q, 1e9):
                    best[q] = nc
                    prev[q] = cur
                    heapq.heappush(pq, (nc, q))
        return None

    # ---------------------------------------------------------------- 7. nature
    def _obstacle_ok(self, tiles):
        for t in tiles:
            if not self.land(*t) or t in self.occ or t in self.clear or t in self.road_tiles or not self._plain(t):
                return False
        return True

    def _near_start(self, t):
        return abs(t[0] - self.start[0]) + abs(t[1] - self.start[1]) < 9

    def add_nature(self, kind, skey, blocked, ax, ay, bias):
        o = self.add(self.oid(skey), kind, "nature", skey, ax, ay, blocked, [], bias)
        for t in blocked:
            self.occ.add(t)
            self.blocked.add(t)
        self.nature.append(o)
        return o

    def _is_sand(self, x, y):
        return self.gm.terrain[y][x] == TERRAIN_SAND or (x, y) in self.gm.sand_roads

    def mountain(self, x, y):
        if not self.land(x, y):
            return False
        sand = self._is_sand(x, y)
        sk = self.rng.choice(["mountain_1", "mountain_2", "mountain_3"])
        key = ("red_" + sk) if sand else sk
        if _FLAT[sk] == 2:
            tiles, (ax, ay) = [(x, y), (x + 1, y)], (x + (0.2 if sand else 0.3), y + 0.2)
        else:
            tiles, (ax, ay) = [(x, y)], ((x + 0.2, y + 0.2) if sand else (x - 0.4, y + 0.4))
        if not self._obstacle_ok(tiles) or any(self._is_sand(*t) != sand for t in tiles):
            return False
        self.add_nature("mountain", key, tiles, ax, ay, 0.25)
        return True

    def tree(self, x, y):
        if not self._obstacle_ok([(x, y)]):
            return False
        if self._is_sand(x, y):
            self.add_nature("palm", self.rng.choice(["palm_1", "palm_2", "palm_3"]), [(x, y)], x + 0.1, y + 0.1, 0.2)
        elif self.rng.random() < 0.55:
            self.add_nature("pine", self.rng.choice(["pine_1", "pine_2", "pine_3"]), [(x, y)], float(x), float(y), 0.1)
        else:
            self.add_nature("oak", self.rng.choice(["oak_1", "oak_2"]), [(x, y)], float(x), float(y), 0.15)
        return True

    def rock(self, x, y):
        if not self._obstacle_ok([(x, y)]):
            return False
        if self._is_sand(x, y):
            self.add_nature("sandrock", self.rng.choice(["sandrock_1", "sandrock_2"]), [(x, y)], float(x), float(y), 0.1)
        else:
            self.add_nature("rock", self.rng.choice(["rock_1", "rock_2"]), [(x, y)], float(x), float(y), 0.05)
        return True

    def make_nature(self):
        rng = self.rng
        cells = self.land_cells
        target = int(len(cells) * 0.17)
        placed, tries = 0, 0
        while placed < target and tries < 4000:
            tries += 1
            x, y = cells[rng.randrange(len(cells))]
            if self._near_start((x, y)) and rng.random() < 0.85:
                continue
            r = rng.random()
            if r < 0.34:                                   # mountain ridge
                dx, dy = rng.choice([(2, 0), (0, 1), (2, 1), (1, 1), (2, -1)])
                cx, cy = x, y
                for _ in range(rng.randint(2, 6)):
                    if self.mountain(cx, cy):
                        placed += 2
                    cx += dx + rng.choice([0, 0, 1, -1]) * (1 if dx != 1 else 0)
                    cy += dy + rng.choice([0, 0, 0, 1, -1]) * (1 if dy else 0)
            elif r < 0.88:                                 # grove
                rad = rng.randint(2, 4)
                dens = rng.uniform(0.45, 0.8)
                for i in range(-rad, rad + 1):
                    for j in range(-rad, rad + 1):
                        if i * i + j * j <= rad * rad + 1 and rng.random() < dens and self.tree(x + i, y + j):
                            placed += 1
            else:                                          # boulders
                for _ in range(rng.randint(1, 3)):
                    if self.rock(x + rng.randint(-2, 2), y + rng.randint(-2, 2)):
                        placed += 1
        for (x, y) in cells:                               # dunes: walkable decor on sand
            if self.gm.terrain[y][x] == TERRAIN_SAND and (x, y) not in self.occ and (x, y) not in self.clear \
                    and self._plain((x, y)) and rng.random() < 0.035:
                self.add(self.oid("dune"), "dune", "nature", rng.choice(["dune_1", "dune_2", "dune_3"]),
                         float(x), float(y), [], [], -0.3)

    # ---------------------------------------------------------------- 8. repair
    def _passable(self, x, y, creatures_block):
        if not self.land(x, y):
            return False
        o = self.gm.blocked_map.get((x, y))
        return o is None or (o.obj_type.startswith("creature_") and not creatures_block)

    def reach(self, creatures_block=False):
        """Tiles the hero can reach from the start using the engine's own movement rules (stacks can be beaten)."""
        gm = self.gm
        gm.rebuild_index()
        seen = {self.start}
        dq = deque([self.start])
        while dq:
            cx, cy = dq.popleft()
            here = gm.trigger_map.get((cx, cy))
            if here is not None and here.sprite_cat == "pickups" and (cx, cy) != self.start:
                continue            # pickups are dead ends for path finding
            for dx, dy in NEIGHBORS_8:
                q = (cx + dx, cy + dy)
                if q in seen or not self._passable(q[0], q[1], creatures_block):
                    continue
                if dx and dy and not self._passable(cx + dx, cy, creatures_block) \
                        and not self._passable(cx, cy + dy, creatures_block):
                    continue
                seen.add(q)
                dq.append(q)
        return seen

    def repair(self):
        gm = self.gm
        for _round in range(60):
            seen = self.reach()
            bad = []
            for o in gm.objects:
                if o.obj_type.startswith("creature_"):
                    t = o.blocked_tiles[0]
                    ok = any((t[0] + dx, t[1] + dy) in seen for dx, dy in NEIGHBORS_8)
                elif o.trigger_tiles:
                    ok = o.trigger_tiles[0] in seen
                else:
                    continue
                if not ok:
                    bad.append(o)
            if not bad:
                return
            target = bad[0]
            tile = target.blocked_tiles[0] if target.obj_type.startswith("creature_") else target.trigger_tiles[0]
            if not self._carve(tile, seen):
                self._drop(target)
        seen = self.reach()
        for o in list(gm.objects):
            if o.trigger_tiles and o.trigger_tiles[0] not in seen:
                self._drop(o)

    def _carve(self, goal, seen):
        """Cheapest route from the reachable region to goal; mountains / trees on the way are removed."""
        gm = self.gm
        gm.rebuild_index()
        best = {t: 0.0 for t in seen}
        pq = [(0.0, t) for t in seen]
        heapq.heapify(pq)
        prev = {}
        while pq:
            c, cur = heapq.heappop(pq)
            if cur == goal:
                break
            if c > best.get(cur, 1e9):
                continue
            for dx, dy in NEIGHBORS_8:
                q = (cur[0] + dx, cur[1] + dy)
                if not self.land(*q):
                    continue
                o = gm.blocked_map.get(q)
                cost = 1.0
                if o is not None:
                    if o.sprite_cat == "nature":
                        cost = 5.0
                    elif o.obj_type.startswith("creature_") or q == goal:
                        cost = 2.0
                    else:
                        continue
                if c + cost < best.get(q, 1e9):
                    best[q] = c + cost
                    prev[q] = cur
                    heapq.heappush(pq, (c + cost, q))
        if goal not in prev:
            return False
        cur, removed = goal, False
        while cur in prev:
            o = gm.blocked_map.get(cur)
            if o is not None and o.sprite_cat == "nature":
                self.remove_object(o)
                gm.rebuild_index()
                removed = True
            cur = prev[cur]
        return removed

    def prune_orphans(self):
        """Waystones are only useful in pairs: if repair dropped one, its twin is removed too."""
        ids = {o.obj_id for o in self.gm.objects}
        for o in list(self.gm.objects):
            if o.obj_type == "waystone" and o.payload.get("pair") not in ids:
                self.remove_object(o)
        # a guard whose prize was dropped would stand around for nothing: keep it only as a roaming stack
        for o in self.gm.objects:
            if o.payload.get("guard") and o.payload["guard"] not in ids:
                o.payload.pop("guard")

    def remove_object(self, o):
        if o in self.gm.objects:
            self.gm.objects.remove(o)
        for t in o.blocked_tiles:
            self.blocked.discard(t)
            self.occ.discard(t)

    def _drop(self, o):
        self.remove_object(o)
        g = o.payload.get("guard")
        if g:
            for c in list(self.gm.objects):
                if c.obj_id == g:
                    self.remove_object(c)
        self.gm.rebuild_index()


# ---------------------------------------------------------------- public API
def normalize_spec(spec=None):
    s = dict(DEFAULT_SPEC)
    s.update(spec or {})
    s["seed"] = int(s["seed"])
    for key, table in (("size", MAP_SIZES), ("water", WATER_LEVELS), ("difficulty", DIFFICULTY)):
        if s[key] not in table:
            s[key] = DEFAULT_SPEC[key]
    if s["biome"] not in BIOMES:
        s["biome"] = "meadow"
    return s


NAME_A = ("Ashen", "Verdant", "Golden", "Mistral", "Gilded", "Silverleaf", "Hollow", "Dawnlit", "Emberfall", "Thorn",
          "Larkspur", "Stormwatch", "Sunken", "Highbanner", "Wyrmrest", "Amber", "Cinder", "Moonvale")
NAME_B = {"meadow": ("Meadows", "Marches", "Vale", "Reaches", "Downs", "Greens", "Heartland"),
          "desert": ("Dunes", "Wastes", "Sands", "Mesas", "Caravan Road", "Expanse", "Badlands"),
          "mixed": ("Frontier", "Borderlands", "Reaches", "Steppe", "Highlands", "Marches", "Isles")}


def map_name(spec):
    r = random.Random(spec["seed"] * 31 + 7)
    return f"{r.choice(NAME_A)} {r.choice(NAME_B[spec['biome']])}"


def generate_map(gm, spec=None):
    """Fill the GameMap `gm` in place from the spec.  Retries with a derived seed if a layout is unusable."""
    spec = normalize_spec(spec)
    last = None
    for attempt in range(6):
        trial = dict(spec)
        trial["seed"] = spec["seed"] + attempt * 100003
        try:
            _generate(gm, trial, spec)
            gm.spec = spec
            return gm
        except MapGenError as e:      # pragma: no cover - only for pathological layouts
            last = e
    raise last


def _generate(gm, spec, orig):
    gm.objects = []
    gm.sand_roads = set()
    b = _Builder(gm, spec)
    b.build_terrain()
    b.measure()
    gm.name = map_name(orig)
    gm.theme = "desert" if spec["biome"] == "desert" else "meadow"
    b.add_castle()
    b.populate()
    b.make_roads()
    b.make_nature()
    b.repair()
    b.prune_orphans()
    gm.rebuild_index()
    gm.hero_start = b.start
    gm.hero_start_dir = "E"
    gm.cam_center = (b.start[0] - 1.0, b.start[1] - 1.0)
    gm.zone_of_tile = b.zone_of
    if not gm.is_walkable(*b.start):
        raise MapGenError("blocked start")
    seen = b.reach()
    gate = [t for t in gm.objects[0].trigger_tiles]
    if not any(t in seen for t in gate):
        raise MapGenError("castle gate unreachable")


def stats(gm):
    """Quick summary used by tests and the setup screen."""
    land = sum(1 for row in gm.terrain for t in row if t != TERRAIN_WATER)
    counts = {}
    for o in gm.objects:
        counts[o.obj_type] = counts.get(o.obj_type, 0) + 1
    return {"land": land, "objects": len(gm.objects), "counts": counts}
