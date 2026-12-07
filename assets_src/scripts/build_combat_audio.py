#!/usr/bin/env python3
"""
Champions of Honor v0.04 — combat audio.

Synthesizes the battle SFX (WAV, numpy) and composes the battle theme (General MIDI),
reusing the helpers from build_audio_and_ui.py / build_music_v3.py.

Outputs:
  assets/sfx/sword_hit.wav  arrow_shot.wav  spell_lance.wav  spell_ward.wav
  assets/sfx/unit_fall.wav  battle_horn.wav victory_fanfare.wav defeat_knell.wav
  assets/music/clash_of_banners.mid   (D minor, 4/4, 148 bpm — battle theme)
"""
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_audio_and_ui as A  # noqa: E402
from build_music_v3 import make_melody, pitch, SCALES, TPQ, EIGHTH  # noqa: E402

SR = A.SR


def env_noise(rng, dur, f_lo=None, decay=18.0, vol=0.6):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    n = rng.normal(0, 1, len(t))
    if f_lo:  # cheap one-pole low-pass to darken the noise
        a = np.exp(-2 * np.pi * f_lo / SR)
        out = np.zeros_like(n)
        acc = 0.0
        for i, x in enumerate(n):
            acc = a * acc + (1 - a) * x
            out[i] = acc
        n = out * 4.0
    return n * np.exp(-decay * t) * vol, t


def build_sfx():
    rng = np.random.default_rng(404)

    # Sword hit: bright metallic ring + short noise burst
    n, t = env_noise(rng, 0.32, decay=20.0, vol=0.55)
    ring = (np.sin(2 * np.pi * 1180 * t) * 0.35 + np.sin(2 * np.pi * 1760 * t) * 0.22
            + np.sin(2 * np.pi * 2490 * t) * 0.14) * np.exp(-11 * t)
    thud = np.sin(2 * np.pi * 110 * t) * np.exp(-30 * t) * 0.7
    A.save_wav("sword_hit.wav", n + ring + thud)

    # Arrow / spit shot: descending whistle + soft thwack
    dur = 0.36
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 2100 - 1500 * (t / dur)
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-6 * t) * 0.35
    n2, _ = env_noise(rng, dur, decay=40.0, vol=0.35)
    A.save_wav("arrow_shot.wav", whistle + n2)

    # Lance of Dawn: rising shimmer + bright burst
    dur = 0.75
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 500 + 1900 * (t / dur) ** 1.5
    beam = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR) * 0.18
    beam *= np.minimum(1, t / 0.05) * np.exp(-2.2 * t)
    burst = rng.normal(0, 1, len(t)) * np.exp(-14 * np.clip(t - 0.35, 0, None)) * (t > 0.35) * 0.3
    A.save_wav("spell_lance.wav", beam + burst)

    # Shield of Honor: warm chime chord
    s = np.zeros(int(SR * 0.9))
    for i, fr in enumerate([523.25, 659.25, 784.0, 1046.5]):
        part = A.tone([(fr, 0.5), (fr * 2, 0.15)], 0.9 - i * 0.05, env_decay=3.5, vol=0.38)
        off = int(i * 0.07 * SR)
        s[off:off + len(part)] += part[:len(s) - off]
    A.save_wav("spell_ward.wav", s)

    # Unit fall: low thump + dust
    n3, t = env_noise(rng, 0.5, f_lo=700, decay=7.0, vol=0.9)
    A.save_wav("unit_fall.wav", n3 + np.sin(2 * np.pi * 70 * t) * np.exp(-9 * t) * 0.8)

    # Battle horn: two low brassy notes (saw-ish via harmonics)
    def horn(freq, dur):
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        sig = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 7))
        env = np.minimum(1, t / 0.12) * np.exp(-1.6 * np.clip(t - dur * 0.55, 0, None))
        return sig * env * 0.22
    h = np.concatenate([horn(146.83, 0.7), horn(220.0, 1.1)])
    A.save_wav("battle_horn.wav", h)

    # Victory fanfare: rising major arpeggio with sustained final chord
    seq = [(392.0, 0.18), (523.25, 0.18), (659.25, 0.18), (783.99, 0.55)]
    out = np.zeros(int(SR * 1.7))
    pos = 0
    for fr, d in seq:
        part = A.tone([(fr, 0.55), (fr * 2, 0.25), (fr * 3, 0.1)], d + 0.5, env_decay=3.0, vol=0.4)
        out[pos:pos + len(part)] += part[:len(out) - pos]
        pos += int(d * SR)
    A.save_wav("victory_fanfare.wav", out)

    # Defeat knell: slow descending minor tones
    seq = [(293.66, 0.5), (233.08, 0.5), (196.0, 0.9)]
    out = np.zeros(int(SR * 2.3))
    pos = 0
    for fr, d in seq:
        part = A.tone([(fr, 0.6), (fr * 2.01, 0.2)], d + 0.8, env_decay=2.4, vol=0.45)
        out[pos:pos + len(part)] += part[:len(out) - pos]
        pos += int(d * SR)
    A.save_wav("defeat_knell.wav", out)


