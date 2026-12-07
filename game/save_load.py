"""
Strictly portable JSON Save / Load manager.
All save files are stored exclusively inside ./saves/ inside the game folder.
"""
import os
import json
from game.constants import SAVES_DIR

QUICKSAVE_FILE = os.path.join(SAVES_DIR, "quicksave.json")


def save_game(hero, game_map, resources, calendar, cam_x, cam_y, towns=None, map_info=None):
    os.makedirs(SAVES_DIR, exist_ok=True)
    obj_states = {
        o.obj_id: {
            "collected": o.collected,
            "visited": o.visited,
            "claimed": o.claimed,
            "payload": {k: o.payload[k] for k in ("count", "available") if k in o.payload},
        }
        for o in game_map.objects
    }
    data = {
        "version": "0.09.0.0",
        "map": map_info or {"stage": getattr(game_map, "stage", "valenhold")},
        "hero": hero.to_dict(),
        "resources": dict(resources),
        "calendar": dict(calendar),
        "camera": {"x": cam_x, "y": cam_y},
        "objects": obj_states,
        "towns": {tid: t.to_dict() for tid, t in (towns or {}).items()},
    }
    with open(QUICKSAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return True


def peek_save():
    """The 'map' block of the quicksave (stage, random-map spec, hero kind) or None; v0.08 saves have none."""
    if not os.path.exists(QUICKSAVE_FILE):
        return None
    try:
        with open(QUICKSAVE_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("map")
    except (OSError, ValueError):
        return None


def load_game(hero, game_map, resources, calendar, towns=None):
    if not os.path.exists(QUICKSAVE_FILE):
        return None
    with open(QUICKSAVE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    hero.from_dict(data.get("hero", {}))
    for k, v in data.get("resources", {}).items():
        if k in resources:
            resources[k] = int(v)
    for k, v in data.get("calendar", {}).items():
        if k in calendar:
            calendar[k] = int(v)
    obj_states = data.get("objects", {})
    for o in game_map.objects:
        st = obj_states.get(o.obj_id)
        if st:
            o.collected = bool(st.get("collected", False))
            o.visited = bool(st.get("visited", False))
            o.claimed = bool(st.get("claimed", False))
            for k, v in st.get("payload", {}).items():
                o.payload[k] = int(v)
    for tid, td in data.get("towns", {}).items():
        if towns and tid in towns:
            towns[tid].from_dict(td)
    game_map.rebuild_index()
    cam = data.get("camera", {})
    return float(cam.get("x", 0.0)), float(cam.get("y", 0.0))
