"""
Tactical battle rules for Champions of Honor (v0.04).

Pure game logic — no pygame imports — so battles can be simulated, balanced and
unit-tested headless.  Heroes fight on the battlefield themselves (HoMM IV style) as a
single, tougher stack, supported by up to five troop stacks.

Battlefield (v0.11): a GRID_W x GRID_H HEXAGONAL board seen from the side (HoMM2/3 style, no
foreshortening).  Pointy-top hexes in 'odd-r' offset layout: every cell has 6 neighbours.  Player starts on the c=0 / c=1 columns, the enemy on c=GRID_W-1 / c=GRID_W-2.

Every action mutates state immediately and appends visual `events` that the combat screen
replays as animations (or skips instantly during auto-battle).
"""
import json
import math
import os
import random
from collections import deque

from game.constants import DATA_DIR
from game import skills as skilllib

GRID_W = 15
GRID_H = 9

_HEX_EVEN = ((1, 0), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1))
_HEX_ODD = ((1, 0), (1, -1), (0, -1), (-1, 0), (0, 1), (1, 1))


def hex_neighbors(c, r):
    """The six neighbours of (col,row) in odd-r offset coordinates (may fall outside the grid)."""
    return [(c + dc, r + dr) for dc, dr in (_HEX_ODD if r & 1 else _HEX_EVEN)]


def hex_cube(c, r):
    x = c - (r - (r & 1)) // 2
    return x, -x - r, r


def hex_dist(a, b):
    ax, ay, az = hex_cube(*a)
    bx, by, bz = hex_cube(*b)
    return max(abs(ax - bx), abs(ay - by), abs(az - bz))

SPELLS = {
    "lance": {"name": "Lance of Dawn", "cost": 5, "target": "enemy",
              "desc": "A spear of sunlight: 20 + 15 x Spell Power damage to one enemy stack."},
    "ward": {"name": "Shield of Honor", "cost": 4, "target": "ally",
             "desc": "+4 Defense to one friendly stack for 3 rounds."},
    "mend": {"name": "Mending Light", "cost": 6, "target": "ally",
             "desc": "Warm radiance heals 25 + 12 x Spell Power HP on one friendly stack and raises fallen troops (never beyond its starting size). Taught by the Mage Guild."},
}

DEFAULT_SPELLS = ("lance", "ward")

_CREATURES = None


def load_creatures():
    global _CREATURES
    if _CREATURES is None:
        with open(os.path.join(DATA_DIR, "creatures.json"), "r", encoding="utf-8") as f:
            _CREATURES = json.load(f)
    return _CREATURES


def hero_battle_stats(hero):
    """Convert adventure-map hero attributes into a battlefield stack definition."""
    return {
        "name": hero.name, "tier": 0, "sprite": "hero", "tint": None,
        "attack": hero.total_attack, "defense": hero.total_defense,
        "min_dmg": 4 + hero.level // 2, "max_dmg": 8 + hero.level,
        "hp": 40 + 8 * hero.level, "speed": 7, "initiative": 10,
        "abilities": [], "xp": 0, "gold_drop": 0, "cost": 0,
        "desc": "Your champion, riding into the thick of the fight.",
    }


