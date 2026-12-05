"""
Portable MIDI OST Music & Retro Fantasy WAV SFX Manager.
Plays standard .mid soundtracks via pygame.mixer.music (like HoMM2)
and gracefully degrades if running on a system without sound hardware.
"""
import os
import pygame
from game.constants import MUSIC_DIR, SFX_DIR


class AudioManager:
    TRACKS = [
        ("valenhold_meadow.mid", "Meadows of Valenhold"),
        ("twilight_sanctuary.mid", "Shrine of the Glade"),
    ]

    def __init__(self):
        self.enabled = False
        self.muted = False
        self.track_idx = 0
        self.sfx = {}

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

    @property
    def current_track_title(self):
        return self.TRACKS[self.track_idx][1]

    def play_track(self, idx):
        self.track_idx = idx % len(self.TRACKS)
        if not self.enabled or self.muted:
            return
        fname = self.TRACKS[self.track_idx][0]
        path = os.path.join(MUSIC_DIR, fname)
        if os.path.exists(path):
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(0.68)
                pygame.mixer.music.play(-1)
            except pygame.error:
                pass

    def next_track(self):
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
