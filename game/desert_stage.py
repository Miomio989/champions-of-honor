"""
Stage 02 — Sunscorch Dunes. Layout transcribed tile-by-tile from concept/desert.jpg:
canyon-strata ridges to the north, a palm grove in the west, the Ziggurat of the Sunken Kings,
a crystal-orb obelisk, nomad manor, columned Sun Temple, an oasis, four artifacts and eight
NEUTRAL creatures (no flags, no mechanics yet).
"""
from game.constants import TERRAIN_SAND


# v0.08 artifact spoils of the neutral stacks (creature key -> artifact id, see data/artifacts.json)
DROPS = {
    "dune_brute": "tusk_mace", "emerald_basilisk": "basilisk_staff", "prism_unicorn": "mirage_veil",
    "sand_squid": "courier_boots", "dune_jackal": "swift_hours_ring", "carrion_vulture": "ironbrow_helm",
}


def build_sunscorch(gm):
    from game.map_data import MapObject
    gm.width = gm.height = 30
    gm.name = "Sunscorch Dunes"
    gm.theme = "desert"
    gm.cam_center = (15.5, 14.5)
    gm.terrain = [[TERRAIN_SAND for _ in range(gm.width)] for _ in range(gm.height)]
    gm.grass_variant = [[((x * 7 + y * 13 + (x ^ y) * 3) & 3) for x in range(gm.width)] for y in range(gm.height)]
    gm.hero_start = (14, 19)
    gm.hero_start_dir = "E"

    def add(oid, otype, cat, skey, ax, ay, blocked=(), trigger=(), bias=0.0, payload=None, phase=0.0):
        gm.objects.append(MapObject(obj_id=oid, obj_type=otype, sprite_cat=cat, sprite_key=skey,
                                    anchor_gx=ax, anchor_gy=ay, blocked_tiles=list(blocked),
                                    trigger_tiles=list(trigger), depth_bias=bias, phase_offset=phase,
                                    payload=dict(payload or {})))

    def box(cx, cy, x0, x1, y0, y1):
        return [(cx + dx, cy + dy) for dx in range(x0, x1 + 1) for dy in range(y0, y1 + 1)]

    # ---- landmarks (blocked footprint + one interactive tile on the SE/visible side)
    add("ziggurat", "ziggurat", "structures", "ziggurat", 16.0, 8.0, box(16, 8, -2, 1, -2, 1), [(18, 8)], 0.6)
    add("crystal_tower", "crystal_tower", "structures", "crystal_tower", 17.0, 14.0, [(17, 14)], [(18, 14)], 0.5)
    add("nomad_manor", "nomad_manor", "structures", "nomad_manor", 10.5, 20.0, box(10, 20, -1, 0, -1, 0), [(12, 20)], 0.5)
    add("sun_temple", "sun_temple", "structures", "sun_temple", 22.0, 22.0, box(22, 22, -2, 2, -2, 1), [(25, 22)], 0.6)
    add("oasis", "oasis", "nature", "oasis", 22.0, 16.0, box(22, 16, -1, 1, -1, 0), [(22, 18)], 0.3)

    # ---- canyon strata mountains
    for i, (sk, x, y) in enumerate([("red_mountain_2", 10, 7), ("red_mountain_1", 11, 5), ("red_mountain_3", 13, 3),
                                    ("red_mountain_1", 13, 24), ("red_mountain_2", 15, 26), ("red_mountain_3", 17, 25),
                                    ("red_mountain_3", 6, 13)]):
        add(f"rmtn_{i}", "mountain", "nature", sk, x + 0.2, y + 0.2, box(x, y, 0, 1, 0, 0), bias=0.25)

    # ---- palm grove
    for i, (sk, x, y) in enumerate([("palm_1", 8, 11), ("palm_2", 9, 13), ("palm_1", 10, 10), ("palm_3", 11, 11),
                                    ("palm_2", 9, 15), ("palm_1", 12, 17), ("palm_3", 12, 14), ("palm_2", 12, 9)]):
        add(f"palm_{i}", "palm", "nature", sk, x + 0.1, y + 0.1, [(x, y)], bias=0.2)

    # ---- dunes (decor, walkable) and sandstone rocks
    for i, (sk, x, y) in enumerate([("dune_1", 16, 20), ("dune_2", 22, 11), ("dune_3", 23, 12), ("dune_1", 25, 14),
                                    ("dune_2", 16, 21), ("dune_3", 18, 12), ("dune_1", 21, 13)]):
        add(f"dune_{i}", "dune", "nature", sk, x, y, bias=-0.3)
    for i, (sk, x, y) in enumerate([("sandrock_1", 19, 23), ("sandrock_2", 18, 12), ("sandrock_2", 8, 20)]):
        add(f"srock_{i}", "sandrock", "nature", sk, x, y, [(x, y)], bias=0.1)

    # ---- artifacts
    add("art_cuirass", "plate_cuirass", "pickups", "plate_cuirass", 14.0, 17.0, trigger=[(14, 17)],
        payload={"artifact_id": "resolve_plate"})
    add("art_robe", "archmage_robe", "pickups", "archmage_robe", 18.0, 24.0, trigger=[(18, 24)],
        payload={"artifact_id": "starweave_robe"})
    add("art_clover", "clover_of_fortune", "pickups", "clover_of_fortune", 21.0, 25.0, trigger=[(21, 25)],
        payload={"artifact_id": "fortune_clover"})
    add("art_shield", "lion_shield", "pickups", "lion_shield", 24.0, 20.0, trigger=[(24, 20)],
        payload={"artifact_id": "lion_shield"})
    # v0.08 Relic Caches (one named artifact each)
    add("relic_nw", "relic_cache", "pickups", "relic_cache", 4.0, 6.0, trigger=[(4, 6)], payload={"artifact_id": "warden_signet"})
    add("relic_ne", "relic_cache", "pickups", "relic_cache", 27.0, 9.0, trigger=[(27, 9)], payload={"artifact_id": "clear_thought_circlet"})
    add("res_gold_d", "gold_pile", "pickups", "gold_pile", 15.0, 21.0, trigger=[(15, 21)],
        payload={"resource": "gold", "amount": 1000})
    add("res_wood_d", "wood_pile", "pickups", "wood_pile", 13.0, 20.0, trigger=[(13, 21)],
        payload={"resource": "wood", "amount": 8})

    # ---- v0.07 resource mines; the farther ones are GUARDED by the neutral stacks (win the fight first)
    add("sawmill_d", "sawmill", "structures", "sawmill", 9.0, 23.0, [(9, 23), (10, 23)], [(10, 24)], 0.45)
    add("gold_mine_d", "gold_mine", "structures", "gold_mine", 4.2, 16.4, [(4, 16), (5, 16), (4, 17)], [(5, 17)], 0.45,
        payload={"daily_gold": 1000, "guard": "creature_sand_squid"})
    add("gem_quarry_d", "gem_quarry", "structures", "gem_quarry", 4.0, 11.0, [(4, 11), (4, 12)], [(5, 12)], 0.45,
        payload={"guard": "creature_dune_brute"})
    add("sulfur_pit_d", "sulfur_pit", "structures", "sulfur_pit", 24.0, 5.0, [(24, 5), (25, 5)], [(24, 6)], 0.3,
        payload={"guard": "creature_emerald_basilisk"})
    add("crystal_cavern_d", "crystal_cavern", "structures", "crystal_cavern", 26.0, 12.4, [(26, 12), (26, 13)], [(25, 13)], 0.45,
        payload={"guard": "creature_prism_unicorn"})

    # ---- NEUTRAL creatures (never flagged; mechanics to come)
    # v0.04: every stack now fights. Counts tuned with the battle simulator (see data/creatures.json).
    for i, (key, x, y, ph, n) in enumerate([("dune_brute", 6, 12, 0.0, 5), ("sand_squid", 7, 17, 0.3, 12), ("dune_jackal", 15, 17, 0.1, 18),
                                            ("carrion_vulture", 19, 18, 0.5, 14), ("prism_unicorn", 19, 12, 0.2, 3),
                                            ("emerald_basilisk", 21, 9, 0.7, 6), ("nomad_spearman", 16, 23, 0.4, 16),
                                            ("sand_imp", 26, 16, 0.6, 36)]):
        payload = {"neutral": True, "ukey": key, "count": n}
        if key in DROPS:
            payload["drop"] = DROPS[key]       # v0.08: the routed stack leaves this artifact behind
        add(f"creature_{key}", "creature_" + key, "creatures", key, x, y, [(x, y)], bias=0.15,
            payload=payload, phase=ph)
