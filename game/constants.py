"""
Core constants, resolution presets, isometric projection math, and medieval UI palette.
Compatible with Python 3.10.0+ and low-end 2010 hardware (720p default, 480p supported).
"""
import os

GAME_TITLE = "Champions of Honor"
GAME_VERSION = "v0.05.0.0 Pre-Alpha"

# Strictly portable base directory (folder containing coh.py)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SPRITES_DIR = os.path.join(ASSETS_DIR, "sprites")
MUSIC_DIR = os.path.join(ASSETS_DIR, "music")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")
DATA_DIR = os.path.join(BASE_DIR, "data")
SAVES_DIR = os.path.join(BASE_DIR, "saves")

# Exact 2:1 isometric tile geometry matching pre-rendered 3D sprites
TILE_W = 64
TILE_H = 32
HALF_W = TILE_W // 2
HALF_H = TILE_H // 2

# Supported PC resolutions (720p default, 480p PS2-era crisp compatibility mode)
RES_720P = (1280, 720)
RES_480P = (854, 480)
FPS_CAP = 60

# Map Terrain Types
TERRAIN_WATER = 0
TERRAIN_GRASS = 1
TERRAIN_ROAD = 2
TERRAIN_SAND = 3

# Movement Costs (classic HoMM scale)
COST_GRASS_ORTHO = 100
COST_GRASS_DIAG = 141
COST_ROAD_ORTHO = 75
COST_ROAD_DIAG = 106
HERO_BASE_MP = 1500

# 8 Isometric Directions matching hero_meta.json row order
DIRECTIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

# Delta (dgx, dgy) -> Direction name
# Reminder: wx = (gx - gy)*32, wy = (gx + gy)*16
DELTA_TO_DIR = {
    (-1, -1): "N",
    ( 0, -1): "NE",
    ( 1, -1): "E",
    ( 1,  0): "SE",
    ( 1,  1): "S",
    ( 0,  1): "SW",
    (-1,  1): "W",
    (-1,  0): "NW",
}

NEIGHBORS_8 = [
    (-1, -1), (0, -1), (1, -1), (1, 0),
    (1, 1),   (0, 1),  (-1, 1), (-1, 0),
]

# Medieval Ornate UI Color Palette (HoMM3 / King's Bounty / Diablo II inspired)
COL_BG_WATER = (46, 102, 148)
COL_WOOD_DARK = (38, 26, 18)
COL_WOOD_MID = (58, 40, 26)
COL_WOOD_LIGHT = (82, 58, 36)
COL_GOLD_BRIGHT = (238, 198, 92)
COL_GOLD_DIM = (158, 122, 48)
COL_GOLD_SHADOW = (88, 64, 22)
COL_PARCHMENT = (232, 218, 184)
COL_PARCHMENT_DARK = (196, 178, 138)
COL_INK_DARK = (32, 22, 14)
COL_TEXT_LIGHT = (244, 234, 206)
COL_TEXT_MUTED = (188, 174, 146)
COL_BLUE_ROYAL = (42, 92, 218)
COL_GREEN_MP = (62, 198, 72)
COL_BLUE_MANA = (56, 138, 232)
COL_RED_ALERT = (212, 62, 52)


def grid_to_world(gx, gy):
    """Convert isometric tile coords (gx, gy) to world pixel center (wx, wy)."""
    wx = (gx - gy) * HALF_W
    wy = (gx + gy) * HALF_H
    return wx, wy


def world_to_grid(wx, wy):
    """Exact algebraic inverse converting world pixel (wx, wy) to nearest integer tile (gx, gy)."""
    u = wx / float(HALF_W)
    v = wy / float(HALF_H)
    gx = int(round((u + v) * 0.5))
    gy = int(round((v - u) * 0.5))
    return gx, gy
