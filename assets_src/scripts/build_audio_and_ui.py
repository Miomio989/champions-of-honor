#!/usr/bin/env python3
"""
Music Composer, SFX Designer & Medieval UI Icon Generator for Champions of Honor.
Generates:
  - assets/music/valenhold_meadow.mid (Main 6/8 High Fantasy Folk MIDI OST)
  - assets/music/twilight_sanctuary.mid (Secondary 3/4 Fairytale Dorian MIDI OST)
  - assets/sfx/*.wav (Crisp retro fantasy sound effects)
  - assets/sprites/ui/*.png (HoMM-style isometric path arrows, resource icons, mine banner)
"""
import os
import math
import struct
import wave
import numpy as np
from PIL import Image, ImageDraw

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(SCRIPTS_DIR))
MUSIC_DIR = os.path.join(REPO_ROOT, "assets", "music")
SFX_DIR = os.path.join(REPO_ROOT, "assets", "sfx")
UI_DIR = os.path.join(REPO_ROOT, "assets", "sprites", "ui")
os.makedirs(MUSIC_DIR, exist_ok=True)
os.makedirs(SFX_DIR, exist_ok=True)
os.makedirs(UI_DIR, exist_ok=True)


# ============================================================
# PURE PYTHON STANDARD MIDI FORMAT 1 WRITER
# ============================================================
def encode_vlq(val):
    val = max(0, int(val))
    out = [val & 0x7F]
    val >>= 7
    while val:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    return bytes(reversed(out))


class MidiTrack:
    def __init__(self, name="Track"):
        self.events = []  # (abs_tick, priority, bytes)
        self.add_meta(0, 0x03, name.encode("ascii"))

    def add_meta(self, tick, meta_type, data):
        self.events.append((int(tick), 0, bytes([0xFF, meta_type]) + encode_vlq(len(data)) + data))

    def set_tempo(self, tick, bpm):
        us = int(round(60_000_000 / float(bpm)))
        self.add_meta(tick, 0x51, struct.pack(">I", us)[1:])

    def set_time_sig(self, tick, num, den_pow2):
        self.add_meta(tick, 0x58, bytes([num, den_pow2, 24, 8]))

    def program_change(self, tick, ch, prog):
        self.events.append((int(tick), 1, bytes([0xC0 | (ch & 0x0F), prog & 0x7F])))

    def cc(self, tick, ch, ctrl, val):
        self.events.append((int(tick), 1, bytes([0xB0 | (ch & 0x0F), ctrl & 0x7F, max(0, min(127, int(val)))])))

    def note(self, tick, ch, pitch, vel, dur):
        p = max(21, min(108, int(pitch)))
        v = max(1, min(127, int(vel)))
        t0 = int(tick)
        t1 = max(t0 + 1, int(tick + dur))
        self.events.append((t0, 3, bytes([0x90 | (ch & 0x0F), p, v])))
        self.events.append((t1, 2, bytes([0x80 | (ch & 0x0F), p, 0])))

    def to_bytes(self):
        self.events.sort(key=lambda e: (e[0], e[1]))
        body = bytearray()
        last_t = 0
        for t, _, data in self.events:
            dt = max(0, t - last_t)
            body.extend(encode_vlq(dt))
            body.extend(data)
            last_t = t
        # End of track
        body.extend(b"\x00\xFF\x2F\x00")
        return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def write_midi(filepath, tracks, tpq=480):
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), tpq)
    with open(filepath, "wb") as f:
        f.write(header)
        for tr in tracks:
            f.write(tr.to_bytes())
    print(f"Composed MIDI OST: {filepath} ({os.path.getsize(filepath)} bytes)")


# Note helper: e.g. N('D4') -> 62
NOTE_MAP = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
            "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def N(name):
    if name is None or name == "-":
        return None
    octv = int(name[-1])
    pitch = name[:-1]
    return 12 * (octv + 1) + NOTE_MAP[pitch]


