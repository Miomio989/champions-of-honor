"""
Town rules for Champions of Honor (v0.05) - the Fortress of Valenhold.

Pure game logic (no pygame imports) so construction, recruitment, income and the
marketplace can be simulated and unit-tested headless.  The town screen
(game/town_ui.py) is only a front-end over these rules.

Rules in brief
  * One building may be raised per day; costs are paid from the shared resource dict.
  * Buildings have prerequisites (see data/buildings.json).
  * Dwellings hold a stock of troops that grows every week (stock capped at 3 weeks of
    growth); a freshly built dwelling starts with one week of troops ready.
  * Village Hall / Town Hall / Capitol set the daily Gold income (highest one counts).
  * Marketplace trades Gold <-> resources, Stables give a weekly movement bonus to a
    visiting hero, Mage Guild refills Mana and teaches a spell.
"""
import json
import os

from game.constants import DATA_DIR

RESOURCE_KEYS = ("gold", "wood", "sulfur", "gems", "crystal")
STABLES_BONUS_MP = 400

_DATA = None


def load_town_data():
    global _DATA
    if _DATA is None:
        with open(os.path.join(DATA_DIR, "buildings.json"), "r", encoding="utf-8") as f:
            _DATA = json.load(f)
    return _DATA


def buildings():
    return load_town_data()["buildings"]


def build_order():
    return list(load_town_data()["order"])


