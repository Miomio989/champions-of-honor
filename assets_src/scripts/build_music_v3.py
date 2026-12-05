#!/usr/bin/env python3
"""
Champions of Honor v0.03 — new MIDI OST (General MIDI, HoMM2-style).

A small deterministic phrase composer: every piece is defined by a scale, a harmonic
progression (2 bars per chord, 16-bar A and B sections), a time signature, and an
instrumentation.  Melodies are built from rhythmic cells and chord-tone aware stepwise
motion in 4-bar antecedent/consequent phrases (A A' B A''), so every theme has repeating
motifs and proper cadences, then loops seamlessly.

Outputs (assets/music/):
  glimmerwood_lullaby.mid     Fairy castle theme            (D Lydian, 3/4)
  moonpetal_dance.mid         Fairy adventure theme         (G major, 6/8 jig)
  citadel_of_nox.mid          Succubus castle theme         (D harmonic minor, 4/4)
  velvet_embers.mid           Succubus adventure theme      (A harmonic minor, 4/4)
  road_of_banners.mid         Warlord march / adventure     (D Dorian, 4/4)
  dawn_over_the_crown_isles.mid  Calm exploration           (E major, 4/4)
  champions_oath.mid          Title / hero selection theme  (D minor, 4/4)
  harvest_moon_jig.mid        Mines & farmland folk jig     (G Mixolydian, 6/8)
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_audio_and_ui import MidiTrack, write_midi, MUSIC_DIR  # noqa: E402

TPQ = 480
EIGHTH = TPQ // 2

SCALES = {
    "lydian":   [0, 2, 4, 6, 7, 9, 11],
    "major":    [0, 2, 4, 5, 7, 9, 11],
    "mixo":     [0, 2, 4, 5, 7, 9, 10],
    "dorian":   [0, 2, 3, 5, 7, 9, 10],
    "harm":     [0, 2, 3, 5, 7, 8, 11],
    "minor":    [0, 2, 3, 5, 7, 8, 10],
}

CELLS = {
    6: [[2, 1, 1, 2], [1, 1, 1, 1, 1, 1], [3, 3], [2, 2, 2], [3, 1, 1, 1], [1, 1, 2, 2], [4, 2], [2, 1, 1, 1, 1], [3, 2, 1]],
    8: [[2, 2, 2, 2], [4, 2, 2], [2, 1, 1, 2, 2], [3, 1, 2, 2], [2, 2, 4], [1, 1, 1, 1, 2, 2], [4, 4], [3, 1, 4], [2, 1, 1, 4], [2, 2, 1, 1, 2]],
}


def pitch(tonic, scale, deg):
    return tonic + scale[deg % 7] + 12 * (deg // 7)


def chord_degs(root):
    return [root, root + 2, root + 4]


def make_melody(rng, prog_bars, units, lo, hi, scale_len=7, start=None, density=1.0):
    """prog_bars: list of chord root degrees per bar. Returns list of (bar, unit_start, dur_units, degree)."""
    notes = []
    cur = start if start is not None else (lo + hi) // 2
    for bar, root in enumerate(prog_bars):
        cells = CELLS[units]
        cell = rng.choice(cells)
        tones = {d % 7 for d in chord_degs(root)}
        u = 0
        end_of_phrase = (bar % 4 == 3)
        for i, dur in enumerate(cell):
            r = rng.random()
            if i == 0:
                # strong beat: land on a chord tone nearest to the current pitch
                cands = [d for d in range(lo, hi + 1) if d % 7 in tones]
                cur = min(cands, key=lambda d: abs(d - cur) + rng.random() * 1.2)
            elif end_of_phrase and i == len(cell) - 1:
                cands = [d for d in range(lo, hi + 1) if d % 7 in tones]
                cur = min(cands, key=lambda d: abs(d - cur) + rng.random() * 0.6)
            elif r < 0.62:
                cur += rng.choice([-1, 1, 1, -1, 2, -2])
            elif r < 0.84:
                cands = [d for d in range(lo, hi + 1) if d % 7 in tones and d != cur]
                cur = rng.choice(cands) if cands else cur
            else:
                cur += rng.choice([-1, 1])
            cur = max(lo, min(hi, cur))
            if rng.random() < 0.06 * (1.0 / max(density, 0.2)) and i != 0 and dur == 1:
                u += dur
                continue  # breath rest
            notes.append((bar, u, dur, cur))
            u += dur
        if end_of_phrase and notes:
            b, uu, dd, dg = notes[-1]
            notes[-1] = (b, uu, dd + (units - (uu + dd)), dg)
    return notes


def build_phrases(seed, progA, units, lo, hi, density=1.0):
    """A A' B A'' structure over 16 bars given a 16-bar chord-per-bar list."""
    rng = random.Random(seed)
    pa = make_melody(rng, progA[0:4], units, lo, hi, density=density)
    pa2 = make_melody(random.Random(seed), progA[4:8], units, lo, hi, density=density)  # same rhythm/contour, new harmony
    pb = make_melody(rng, progA[8:12], units, lo, hi, density=density)
    pa3 = make_melody(random.Random(seed + 1), progA[12:16], units, lo, hi, density=density)
    out = []
    for k, ph in enumerate((pa, pa2, pb, pa3)):
        for (b, u, d, dg) in ph:
            out.append((b + 4 * k, u, d, dg))
    return out