def compose_valenhold_meadow():
    """
    'Meadows of Valenhold' — Main Exploration Theme (D Major / B Minor, 6/8 pastoral folk).
    Inspired by Lineage II Interlude (Dion / Gludio) & HoMM2 Grass Theme.
    32 measures (~74 seconds seamless loop).
    """
    TPQ = 480
    E = TPQ // 2          # eighth note = 240 ticks
    BAR = E * 6           # 6/8 measure = 1440 ticks

    tr_meta = MidiTrack("Valenhold_Tempo")
    tr_meta.set_time_sig(0, 6, 3)  # 6/8
    tr_meta.set_tempo(0, 114)      # brisk, soothing pastoral 6/8 lilt

    tr_harp = MidiTrack("Celtic_Harp")
    tr_flute = MidiTrack("Concert_Flute")
    tr_guitar = MidiTrack("Folk_Lute_Guitar")
    tr_strings = MidiTrack("Warm_Strings")
    tr_cello = MidiTrack("Folk_Cello")
    tr_rec = MidiTrack("Fairytale_Recorder")
    tr_perc = MidiTrack("Soft_Folk_Perc")

    # Configure General MIDI instruments + lush stereo & hall reverb
    # (ch, prog, vol, pan, rev)
    setup = [
        (tr_harp,    0, 46, 86, 46, 78),   # Orchestral Harp (slightly left)
        (tr_flute,   1, 73, 102, 64, 72),  # Concert Flute (center lead)
        (tr_guitar,  2, 24, 82, 82, 58),   # Acoustic Nylon Guitar (slightly right)
        (tr_strings, 3, 48, 62, 60, 88),   # String Ensemble (soft warm halo)
        (tr_cello,   4, 42, 74, 54, 62),   # Cello (warm bass)
        (tr_rec,     5, 74, 76, 74, 76),   # Recorder countermelody
    ]
    for tr, ch, prog, vol, pan, rev in setup:
        tr.program_change(0, ch, prog)
        tr.cc(0, ch, 7, vol)
        tr.cc(0, ch, 10, pan)
        tr.cc(0, ch, 91, rev)
        tr.cc(0, ch, 93, 28)
    tr_perc.cc(0, 9, 7, 54)
    tr_perc.cc(0, 9, 91, 48)

    # 32-bar harmonic progression: A (8) + A' (8) + B lyrical minor bridge (8) + C noble meadow refrain (8)
    # Each chord = (bass, arp_notes_6, string_triad)
    CHORDS = {
        "D":   ("D3",  ["D4", "A4", "D5", "F#5", "D5", "A4"],  ["D4", "F#4", "A4"]),
        "A":   ("A2",  ["A3", "E4", "A4", "C#5", "A4", "E4"],  ["C#4", "E4", "A4"]),
        "Bm":  ("B2",  ["B3", "F#4", "B4", "D5", "B4", "F#4"], ["D4", "F#4", "B4"]),
        "G":   ("G2",  ["G3", "D4", "G4", "B4", "G4", "D4"],   ["D4", "G4", "B4"]),
        "Em":  ("E3",  ["E4", "B4", "E5", "G5", "E5", "B4"],   ["E4", "G4", "B4"]),
        "F#m": ("F#2", ["F#3", "C#4", "F#4", "A4", "F#4", "C#4"], ["C#4", "F#4", "A4"]),
        "A7":  ("A2",  ["A3", "E4", "G4", "C#5", "G4", "E4"],  ["C#4", "G4", "A4"]),
        "D/F#":("F#2", ["F#3", "D4", "A4", "D5", "A4", "D4"],  ["D4", "F#4", "A4"]),
    }

    prog_32 = [
        # Section A: Sunny Valenhold Pasture
        "D", "A", "Bm", "F#m", "G", "D/F#", "Em", "A7",
        # Section A': Expanding Fairy Meadow
        "D", "A", "Bm", "G", "D", "A", "G", "D",
        # Section B: Nostalgic Lineage-II style B-minor Glade
        "Bm", "F#m", "G", "D", "Em", "Bm", "G", "A7",
        # Section C: Joyous High Fantasy Heroic Folk Refrain
        "D", "G", "D/F#", "A", "Bm", "G", "Em", "A7",
    ]

    # Render accompaniment across all 32 bars
    for bar_i, cname in enumerate(prog_32):
        t0 = bar_i * BAR
        bass_n, arp, triad = CHORDS[cname]

        # Harp rolling 6/8 arpeggio
        for step, anote in enumerate(arp):
            vel = 78 if step in (0, 3) else 62 + (step % 2) * 6
            tr_harp.note(t0 + step * E, 0, N(anote), vel, E * 1.45)

        # Folk Acoustic Guitar rhythmical medieval strum-pluck pattern (1 - 2 3 | 4 - 5 6)
        root = N(bass_n) + 12
        fifth = root + 7
        tr_guitar.note(t0, 2, root, 76, E * 1.6)
        tr_guitar.note(t0 + 2 * E, 2, N(triad[0]), 60, E * 0.9)
        tr_guitar.note(t0 + 2 * E, 2, N(triad[1]), 58, E * 0.9)
        tr_guitar.note(t0 + 3 * E, 2, fifth, 70, E * 1.5)
        tr_guitar.note(t0 + 4 * E, 2, N(triad[2]), 56, E * 0.9)
        tr_guitar.note(t0 + 5 * E, 2, N(triad[1]), 62, E * 0.9)

        # Warm Cello bass line (gentle dotted-quarter pulse)
        tr_cello.note(t0, 4, N(bass_n), 78, E * 2.8)
        tr_cello.note(t0 + 3 * E, 4, N(bass_n) + (7 if bar_i % 2 == 0 else 5), 64, E * 2.7)

        # Lush soft string pad (skip bars 0-1 for delicate harp-flute opening!)
        if bar_i >= 2:
            sv = 58 if bar_i < 16 else 68
            for sn in triad:
                tr_strings.note(t0, 3, N(sn), sv, BAR - 20)

        # Subtle medieval folk percussion (soft bodhran low tom + tambourine shimmer from bar 4 onward!)
        if bar_i >= 4:
            tr_perc.note(t0, 9, 43, 62, E)            # low floor tom (bodhran pulse)
            tr_perc.note(t0 + 2 * E, 9, 54, 34, E)    # soft tambourine lift
            tr_perc.note(t0 + 3 * E, 9, 45, 52, E)    # mid tom beat 4
            tr_perc.note(t0 + 5 * E, 9, 54, 40, E)    # tambourine pickup

    # Lyrical Concert Flute Lead Melody (list of (note_name, dur_in_eighths, vel))
    # Total per section = 8 bars * 6 eighths = 48 eighths!
    mel_A = [
        # Bar 0 (D) & Bar 1 (A)
        ("F#5", 2, 92), ("A5", 1, 86), ("G5", 2, 88), ("F#5", 1, 84),
        ("E5", 3, 90), ("A4", 2, 78), ("C#5", 1, 82),
        # Bar 2 (Bm) & Bar 3 (F#m)
        ("D5", 2, 90), ("F#5", 1, 86), ("E5", 2, 84), ("D5", 1, 82),
        ("C#5", 3, 86), ("A4", 3, 76),
        # Bar 4 (G) & Bar 5 (D/F#)
        ("B4", 2, 88), ("D5", 1, 86), ("G5", 2, 94), ("F#5", 1, 88),
        ("F#5", 3, 92), ("D5", 2, 82), ("A4", 1, 78),
        # Bar 6 (Em) & Bar 7 (A7)
        ("B4", 2, 84), ("E5", 1, 86), ("G5", 2, 90), ("F#5", 1, 86),
        ("E5", 5, 88), (None, 1, 0),
    ]
    mel_A2 = [
        # Bar 8 (D) & Bar 9 (A)
        ("F#5", 2, 94), ("A5", 1, 90), ("B5", 2, 98), ("A5", 1, 92),
        ("A5", 3, 94), ("E5", 2, 84), ("F#5", 1, 86),
        # Bar 10 (Bm) & Bar 11 (G)
        ("D5", 2, 90), ("F#5", 1, 88), ("A5", 2, 94), ("G5", 1, 90),
        ("G5", 3, 92), ("D5", 2, 84), ("B4", 1, 80),
        # Bar 12 (D) & Bar 13 (A)
        ("A4", 2, 84), ("D5", 1, 88), ("F#5", 2, 94), ("E5", 1, 90),
        ("E5", 3, 90), ("C#5", 2, 82), ("A4", 1, 78),
        # Bar 14 (G) & Bar 15 (D)
        ("B4", 2, 86), ("D5", 1, 88), ("E5", 2, 90), ("C#5", 1, 86),
        ("D5", 5, 92), (None, 1, 0),
    ]
    mel_B = [
        # Bar 16 (Bm) & Bar 17 (F#m) — Dreamy fairytale minor bridge
        ("F#5", 3, 88), ("D5", 2, 84), ("B4", 1, 80),
        ("C#5", 3, 86), ("A4", 2, 78), ("C#5", 1, 82),
        # Bar 18 (G) & Bar 19 (D)
        ("D5", 2, 88), ("G5", 1, 92), ("F#5", 2, 88), ("E5", 1, 84),
        ("F#5", 4, 90), (None, 2, 0),
        # Bar 20 (Em) & Bar 21 (Bm)
        ("G5", 3, 92), ("E5", 2, 86), ("B4", 1, 82),
        ("D5", 3, 88), ("F#5", 2, 90), ("D5", 1, 84),
        # Bar 22 (G) & Bar 23 (A7)
        ("B4", 2, 84), ("D5", 1, 86), ("G5", 2, 92), ("F#5", 1, 88),
        ("E5", 4, 90), ("C#5", 2, 84),
    ]
    mel_C = [
        # Bar 24 (D) & Bar 25 (G) — Uplifting heroic folk finale
        ("D5", 1, 88), ("F#5", 1, 92), ("A5", 1, 96), ("D6", 2, 100), ("A5", 1, 92),
        ("B5", 2, 96), ("A5", 1, 90), ("G5", 2, 92), ("D5", 1, 86),
        # Bar 26 (D/F#) & Bar 27 (A)
        ("F#5", 2, 92), ("A5", 1, 94), ("F#5", 2, 88), ("D5", 1, 84),
        ("E5", 4, 90), ("A4", 2, 82),
        # Bar 28 (Bm) & Bar 29 (G)
        ("B4", 1, 86), ("D5", 1, 90), ("F#5", 1, 94), ("B5", 2, 98), ("A5", 1, 92),
        ("G5", 2, 92), ("F#5", 1, 88), ("E5", 2, 86), ("D5", 1, 84),
        # Bar 30 (Em) & Bar 31 (A7) -> resolves cleanly back to Bar 0 (D)!
        ("E5", 2, 88), ("G5", 1, 92), ("F#5", 2, 90), ("E5", 1, 86),
        ("E5", 3, 88), ("C#5", 2, 82), ("E5", 1, 84),
    ]

    cur = 0
    for nname, dur_e, vel in (mel_A + mel_A2 + mel_B + mel_C):
        if nname is not None:
            tr_flute.note(cur, 1, N(nname), vel, int(dur_e * E * 0.92))
        cur += dur_e * E

    # Fairytale Recorder gentle harmony echo in Sections B & C!
    cur = 16 * BAR
    rec_notes = [
        ("D5", 3), ("B4", 3), ("A4", 3), ("F#4", 3),
        ("B4", 3), ("D5", 3), ("A4", 4), (None, 2),
        ("E5", 3), ("G4", 3), ("B4", 3), ("D5", 3),
        ("G4", 3), ("B4", 3), ("C#5", 4), (None, 2),
        ("F#5", 3), ("A5", 3), ("G5", 3), ("B5", 3),
        ("A5", 3), ("F#5", 3), ("C#5", 4), (None, 2),
        ("D5", 3), ("F#5", 3), ("B4", 3), ("G4", 3),
        ("G4", 3), ("B4", 3), ("A4", 4), (None, 2),
    ]
    for nname, dur_e in rec_notes:
        if nname is not None:
            tr_rec.note(cur, 5, N(nname), 66, int(dur_e * E * 0.88))
        cur += dur_e * E

    write_midi(os.path.join(MUSIC_DIR, "valenhold_meadow.mid"),
               [tr_meta, tr_harp, tr_flute, tr_guitar, tr_strings, tr_cello, tr_rec, tr_perc], TPQ)


