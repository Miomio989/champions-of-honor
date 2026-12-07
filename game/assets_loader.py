"""
Portable asset loader and spritesheet cache optimized for low-end 2010 GPUs.
Loads all pre-rendered PNG sprites via pygame.image.load and convert_alpha().
"""
import os
import json
import pygame
from game.constants import SPRITES_DIR, DATA_DIR, DIRECTIONS


class SpriteAnim:
    """Container for static or animated pre-rendered sprite frames and anchor."""
    def __init__(self, frames, anchor_x, anchor_y, fps=6.0, flag_x=-4, flag_y=96):
        self.frames = frames
        self.anchor_x = anchor_x
        self.anchor_y = anchor_y
        self.fps = fps
        self.flag_x = flag_x      # banner offset from the anchor (claimable objects)
        self.flag_y = flag_y

    def get_frame(self, elapsed_time, phase_offset=0.0):
        if len(self.frames) == 1:
            return self.frames[0]
        idx = int((elapsed_time + phase_offset) * self.fps) % len(self.frames)
        return self.frames[idx]


class AssetManager:
    def __init__(self):
        self.terrain = {}
        self.structures = {}
        self.pickups = {}
        self.nature = {}
        self.ui = {}
        self.hero_anims = {}  # anim_name -> {dir_name: [Surface, ...]}
        self.hero_meta = {}
        self.hero_portrait = None
        self.lore = {}

    def _load_img(self, path, alpha=True):
        surf = pygame.image.load(path)
        try:
            return surf.convert_alpha() if alpha else surf.convert()
        except pygame.error:
            return surf

    def load_all(self):
        # Load Lore JSON
        lore_path = os.path.join(DATA_DIR, "objects_lore.json")
        if os.path.exists(lore_path):
            with open(lore_path, "r", encoding="utf-8") as f:
                self.lore = json.load(f)

        # 1. Terrain tiles
        tdir = os.path.join(SPRITES_DIR, "terrain")
        def _load_seq(prefix, alpha=True):
            imgs = []
            idx = 0
            while True:
                fp = os.path.join(tdir, f"{prefix}{idx}.png")
                if not os.path.exists(fp):
                    break
                imgs.append(self._load_img(fp, alpha=alpha))
                idx += 1
            return imgs

        self.terrain["grass"] = _load_seq("grass_", alpha=True)
        self.terrain["water"] = _load_seq("water_", alpha=True)
        self.terrain["water_bg"] = _load_seq("water_bg_", alpha=False)
        self.terrain["sand"] = _load_seq("sand_", alpha=True)
        self.terrain["sand_bg"] = [self._load_img(os.path.join(tdir, "sand_bg.png"), alpha=False)]
        self.terrain["road"] = self._load_img(os.path.join(tdir, "road_overlay.png"))
        self.terrain["shore"] = {
            side: self._load_img(os.path.join(tdir, f"shore_{side}.png"))
            for side in ("nw", "ne", "sw", "se")
        }

        # 2. Hero 8-direction Idle & Move spritesheets + Portraits (Knight, Dervish and Ranger; set_hero() picks one)
        self.hero_sets = {
            "knight": self._load_hero_set("hero", "hero_meta.json", "hero_portrait.png"),
            "dervish": self._load_hero_set("dervish", "dervish_meta.json", "dervish_portrait.png"),
            "ranger": self._load_hero_set("ranger", "ranger_meta.json", "ranger_portrait.png"),
        }
        self.set_hero("knight")

        # 3. Structures, Pickups, Nature
        self._load_group(os.path.join(SPRITES_DIR, "structures"), "structures_meta.json", self.structures)
        self._load_group(os.path.join(SPRITES_DIR, "pickups"), "pickups_meta.json", self.pickups)
        self._load_group(os.path.join(SPRITES_DIR, "nature"), "nature_meta.json", self.nature)
        self.creatures = {}
        self._load_group(os.path.join(SPRITES_DIR, "creatures"), "creatures_meta.json", self.creatures)

        # 4. UI Icons, Path Arrows, Flag
        udir = os.path.join(SPRITES_DIR, "ui")
        for fname in os.listdir(udir):
            if fname.endswith(".png"):
                key = os.path.splitext(fname)[0]
                self.ui[key] = self._load_img(os.path.join(udir, fname))

    def _load_hero_set(self, folder, meta_name, portrait_name):
        hdir = os.path.join(SPRITES_DIR, folder)
        with open(os.path.join(hdir, meta_name), "r", encoding="utf-8") as f:
            meta = json.load(f)
        fw, fh = meta["frame_w"], meta["frame_h"]
        dirs = meta.get("directions", DIRECTIONS)
        anims = {}
        for anim_name, info in meta["animations"].items():
            sheet = self._load_img(os.path.join(hdir, info["sheet"]))
            per_dir = {}
            for row, dname in enumerate(dirs):
                frames = []
                for col in range(info["frames"]):
                    sub = pygame.Surface((fw, fh), pygame.SRCALPHA)
                    sub.blit(sheet, (0, 0), pygame.Rect(col * fw, row * fh, fw, fh))
                    frames.append(sub)
                per_dir[dname] = frames
            anims[anim_name] = per_dir
        return meta, anims, self._load_img(os.path.join(hdir, portrait_name))

    def set_hero(self, kind):
        """Make `kind` the hero whose sprites / portrait the map, battle, town and inventory screens use."""
        meta, anims, portrait = self.hero_sets.get(kind, self.hero_sets["knight"])
        self.hero_meta, self.hero_anims, self.hero_portrait = meta, anims, portrait

    def _load_group(self, folder, meta_name, target_dict):
        with open(os.path.join(folder, meta_name), "r", encoding="utf-8") as f:
            meta = json.load(f)
        for key, info in meta.items():
            sheet = self._load_img(os.path.join(folder, info["file"]))
            w, h = info["w"], info["h"]
            nframes = info.get("frames", 1)
            fps = info.get("fps", 6.0)
            frames = []
            for i in range(nframes):
                if nframes == 1:
                    frames.append(sheet)
                else:
                    sub = pygame.Surface((w, h), pygame.SRCALPHA)
                    sub.blit(sheet, (0, 0), pygame.Rect(i * w, 0, w, h))
                    frames.append(sub)
            target_dict[key] = SpriteAnim(frames, info["anchor_x"], info["anchor_y"], fps=fps,
                                          flag_x=info.get("flag_x", -4), flag_y=info.get("flag_y", 96))

    def get_sprite(self, category, sprite_key):
        if category == "structures":
            return self.structures[sprite_key]
        if category == "pickups":
            return self.pickups[sprite_key]
        if category == "creatures":
            return self.creatures[sprite_key]
        return self.nature[sprite_key]