def expand(prog8):
    bars = []
    for c in prog8:
        bars += [c, c]
    return bars


def compose(spec):
    units = spec["units"]
    bar_ticks = units * EIGHTH
    tonic = spec["tonic"]
    scale = SCALES[spec["scale"]]
    name = spec["name"]

    meta = MidiTrack(name + "_Tempo")
    meta.set_time_sig(0, spec["ts"][0], spec["ts"][1])
    meta.set_tempo(0, spec["bpm"])

    tr = {k: MidiTrack(name + "_" + k) for k in ("lead", "counter", "arp", "pad", "bass", "perc")}
    chans = {"lead": 0, "counter": 1, "arp": 2, "pad": 3, "bass": 4, "perc": 9}
    inst = spec["inst"]
    for key, ch in chans.items():
        if key == "perc":
            continue
        prog, vol, pan, rev = inst[key]
        tr[key].program_change(0, ch, prog)
        tr[key].cc(0, ch, 7, vol)
        tr[key].cc(0, ch, 10, pan)
        tr[key].cc(0, ch, 91, rev)
    tr["perc"].cc(0, 9, 7, 70)

    secs = [expand(spec["progA"]), expand(spec["progB"])]
    lo, hi = spec["range"]
    total_bars = 0
    for si, bars in enumerate(secs):
        base = total_bars * bar_ticks
        seed = spec["seed"] + si * 101
        shift = 0 if si == 0 else spec.get("b_shift", 0)
        mel = build_phrases(seed, bars, units, lo + shift, hi + shift, spec.get("density", 1.0))
        for (b, u, d, dg) in mel:
            t = base + b * bar_ticks + u * EIGHTH
            vel = 92 if u == 0 else 78
            tr["lead"].note(t, 0, pitch(tonic, scale, dg), vel + (4 if si else 0), int(d * EIGHTH * 0.94))
            if si == 1 and spec.get("b_double"):
                tr["counter"].note(t, 1, pitch(tonic, scale, dg - 2), 62, int(d * EIGHTH * 0.9))
        if si == 0:
            # A-section countermelody: slow chord-tone line one octave below
            cm = make_melody(random.Random(seed + 7), bars, units, lo - 7, lo, density=0.5)
            for (b, u, d, dg) in cm:
                if d >= 2 or u == 0:
                    tr["counter"].note(base + b * bar_ticks + u * EIGHTH, 1, pitch(tonic, scale, dg), 58, int(d * EIGHTH * 0.9))
        for b, root in enumerate(bars):
            t0 = base + b * bar_ticks
            ch = [pitch(tonic, scale, root + k + 7) for k in (0, 2, 4)]
            low = [pitch(tonic, scale, root + k) - 12 for k in (0, 2, 4)]
            # pad
            for p in ch:
                tr["pad"].note(t0, 3, p - 12, 50, bar_ticks - 20)
            # arp
            style = spec["arp"]
            if style == "arp":
                seq = [ch[0], ch[1], ch[2], ch[1] + 12 if False else ch[2] + 12, ch[2], ch[1]] * 2
                for i in range(units):
                    tr["arp"].note(t0 + i * EIGHTH, 2, seq[i % len(seq)], 54 if i % (units // 2) else 64, EIGHTH - 20)
            elif style == "waltz":
                for i in (2, 4):
                    for p in ch:
                        tr["arp"].note(t0 + i * EIGHTH, 2, p, 50, EIGHTH * 2 - 40)
            elif style == "offbeat":
                for i in range(1, units, 2):
                    tr["arp"].note(t0 + i * EIGHTH, 2, ch[(i // 2) % 3], 58, EIGHTH - 30)
            elif style == "stab":
                for i in range(0, units, 2):
                    for p in ch:
                        tr["arp"].note(t0 + i * EIGHTH, 2, p, 66 if i == 0 else 54, EIGHTH * 2 - 50)
            # bass
            bstyle = spec["bass"]
            if bstyle == "root":
                tr["bass"].note(t0, 4, low[0] - 12, 82, bar_ticks // 2 - 20)
                tr["bass"].note(t0 + bar_ticks // 2, 4, low[2] - 12, 70, bar_ticks // 2 - 20)
            elif bstyle == "pulse":
                for i in range(0, units, 2):
                    tr["bass"].note(t0 + i * EIGHTH, 4, low[0] - 12 if i % 4 == 0 else low[2] - 12, 80 if i == 0 else 64, EIGHTH * 2 - 40)
            elif bstyle == "waltz":
                tr["bass"].note(t0, 4, low[0] - 12, 86, EIGHTH * 2 - 20)
                tr["bass"].note(t0 + 2 * EIGHTH, 4, low[2] - 12, 60, EIGHTH * 2 - 20)
                tr["bass"].note(t0 + 4 * EIGHTH, 4, low[1] - 12, 60, EIGHTH * 2 - 20)
            elif bstyle == "drone":
                tr["bass"].note(t0, 4, low[0] - 12, 84, bar_ticks - 30)
            # percussion
            pst = spec["perc"]
            if pst == "waltz":
                tr["perc"].note(t0, 9, 36, 58, 120)
                tr["perc"].note(t0 + 2 * EIGHTH, 9, 42, 38, 60)
                tr["perc"].note(t0 + 4 * EIGHTH, 9, 42, 38, 60)
            elif pst == "march":
                for i in range(0, units, 2):
                    tr["perc"].note(t0 + i * EIGHTH, 9, 36 if i % 4 == 0 else 38, 72 if i % 4 == 0 else 60, 100)
                    tr["perc"].note(t0 + i * EIGHTH + EIGHTH, 9, 42, 36, 50)
            elif pst == "jig":
                tr["perc"].note(t0, 9, 36, 66, 100)
                tr["perc"].note(t0 + 3 * EIGHTH, 9, 38, 56, 100)
                for i in range(units):
                    tr["perc"].note(t0 + i * EIGHTH, 9, 54, 34, 50)
            elif pst == "slow":
                tr["perc"].note(t0, 9, 41, 80, 300)
                if b % 2 == 1:
                    tr["perc"].note(t0 + bar_ticks // 2, 9, 43, 66, 300)
                tr["perc"].note(t0 + bar_ticks - EIGHTH, 9, 49 if b % 8 == 7 else 42, 40, 80)
            elif pst == "syncop":
                for i, nn in ((0, 36), (3, 38), (5, 36), (6, 38)):
                    tr["perc"].note(t0 + i * EIGHTH, 9, nn, 64, 90)
                for i in range(0, units, 1):
                    tr["perc"].note(t0 + i * EIGHTH, 9, 42, 30, 50)
        total_bars += len(bars)

    write_midi(os.path.join(MUSIC_DIR, spec["file"]),
               [meta] + [tr[k] for k in ("lead", "counter", "arp", "pad", "bass", "perc")], TPQ)


SPECS = [
    dict(file="glimmerwood_lullaby.mid", name="Glimmerwood", tonic=62, scale="lydian", ts=(3, 2), bpm=84, units=6, seed=11,
         progA=[0, 1, 0, 4, 5, 1, 0, 4], progB=[5, 4, 0, 1, 5, 4, 1, 0], range=(7, 14), b_shift=0, b_double=True,
         arp="arp", bass="waltz", perc="waltz",
         inst=dict(lead=(73, 96, 70, 80), counter=(8, 72, 54, 92), arp=(46, 78, 46, 86), pad=(52, 56, 64, 96), bass=(32, 60, 62, 60))),
    dict(file="moonpetal_dance.mid", name="Moonpetal", tonic=67, scale="major", ts=(6, 3), bpm=126, units=6, seed=23,
         progA=[0, 4, 5, 3, 0, 4, 3, 4], progB=[5, 3, 0, 4, 5, 3, 1, 4], range=(7, 15), b_shift=0, b_double=True,
         arp="offbeat", bass="pulse", perc="jig", density=1.3,
         inst=dict(lead=(72, 98, 68, 70), counter=(9, 70, 80, 90), arp=(45, 72, 50, 60), pad=(48, 46, 64, 80), bass=(33, 66, 60, 50))),
    dict(file="citadel_of_nox.mid", name="Nox", tonic=50, scale="harm", ts=(4, 2), bpm=74, units=8, seed=37,
         progA=[0, 5, 3, 4, 0, 5, 4, 4], progB=[0, 3, 5, 4, 0, 3, 4, 0], range=(7, 14), b_shift=0, b_double=True,
         arp="arp", bass="drone", perc="slow", density=0.7,
         inst=dict(lead=(19, 84, 64, 96), counter=(53, 70, 80, 100), arp=(6, 66, 46, 90), pad=(49, 60, 64, 100), bass=(43, 78, 60, 70))),
    dict(file="velvet_embers.mid", name="Velvet", tonic=57, scale="harm", ts=(4, 2), bpm=104, units=8, seed=41,
         progA=[0, 3, 4, 0, 5, 3, 4, 0], progB=[5, 3, 0, 4, 5, 3, 4, 0], range=(7, 15), b_shift=0, b_double=True,
         arp="stab", bass="pulse", perc="syncop", density=1.1,
         inst=dict(lead=(68, 92, 60, 78), counter=(40, 64, 84, 90), arp=(45, 70, 46, 70), pad=(49, 52, 64, 90), bass=(70, 74, 60, 60))),
    dict(file="road_of_banners.mid", name="Banners", tonic=62, scale="dorian", ts=(4, 2), bpm=108, units=8, seed=53,
         progA=[0, 6, 3, 6, 0, 6, 3, 4], progB=[3, 0, 6, 3, 0, 6, 3, 0], range=(7, 14), b_shift=0, b_double=True,
         arp="stab", bass="pulse", perc="march", density=0.9,
         inst=dict(lead=(56, 96, 64, 70), counter=(60, 74, 84, 80), arp=(24, 64, 50, 60), pad=(48, 56, 64, 84), bass=(58, 72, 60, 60))),
    dict(file="dawn_over_the_crown_isles.mid", name="Dawn", tonic=64, scale="major", ts=(4, 2), bpm=66, units=8, seed=67,
         progA=[0, 4, 5, 3, 0, 4, 3, 4], progB=[5, 3, 0, 4, 5, 3, 1, 4], range=(7, 14), b_shift=0, b_double=True,
         arp="arp", bass="root", perc="none", density=0.6,
         inst=dict(lead=(73, 90, 64, 90), counter=(60, 66, 82, 96), arp=(46, 76, 46, 90), pad=(89, 58, 64, 100), bass=(42, 62, 60, 70))),
    dict(file="champions_oath.mid", name="Oath", tonic=50, scale="minor", ts=(4, 2), bpm=80, units=8, seed=79,
         progA=[0, 5, 2, 6, 0, 3, 6, 4], progB=[5, 2, 6, 0, 3, 0, 6, 4], range=(7, 14), b_shift=0, b_double=True,
         arp="arp", bass="pulse", perc="slow", density=0.8,
         inst=dict(lead=(60, 96, 64, 90), counter=(48, 76, 80, 100), arp=(46, 62, 46, 80), pad=(52, 60, 64, 100), bass=(43, 80, 60, 60))),
    dict(file="harvest_moon_jig.mid", name="Harvest", tonic=55, scale="mixo", ts=(6, 3), bpm=138, units=6, seed=97,
         progA=[0, 6, 0, 3, 0, 6, 3, 0], progB=[3, 0, 6, 0, 3, 0, 6, 0], range=(7, 15), b_shift=0, b_double=True,
         arp="offbeat", bass="pulse", perc="jig", density=1.4,
         inst=dict(lead=(110, 100, 66, 60), counter=(21, 66, 84, 70), arp=(24, 66, 46, 50), pad=(48, 40, 64, 70), bass=(33, 70, 60, 40))),
]


def main():
    for s in SPECS:
        compose(s)
    print("ALL v0.03 MIDI TRACKS COMPOSED")


if __name__ == "__main__":
    main()