def compose_twilight_sanctuary():
    """
    'Shrine of the Glade' — Secondary Fairytale Dorian 3/4 Waltz Theme.
    Inspired by Lineage II Elven Forest / Hunters Village & HoMM2 Sorceress.
    """
    TPQ = 480
    Q = TPQ
    E = TPQ // 2
    BAR = Q * 3  # 3/4 waltz

    tr_meta = MidiTrack("Sanctuary_Tempo")
    tr_meta.set_time_sig(0, 3, 2)
    tr_meta.set_tempo(0, 96)

    tr_harp = MidiTrack("Harp")
    tr_cel = MidiTrack("Celesta")
    tr_oboe = MidiTrack("Oboe_Lead")
    tr_flute = MidiTrack("Flute_Duet")
    tr_str = MidiTrack("Strings")
    tr_cello = MidiTrack("Cello")

    for tr, ch, prog, vol, pan, rev in [
        (tr_harp,  0, 46, 86, 48, 86),
        (tr_cel,   1,  8, 68, 78, 92),  # Celesta fairytale sparkle
        (tr_oboe,  2, 68, 90, 58, 76),  # Expressive medieval Oboe
        (tr_flute, 3, 73, 92, 70, 80),  # Flute duet
        (tr_str,   4, 49, 60, 64, 92),  # Slow Strings
        (tr_cello, 5, 42, 72, 50, 64),
    ]:
        tr.program_change(0, ch, prog)
        tr.cc(0, ch, 7, vol)
        tr.cc(0, ch, 10, pan)
        tr.cc(0, ch, 91, rev)

    # A Dorian mystical progression (16 bars)
    chords = [
        ("A2", ["A3", "E4", "A4", "C5", "E5", "C5"], ["A3", "C4", "E4"]),
        ("G2", ["G3", "D4", "G4", "B4", "D5", "B4"], ["G3", "B3", "D4"]),
        ("F2", ["F3", "C4", "F4", "A4", "C5", "A4"], ["F3", "A3", "C4"]),
        ("E2", ["E3", "B3", "E4", "G4", "B4", "G4"], ["E3", "G3", "B3"]),
        ("D3", ["D4", "A4", "D5", "F#5", "A5", "F#5"], ["D4", "F#4", "A4"]),
        ("C3", ["C4", "G4", "C5", "E5", "G5", "E5"], ["C4", "E4", "G4"]),
        ("G2", ["G3", "D4", "G4", "B4", "D5", "B4"], ["G3", "B3", "D4"]),
        ("A2", ["A3", "E4", "A4", "C5", "E5", "C5"], ["A3", "C4", "E4"]),
    ] * 2

    for i, (bass, arp, tri) in enumerate(chords):
        t0 = i * BAR
        for s, an in enumerate(arp):
            tr_harp.note(t0 + s * E, 0, N(an), 74 if s == 0 else 58, E * 1.5)
        tr_cello.note(t0, 5, N(bass), 72, BAR - 40)
        for sn in tri:
            tr_str.note(t0, 4, N(sn) + 12, 54, BAR - 40)
        if i % 2 == 0:
            tr_cel.note(t0 + Q, 1, N(arp[4]), 58, Q * 1.6)
            tr_cel.note(t0 + 2 * Q, 1, N(arp[3]), 50, Q * 1.2)

    oboe_mel = [
        ("E5", 4), ("D5", 2), ("D5", 4), ("B4", 2),
        ("C5", 4), ("A4", 2), ("B4", 6),
        ("A4", 2), ("D5", 2), ("F#5", 2), ("E5", 4), ("C5", 2),
        ("D5", 4), ("B4", 2), ("A4", 6),
    ]
    flute_mel = [
        ("A5", 4), ("G5", 2), ("G5", 4), ("D5", 2),
        ("F5", 3), ("E5", 1), ("D5", 2), ("E5", 6),
        ("F#5", 4), ("A5", 2), ("G5", 4), ("E5", 2),
        ("D5", 3), ("C5", 1), ("B4", 2), ("A4", 6),
    ]
    t = 0
    for n, d in oboe_mel:
        tr_oboe.note(t, 2, N(n), 86, int(d * E * 0.92))
        t += d * E
    for n, d in flute_mel:
        tr_flute.note(t, 3, N(n), 88, int(d * E * 0.92))
        t += d * E

    write_midi(os.path.join(MUSIC_DIR, "twilight_sanctuary.mid"),
               [tr_meta, tr_harp, tr_cel, tr_oboe, tr_flute, tr_str, tr_cello], TPQ)