class Stack:
    def __init__(self, uid, ukey, side, count, c, r, stats, is_hero=False):
        self.uid = uid
        self.ukey = ukey
        self.side = side              # "P" player, "E" enemy
        self.count = count
        self.start_count = count
        self.c = c
        self.r = r
        self.stats = stats
        self.is_hero = is_hero
        self.top_hp = stats["hp"]
        self.shots = int(stats.get("shots", 0))
        self.retaliated = False
        self.defending = False
        self.waited = False
        self.ward = 0
        self.abilities = set(stats.get("abilities", []))

    # --- derived stats
    @property
    def name(self):
        return self.stats["name"]

    @property
    def alive(self):
        return self.count > 0

    @property
    def max_hp(self):
        return self.stats["hp"]

    @property
    def total_hp(self):
        return (self.count - 1) * self.max_hp + self.top_hp if self.count > 0 else 0

    @property
    def attack(self):
        return self.stats["attack"]

    @property
    def defense(self):
        d = self.stats["defense"]
        if self.ward > 0:
            d += 4
        if self.defending:
            d += max(2, int(d * 0.3))
        return d

    @property
    def speed(self):
        return self.stats["speed"]

    @property
    def initiative(self):
        return self.stats["initiative"]

    @property
    def flying(self):
        return "flying" in self.abilities

    @property
    def ranged(self):
        return "ranged" in self.abilities

    def heal(self, amount):
        """Restore HP, raising fallen troops, up to the stack's starting size. Returns HP actually restored."""
        cap = max(self.start_count, self.count) * self.max_hp
        before = self.total_hp
        total = min(cap, before + int(amount))
        self.count = int(math.ceil(total / float(self.max_hp)))
        self.top_hp = total - (self.count - 1) * self.max_hp
        return total - before

    def take_damage(self, dmg):
        """Apply damage to the stack; returns number of units killed."""
        before = self.count
        total = max(0, self.total_hp - int(dmg))
        if total <= 0:
            self.count = 0
            self.top_hp = 0
        else:
            self.count = int(math.ceil(total / float(self.max_hp)))
            self.top_hp = total - (self.count - 1) * self.max_hp
        return before - self.count