def compose_battle_theme():
    """D minor war march: brass lead, string ostinato, tremolo pad, driving taiko."""
    rng = random.Random(4040)
    tonic, scale = 50, SCALES["minor"]
    units = 8
    bar_ticks = units * EIGHTH
    progA = [0, 0, 5, 4, 0, 0, 3, 4]      # i i VI v | i i iv v
    progB = [5, 3, 0, 4, 5, 3, 4, 4]
    meta = A.MidiTrack("Battle")
    meta.set_tempo(0, 148)
    meta.set_time_sig(0, 4, 2)
    names = {"lead": (61, 0, 104), "counter": (57, 1, 80), "ostin": (48, 2, 72),
             "pad": (50, 3, 56), "bass": (33, 4, 92), "perc": (0, 9, 0)}
    tr = {k: A.MidiTrack(k) for k in names}
    for k, (prog, ch, vol) in names.items():
        if k != "perc":
            tr[k].program_change(0, ch, prog)
            tr[k].cc(0, ch, 7, vol + 20)
    base = 0
    for si, bars in enumerate([progA, progB, progA]):
        mel = make_melody(random.Random(4040 + si), bars, units, 7, 14, density=1.0)
        for (b, u, d, dg) in mel:
            tr["lead"].note(base + b * bar_ticks + u * EIGHTH, 0, pitch(tonic, scale, dg), 96, int(d * EIGHTH * 0.92))
            tr["counter"].note(base + b * bar_ticks + u * EIGHTH, 1, pitch(tonic, scale, dg - 2), 60, int(d * EIGHTH * 0.9))
        for b, root in enumerate(bars):
            t0 = base + b * bar_ticks
            ch = [pitch(tonic, scale, root + k + 7) for k in (0, 2, 4)]
            low = pitch(tonic, scale, root) - 12
            for p in ch:
                tr["pad"].note(t0, 3, p - 12, 48, bar_ticks - 20)
            # galloping string ostinato (root-fifth, 3+3+2 feel)
            for i in range(units):
                p = low + 12 + (7 if i in (3, 6) else 0)
                tr["ostin"].note(t0 + i * EIGHTH, 2, p, 70 if i in (0, 3, 6) else 52, EIGHTH - 30)
            # driving bass
            for i in range(0, units, 2):
                tr["bass"].note(t0 + i * EIGHTH, 4, low - 12, 90 if i == 0 else 72, EIGHTH * 2 - 30)
            # taiko + snare + cymbal accents
            for i in range(units):
                if i in (0, 3, 6):
                    tr["perc"].note(t0 + i * EIGHTH, 9, 36 if i != 3 else 41, 100, 90)
                if i in (2, 5):
                    tr["perc"].note(t0 + i * EIGHTH, 9, 38, 78, 70)
                tr["perc"].note(t0 + i * EIGHTH, 9, 42, 34, 40)
            if b % 8 == 7:
                for k in range(4):
                    tr["perc"].note(t0 + bar_ticks - (4 - k) * EIGHTH // 2, 9, 38, 70 + 8 * k, 60)
                tr["perc"].note(t0 + bar_ticks - 10, 9, 49, 90, 200)
        base += len(bars) * bar_ticks
    A.write_midi(os.path.join(A.MUSIC_DIR, "clash_of_banners.mid"),
                 [meta] + [tr[k] for k in ("lead", "counter", "ostin", "pad", "bass", "perc")], TPQ)


if __name__ == "__main__":
    build_sfx()
    compose_battle_theme()