# ============================================================
# CRISP RETRO FANTASY WAV SFX GENERATOR
# ============================================================
SR = 22050


def save_wav(name, samples):
    samples = np.clip(samples, -1.0, 1.0)
    pcm = (samples * 30000.0).astype(np.int16)
    path = os.path.join(SFX_DIR, name)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Synthesized SFX: {name} ({len(samples)/SR:.2f}s)")


def tone(freqs, dur, env_decay=6.0, wave_type="sine", vol=0.5):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    sig = np.zeros_like(t)
    for f, amp in freqs:
        if wave_type == "sine":
            sig += amp * np.sin(2 * np.pi * f * t)
        elif wave_type == "tri":
            sig += amp * (2.0 / np.pi) * np.arcsin(np.sin(2 * np.pi * f * t))
    env = np.minimum(1.0, t / 0.008) * np.exp(-env_decay * t)
    return sig * env * vol


def build_sfx():
    rng = np.random.default_rng(42)

    # 1. Soft Hoofbeat (double clip-clop)
    dur = 0.22
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    noise = rng.normal(0, 1, len(t))
    # Band-shaped soft hoof thud
    env1 = np.exp(-((t - 0.03) ** 2) / 0.00018)
    env2 = np.exp(-((t - 0.12) ** 2) / 0.00022) * 0.75
    hoof = (np.sin(2 * np.pi * 160 * t) * 0.55 + np.sin(2 * np.pi * 310 * t) * 0.25 + noise * 0.25) * (env1 + env2) * 0.48
    save_wav("hoof_step.wav", hoof)

    # 2. Gold Coin Shimmer
    s = np.zeros(int(SR * 0.45))
    for idx, f in enumerate([1318.5, 1760.0, 2093.0, 2637.0]):
        off = int(idx * 0.045 * SR)
        seg = tone([(f, 1.0), (f * 2.01, 0.35)], 0.25, env_decay=12.0, vol=0.35)
        n = min(len(seg), len(s) - off)
        s[off:off + n] += seg[:n]
    save_wav("pickup_gold.wav", s)

    # 3. Resource Pickup (warm medieval harp triad)
    s = np.zeros(int(SR * 0.48))
    for idx, f in enumerate([440.0, 554.4, 659.3]):
        off = int(idx * 0.055 * SR)
        seg = tone([(f, 1.0), (f * 2.0, 0.3)], 0.30, env_decay=8.5, wave_type="tri", vol=0.38)
        n = min(len(seg), len(s) - off)
        s[off:off + n] += seg[:n]
    save_wav("pickup_resource.wav", s)

    # 4. Artifact / Chest Fanfare (D major heroic flourish!)
    s = np.zeros(int(SR * 0.85))
    for idx, f in enumerate([587.3, 740.0, 880.0, 1174.7]):
        off = int(idx * 0.095 * SR)
        seg = tone([(f, 1.0), (f * 1.5, 0.25), (f * 2.0, 0.3)], 0.46, env_decay=5.0, wave_type="tri", vol=0.40)
        n = min(len(seg), len(s) - off)
        s[off:off + n] += seg[:n]
    save_wav("pickup_artifact.wav", s)

    # 5. Magic Shrine / Fountain / Fairy Ring Shimmer
    s = np.zeros(int(SR * 0.72))
    for idx, f in enumerate([587.3, 659.3, 880.0, 1174.7, 1480.0, 1760.0]):
        off = int(idx * 0.065 * SR)
        seg = tone([(f, 1.0), (f * 2.0, 0.2)], 0.34, env_decay=7.5, vol=0.30)
        n = min(len(seg), len(s) - off)
        s[off:off + n] += seg[:n]
    save_wav("shrine_magic.wav", s)

    # 6. End Turn Herald Horn (warm fifth interval!)
    s = np.zeros(int(SR * 0.70))
    seg1 = tone([(293.7, 1.0), (587.3, 0.45), (880.0, 0.2)], 0.28, env_decay=4.0, wave_type="tri", vol=0.42)
    seg2 = tone([(440.0, 1.0), (880.0, 0.42), (1320.0, 0.18)], 0.45, env_decay=3.5, wave_type="tri", vol=0.45)
    s[:len(seg1)] += seg1
    off = int(0.18 * SR)
    n = min(len(seg2), len(s) - off)
    s[off:off + n] += seg2[:n]
    save_wav("end_turn.wav", s)

    # 7. Crisp Medieval UI Click
    click = tone([(620.0, 0.8), (1240.0, 0.4)], 0.055, env_decay=48.0, wave_type="tri", vol=0.42)
    save_wav("ui_click.wav", click)

    # 8. Gentle Denied Thud
    thud = tone([(140.0, 1.0), (95.0, 0.6)], 0.14, env_decay=22.0, vol=0.45)
    save_wav("ui_denied.wav", thud)


