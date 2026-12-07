"""
Valenhold Meadow — Stage 01 Map Data.
Faithfully reproduces every terrain tile, coastline, cobblestone road, fortress,
shrine, resource pickup, treasure chest, mountain range, pine forest, and oak grove
from concept/overall-graphics-reference.zip (champions.jpg, champions-grid.jpg,
and champions-walkability.jpg), with clean navigable paths to every single landmark.
"""
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional
from game.constants import TERRAIN_WATER, TERRAIN_GRASS, TERRAIN_ROAD


@dataclass
class MapObject:
    obj_id: str
    obj_type: str
    sprite_cat: str
    sprite_key: str
    anchor_gx: float
    anchor_gy: float
    blocked_tiles: List[Tuple[int, int]] = field(default_factory=list)
    trigger_tiles: List[Tuple[int, int]] = field(default_factory=list)
    depth_bias: float = 0.0
    phase_offset: float = 0.0
    collected: bool = False
    visited: bool = False
    claimed: bool = False
    payload: Dict = field(default_factory=dict)

    @property
    def depth_key(self):
        return (self.anchor_gx + self.anchor_gy) + self.depth_bias


class GameMap:
    def __init__(self, stage="valenhold", spec=None):
        self.stage = stage
        self.spec = None
        self.sand_roads = set()       # road tiles laid over sand (caravan roads, v0.09)
        self.theme = "meadow"
        self.cam_center = (12.2, 11.4)
        self.width = 26
        self.height = 26
        self.name = "Valenhold Meadow"
        self.terrain: List[List[int]] = [[TERRAIN_WATER for _ in range(self.width)] for _ in range(self.height)]
        self.grass_variant: List[List[int]] = [[0 for _ in range(self.width)] for _ in range(self.height)]
        self.objects: List[MapObject] = []
        self.hero_start = (10, 12)
        self.hero_start_dir = "E"

        self.blocked_map: Dict[Tuple[int, int], MapObject] = {}
        self.trigger_map: Dict[Tuple[int, int], MapObject] = {}

        if stage == "random":
            from game.mapgen import generate_map
            generate_map(self, spec)
        elif stage == "desert":
            from game.desert_stage import build_sunscorch
            build_sunscorch(self)
        else:
            self._build_valenhold_meadow()
        self.rebuild_index()

    def in_bounds(self, gx, gy):
        return 0 <= gx < self.width and 0 <= gy < self.height

    def get_terrain(self, gx, gy):
        if not self.in_bounds(gx, gy):
            return TERRAIN_WATER
        return self.terrain[gy][gx]

    def is_water(self, gx, gy):
        return self.get_terrain(gx, gy) == TERRAIN_WATER

    def is_walkable(self, gx, gy):
        if not self.in_bounds(gx, gy):
            return False
        if self.terrain[gy][gx] == TERRAIN_WATER:
            return False
        if (gx, gy) in self.blocked_map:
            return False
        return True

    def get_object_at(self, gx, gy) -> Optional[MapObject]:
        if (gx, gy) in self.trigger_map:
            return self.trigger_map[(gx, gy)]
        if (gx, gy) in self.blocked_map:
            return self.blocked_map[(gx, gy)]
        return None

    def rebuild_index(self):
        self.blocked_map.clear()
        self.trigger_map.clear()
        for obj in self.objects:
            if obj.collected:
                continue
            for t in obj.blocked_tiles:
                self.blocked_map[t] = obj
            for t in obj.trigger_tiles:
                self.trigger_map[t] = obj

    def _build_valenhold_meadow(self):
        # 1. Lush Island Peninsula surrounded by shimmering seas on NW, NE, SW, SE
        for gy in range(self.height):
            for gx in range(self.width):
                self.grass_variant[gy][gx] = ((gx * 7 + gy * 13 + (gx ^ gy) * 3) & 3)
                in_island = (3 <= gx <= 21) and (3 <= gy <= 20)
                # Natural sculpted coastal bays matching champions.jpg
                if gx == 3 and gy <= 12:
                    in_island = False
                if gx == 4 and gy <= 8:
                    in_island = False
                if gy == 3 and gx >= 10:
                    in_island = False
                if gy == 4 and gx >= 16:
                    in_island = False
                if gy == 20 and gx >= 11:
                    in_island = False
                if gy >= 19 and gx <= 6:
                    in_island = False
                if gx == 21 and gy <= 14:
                    in_island = False
                if gx == 20 and gy <= 10:
                    in_island = False
                if in_island:
                    self.terrain[gy][gx] = TERRAIN_GRASS

        # 2. Winding Cobblestone Road from Castle SE Gate down to SE edge
        road_tiles = [
            (9, 9), (9, 10), (10, 10), (11, 10), (11, 11),
            (12, 11), (13, 11), (13, 12), (14, 12), (15, 12),
            (16, 12), (16, 13), (17, 13), (18, 13), (19, 13),
            (19, 14), (20, 14), (21, 14), (21, 15),
        ]
        for rx, ry in road_tiles:
            if self.in_bounds(rx, ry):
                self.terrain[ry][rx] = TERRAIN_ROAD

        # 3. Hero starts cleanly in open meadow SW of Castle corner tower
        self.hero_start = (10, 12)
        self.hero_start_dir = "E"

        def add(oid, otype, cat, skey, ax, ay, blocked=None, trigger=None, bias=0.0, phase=0.0, payload=None):
            self.objects.append(MapObject(
                obj_id=oid, obj_type=otype, sprite_cat=cat, sprite_key=skey,
                anchor_gx=ax, anchor_gy=ay,
                blocked_tiles=list(blocked or []),
                trigger_tiles=list(trigger or []),
                depth_bias=bias, phase_offset=phase,
                payload=dict(payload or {}),
            ))

        # ------------------------------------------------------------
        # 4. ARCHITECTURAL & MAGICAL LANDMARKS
        # ------------------------------------------------------------
        # A. Fortress of Valenhold (5x5 footprint: gx 4..8, gy 8..12)
        castle_blocked = []
        for cx in range(4, 9):
            for cy in range(8, 13):
                self.terrain[cy][cx] = TERRAIN_GRASS
                if (cx, cy) in ((8, 9), (8, 10)):
                    continue
                castle_blocked.append((cx, cy))
        add("castle_valenhold", "castle", "structures", "castle",
            ax=6.0, ay=10.0, blocked=castle_blocked, trigger=[(8, 9), (8, 10)], bias=0.8)

        # B. Fountain of Youth (NE side of cobblestone road, plenty of breathing space below Chest #1!)
        add("fountain_youth", "fountain", "structures", "fountain",
            ax=10.8, ay=8.8,
            blocked=[(10, 8), (11, 8), (10, 9)],
            trigger=[(11, 9)], bias=0.4)

        # C. Old Post Windmill (SW meadow with open navigable path right to its SE entrance!)
        add("windmill_sw", "windmill", "structures", "windmill",
            ax=10.8, ay=17.4,
            blocked=[(10, 17), (10, 18), (11, 18)],
            trigger=[(11, 17)], bias=0.45)

        # D. Gold Mine Watchtower (NE quadrant below NE pines)
        add("gold_mine_ne", "gold_mine", "structures", "gold_mine",
            ax=11.0, ay=5.2,
            blocked=[(11, 5), (11, 6), (12, 5)],
            trigger=[(12, 6)], bias=0.45,
            payload={"daily_gold": 1000})

        # E. Ring of the Fae / Magic Mushroom Circle (Far East meadow)
        add("fairy_ring_e", "fairy_ring", "structures", "fairy_ring",
            ax=16.0, ay=5.4,
            blocked=[(16, 5), (17, 5), (16, 6)],
            trigger=[(17, 6)], bias=0.35)

        # F. Arcane Shrine / Magic Well (SE-East near sea coast)
        add("magic_well_se", "magic_well", "structures", "magic_well",
            ax=18.2, ay=7.6,
            blocked=[(18, 7)],
            trigger=[(18, 8)], bias=0.35)

        # G. Silent Crypts / Cemetery (Southern quadrant SW of cobblestone road)
        cem_blocked = []
        for cx in range(16, 19):
            for cy in range(15, 18):
                if (cx, cy) == (18, 16):
                    continue
                cem_blocked.append((cx, cy))
        add("cemetery_s", "cemetery", "structures", "cemetery",
            ax=17.0, ay=16.0,
            blocked=cem_blocked, trigger=[(18, 16)], bias=0.65,
            payload={"gold": 500})

        # ------------------------------------------------------------
        # 5. INTERACTIVE PICKUPS, TREASURES, ARTIFACT & SHRINES
        # ------------------------------------------------------------
        # Golden Cuirass Artifact (open meadow NE of Castle & east of North Mountains)
        add("artifact_cuirass", "golden_armor", "pickups", "golden_armor",
            ax=6.0, ay=5.8, trigger=[(6, 6)],
            payload={"artifact_id": "lionheart_cuirass"})

        # Treasure Chest #1 (open grass cleanly between Castle right tower & Fountain!)
        add("chest_north", "treasure_chest", "pickups", "treasure_chest",
            ax=9.0, ay=6.8, trigger=[(9, 7)],
            payload={"gold": 1500, "xp": 1000})

        # Wood Pile (SW of Hero)
        add("res_wood_1", "wood_pile", "pickups", "wood_pile",
            ax=9.4, ay=14.0, trigger=[(9, 14)],
            payload={"resource": "wood", "amount": 10})

        # Treasure Chest #2 (SW of Wood Pile, north of Windmill — open tile at (10,15) lets hero pass to Windmill!)
        add("chest_west", "treasure_chest", "pickups", "treasure_chest",
            ax=9.4, ay=15.0, trigger=[(9, 15)],
            payload={"gold": 1000, "xp": 500})

        # v0.08 Relic Caches: sealed reliquaries, each holding one named artifact (see data/artifacts.json)
        for oid, rx, ry, aid in (("relic_ne", 19, 6, "dawn_orb_pendant"), ("relic_sw", 4, 15, "oathkeeper_blade"),
                                 ("relic_se", 20, 15, "swift_hours_ring")):
            add(oid, "relic_cache", "pickups", "relic_cache", ax=float(rx), ay=float(ry), trigger=[(rx, ry)],
                payload={"artifact_id": aid})

        # Campfire (glowing cleanly in open meadow east of Fountain & south of Gold Mine!)
        add("campfire_mid", "campfire", "pickups", "campfire",
            ax=12.4, ay=7.8, trigger=[(12, 8)],
            payload={"gold": 500, "resource": "wood", "amount": 5})

        # Gold Pile (on cobblestone road SE of Fountain)
        add("res_gold_1", "gold_pile", "pickups", "gold_pile",
            ax=13.0, ay=11.0, trigger=[(13, 11)],
            payload={"resource": "gold", "amount": 750})

        # Witch's Bubbling Cauldron (on road SE of Gold Pile)
        add("cauldron_road", "cauldron", "pickups", "cauldron",
            ax=14.4, ay=12.0, trigger=[(14, 12)],
            payload={"spell_power": 1})

        # Sulfur Pile (on road SE of Cauldron)
        add("res_sulfur_1", "sulfur_pile", "pickups", "sulfur_pile",
            ax=16.0, ay=12.8, trigger=[(16, 13)],
            payload={"resource": "sulfur", "amount": 6})

        # Gems Pile (on road SE of Sulfur)
        add("res_gems_1", "gems_pile", "pickups", "gems_pile",
            ax=18.0, ay=13.0, trigger=[(18, 13)],
            payload={"resource": "gems", "amount": 5})

        # Crystal Cluster (glowing spires just east of road beside Gems!)
        add("res_crystal_1", "crystal_cluster", "pickups", "crystal_cluster",
            ax=19.2, ay=12.0, trigger=[(19, 12)],
            payload={"resource": "crystal", "amount": 5})

        # ------------------------------------------------------------
        # 6. NATURAL TERRAIN OBSTACLES
        # ------------------------------------------------------------
        # Northern Mountains
        north_mtns = [
            ("mtn_n1", "mountain_2", 4.3, 6.2, [(4, 6), (5, 6)]),
            ("mtn_n2", "mountain_1", 4.4, 4.8, [(4, 5), (5, 5)]),
            ("mtn_n3", "mountain_3", 5.6, 4.4, [(6, 4)]),
        ]
        for mid, sk, ax, ay, bl in north_mtns:
            for bx, by in bl:
                self.terrain[by][bx] = TERRAIN_GRASS
            add(mid, "mountain", "nature", sk, ax, ay, blocked=bl, bias=0.25)

        # Western Mountains
        west_mtns = [
            ("mtn_w1", "mountain_2", 5.6, 14.4, [(5, 14), (6, 14)]),
            ("mtn_w2", "mountain_1", 6.4, 15.8, [(6, 15), (6, 16)]),
            ("mtn_w3", "mountain_1", 7.4, 17.2, [(7, 17), (8, 17)]),
            ("mtn_w4", "mountain_3", 7.0, 14.0, [(7, 14)]),
        ]
        for mid, sk, ax, ay, bl in west_mtns:
            for bx, by in bl:
                self.terrain[by][bx] = TERRAIN_GRASS
            add(mid, "mountain", "nature", sk, ax, ay, blocked=bl, bias=0.25)

        # NE Pine Forest
        ne_pines = [
            (7, 4, "pine_1"), (8, 4, "pine_2"), (9, 4, "pine_1"),
            (8, 5, "pine_2"), (9, 5, "pine_3"), (10, 4, "pine_1"),
            (11, 4, "pine_2"), (12, 4, "pine_1"), (13, 4, "pine_2"),
            (13, 5, "pine_1"), (14, 4, "pine_3"), (15, 4, "pine_2"),
        ]
        for i, (px, py, sk) in enumerate(ne_pines):
            if self.terrain[py][px] == TERRAIN_GRASS:
                add(f"pine_ne_{i}", "pine", "nature", sk, px, py, blocked=[(px, py)], bias=0.1)

        # SW-Center Pine Grove (leaves clear corridor at gx=10..11, gy=13..16 to reach Windmill!)
        sw_pines = [
            (12, 13, "pine_1"), (13, 13, "pine_2"), (12, 14, "pine_1"),
            (13, 14, "pine_2"), (14, 15, "pine_1"), (13, 16, "pine_2"),
            (14, 16, "pine_3"), (13, 17, "pine_2"), (12, 16, "pine_3"),
        ]
        for i, (px, py, sk) in enumerate(sw_pines):
            add(f"pine_sw_{i}", "pine", "nature", sk, px, py, blocked=[(px, py)], bias=0.1)

        # Eastern Gnarled Oak Grove (cleanly east of Campfire & Road, west of Magic Well!)
        east_oaks = [
            (14, 8, "oak_1"), (15, 8, "oak_2"), (15, 9, "oak_1"),
            (16, 8, "oak_2"), (16, 9, "oak_1"), (16, 10, "oak_2"),
            (17, 9, "oak_1"), (17, 10, "oak_2"), (17, 11, "oak_1"),
        ]
        for i, (ox, oy, sk) in enumerate(east_oaks):
            add(f"oak_e_{i}", "oak", "nature", sk, ox, oy, blocked=[(ox, oy)], bias=0.15)

        # Decorative Granite Boulders
        rocks = [
            ("rock_mine", "rock_1", 10, 6),
            ("rock_east", "rock_2", 14, 5),
            ("rock_south", "rock_1", 15, 14),
        ]
        for rid, sk, rx, ry in rocks:
            add(rid, "rock", "nature", sk, rx, ry, blocked=[(rx, ry)], bias=0.05)

        # ------------------------------------------------------------
        # 7. v0.07 RESOURCE MINES (each flagged mine pays out at every dawn)
        # ------------------------------------------------------------
        # Greenhollow Sawmill (SW shore, +2 Wood / day)
        add("sawmill_sw", "sawmill", "structures", "sawmill",
            ax=4.6, ay=16.6, blocked=[(4, 16), (5, 16), (4, 17)], trigger=[(5, 17)], bias=0.45)
        # Brimstone Pit (southern flats, +1 Sulfur / day)
        add("sulfur_pit_s", "sulfur_pit", "structures", "sulfur_pit",
            ax=15.4, ay=18.2, blocked=[(15, 18), (16, 18)], trigger=[(15, 19)], bias=0.3)
        # Gem Quarry (south-east shore, +1 Gems / day)
        add("gem_quarry_se", "gem_quarry", "structures", "gem_quarry",
            ax=20.0, ay=17.4, blocked=[(20, 17), (20, 18), (21, 18)], trigger=[(19, 18)], bias=0.45)
        # Crystal Cavern (far southern spit, +1 Crystal / day)
        add("crystal_cavern_s", "crystal_cavern", "structures", "crystal_cavern",
            ax=8.4, ay=19.2, blocked=[(8, 19), (9, 19)], trigger=[(9, 20)], bias=0.45)
