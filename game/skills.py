"""
Hero Disciplines (v0.06): HoMM-style secondary skills with Basic / Advanced / Expert ranks.

Pure Python (no pygame) so it can be unit-tested headlessly. A hero holds ``skills``: {key: rank 1..3}.
Every level-up grants one pick: three distinct, not-yet-Expert disciplines are offered (deterministic
for a given hero/level/skill-set so reloading a save cannot be used to re-roll the offer).
"""
import json
import os
import random

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "skills.json")
_CACHE = None
MAX_RANK = 3
OFFER_SIZE = 3


def load_skills():
    global _CACHE
    if _CACHE is None:
        with open(_DATA, "r", encoding="utf-8") as f:
            _CACHE = json.load(f)
    return _CACHE


def skill_keys():
    return list(load_skills()["skills"].keys())


def skill_name(key):
    return load_skills()["skills"][key]["name"]


def rank_name(rank):
    names = load_skills()["ranks"]
    return names[max(1, min(MAX_RANK, rank)) - 1] if rank > 0 else "None"


def _fmt_value(sk, rank):
    v = sk["per_rank"] * rank
    if isinstance(sk["per_rank"], float):
        return int(round(v * 100))
    return int(v)


def describe(key, rank):
    """Human text for a skill at a given rank (used by level-up and hero sheet)."""
    sk = load_skills()["skills"][key]
    return sk["blurb"].format(v=_fmt_value(sk, rank))


def bonus(skills, effect):
    """Total bonus of one effect type over a hero's skill dict."""
    total = 0
    for key, rank in skills.items():
        sk = load_skills()["skills"].get(key)
        if sk and sk["effect"] == effect:
            total += sk["per_rank"] * max(0, min(MAX_RANK, int(rank)))
    return total


def can_learn(skills, key):
    return key in load_skills()["skills"] and skills.get(key, 0) < MAX_RANK


def learn(skills, key):
    """Raise a discipline by one rank. Returns the new rank (0 if it could not be learned)."""
    if not can_learn(skills, key):
        return 0
    skills[key] = skills.get(key, 0) + 1
    return skills[key]


def offer(skills, seed_text="", count=OFFER_SIZE):
    """Pick up to ``count`` distinct disciplines the hero can still improve."""
    pool = [k for k in skill_keys() if can_learn(skills, k)]
    rng = random.Random(f"{seed_text}|{sorted(skills.items())}")
    rng.shuffle(pool)
    return pool[:count]


_ROMAN = {1: "I", 2: "II", 3: "III"}


def short_line(skills, max_chars=None):
    """Compact one-liner such as 'Swordcraft II, Bulwark I' (empty string when nothing is learned)."""
    parts = [f"{skill_name(k)} {_ROMAN[r]}" for k, r in sorted(skills.items(), key=lambda kv: (-kv[1], kv[0]))
             if r > 0 and k in load_skills()["skills"]]
    txt = ", ".join(parts)
    if max_chars and len(txt) > max_chars:
        txt = txt[: max_chars - 3] + "..."
    return txt


def sheet_lines(skills):
    """Lines for the hero sheet, strongest first."""
    out = []
    for key, rank in sorted(skills.items(), key=lambda kv: (-kv[1], kv[0])):
        if rank > 0 and key in load_skills()["skills"]:
            out.append(f"{skill_name(key)} - {rank_name(rank)}: {describe(key, rank)}")
    return out
