"""
Classic HoMM-style 8-directional A* pathfinder with road speed bonus,
no diagonal corner-cutting, and automatic structure entrance targeting.
"""
import heapq
from typing import List, Tuple, Optional
from game.constants import (
    TERRAIN_ROAD, COST_GRASS_ORTHO, COST_GRASS_DIAG,
    COST_ROAD_ORTHO, COST_ROAD_DIAG, NEIGHBORS_8
)


def step_cost(game_map, ax, ay, bx, by):
    is_diag = (ax != bx) and (ay != by)
    on_road = (game_map.get_terrain(ax, ay) == TERRAIN_ROAD) and (game_map.get_terrain(bx, by) == TERRAIN_ROAD)
    if on_road:
        return COST_ROAD_DIAG if is_diag else COST_ROAD_ORTHO
    return COST_GRASS_DIAG if is_diag else COST_GRASS_ORTHO


def _heuristic(ax, ay, bx, by):
    dx = abs(ax - bx)
    dy = abs(ay - by)
    dmin = min(dx, dy)
    dmax = max(dx, dy)
    return dmin * COST_ROAD_DIAG + (dmax - dmin) * COST_ROAD_ORTHO


def resolve_click_target(game_map, start, clicked) -> Optional[Tuple[int, int]]:
    """
    If player clicks a walkable tile or interactive trigger tile, target it directly.
    If player clicks a multi-tile structure's blocked body (e.g., Castle roof or Windmill body),
    automatically redirect to its nearest interactive yellow entrance tile (classic HoMM QoL!).
    """
    cx, cy = clicked
    if not game_map.in_bounds(cx, cy):
        return None
    if game_map.is_walkable(cx, cy):
        return (cx, cy)
    obj = game_map.blocked_map.get((cx, cy))
    if obj and obj.trigger_tiles:
        best = min(obj.trigger_tiles, key=lambda t: abs(t[0] - start[0]) + abs(t[1] - start[1]))
        if game_map.is_walkable(best[0], best[1]):
            return best
    return None


def find_path(game_map, start: Tuple[int, int], goal: Tuple[int, int]) -> List[Tuple[int, int]]:
    """
    Return list of tiles [(x1, y1), ..., goal] excluding start, or [] if unreachable.
    """
    if start == goal:
        return []
    if not game_map.is_walkable(goal[0], goal[1]):
        return []

    open_heap = [(0, start)]
    came_from = {}
    g_score = {start: 0}
    closed = set()

    while open_heap:
        _, cur = heapq.heappop(open_heap)
        if cur == goal:
            path = []
            while cur != start:
                path.append(cur)
                cur = came_from[cur]
            path.reverse()
            return path
        if cur in closed:
            continue
        closed.add(cur)

        cx, cy = cur
        for dx, dy in NEIGHBORS_8:
            nx, ny = cx + dx, cy + dy
            if not game_map.is_walkable(nx, ny):
                continue
            # Prevent squeezing diagonally between two blocked/water tiles
            if dx != 0 and dy != 0:
                if not game_map.is_walkable(cx + dx, cy) and not game_map.is_walkable(cx, cy + dy):
                    continue
            # Avoid stepping through uncollected pickups mid-path unless it's the goal
            if (nx, ny) != goal and (nx, ny) in game_map.trigger_map:
                trig_obj = game_map.trigger_map[(nx, ny)]
                if trig_obj.sprite_cat == "pickups" and not trig_obj.collected:
                    continue

            ng = g_score[cur] + step_cost(game_map, cx, cy, nx, ny)
            nxt = (nx, ny)
            if ng < g_score.get(nxt, 10**9):
                came_from[nxt] = cur
                g_score[nxt] = ng
                f = ng + _heuristic(nx, ny, goal[0], goal[1])
                heapq.heappush(open_heap, (f, nxt))
    return []


def compute_path_costs(game_map, start: Tuple[int, int], path: List[Tuple[int, int]]) -> List[int]:
    """Return cumulative movement point cost at each step of path."""
    costs = []
    total = 0
    prev = start
    for node in path:
        total += step_cost(game_map, prev[0], prev[1], node[0], node[1])
        costs.append(total)
        prev = node
    return costs
