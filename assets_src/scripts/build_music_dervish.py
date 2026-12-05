#!/usr/bin/env python3
"""
Champions of Honor v0.03 - Dervish OST & SFX (General MIDI, HoMM2-style).

Two themes in classical Arabic maqam colours (ney, oud, qanun, darbuka):
  assets/music/sultans_sapphire_palace.mid     Dervish castle theme   (D Hijaz, 4/4, maqsum rhythm)
  assets/music/caravan_of_a_thousand_nights.mid Dervish adventure     (E Hijaz / A Kurd, 6/8 caravan gait)
  assets/sfx/carpet_whoosh.wav                 flying-carpet step sound (filtered-noise swell + shimmer)

Both are deterministic: hand-written melodic cells (descending taqsim-style lines with grace-note
ornaments) over a drone, an arpeggiating qanun and a darbuka pattern, played twice with the second
pass doubled by the oud, then looping seamlessly.
"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_audio_and_ui import MidiTrack, write_midi, MUSIC_DIR, save_wav, SR  # noqa: E402

TPQ = 480
E8 = TPQ // 2
HIJAZ = [0, 1, 4, 5, 7, 8, 10]
KURD = [0, 1, 3, 5, 7, 8, 10]


def pitch(tonic, scale, deg):
    return tonic + 12 * (deg // 7) + scale[deg % 7]


def melody_events(phrases, order, tonic, scale):
    """order -> list of (start_eighth, degree, dur_eighths) with rests as degree None."""
    t, out = 0, []
    for k in order:
        for deg, d in phrases[k]:
            if deg is not None:
                out.append((t, deg, d))
            t += d
    return out, t


def compose(path, title, tonic, scale, bpm, ts, bar8, phrases, order, perc_pattern, alt_scale=None, alt_from=None):
    tempo = MidiTrack("Tempo")
    tempo.set_tempo(0, bpm)
    tempo.set_time_sig(0, *ts)
    ney, oud, qan, pad, bass, perc = (MidiTrack(n) for n in ("Ney", "Oud", "Qanun", "Pad", "Bass", "Darbuka"))
    ney.program_change(0, 0, 75); oud.program_change(0, 1, 24); qan.program_change(0, 2, 46)
    pad.program_change(0, 3, 89); bass.program_change(0, 4, 32)
    for tr, ch, vol in ((ney, 0, 100), (oud, 1, 92), (qan, 2, 84), (pad, 3, 62), (bass, 4, 92)):
        tr.cc(0, ch, 7, vol)
    ev, total8 = melody_events(phrases, order, tonic, scale)
    for rep in range(2):
        base8 = rep * total8
        for (s8, deg, d8) in ev:
            sc = scale
            if alt_scale and alt_from is not None and (s8 // bar8) % 8 >= alt_from:
                sc = alt_scale
            p = pitch(tonic + 12, sc, deg)
            t0 = (base8 + s8) * E8
            if d8 >= 3:  # grace-note ornament (a step above, quick)
                ney.note(t0 - 60, 0, pitch(tonic + 12, sc, deg + 1), 70, 60)
            ney.note(t0, 0, p, 96 if rep == 0 else 104, d8 * E8 - 24)
            if rep == 1:
                oud.note(t0, 1, p - 12, 84, min(d8, 2) * E8 - 20)
                if d8 >= 3:
                    oud.note(t0 + 2 * E8, 1, p - 12, 70, (d8 - 2) * E8 - 20)
        bars = total8 // bar8
        for b in range(bars):
            t0 = (base8 + b * bar8) * E8
            # qanun arpeggio
            cyc = [0, 2, 4, 7, 4, 2]
            for i in range(bar8):
                qan.note(t0 + i * E8, 2, pitch(tonic, scale, cyc[i % len(cyc)]) + 12, 58 + (i % 3 == 0) * 14, E8 - 10)
            # drone pad + bass
            pad.note(t0, 3, pitch(tonic, scale, 0) + 12, 54, bar8 * E8 - 10)
            pad.note(t0, 3, pitch(tonic, scale, 4) + 12, 46, bar8 * E8 - 10)
            root = pitch(tonic, scale, 1 if b % 8 == 7 else 0) - 12
            bass.note(t0, 4, root, 90, bar8 * E8 // 2 - 20)
            bass.note(t0 + bar8 * E8 // 2, 4, pitch(tonic, scale, 4) - 12, 78, bar8 * E8 // 2 - 20)
            for i, hit in enumerate(perc_pattern):
                if hit:
                    note, vel = hit
                    perc.note(t0 + i * E8, 9, note, vel, E8 // 2)
    write_midi(path, [tempo, ney, oud, qan, pad, bass, perc], TPQ)


def main():
    D, T, K = (64, 108), (62, 78), (63, 70)
    # --- Sultan's Sapphire Palace: D Hijaz, 4/4 (16 eighths per 2 bars)
    P = {
        1: [(7, 3), (6, 1), (5, 2), (4, 2), (2, 2), (1, 2), (0, 4)],
        2: [(0, 2), (2, 2), (4, 3), (5, 1), (4, 2), (2, 2), (1, 2), (0, 2)],
        3: [(4, 2), (5, 2), (7, 4), (8, 2), (7, 2), (5, 2), (4, 2)],
        4: [(5, 2), (4, 2), (2, 2), (1, 2), (0, 6), (None, 2)],
    }
    maqsum = [D, T, None, T, D, None, T, None]
    compose(os.path.join(MUSIC_DIR, "sultans_sapphire_palace.mid"), "Sultan's Sapphire Palace", 62, HIJAZ, 84, (4, 2), 8,
            {k: v for k, v in P.items()}, [1, 2, 3, 4, 2, 3, 1, 4], maqsum)
    # --- Caravan of a Thousand Nights: E Hijaz, 6/8 camel-gait (12 eighths per bar)
    Q = {
        1: [(4, 2), (5, 1), (4, 1), (2, 2), (1, 2), (0, 4)],
        2: [(0, 2), (1, 1), (0, 1), (2, 2), (4, 2), (5, 4)],
        3: [(7, 3), (5, 1), (4, 2), (5, 2), (4, 2), (None, 2)],
        4: [(4, 2), (2, 2), (1, 2), (0, 6)],
    }
    gait = [D, None, T, D, T, None]
    compose(os.path.join(MUSIC_DIR, "caravan_of_a_thousand_nights.mid"), "Caravan of a Thousand Nights", 64, HIJAZ, 104, (6, 3), 6,
            Q, [1, 2, 1, 4, 3, 2, 3, 4, 1, 2, 1, 4, 3, 2, 3, 4], gait)

    # --- carpet whoosh SFX
    n = int(SR * 0.34)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)
    k = 24
    low = np.convolve(noise, np.ones(k) / k, mode="same")
    band = low - np.convolve(noise, np.ones(k * 4) / (k * 4), mode="same")
    env = np.sin(np.pi * np.clip(t / 0.34, 0, 1)) ** 1.6
    shimmer = 0.10 * np.sin(2 * np.pi * (780 + 520 * t) * t) * env ** 2 + 0.06 * np.sin(2 * np.pi * (1170 + 780 * t) * t) * env ** 3
    s = band / (np.abs(band).max() + 1e-6) * 0.55 * env + shimmer
    save_wav("carpet_whoosh.wav", s)
    print("DERVISH OST & SFX COMPLETE")


if __name__ == "__main__":
    main()