class Town:
    def __init__(self, obj_id="castle_valenhold", name="Fortress of Valenhold"):
        self.obj_id = obj_id
        self.name = name
        self.built = set()
        self.avail = {}           # dwelling building id -> troops ready to hire
        self.built_today = False
        self.stables_used = False  # reset every week
        for bid, b in buildings().items():
            if b.get("start"):
                self.built.add(bid)
                if "recruit" in b:
                    self.avail[bid] = int(b["weekly"])

    # ------------------------------------------------------------------ queries
    def has(self, bid):
        return bid in self.built

    def missing_requirements(self, bid):
        return [r for r in buildings()[bid].get("requires", []) if r not in self.built]

    def cost_of(self, bid):
        return dict(buildings()[bid].get("cost", {}))

    def can_afford(self, bid, resources):
        return all(resources.get(k, 0) >= v for k, v in self.cost_of(bid).items())

    def shortfall(self, bid, resources):
        return {k: v - resources.get(k, 0) for k, v in self.cost_of(bid).items() if resources.get(k, 0) < v}

    def build_status(self, bid, resources):
        """Returns (state, reason).  state: built | ready | locked | poor | today"""
        if bid in self.built:
            return "built", "Already raised."
        miss = self.missing_requirements(bid)
        if miss:
            names = ", ".join(buildings()[m]["name"] for m in miss)
            return "locked", f"Requires: {names}"
        if self.built_today:
            return "today", "Only one building may be raised per day."
        short = self.shortfall(bid, resources)
        if short:
            txt = ", ".join(f"{v:,} more {k.title()}" for k, v in short.items())
            return "poor", f"Need {txt}"
        return "ready", "Ready to build."

    def income(self):
        """Daily Gold income from the highest civic hall that stands."""
        return max([int(b.get("income", 0)) for bid, b in buildings().items() if bid in self.built] + [0])

    def dwellings(self):
        """[(building_id, creature_key, available, weekly)] for every raised dwelling, in build order."""
        out = []
        for bid in build_order():
            b = buildings()[bid]
            if bid in self.built and "recruit" in b:
                out.append((bid, b["recruit"], int(self.avail.get(bid, 0)), int(b["weekly"])))
        return out

    def known_spells(self):
        return [b["spell"] for bid, b in buildings().items() if bid in self.built and "spell" in b]

    # ------------------------------------------------------------------ actions
    def build(self, bid, resources):
        state, reason = self.build_status(bid, resources)
        if state != "ready":
            return False, reason
        for k, v in self.cost_of(bid).items():
            resources[k] -= v
        self.built.add(bid)
        self.built_today = True
        b = buildings()[bid]
        if "recruit" in b:
            self.avail[bid] = int(b["weekly"])
        return True, f"{b['name']} raised!"

    def max_recruitable(self, bid, resources, free_for=None):
        """How many troops of a dwelling the player could hire right now."""
        from game.combat import load_creatures
        if bid not in self.built or "recruit" not in buildings()[bid]:
            return 0
        cr = load_creatures()[buildings()[bid]["recruit"]]
        return max(0, min(int(self.avail.get(bid, 0)), int(resources.get("gold", 0)) // int(cr["cost"])))

    def recruit(self, bid, n, resources, hero):
        """Hire up to n troops into the hero's army.  Returns (hired, message)."""
        from game.combat import load_creatures
        b = buildings().get(bid)
        if b is None or bid not in self.built or "recruit" not in b:
            return 0, "That dwelling has not been built."
        ukey = b["recruit"]
        cr = load_creatures()[ukey]
        n = min(int(n), self.max_recruitable(bid, resources))
        if n <= 0:
            if self.avail.get(bid, 0) <= 0:
                return 0, f"No {cr['name']} remain this week."
            return 0, f"Not enough Gold for a single {cr['name']} ({cr['cost']} each)."
        added = hero.add_troops(ukey, n)
        if added <= 0:
            return 0, "Your army is full (5 stacks) - no free slot for a new troop type."
        resources["gold"] -= n * int(cr["cost"])
        self.avail[bid] = int(self.avail.get(bid, 0)) - n
        return n, f"Recruited {n} {cr['name']} for {n * int(cr['cost']):,} Gold."

    # ------------------------------------------------------------------ calendar
    def new_day(self):
        self.built_today = False
        return self.income()

    def new_week(self):
        self.stables_used = False
        for bid, _u, avail, weekly in self.dwellings():
            self.avail[bid] = min(weekly * 3, avail + weekly)

    # ------------------------------------------------------------------ hero visit
    def visit(self, hero):
        """Apply passive benefits when the hero rides in.  Returns a list of message strings."""
        msgs = []
        if "mage_guild" in self.built:
            if hero.mana < hero.max_mana:
                hero.mana = hero.max_mana
                msgs.append("The Mage Guild restores your Mana in full.")
            for sp in self.known_spells():
                if sp not in hero.spells:
                    hero.spells.append(sp)
                    from game.combat import SPELLS
                    msgs.append(f"The guild masters teach you {SPELLS[sp]['name']}!")
        else:
            if hero.mana < hero.max_mana:
                hero.mana = min(hero.max_mana, hero.mana + 10)
                msgs.append("The courtyard well restores 10 Mana.")
        if "stables" in self.built and not self.stables_used:
            self.stables_used = True
            hero.mp += STABLES_BONUS_MP
            msgs.append(f"Fresh coursers from the Stables grant +{STABLES_BONUS_MP} movement.")
        return msgs

    # ------------------------------------------------------------------ marketplace
    @staticmethod
    def market_prices():
        return load_town_data()["market"]["prices"]

    def market_buy_cost(self, res):
        m = load_town_data()["market"]
        return int(round(m["prices"][res] * m["buy_markup"]))

    def market_sell_value(self, res):
        m = load_town_data()["market"]
        return int(m["prices"][res] * m["sell_rate"])

    def market_buy(self, res, resources, qty=1):
        if "marketplace" not in self.built:
            return False, "The Marketplace has not been built."
        cost = self.market_buy_cost(res) * qty
        if resources["gold"] < cost:
            return False, f"You need {cost:,} Gold."
        resources["gold"] -= cost
        resources[res] += qty
        return True, f"Bought {qty} {res.title()} for {cost:,} Gold."

    def market_sell(self, res, resources, qty=1):
        if "marketplace" not in self.built:
            return False, "The Marketplace has not been built."
        if resources[res] < qty:
            return False, f"You have no {res.title()} to sell."
        gain = self.market_sell_value(res) * qty
        resources[res] -= qty
        resources["gold"] += gain
        return True, f"Sold {qty} {res.title()} for {gain:,} Gold."

    # ------------------------------------------------------------------ persistence
    def to_dict(self):
        return {"built": sorted(self.built), "avail": dict(self.avail),
                "built_today": self.built_today, "stables_used": self.stables_used}

    def from_dict(self, d):
        valid = buildings()
        self.built = {b for b in d.get("built", []) if b in valid}
        for bid, b in valid.items():
            if b.get("start"):
                self.built.add(bid)
        self.avail = {k: int(v) for k, v in d.get("avail", {}).items() if k in valid}
        self.built_today = bool(d.get("built_today", False))
        self.stables_used = bool(d.get("stables_used", False))
