"""
Portable MIDI OST Music & Retro Fantasy WAV SFX Manager.
Plays standard .mid soundtracks via pygame.mixer.music (like HoMM2)
and gracefully degrades if running on a system without sound hardware.
"""
import os
import pygame
from game.constants import MUSIC_DIR, SFX_DIR


class AudioManager:
    PLAYLISTS = {
        "valenhold": [
            ("valenhold_meadow.mid", "Meadows of Valenhold"),
            ("twilight_sanctuary.mid", "Shrine of the Glade"),
            ("dawn_over_the_crown_isles.mid", "Dawn over the Crown Isles"),
            ("road_of_banners.mid", "Road of Banners"),
            ("harvest_moon_jig.mid", "Harvest Moon Jig"),
        ],
        "desert": [
            ("caravan_of_a_thousand_nights.mid", "Caravan of a Thousand Nights"),
            ("sultans_sapphire_palace.mid", "Sultan's Sapphire Palace"),
            ("road_of_banners.mid", "Road of Banners"),
            ("dawn_over_the_crown_isles.mid", "Dawn over the Crown Isles"),
        ],
    }
    BATTLE_TRACK = ("clash_of_banners.mid", "Clash of Banners")

    def __init__(self):
        self.enabled = False
        self.muted = False
        self.track_idx = 0
        self.sfx = {}
        self.TRACKS = list(self.PLAYLISTS["valenhold"])
        self.in_battle = False

    def init(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=1024)
            self.enabled = True
        except pygame.error:
            self.enabled = False
            return

        # Load WAV SFX
        if os.path.isdir(SFX_DIR):
            for fname in os.listdir(SFX_DIR):
                if fname.endswith(".wav"):
                    key = os.path.splitext(fname)[0]
                    try:
                        self.sfx[key] = pygame.mixer.Sound(os.path.join(SFX_DIR, fname))
                    except pygame.error:
                        pass

        self.play_track(0)

    def set_stage_playlist(self, stage):
        """Switch the adventure playlist when the stage changes (desert vs. meadow)."""
        self.TRACKS = list(self.PLAYLISTS.get(stage, self.PLAYLISTS["valenhold"]))
        self.in_battle = False
        self.play_track(0)

    def start_battle_music(self):
        self.in_battle = True
        self._play_file(self.BATTLE_TRACK[0], 0.72)

    def end_battle_music(self):
        self.in_battle = False
        self.play_track(self.track_idx)

    def _play_file(self, fname, vol=0.68):
        if not self.enabled or self.muted:
            return
        path = os.path.join(MUSIC_DIR, fname)
        if os.path.exists(path):
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(vol)
                pygame.mixer.music.play(-1)
            except pygame.error:
                pass

    @property
    def current_track_title(self):
        if self.in_battle:
            return self.BATTLE_TRACK[1]
        return self.TRACKS[self.track_idx][1]

    def play_track(self, idx):
        self.track_idx = idx % len(self.TRACKS)
        self._play_file(self.TRACKS[self.track_idx][0])

    def next_track(self):
        if self.in_battle:
            return
        self.track_idx = (self.track_idx + 1) % len(self.TRACKS)
        if not self.muted:
            self.play_track(self.track_idx)

    def toggle_mute(self):
        self.muted = not self.muted
        if not self.enabled:
            return
        try:
            if self.muted:
                pygame.mixer.music.stop()
            elif self.in_battle:
                self._play_file(self.BATTLE_TRACK[0], 0.72)
            else:
                self.play_track(self.track_idx)
        except pygame.error:
            pass

    def play_sfx(self, key, volume=0.72):
        if not self.enabled or self.muted:
            return
        snd = self.sfx.get(key)
        if snd is not None:
            try:
                snd.set_volume(volume)
                snd.play()
            except pygame.error:
                pass