# ============================================================
# HOMM-STYLE ISOMETRIC PATH ARROWS, RESOURCE ICONS & MINE FLAG
# ============================================================
def draw_arrow_icon(angle_deg, color_fill, color_hi, color_edge, out_path):
    """Draw a crisp shadowed isometric pathfinding arrow (48x32) pointing along angle_deg."""
    img = Image.new("RGBA", (48, 32), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = 24.0, 16.0
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    # Classic HoMM arrow polygon in local coords (+x forward)
    pts_local = [
        (14.0,  0.0),
        ( 2.0, -8.5),
        ( 4.0, -3.5),
        (-11.0, -3.5),
        (-8.0,  0.0),
        (-11.0,  3.5),
        ( 4.0,  3.5),
        ( 2.0,  8.5),
    ]
    def xform(pts, dy_off=0.0):
        res = []
        for lx, ly in pts:
            rx = lx * ca - ly * sa
            ry = (lx * sa + ly * ca) * 0.62  # isometric squash!
            res.append((cx + rx, cy + ry + dy_off))
        return res

    # Drop shadow
    draw.polygon(xform(pts_local, 2.5), fill=(10, 14, 8, 145))
    # Main body & outline
    draw.polygon(xform(pts_local, 0.0), fill=color_fill, outline=color_edge)
    # Specular highlight
    hi_pts = [(11.0, 0.0), (3.0, -4.5), (-6.0, -1.5), (3.0, 0.0)]
    draw.polygon(xform(hi_pts, -0.5), fill=color_hi)
    img.save(out_path, optimize=True)


def draw_target_x(color_fill, color_edge, out_path):
    """Classic HoMM3/4 isometric target X marker at the destination tile."""
    img = Image.new("RGBA", (48, 32), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for dy, col, w in [(2, (10, 14, 8, 150), 6), (0, color_edge, 6), (0, color_fill, 4)]:
        draw.line([(12, 8 + dy), (36, 24 + dy)], fill=col, width=w)
        draw.line([(36, 8 + dy), (12, 24 + dy)], fill=col, width=w)
    img.save(out_path, optimize=True)


def build_ui_sprites():
    # 8 screen-space directions matching HoMM movement arrows!
    # E=0, SE=26.6, S=90, SW=153.4, W=180, NW=206.6, N=270, NE=333.4
    dir_angles = {
        "E": 0.0, "SE": 28.0, "S": 90.0, "SW": 152.0,
        "W": 180.0, "NW": 208.0, "N": 270.0, "NE": 332.0,
    }
    for d, ang in dir_angles.items():
        # Reachable THIS turn = vibrant HoMM emerald-gold green!
        draw_arrow_icon(ang, (62, 224, 72, 245), (175, 255, 165, 245), (18, 72, 24, 255),
                        os.path.join(UI_DIR, f"arrow_green_{d}.png"))
        # Reachable NEXT turn(s) = classic HoMM amber-crimson!
        draw_arrow_icon(ang, (232, 138, 38, 235), (255, 215, 118, 240), (96, 36, 12, 255),
                        os.path.join(UI_DIR, f"arrow_amber_{d}.png"))

    draw_target_x((82, 245, 92, 250), (18, 76, 24, 255), os.path.join(UI_DIR, "target_green.png"))
    draw_target_x((245, 152, 46, 245), (96, 36, 12, 255), os.path.join(UI_DIR, "target_amber.png"))

    # Crisp 24x24 Resource Bar Icons
    def make_icon(name, draw_fn):
        im = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        draw_fn(d)
        im.save(os.path.join(UI_DIR, f"icon_{name}.png"), optimize=True)

    # Gold coins icon
    make_icon("gold", lambda d: (
        d.ellipse([3, 10, 17, 21], fill=(215, 158, 22), outline=(92, 58, 8)),
        d.ellipse([7, 5, 21, 16], fill=(252, 212, 58), outline=(112, 74, 12)),
        d.ellipse([10, 7, 17, 12], fill=(255, 242, 155)),
    ))
    # Wood logs icon
    make_icon("wood", lambda d: (
        d.rectangle([3, 13, 19, 20], fill=(122, 76, 38), outline=(52, 28, 12)),
        d.rectangle([5, 7, 21, 14], fill=(148, 96, 48), outline=(52, 28, 12)),
        d.ellipse([16, 13, 21, 20], fill=(220, 178, 114), outline=(62, 36, 14)),
        d.ellipse([18, 7, 23, 14], fill=(232, 192, 128), outline=(62, 36, 14)),
    ))
    # Sulfur icon
    make_icon("sulfur", lambda d: (
        d.polygon([(12, 3), (21, 16), (17, 21), (6, 21), (3, 15)], fill=(242, 226, 28), outline=(118, 96, 10)),
        d.polygon([(12, 5), (16, 14), (9, 15)], fill=(255, 250, 148)),
    ))
    # Gems icon
    make_icon("gems", lambda d: (
        d.polygon([(7, 4), (13, 10), (7, 18), (2, 10)], fill=(232, 42, 68), outline=(92, 12, 24)),
        d.polygon([(16, 6), (22, 13), (16, 21), (10, 13)], fill=(48, 142, 252), outline=(14, 46, 108)),
        d.polygon([(11, 11), (16, 17), (11, 22), (6, 17)], fill=(46, 212, 92), outline=(14, 82, 32)),
    ))
    # Crystal icon
    make_icon("crystal", lambda d: (
        d.polygon([(12, 2), (17, 14), (14, 21), (8, 21), (7, 13)], fill=(222, 92, 242), outline=(88, 22, 112)),
        d.polygon([(17, 7), (22, 16), (18, 21), (14, 18)], fill=(96, 172, 255), outline=(28, 62, 118)),
        d.polygon([(12, 4), (14, 13), (10, 14)], fill=(252, 200, 255)),
    ))
    # Royal Blue Claim Flag for claimed Gold Mine (36x48)
    flag = Image.new("RGBA", (36, 48), (0, 0, 0, 0))
    fd = ImageDraw.Draw(flag)
    fd.ellipse([11, 39, 25, 45], fill=(10, 14, 8, 120))
    fd.line([(17, 6), (17, 42)], fill=(98, 66, 36), width=3)
    fd.ellipse([14, 3, 20, 9], fill=(248, 208, 64), outline=(112, 74, 12))
    fd.polygon([(18, 9), (34, 14), (29, 19), (34, 23), (18, 26)], fill=(38, 86, 232), outline=(14, 34, 112))
    fd.line([(19, 12), (30, 15)], fill=(120, 168, 255), width=2)
    flag.save(os.path.join(UI_DIR, "flag_blue.png"), optimize=True)
    print("Generated all HoMM isometric path arrows, resource icons, and claim flag!")


def main():
    compose_valenhold_meadow()
    compose_twilight_sanctuary()
    build_sfx()
    build_ui_sprites()
    print("ALL AUDIO (MIDI OST + WAV SFX) & UI ASSETS COMPLETE!")


if __name__ == "__main__":
    main()
