"""
Playable heroes (v0.09).  Pure data + one helper, headless-testable.

Sir Aldric  - the Knight of Valenhold: a solid fighter who starts with a levy company.
Lady Isolde - the Marchwarden Ranger (v0.10): archers, Pathfinding and a high Attack, but little magic.
Emir Zahir  - the Dervish of the Sunscorch, a flying-carpet spell-rider: frail in melee, strong in Spell Power and
              Knowledge, starts with Arcana, Mending Light and a mixed Nomad / Levy company.
"""

HEROES = {
    "knight": {
        "name": "Sir Aldric", "title": "Knight of Valenhold", "sheet": "hero",
        "attack": 2, "defense": 2, "spell_power": 1, "knowledge": 2,
        "army": [["levy_spearman", 12]], "spells": ["lance", "ward"], "skills": {},
        "blurb": "A steady lance of the Crown. Strong in the shield-wall; starts with 12 Valenhold Levies.",
        "perks": "Attack 2  Defense 2  Power 1  Knowledge 2",
    },
    "dervish": {
        "name": "Emir Zahir", "title": "Dervish of the Sunscorch", "sheet": "dervish",
        "attack": 1, "defense": 1, "spell_power": 3, "knowledge": 3,
        "army": [["nomad_spearman", 6], ["levy_spearman", 6]], "spells": ["lance", "ward", "mend"],
        "skills": {"arcana": 1},
        "blurb": "A carpet-riding spell-warden who left the caravan roads to serve the Realm. Arcana, three spells and a deep mana pool.",
        "perks": "Attack 1  Defense 1  Power 3  Knowledge 3",
    },
    "ranger": {
        "name": "Lady Isolde Wren", "title": "Marchwarden Ranger", "sheet": "ranger",
        "attack": 3, "defense": 1, "spell_power": 1, "knowledge": 1,
        "army": [["marchwarden_archer", 6], ["levy_spearman", 6]], "spells": ["lance"], "skills": {"pathfinding": 1},
        "blurb": "A border-scout of the Greenmarch who knows every ford and deer-track. Pathfinding, six archers and a sharp Attack, but little magic.",
        "perks": "Attack 3  Defense 1  Power 1  Knowledge 1",
    },
}
ORDER = ("knight", "dervish", "ranger")


def get(kind):
    return HEROES.get(kind, HEROES["knight"])


def apply(hero, kind):
    """Give a freshly created Hero the stats, army, spells and skills of the chosen template."""
    t = get(kind)
    hero.kind = kind if kind in HEROES else "knight"
    hero.name, hero.title = t["name"], t["title"]
    hero.attack, hero.defense = t["attack"], t["defense"]
    hero.spell_power, hero.knowledge = t["spell_power"], t["knowledge"]
    hero.army = [list(a) for a in t["army"]]
    hero.spells = list(t["spells"])
    hero.skills = dict(t["skills"])
    hero.mp = hero.max_mp
    hero.mana = hero.max_mana if hero.kind != "knight" else hero.mana