class Battle:
    def __init__(self, player_units, enemy_units, hero=None, seed=None, theme="meadow"):
        """
        player_units / enemy_units: lists of (ukey, count).
        hero: adventure Hero object (fights as a stack and casts spells) or None.
        """
        self.rng = random.Random(seed)
        self.theme = theme
        self.creatures = load_creatures()
        self.stacks = []
        self.events = []
        self.log = []
        self.round = 0
        self.winner = None
        self.fled = False
        self.hero = hero
        self.mana = hero.mana if hero is not None else 0
        self.spell_power = hero.total_spell_power if hero is not None else 0
        self.xp_earned = 0
        self.kills = {}
        self._uid = 0
        self.hero_stack = None
        self.obstacles = set()

        rows = [4, 2, 6, 0, 8]
        army_rows = [3, 5, 1, 7, 4]
        if hero is not None:
            hs = self._add("hero", "P", 1, 0, 4, hero_battle_stats(hero), is_hero=True)
            self.hero_stack = hs
        for i, (ukey, n) in enumerate(player_units[:5]):
            self._add(ukey, "P", n, 1, army_rows[i], self.creatures[ukey])
        for i, (ukey, n) in enumerate(enemy_units[:5]):
            self._add(ukey, "E", n, GRID_W - 1 - (1 if i % 2 else 0), rows[i], self.creatures[ukey])
        self._place_obstacles()
        self.current = None
        self.queue = []
        self.wait_queue = []
        self.wait_phase = False
        self._new_round()
        self._next_turn(first=True)

    # ------------------------------------------------------------------ setup
    def _add(self, ukey, side, count, c, r, stats, is_hero=False):
        self._uid += 1
        s = Stack(self._uid, ukey, side, count, c, r, stats, is_hero)
        self.stacks.append(s)
        return s

    def _place_obstacles(self):
        per_col = {}
        for _ in range(7):
            c = self.rng.randint(3, GRID_W - 4)
            r = self.rng.randint(0, GRID_H - 1)
            if per_col.get(c, 0) >= 3 or self.stack_at(c, r) is not None:
                continue
            per_col[c] = per_col.get(c, 0) + 1
            self.obstacles.add((c, r))

    # ------------------------------------------------------------------ queries
    def alive_stacks(self, side=None):
        return [s for s in self.stacks if s.alive and (side is None or s.side == side)]

    def stack_at(self, c, r):
        for s in self.stacks:
            if s.alive and s.c == c and s.r == r:
                return s
        return None

    def get(self, uid):
        for s in self.stacks:
            if s.uid == uid:
                return s
        return None

    def enemies_of(self, s):
        return self.alive_stacks("E" if s.side == "P" else "P")

    def allies_of(self, s):
        return self.alive_stacks(s.side)

    @staticmethod
    def cheb(a, b):
        """Hex distance (name kept from the 8-way grid for API compatibility)."""
        return hex_dist(a, b)

    @staticmethod
    def in_grid(c, r):
        return 0 <= c < GRID_W and 0 <= r < GRID_H

    def is_free(self, c, r, ignore=None):
        if not self.in_grid(c, r) or (c, r) in self.obstacles:
            return False
        o = self.stack_at(c, r)
        return o is None or o is ignore

    def adjacent_enemies(self, s, cell=None):
        cell = cell or (s.c, s.r)
        return [e for e in self.enemies_of(s) if self.cheb(cell, (e.c, e.r)) == 1]

    def can_shoot(self, s):
        return s.ranged and s.shots > 0 and not self.adjacent_enemies(s)

    def reachable(self, s):
        """Return {cell: (distance, previous_cell)} for every cell the stack may end its move on."""
        start = (s.c, s.r)
        out = {start: (0, None)}
        if s.flying:
            for c in range(GRID_W):
                for r in range(GRID_H):
                    d = self.cheb(start, (c, r))
                    if 0 < d <= s.speed and self.is_free(c, r, s):
                        out[(c, r)] = (d, start)
            return out
        dq = deque([start])
        while dq:
            cur = dq.popleft()
            d = out[cur][0]
            if d >= s.speed:
                continue
            for n in hex_neighbors(cur[0], cur[1]):
                if n in out or not self.is_free(n[0], n[1], s):
                    continue
                out[n] = (d + 1, cur)
                dq.append(n)
        return out

    def path_to(self, s, cell, reach=None):
        reach = reach or self.reachable(s)
        if cell not in reach:
            return []
        if s.flying:
            return [cell]
        path = []
        cur = cell
        while cur is not None and cur != (s.c, s.r):
            path.append(cur)
            cur = reach[cur][1]
        path.reverse()
        return path

    def melee_origins(self, s, target, reach=None):
        reach = reach or self.reachable(s)
        return [c for c in reach if self.cheb(c, (target.c, target.r)) == 1]

    def valid_targets(self, s):
        """Enemy uids the stack could attack right now (shoot or melee after moving)."""
        res = {}
        reach = self.reachable(s)
        shoot = self.can_shoot(s)
        for e in self.enemies_of(s):
            if shoot:
                res[e.uid] = []
            else:
                o = self.melee_origins(s, e, reach)
                if o:
                    res[e.uid] = o
        return res

    # ------------------------------------------------------------------ damage
    def damage_multiplier(self, att, tgt):
        diff = att.attack - tgt.defense
        if diff >= 0:
            return min(4.0, 1.0 + 0.05 * diff)
        return max(0.3, 1.0 + 0.025 * diff)

    def skill_multiplier(self, att, tgt, ranged):
        """v0.06 Disciplines: Swordcraft boosts the player's melee blows, Bulwark softens every blow he takes."""
        if self.hero is None:
            return 1.0
        sk = getattr(self.hero, "skills", None) or {}
        m = 1.0
        if att.side == "P" and not ranged:
            m *= 1.0 + skilllib.bonus(sk, "melee_damage")
        if tgt.side == "P":
            m *= max(0.3, 1.0 - skilllib.bonus(sk, "damage_taken"))
        return m

    def expected_damage(self, att, tgt, ranged=False):
        avg = (att.stats["min_dmg"] + att.stats["max_dmg"]) / 2.0
        mult = self.damage_multiplier(att, tgt) * self.skill_multiplier(att, tgt, ranged)
        if att.ranged and not ranged:
            mult *= 0.5
        return avg * att.count * mult

    def _roll(self, att, tgt, ranged):
        lo, hi = att.stats["min_dmg"], att.stats["max_dmg"]
        if att.count <= 30:
            base = sum(self.rng.randint(lo, hi) for _ in range(att.count))
        else:
            base = att.count * (lo + hi) / 2.0 * self.rng.uniform(0.9, 1.1)
        mult = self.damage_multiplier(att, tgt) * self.skill_multiplier(att, tgt, ranged)
        if att.ranged and not ranged:
            mult *= 0.5
        lucky = False
        if att.is_hero and self.hero is not None and self.hero.total_luck > 0:
            if self.rng.random() < min(0.5, 0.1 * self.hero.total_luck):
                mult *= 2.0
                lucky = True
        return max(1, int(base * mult)), lucky

    def _inflict(self, att, tgt, dmg, kind, lucky=False, spell=None):
        killed = tgt.take_damage(dmg)
        if tgt.side == "E":
            self.xp_earned += killed * tgt.stats.get("xp", 0)
            self.kills[tgt.ukey] = self.kills.get(tgt.ukey, 0) + killed
        ev = {"type": "hit", "kind": kind, "att": att.uid, "tgt": tgt.uid, "dmg": int(dmg),
              "killed": killed, "count_after": tgt.count, "lucky": lucky, "spell": spell}
        self.events.append(ev)
        txt = f"{att.name} {'deals' if kind != 'retaliate' else 'retaliates for'} {int(dmg)} to {tgt.name}"
        if killed:
            txt += f" ({killed} perish{'es' if killed == 1 else ''})"
        self._log(txt + ("  LUCKY!" if lucky else ""))
        return killed

    def _log(self, text):
        self.log.append(text)
        self.log[:] = self.log[-60:]

    # ------------------------------------------------------------------ turn flow
    def _new_round(self):
        self.round += 1
        alive = self.alive_stacks()
        for s in alive:
            s.retaliated = False
            s.waited = False
            if s.ward > 0:
                s.ward -= 1
        alive.sort(key=lambda s: (-s.initiative, self.rng.random()))
        self.queue = alive
        self.wait_queue = []
        self.wait_phase = False
        self._log(f"— Round {self.round} —")

    def _check_winner(self):
        if self.fled:
            self.winner = "E"
        elif not self.alive_stacks("E"):
            self.winner = "P"
        elif not self.alive_stacks("P"):
            self.winner = "E"
        if self.winner:
            self.events.append({"type": "end", "winner": self.winner})
        return self.winner

    def _next_turn(self, first=False):
        if self._check_winner():
            self.current = None
            return
        while True:
            if self.queue:
                s = self.queue.pop(0)
                if s.alive:
                    self.current = s
                    break
            elif not self.wait_phase and self.wait_queue:
                self.queue = list(reversed(self.wait_queue))
                self.wait_queue = []
                self.wait_phase = True
            else:
                self._new_round()
        self.current.defending = False
        self.events.append({"type": "turn", "uid": self.current.uid})

    def end_turn(self):
        self._next_turn()

    # ------------------------------------------------------------------ actions
    def act_wait(self):
        s = self.current
        if self.wait_phase or s.waited:
            return False
        s.waited = True
        self.wait_queue.append(s)
        self._log(f"{s.name} waits.")
        self._next_turn()
        return True

    def act_defend(self):
        s = self.current
        s.defending = True
        self._log(f"{s.name} takes a defensive stance (+Defense).")
        self.events.append({"type": "buff", "tgt": s.uid, "text": "Defend"})
        self._next_turn()

    def act_move(self, cell):
        s = self.current
        reach = self.reachable(s)
        if cell not in reach or cell == (s.c, s.r):
            return False
        self._do_move(s, cell, reach)
        self._next_turn()
        return True

    def _do_move(self, s, cell, reach=None):
        path = self.path_to(s, cell, reach)
        if not path:
            return
        self.events.append({"type": "move", "uid": s.uid, "path": [(s.c, s.r)] + path, "fly": s.flying})
        s.c, s.r = cell

    def act_attack(self, target_uid, origin=None):
        s = self.current
        t = self.get(target_uid)
        if t is None or not t.alive or t.side == s.side:
            return False
        shoot = self.can_shoot(s)
        if not shoot:
            reach = self.reachable(s)
            origins = self.melee_origins(s, t, reach)
            if not origins:
                return False
            if origin is None or origin not in origins:
                origin = min(origins, key=lambda o: (reach[o][0], self.cheb(o, (t.c, t.r))))
            if origin != (s.c, s.r):
                self._do_move(s, origin, reach)
        self._strike(s, t, shoot)
        self._next_turn()
        return True

    def _strike(self, s, t, ranged):
        self.events.append({"type": "strike", "att": s.uid, "tgt": t.uid, "ranged": ranged})
        strikes = 2 if ("double_strike" in s.abilities and not ranged) else 1
        for i in range(strikes):
            if not t.alive:
                break
            dmg, lucky = self._roll(s, t, ranged)
            self._inflict(s, t, dmg, "ranged" if ranged else "melee", lucky)
        if ranged:
            s.shots -= 1
        elif t.alive and (not t.retaliated or "braced" in t.abilities):
            t.retaliated = True
            self.events.append({"type": "strike", "att": t.uid, "tgt": s.uid, "ranged": False, "retaliation": True})
            dmg, lucky = self._roll(t, s, False)
            self._inflict(t, s, dmg, "retaliate", lucky)

    def can_cast(self, spell_key):
        s = self.current
        sp = SPELLS[spell_key]
        return (s is not None and s.is_hero and s.side == "P" and self.mana >= sp["cost"]
                and spell_key in self.known_spells())

    def known_spells(self):
        h = self.hero
        return list(getattr(h, "spells", DEFAULT_SPELLS)) if h is not None else list(DEFAULT_SPELLS)

    def act_spell(self, spell_key, target_uid):
        s = self.current
        t = self.get(target_uid)
        if not self.can_cast(spell_key) or t is None or not t.alive:
            return False
        sp = SPELLS[spell_key]
        if sp["target"] == "enemy" and t.side == s.side:
            return False
        if sp["target"] == "ally" and t.side != s.side:
            return False
        self.mana -= sp["cost"]
        self.events.append({"type": "cast", "att": s.uid, "tgt": t.uid, "spell": spell_key})
        if spell_key == "lance":
            dmg = 20 + 15 * self.spell_power
            if "magic_resist" in t.abilities:
                dmg //= 2
            self._inflict(s, t, dmg, "spell", spell=spell_key)
        elif spell_key == "mend":
            healed = t.heal(25 + 12 * self.spell_power)
            self.events.append({"type": "heal", "tgt": t.uid, "amount": healed, "count_after": t.count})
            self._log(f"{s.name} casts Mending Light on {t.name}: {healed} HP restored.")
        elif spell_key == "ward":
            t.ward = 3
            self._log(f"{s.name} casts Shield of Honor on {t.name} (+4 Defense, 3 rounds).")
            self.events.append({"type": "buff", "tgt": t.uid, "text": "+4 DEF"})
        self._next_turn()
        return True

    def act_flee(self):
        self.fled = True
        self._log("The champion sounds the retreat!")
        self._next_turn()

    # ------------------------------------------------------------------ AI
    def _obstacle_distance_field(self, sources):
        dist = {}
        dq = deque()
        for c in sources:
            dist[c] = 0
            dq.append(c)
        while dq:
            cur = dq.popleft()
            for n in hex_neighbors(cur[0], cur[1]):
                if n in dist or not self.in_grid(*n) or n in self.obstacles:
                    continue
                dist[n] = dist[cur] + 1
                dq.append(n)
        return dist

    def ai_decide(self):
        s = self.current
        foes = self.enemies_of(s)
        if self.can_shoot(s):
            t = max(foes, key=lambda e: self.expected_damage(s, e, True) / max(1.0, e.max_hp) * (1 + e.stats["tier"] * 0.15))
            return ("attack", t.uid, None)
        reach = self.reachable(s)
        best = None
        for e in foes:
            origins = self.melee_origins(s, e, reach)
            if not origins:
                continue
            exp = self.expected_damage(s, e)
            kill_val = min(e.total_hp, exp) / max(1.0, e.max_hp) * max(1.0, e.stats.get("cost", 20) / 20.0)
            retal = 0.0 if (e.retaliated and "braced" not in e.abilities) else self.expected_damage(e, s) * 0.15
            score = kill_val - retal / max(1.0, s.max_hp)
            if best is None or score > best[0]:
                best = (score, e)
        if best is not None:
            return ("attack", best[1].uid, None)
        field = self._obstacle_distance_field([(e.c, e.r) for e in foes])
        cur_d = field.get((s.c, s.r), 99)
        cand = min(reach, key=lambda c: (field.get(c, 99), reach[c][0]))
        if field.get(cand, 99) < cur_d:
            return ("move", cand, None)
        return ("defend", None, None)

    def ai_act(self):
        kind, a, b = self.ai_decide()
        if kind == "attack":
            if not self.act_attack(a, b):
                self.act_defend()
        elif kind == "move":
            if not self.act_move(a):
                self.act_defend()
        else:
            self.act_defend()

    def auto_step(self):
        """One automatic action for whichever stack is up (hero opens with Lance of Dawn when able)."""
        s = self.current
        if s is None:
            return
        if s.side == "P" and s.is_hero:
            if self.can_cast("mend"):
                hurt = [a for a in self.allies_of(s) if a.alive and
                        a.total_hp <= 0.5 * max(a.start_count, a.count) * a.max_hp]
                if hurt:
                    t = max(hurt, key=lambda a: (max(a.start_count, a.count) * a.max_hp - a.total_hp) * a.stats.get("cost", 1))
                    self.act_spell("mend", t.uid)
                    return
            if self.can_cast("lance"):
                foes = self.enemies_of(s)
                t = max(foes, key=lambda e: e.total_hp * e.stats.get("cost", 1))
                self.act_spell("lance", t.uid)
                return
            # Keep the champion behind his troops until he is cornered or they have fallen.
            troops_alive = [a for a in self.allies_of(s) if not a.is_hero]
            if troops_alive and not self.adjacent_enemies(s) and not self.can_shoot(s):
                self.act_defend()
                return
        self.ai_act()

    def auto_resolve(self, max_rounds=60):
        """Let the AI play both sides to the end (no animation)."""
        guard = 0
        while self.winner is None and guard < 4000 and self.round <= max_rounds:
            guard += 1
            self.auto_step()
        if self.winner is None:
            self.winner = "E"
        self.events.clear()
        return self.winner

    # ------------------------------------------------------------------ result
    def result(self):
        troops = [(s.ukey, s.count) for s in self.stacks
                  if s.side == "P" and not s.is_hero and s.alive]
        enemy_left = [(s.ukey, s.count) for s in self.stacks if s.side == "E" and s.alive]
        gold = 0
        if self.winner == "P":
            gold = sum(s.stats.get("gold_drop", 0) * s.start_count for s in self.stacks if s.side == "E")
        hero_alive = self.hero_stack is not None and self.hero_stack.alive
        return {
            "winner": self.winner, "fled": self.fled, "troops": troops, "enemy_left": enemy_left,
            "xp": self.xp_earned if self.winner == "P" else 0, "gold": gold,
            "hero_alive": hero_alive, "mana": self.mana, "rounds": self.round,
            "losses": {s.ukey: s.start_count - s.count for s in self.stacks
                       if s.side == "P" and not s.is_hero and s.start_count != s.count},
            "kills": dict(self.kills),
        }


def estimate_threat(player_units, enemy_units, hero, runs=12):
    """Quick Monte-Carlo odds (0..1) that the player wins; powers the HoMM-style threat readout."""
    wins = 0
    for i in range(runs):
        b = Battle(list(player_units), list(enemy_units), hero=hero, seed=1000 + i)
        if b.auto_resolve() == "P":
            wins += 1
    return wins / float(runs)


def threat_label(p):
    if p >= 0.92:
        return "Trivial"
    if p >= 0.66:
        return "Favorable"
    if p >= 0.36:
        return "Even odds"
    if p >= 0.10:
        return "Dangerous"
    return "Overwhelming"
