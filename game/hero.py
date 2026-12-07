"""
Hero entity state, RPG attributes, artifacts, and smooth 8-directional
tile-by-tile mounted gallop animation.
"""
from typing import List, Tuple
from game.constants import HERO_BASE_MP, DELTA_TO_DIR
from game.pathfinding import step_cost
from game import skills as skilllib


class Hero:
    def __init__(self, gx=9, gy=12, direction="E"):
        self.name = "Sir Aldric"
        self.title = "Knight of Valenhold"
        self.gx = gx
        self.gy = gy
        self.vis_gx = float(gx)
        self.vis_gy = float(gy)
        self.direction = direction

        # Classic HoMM RPG stats
        self.level = 1
        self.xp = 0
        self.xp_next = 1000
        self.attack = 2
        self.defense = 2
        self.spell_power = 1
        self.knowledge = 2
        self.mana = 20
        self.morale = 0
        self.luck = 0

        self._base_max_mp = HERO_BASE_MP
        self.mp = HERO_BASE_MP
        # v0.06 Disciplines: {skill_key: rank 1..3}; one pick is granted per level gained
        self.skills = {}
        self.pending_picks = 0
        self.artifacts: List[str] = []
        self.spells: List[str] = ["lance", "ward"]   # grows via the Mage Guild (v0.05)

        # Army: up to MAX_ARMY_SLOTS stacks of [creature_key, count] (the hero fights beside them)
        self.army: List[List] = [["levy_spearman", 12]]
        self.wounded = False

        # Smooth movement animation state
        self.move_queue: List[Tuple[int, int]] = []
        self.moving = False
        self._step_from = (gx, gy)
        self._step_to = (gx, gy)
        self._step_t = 0.0
        self._step_speed = 4.6  # tiles per second (~215ms/tile smooth HoMM gallop!)
        self.anim_time = 0.0
        self._pending_arrival_callback = None

    MAX_ARMY_SLOTS = 5

    def army_units(self):
        return [(k, n) for k, n in self.army if n > 0]

    def add_troops(self, ukey, count):
        """Merge into an existing stack or take a free slot. Returns the number actually added."""
        for st in self.army:
            if st[0] == ukey:
                st[1] += count
                return count
        if len(self.army) < self.MAX_ARMY_SLOTS:
            self.army.append([ukey, count])
            return count
        return 0

    def set_army(self, units):
        self.army = [[k, int(n)] for k, n in units if n > 0]

    @property
    def max_mp(self):
        """Daily movement allowance including the Pathfinding discipline."""
        return int(self._base_max_mp * (1.0 + skilllib.bonus(self.skills, "movement")))

    @max_mp.setter
    def max_mp(self, value):
        self._base_max_mp = int(value)

    @property
    def max_mana(self):
        return self.knowledge * 10 + int(skilllib.bonus(self.skills, "max_mana"))

    @property
    def total_luck(self):
        """Luck from shrines plus the Fortune's Favour discipline."""
        return self.luck + int(skilllib.bonus(self.skills, "luck"))

    @property
    def daily_gold_bonus(self):
        return int(skilllib.bonus(self.skills, "daily_gold"))

    def skill_rank(self, key):
        return self.skills.get(key, 0)

    def skill_offer(self):
        """Disciplines offered for the next pending pick (stable until a pick is made)."""
        return skilllib.offer(self.skills, f"{self.name}|{self.level}|{self.pending_picks}")

    def learn_skill(self, key):
        """Spend one pending pick on a discipline. Returns the new rank (0 if refused)."""
        if self.pending_picks <= 0:
            return 0
        rank = skilllib.learn(self.skills, key)
        if rank:
            self.pending_picks -= 1
            if key == "arcana":
                self.mana += 10   # the study pays off at once
        return rank

    def gain_xp(self, amount):
        self.xp += amount
        leveled = False
        while self.xp >= self.xp_next:
            self.level += 1
            self.pending_picks += 1
            self.xp_next = int(self.xp_next * 1.65)
            # Knight primary stat growth
            if self.level % 2 == 0:
                self.attack += 1
            else:
                self.defense += 1
            if self.level % 3 == 0:
                self.spell_power += 1
            if self.level % 4 == 0:
                self.knowledge += 1
            leveled = True
        return leveled

    def new_day(self):
        self.mp = self.max_mp
        if self.mana < self.max_mana:
            self.mana = min(self.max_mana, self.mana + 2)

    def start_path(self, path: List[Tuple[int, int]]):
        if not path:
            return
        self.move_queue = list(path)
        self.moving = False

    def stop_movement(self):
        self.move_queue.clear()

    def update(self, dt, game_map, audio):
        """
        Advance animation & smooth tile movement.
        Returns (arrived_tile_or_None, stopped_out_of_mp_bool).
        """
        self.anim_time += dt
        arrived_tile = None
        out_of_mp = False

        if not self.moving and self.move_queue:
            nxt = self.move_queue[0]
            cost = step_cost(game_map, self.gx, self.gy, nxt[0], nxt[1])
            if self.mp >= cost:
                self.mp -= cost
                self._step_from = (self.gx, self.gy)
                self._step_to = nxt
                self._step_t = 0.0
                dx = nxt[0] - self.gx
                dy = nxt[1] - self.gy
                self.direction = DELTA_TO_DIR.get((dx, dy), self.direction)
                self.moving = True
                audio.play_sfx("hoof_step", volume=0.42)
            else:
                # Out of movement points for today — keep path preview for next turn!
                self.move_queue.clear()
                out_of_mp = True

        if self.moving:
            self._step_t += dt * self._step_speed
            if self._step_t >= 1.0:
                self.gx, self.gy = self._step_to
                self.vis_gx = float(self.gx)
                self.vis_gy = float(self.gy)
                self.moving = False
                if self.move_queue and self.move_queue[0] == self._step_to:
                    self.move_queue.pop(0)
                arrived_tile = (self.gx, self.gy)
            else:
                t = self._step_t
                self.vis_gx = self._step_from[0] + (self._step_to[0] - self._step_from[0]) * t
                self.vis_gy = self._step_from[1] + (self._step_to[1] - self._step_from[1]) * t

        return arrived_tile, out_of_mp

    def to_dict(self):
        return {
            "gx": self.gx, "gy": self.gy, "direction": self.direction,
            "level": self.level, "xp": self.xp, "xp_next": self.xp_next,
            "attack": self.attack, "defense": self.defense,
            "spell_power": self.spell_power, "knowledge": self.knowledge,
            "mana": self.mana, "morale": self.morale, "luck": self.luck,
            "mp": self.mp, "max_mp": self._base_max_mp, "artifacts": list(self.artifacts),
            "spells": list(self.spells),
            "skills": dict(self.skills), "pending_picks": self.pending_picks,
            "army": [list(a) for a in self.army], "wounded": self.wounded,
        }

    def from_dict(self, d):
        self.gx = int(d.get("gx", 9))
        self.gy = int(d.get("gy", 12))
        self.vis_gx = float(self.gx)
        self.vis_gy = float(self.gy)
        self.direction = d.get("direction", "E")
        self.level = int(d.get("level", 1))
        self.xp = int(d.get("xp", 0))
        self.xp_next = int(d.get("xp_next", 1000))
        self.attack = int(d.get("attack", 2))
        self.defense = int(d.get("defense", 2))
        self.spell_power = int(d.get("spell_power", 1))
        self.knowledge = int(d.get("knowledge", 2))
        self.mana = int(d.get("mana", 20))
        self.morale = int(d.get("morale", 0))
        self.luck = int(d.get("luck", 0))
        self.mp = int(d.get("mp", HERO_BASE_MP))
        self.max_mp = int(d.get("max_mp", HERO_BASE_MP))
        self.skills = {str(k): int(v) for k, v in d.get("skills", {}).items() if int(v) > 0}
        self.pending_picks = int(d.get("pending_picks", 0))
        self.artifacts = list(d.get("artifacts", []))
        self.spells = [str(x) for x in d.get("spells", ["lance", "ward"])]
        self.army = [[str(k), int(n)] for k, n in d.get("army", [["levy_spearman", 12]])]
        self.wounded = bool(d.get("wounded", False))
        self.move_queue.clear()
        self.moving = False
