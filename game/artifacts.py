"""
Artifacts & equipment rules for Champions of Honor (v0.08).

Pure Python (no pygame) so it can be unit-tested headless.  A hero owns

    equipment : {slot: artifact_id}     one artifact per slot (helm, neck, cloak, weapon, armor, shield, ring, boots)
    backpack  : [artifact_id, ...]      spare artifacts, at most ``backpack_size()``

Worn artifacts add their ``mods`` to the hero (attack, defense, spell_power, knowledge, luck, movement,
max_mana, daily_gold).  Wearing several pieces of a SET (data/artifacts.json "sets") adds the bonus of the
highest tier reached.  Data lives in data/artifacts.json.
"""
import json
import os

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "artifacts.json")
_CACHE = None

MOD_LABELS = {
    "attack": "Attack", "defense": "Defense", "spell_power": "Spell Power", "knowledge": "Knowledge",
    "luck": "Luck", "movement": "Movement", "max_mana": "Max Mana", "daily_gold": "Gold per day",
}
# (attack, defense) that the five pre-v0.08 artifacts added permanently to the base stats (for save migration)
LEGACY_STATS = {"lionheart_cuirass": (1, 2), "resolve_plate": (0, 2), "starweave_robe": (1, 1),
                "fortune_clover": (1, 1), "lion_shield": (0, 3)}
RARITY_COLORS = {"common": (196, 190, 170), "rare": (110, 176, 255), "relic": (255, 206, 92)}


def load():
    global _CACHE
    if _CACHE is None:
        with open(_DATA, "r", encoding="utf-8") as f:
            _CACHE = json.load(f)
    return _CACHE


def all_ids():
    return list(load()["artifacts"].keys())


def get(aid):
    return load()["artifacts"][aid]


def exists(aid):
    return aid in load()["artifacts"]


def name(aid):
    return get(aid)["name"]


def slot_order():
    return list(load()["slot_order"])


def slot_name(slot):
    return load()["slots"][slot]


def backpack_size():
    return int(load()["backpack_size"])


def legacy_id(art_name):
    """Map a pre-v0.08 artifact NAME (saved as a plain string) to its id, or None."""
    for aid, a in load()["artifacts"].items():
        if art_name in (a["name"], a.get("legacy")):
            return aid
    return None


def set_of(aid):
    for sid, s in load()["sets"].items():
        if aid in s["pieces"]:
            return sid
    return None


# ------------------------------------------------------------------------------------ bonuses
def active_sets(equipment):
    """[(set_id, pieces_worn, pieces_total, bonus_dict)] for every set with at least one worn piece."""
    worn = set(equipment.values())
    out = []
    for sid, s in load()["sets"].items():
        n = sum(1 for p in s["pieces"] if p in worn)
        if n == 0:
            continue
        bonus, best = {}, 0
        for tier, b in s["bonus_at"].items():
            if int(tier) <= n and int(tier) > best:
                best, bonus = int(tier), b
        out.append((sid, n, len(s["pieces"]), dict(bonus)))
    return out


def bonuses(equipment):
    """Total modifiers of everything worn (items + set bonuses): {mod_key: value}."""
    total = {}
    for aid in equipment.values():
        if not exists(aid):
            continue
        for k, v in get(aid)["mods"].items():
            total[k] = total.get(k, 0) + v
    for _sid, _n, _t, b in active_sets(equipment):
        for k, v in b.items():
            total[k] = total.get(k, 0) + v
    return total


def format_mods(mods, sep=", "):
    parts = []
    for k, v in mods.items():
        label = MOD_LABELS.get(k, k)
        parts.append(f"{v:+d} {label}")
    return sep.join(parts)


# ------------------------------------------------------------------------------------ actions
def equip(equipment, backpack, aid):
    """Wear ``aid`` (which must be in the backpack).  A previously worn item in that slot returns to the pack.
    Returns (ok, message)."""
    if aid not in backpack:
        return False, "That artifact is not in your backpack."
    slot = get(aid)["slot"]
    backpack.remove(aid)
    old = equipment.get(slot)
    equipment[slot] = aid
    if old is not None:
        backpack.append(old)
        return True, f"{name(aid)} is worn; {name(old)} goes back to the pack."
    return True, f"{name(aid)} is worn ({format_mods(get(aid)['mods'])})."


def unequip(equipment, backpack, slot):
    """Take the artifact in ``slot`` off into the backpack.  Returns (ok, message)."""
    aid = equipment.get(slot)
    if aid is None:
        return False, "Nothing is worn in that slot."
    if len(backpack) >= backpack_size():
        return False, "The backpack is full."
    del equipment[slot]
    backpack.append(aid)
    return True, f"{name(aid)} is taken off."


def can_carry(equipment, backpack, aid):
    """True when ``aid`` can be picked up (a free slot to wear it in, or room in the backpack)."""
    return get(aid)["slot"] not in equipment or len(backpack) < backpack_size()


def acquire(equipment, backpack, aid):
    """Pick up an artifact: it is worn at once if its slot is free, otherwise it goes to the backpack.
    Returns "worn", "pack" or "full" (not picked up)."""
    if not can_carry(equipment, backpack, aid):
        return "full"
    slot = get(aid)["slot"]
    if slot not in equipment:
        equipment[slot] = aid
        return "worn"
    backpack.append(aid)
    return "pack"


def owns(equipment, backpack, aid):
    return aid in backpack or aid in equipment.values()


def owned_names(equipment, backpack):
    ids = [equipment[s] for s in slot_order() if s in equipment] + list(backpack)
    return [name(a) for a in ids if exists(a)]
