"""
Hero entity state, RPG attributes, artifacts, and smooth 8-directional
tile-by-tile mounted gallop animation.
"""
from typing import List, Tuple
from game.constants import HERO_BASE_MP, DELTA_TO_DIR
from game.pathfinding import step_cost
from game import skills as skilllib
from game import artifacts as artlib


class Hero:
    def __init__(self, gx=9, gy=12, direction="E", kind="knight"):
        self.kind = "knight"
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
        # v0.08 equipment: {slot: artifact_id} worn + backpack of spare artifact ids
        self.equipment = {}
        self.backpack: List[str] = []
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
        if kind != "knight":
            from game import heroes as _heroes
            _heroes.apply(self, kind)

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

    # ---- v0.08 artifacts: attack / defense / spell_power / knowledge / luck stay the BASE values
    # (level-ups, shrines); the total_* properties add everything worn.
    def art_bonus(self, key):
        return artlib.bonuses(self.equipment).get(key, 0)

    @property
    def artifacts(self):
        """Names of every artifact carried (worn first, then the backpack)."""
        return artlib.owned_names(self.equipment, self.backpack)

    @property
    def total_attack(self):
        return max(0, self.attack + self.art_bonus("attack"))

    @property
    def total_defense(self):
        return max(0, self.defense + self.art_bonus("defense"))

    @property
    def total_spell_power(self):
        return max(0, self.spell_power + self.art_bonus("spell_power"))

    @property
    def total_knowledge(self):
        return max(0, self.knowledge + self.art_bonus("knowledge"))

    @property
    def max_mp(self):
        """Daily movement allowance including the Pathfinding discipline and artifacts."""
        base = int(self._base_max_mp * (1.0 + skilllib.bonus(self.skills, "movement")))
        return base + int(self.art_bonus("movement"))

    @max_mp.setter
    def max_mp(self, value):
        self._base_max_mp = int(value)

    @property
    def max_mana(self):
        return self.total_knowledge * 10 + int(skilllib.bonus(self.skills, "max_mana")) + int(self.art_bonus("max_mana"))

    @property
    def total_luck(self):
        """Luck from shrines plus the Fortune's Favour discipline."""
        return self.luck + int(skilllib.bonus(self.skills, "luck")) + int(self.art_bonus("luck"))

    @property
    def daily_gold_bonus(self):
        return int(skilllib.bonus(self.skills, "daily_gold")) + int(self.art_bonus("daily_gold"))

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

    # ---- v0.08 equipment actions
    def pick_up_artifact(self, aid):
        """Returns "worn", "pack" or "full".  Keeps the movement points ratio when gear changes the allowance."""
        res = artlib.acquire(self.equipment, self.backpack, aid)
        return res

    def equip_artifact(self, aid):
        before = self.max_mp
        ok, msg = artlib.equip(self.equipment, self.backpack, aid)
        self._gear_changed(before)
        return ok, msg

    def unequip_artifact(self, slot):
        before = self.max_mp
        ok, msg = artlib.unequip(self.equipment, self.backpack, slot)
        self._gear_changed(before)
        return ok, msg

    def _gear_changed(self, max_mp_before):
        """Today's movement follows the allowance (boots grant their points at once); mana is capped."""
        self.mp = max(0, min(self.max_mp, self.mp + (self.max_mp - max_mp_before)))
        if self.mana > self.max_mana:
            self.mana = self.max_mana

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
            "kind": self.kind, "gx": self.gx, "gy": self.gy, "direction": self.direction,
            "level": self.level, "xp": self.xp, "xp_next": self.xp_next,
            "attack": self.attack, "defense": self.defense,
            "spell_power": self.spell_power, "knowledge": self.knowledge,
            "mana": self.mana, "morale": self.morale, "luck": self.luck,
            "mp": self.mp, "max_mp": self._base_max_mp,
            "equipment": dict(self.equipment), "backpack": list(self.backpack),
            "spells": list(self.spells),
            "skills": dict(self.skills), "pending_picks": self.pending_picks,
            "army": [list(a) for a in self.army], "wounded": self.wounded,
        }

    def from_dict(self, d):
        from game import heroes as _heroes
        self.kind = d.get("kind", "knight") if d.get("kind", "knight") in _heroes.HEROES else "knight"
        self.name, self.title = _heroes.get(self.kind)["name"], _heroes.get(self.kind)["title"]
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
        self.equipment = {str(k): str(v) for k, v in d.get("equipment", {}).items() if artlib.exists(str(v))}
        self.backpack = [str(a) for a in d.get("backpack", []) if artlib.exists(str(a))]
        if "equipment" not in d and d.get("artifacts"):
            self._migrate_legacy_artifacts(d["artifacts"])
        self.spells = [str(x) for x in d.get("spells", ["lance", "ward"])]
        self.army = [[str(k), int(n)] for k, n in d.get("army", [["levy_spearman", 12]])]
        self.wounded = bool(d.get("wounded", False))
        self.move_queue.clear()
        self.moving = False

    def _migrate_legacy_artifacts(self, names):
        """Saves before v0.08 stored artifact NAMES and had already added their stats to the base values:
        take those stats back out and put the artifacts into the new equipment system."""
        for nm in names:
            aid = artlib.legacy_id(nm)
            if aid is None:
                continue
            atk, dfn = artlib.LEGACY_STATS.get(aid, (0, 0))
            self.attack = max(0, self.attack - atk)
            self.defense = max(0, self.defense - dfn)
            if not artlib.owns(self.equipment, self.backpack, aid):
                artlib.acquire(self.equipment, self.backpack, aid)
