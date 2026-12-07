"""
Resource mines for Champions of Honor (v0.07) - pure Python, headless-testable.

Five mine types (data/mines.json): Gold Mine (+1,000 Gold), Sawmill (+2 Wood), Brimstone Pit (+1 Sulfur),
Gem Quarry (+1 Gems) and Crystal Cavern (+1 Crystal) per day once flagged by the hero.

A mine may be GUARDED: its payload names a neutral creature stack ("guard": obj_id). While that stack is
still alive the hero cannot raise his banner, he has to win the battle first.

The Kingdom income report (hotkey O) adds up every source of daily income: Towns, the Stewardship
Discipline and all flagged mines.
"""
import json
import os
from game.constants import DATA_DIR

RES_ORDER = ("gold", "wood", "sulfur", "gems", "crystal")
RES_NAMES = {"gold": "Gold", "wood": "Wood", "sulfur": "Sulfur", "gems": "Gems", "crystal": "Crystal"}

_CACHE = None


def load_mines():
    global _CACHE
    if _CACHE is None:
        with open(os.path.join(DATA_DIR, "mines.json"), "r", encoding="utf-8") as f:
            _CACHE = json.load(f)
    return _CACHE


def is_mine(obj_type):
    return obj_type in load_mines()


def mine_info(obj):
    """name / resource / daily amount of a mine object (per-object payload may override the amount)."""
    base = load_mines()[obj.obj_type]
    if "daily" in obj.payload:
        daily = int(obj.payload["daily"])
    elif base["resource"] == "gold" and "daily_gold" in obj.payload:
        daily = int(obj.payload["daily_gold"])
    else:
        daily = int(base["daily"])
    return {"name": base["name"], "resource": base["resource"], "daily": daily, "flag": base.get("flag", "Mine Claimed!")}


def guard_of(game_map, obj):
    """The living neutral stack guarding this mine, or None."""
    gid = obj.payload.get("guard")
    if not gid:
        return None
    for o in game_map.objects:
        if o.obj_id == gid and not o.collected:
            return o
    return None


def claim(game_map, obj):
    """Try to flag a mine. Returns 'claimed', 'owned' or 'guarded' (state is only changed on 'claimed')."""
    if obj.claimed:
        return "owned"
    if guard_of(game_map, obj) is not None:
        return "guarded"
    obj.claimed = True
    obj.visited = True
    return "claimed"


def owned_mines(objects):
    return [o for o in objects if o.claimed and is_mine(o.obj_type) and not o.collected]


def mine_income(objects):
    """{'gold': n, 'wood': n, ...} produced every dawn by the flagged mines."""
    inc = {k: 0 for k in RES_ORDER}
    for o in owned_mines(objects):
        info = mine_info(o)
        inc[info["resource"]] += info["daily"]
    return inc


def kingdom_income(objects, towns=None, hero=None):
    """Total daily income of every kind: {'gold', 'wood', ...} plus a breakdown list of (source, resource, amount)."""
    total = {k: 0 for k in RES_ORDER}
    rows = []
    for t in (towns or {}).values():
        g = t.income()
        if g:
            total["gold"] += g
            rows.append((t.name, "gold", g))
    stew = hero.daily_gold_bonus if hero is not None else 0
    if stew:
        total["gold"] += stew
        rows.append(("Stewardship", "gold", stew))
    for o in owned_mines(objects):
        info = mine_info(o)
        total[info["resource"]] += info["daily"]
        rows.append((info["name"], info["resource"], info["daily"]))
    return total, rows


def format_income(inc, only_nonzero=True):
    parts = []
    for k in RES_ORDER:
        v = inc.get(k, 0)
        if v or not only_nonzero:
            parts.append(f"+{v:,} {RES_NAMES[k]}")
    return ", ".join(parts)


def mine_status(game_map, obj, lore=None):
    """('owned' | 'guarded' | 'free', text) for one mine, used by the Kingdom Overview and the inspector."""
    info = mine_info(obj)
    yld = f"+{info['daily']:,} {RES_NAMES[info['resource']]}/day"
    if obj.claimed:
        return "owned", f"{yld}, flagged"
    g = guard_of(game_map, obj)
    if g is not None:
        gname = (lore or {}).get(g.obj_type, {}).get("name", "monsters")
        return "guarded", f"{yld} when claimed, guarded by {g.payload.get('count', '?')} {gname}"
    return "free", f"{yld} when claimed, unguarded - ride in to raise your banner"


def overview_text(game_map, towns=None, hero=None, lore=None):
    """Body text of the Kingdom Overview dialog: daily income, its sources and the state of every mine."""
    total, rows = kingdom_income(game_map.objects, towns, hero)
    inc = format_income(total) or "no income yet"
    parts = [f"Every dawn your realm yields {inc}."]
    if rows:
        parts.append("Sources: " + "; ".join(f"{src} {format_income({res: amt})}" for src, res, amt in rows) + ".")
    mines = [o for o in game_map.objects if is_mine(o.obj_type) and not o.collected]
    owned = sum(1 for o in mines if o.claimed)
    parts.append(f"Mines on this map: {owned} of {len(mines)} flagged.")
    for o in mines:
        state, txt = mine_status(game_map, o, lore)
        mark = {"owned": "[x]", "guarded": "[!]", "free": "[ ]"}[state]
        parts.append(f"{mark} {mine_info(o)['name']}: {txt}.")
    return " ".join(parts)
