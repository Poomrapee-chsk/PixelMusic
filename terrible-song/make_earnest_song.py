#!/usr/bin/env python3
"""'Our Song (Final Version v3 REAL)' - a band that genuinely tries.

Proper structure (count-in, intro, verse, pre-chorus, chorus, verse, chorus,
bridge, final chorus with key change, outro) in C major over I-V-vi-IV...
performed by people who fumble at every important moment.

Usage: python3 make_earnest_song.py <basename>   -> <basename>.mid + <basename>.wav
"""
import struct, random, wave, sys
import numpy as np

random.seed(2026)
np.random.seed(2026)
SR = 44100

events = []   # dicts: t, d, p, v, inst, glide
markers = []  # (sec, name)
T = 0.0       # playhead in seconds


def note(t, d, p, v, inst, glide=None):
    events.append(dict(t=max(0.0, t), d=d, p=p, v=min(1.0, max(0.05, v)), inst=inst, glide=glide))


def section(name):
    markers.append((T, name))


CH = {"C": [60, 64, 67], "G": [59, 62, 67], "Am": [57, 60, 64], "F": [57, 60, 65],
      "Em": [59, 64, 67], "Dm": [57, 62, 65], "G7": [59, 62, 65, 67]}
ROOT = {"C": 36, "G": 43, "Am": 45, "F": 41, "Em": 40, "Dm": 38, "G7": 43}


def bar(chord, bpm, mel=(), mel_inst="recorder", kit="verse", tr=0, piano_tr=None, tuba_tr=None,
        piano=None, tuba=None, crash=False, beats=4, extra_drums=(), drummer_offset=0.0):
    """One bar. mel items: (beat, dur_beats, pitch[, glide]). Everything is lightly humanised."""
    global T
    spb = 60.0 / bpm
    at = lambda b, j=0.018: T + max(0.0, b + random.gauss(0, j)) * spb
    ptr = tr if piano_tr is None else piano_tr
    ttr = tr if tuba_tr is None else tuba_tr

    # piano: half-note chords, slightly strummed
    pv = [(0, 2, CH[chord]), (2, 2, CH[chord])] if piano is None else piano
    for b, d, ps in pv:
        t0 = at(b)
        for k, p in enumerate(ps):
            note(t0 + k * 0.011, d * spb * 0.97, p + ptr, 0.5 + random.uniform(-0.08, 0.08), "piano")

    # tuba: root on 1 and 3
    tb = [(0, 1.6, ROOT[chord]), (2, 1.6, ROOT[chord])] if tuba is None else tuba
    for item in tb:
        b, d, p = item[:3]
        note(at(b, 0.03), d * spb, p + ttr, 0.75, "tuba", item[3] if len(item) > 3 else None)

    # melody
    for item in mel:
        b, d, p = item[:3]
        note(at(b), d * spb * 0.93, p + tr, 0.8 + random.uniform(-0.1, 0.05), mel_inst,
             item[3] if len(item) > 3 else None)

    # drums
    off = drummer_offset
    hits = []
    if kit in ("verse", "chorus"):
        hits += [(0, "kick"), (2, "kick"), (1, "snare"), (3, "snare")]
        hits += [(h / 2, "hat") for h in range(8)]
        if kit == "chorus":
            hits += [(2.5, "kick")]
    elif kit == "soft":
        hits += [(0, "kick")] + [(h, "hat") for h in range(4)]
    if crash:
        hits.append((0, "crash"))
    hits += list(extra_drums)
    for b, kind in hits:
        vel = {"kick": 0.9, "snare": 0.8, "hat": 0.5 + 0.2 * (b % 1 == 0), "crash": 0.8, "cowbell": 0.9}[kind]
        note(at(b + off, 0.025), 0.1, 0, vel + random.uniform(-0.1, 0.05), kind)

    T += beats * spb


# ---------------------------------------------------------------- melodies --
VERSE = [
    [(0, 1, 64), (1, 1, 64), (2, 1, 67), (3, 1, 64)],     # C
    [(0, 1.5, 62), (1.5, 0.5, 64), (2, 2, 62)],            # G
    [(0, 1, 60), (1, 1, 60), (2, 1, 64), (3, 1, 67)],      # Am
    [(0, 3, 65), (3, 1, 64)],                              # F
    [(0, 1, 64), (1, 1, 64), (2, 1, 67), (3, 1, 72)],      # C
    [(0, 1.5, 71), (1.5, 0.5, 69), (2, 2, 67)],            # G
    [(0, 1, 69), (1, 1, 67), (2, 1, 64), (3, 1, 62)],      # Am
    [(0, 4, 60)],                                          # F
]
VERSE_CHORDS = ["C", "G", "Am", "F"] * 2

CHORUS = [
    [(0, .5, 69), (.5, .5, 72), (1, 1.5, 72), (2.5, .5, 71), (3, 1, 72)],   # F
    [(0, .5, 71), (.5, .5, 74), (1, 1.5, 74), (2.5, .5, 72), (3, 1, 71)],   # G
    [(0, 1, 72), (1, 1, 76), (2, 2, 79)],                                   # C  <- THE big note
    [(0, 1, 76), (1, 1, 72), (2, 2, 69)],                                   # Am
    [(0, .5, 69), (.5, .5, 72), (1, 1.5, 72), (2.5, .5, 71), (3, 1, 72)],   # F
    [(0, .5, 71), (.5, .5, 74), (1, 1.5, 74), (2.5, .5, 72), (3, 1, 74)],   # G
    [(0, 4, 72)],                                                           # C
    [],                                                                     # C
]
CHORUS_CHORDS = ["F", "G", "C", "Am", "F", "G", "C", "C"]
CRACK = [(0, -0.9), (0.12, 0), (0.65, 0), (0.68, -1.3), (1, -1.6)]   # voice breaks on the high note


def chorus(bpm, tr=0, crack=True, hook_override=None, first_piano_tr=None, last_bar_mel=None):
    for i, ch in enumerate(CHORUS_CHORDS):
        mel = list(CHORUS[i])
        if i == 2 and crack:
            mel[2] = (2, 2, 79, CRACK)
        if i == 7 and last_bar_mel is not None:
            mel = last_bar_mel
        bar(ch, bpm + i * 0.6, mel, "kazoo", "chorus", tr=tr, crash=(i in (0, 4)),
            piano_tr=(first_piano_tr if i == 0 else None), drummer_offset=-0.04)   # drummer rushes


# ================================================================= SONG =====
BPM = 96

# Count-in: "one, two, three, fo-" (four comes early)
section("Count-in")
bar("C", BPM, kit="none", piano=[], tuba=[],
    extra_drums=[(0, "cowbell"), (1, "cowbell"), (2, "cowbell"), (2.7, "cowbell")])

# Intro: piano alone. First chord is minor by accident, quickly fixed. Tuba gets excited and joins early.
section("Intro")
bar("C", BPM, kit="none", tuba=[], piano=[(0, .45, [60, 63, 67]), (.5, 1.5, [60, 64, 67]), (2, 2, [60, 64, 67])])
bar("G", BPM, kit="none", tuba=[])
bar("Am", BPM, kit="none", tuba=[(1.5, 2.5, 45)])
bar("F", BPM, kit="soft")

# Verse 1: mostly fine! Tuba changes chord a beat early in bar 4; singer holds a note too long in bar 6.
section("Verse 1")
for i, ch in enumerate(VERSE_CHORDS):
    mel = VERSE[i]
    tuba = None
    if i == 3:
        tuba = [(0, 1.6, 41), (2, 0.9, 41), (3, 1, 36)]
    if i == 5:
        mel = [(0, 2.4, 71), (2.4, .4, 69), (2.8, 1.2, 67)]
    bar(ch, BPM, mel, "recorder", "verse", tuba=tuba)

# Pre-chorus: building up... drum fill rushes and the crash lands early
section("Pre-chorus")
bar("F", BPM, [(0, 1, 65), (1, 1, 67), (2, 1, 69), (3, 1, 71)])
fill = [(2 + k * 0.2, "snare") for k in range(9)] + [(3.75, "crash")]
bar("G", BPM, [(0, 2, 72)], kit="none", tuba=[(0, 4, 43)], extra_drums=[(0, "kick")] + fill)

# Chorus 1: the big hook note cracks
section("Chorus 1")
chorus(BPM + 5, crack=True)

# Verse 2: forgets the words in bar 3, mumbles through bar 4; pianist tries a fancy voicing and misses
section("Verse 2")
for i, ch in enumerate(VERSE_CHORDS):
    mel = VERSE[i]
    piano = None
    if i == 1:
        piano = [(0, 2, [59, 61, 67, 71]), (2, 2, [59, 62, 65, 67])]
    if i == 2:
        mel = [(3.5, .5, 64)]
    if i == 3:
        mel = [(0, .5, 65), (.5, .5, 64), (1, .5, 65), (1.5, .5, 63), (2, 1, 62), (3, 1, 64)]
    bar(ch, BPM + 1, mel, "recorder", "verse", piano=piano)

section("Pre-chorus 2")
bar("F", BPM, [(0, 1, 65), (1, 1, 67), (2, 1, 69), (3, 1, 71)])
bar("G", BPM, [(0, 2, 72)], kit="none", tuba=[(0, 4, 43)],
    extra_drums=[(0, "kick")] + [(2 + k * 0.25, "snare") for k in range(8)])

# Chorus 2: nails the high note this time! ...then starts the chorus AGAIN instead of going to the bridge
section("Chorus 2")
chorus(BPM + 6, crack=False, last_bar_mel=[(2, 1, 72)])

# Bridge: ambitious key change down to Ab. The tuba didn't get the memo for two bars.
# Recorder solo with a big scale run that ends in a squeak.
section("Bridge (key change, ambitious)")
B = BPM - 3
bar("Am", B, [(0, .5, 69), (.5, .5, 72), (1, 1, 72)], "kazoo", "soft", tr=-4, tuba_tr=0)   # kazoo still doing chorus
bar("F", B, [(1, 1, 72), (2, 1, 74), (3, 1, 76)], "recorder", "soft", tr=-4, tuba_tr=0)
bar("C", B, [(0, 3, 77), (3, 1, 76)], "recorder", "soft", tr=-4)
bar("G", B, [(0, 1, 72), (1, 1, 74), (2, 1, 76), (3, 1, 79)], "recorder", "soft", tr=-4)
run = [72, 74, 76, 77, 79, 81, 83, 84, 86, 88, 89, 90, 91, 93, 95, 96]   # 90 = wrong
bar("Am", B, [(k * .25, .25, p) for k, p in enumerate(run)], "recorder", "verse", tr=-4)
bar("F", B, [(0, .2, 100, [(0, 0), (1, 1.5)]), (2.5, 1.5, 79)], "recorder", "verse", tr=-4)  # squeak... recover
bar("C", B, [(0, 4, 79)], "recorder", "verse", tr=-4)
# Fill into the last chorus: drummer drops a stick halfway
bar("G7", B, [], kit="none", tr=-4, tuba=[(0, 2, 43)],
    extra_drums=[(0, "kick"), (2, "snare"), (2.25, "snare"), (2.5, "snare"), (3.85, "snare")])

# Final chorus: truck-driver key change up a semitone. Pianist goes up a whole tone for the first bar.
section("Final chorus (+1 key change)")
chorus(BPM + 8, tr=1, crack=True, first_piano_tr=2,
       last_bar_mel=[(0, 4, 72, [(0, 0), (0.7, 0), (1, -0.4)])])

# Outro: dramatic slowdown. Kazoo holds the last note until it runs out of breath.
# Tuba lands on the wrong note and slides to the right one. Then someone counts in again.
section("Outro")
bar("C", 88, [], kit="soft", tr=1, piano=[(0, 4, [60, 64, 67, 72])])
bar("G", 78, [], kit="soft", tr=1, piano=[(0, 4, [59, 62, 67, 71])])
bar("F", 66, [(0, 4, 72)], "kazoo", "soft", tr=1, piano=[(0, 4, [57, 60, 65, 69])])
bar("C", 52, [(0, 6.4, 72, [(0, 0), (0.55, 0), (0.8, -0.6), (1, -2.0)])], "kazoo", "none", tr=1,
    piano=[(0, 6, [48, 55, 60, 64, 67, 72])], tuba=[(0, 6, 36, [(0, -1), (0.25, -1), (0.33, 0), (1, 0)])],
    extra_drums=[(0, "crash"), (0, "kick")], beats=7)
section("...")
bar("C", BPM, kit="none", piano=[], tuba=[],
    extra_drums=[(0, "cowbell"), (1, "cowbell"), (2, "cowbell")])
TOTAL = T + 1.0

# ============================================================ MIDI writer ===
GM = {"kazoo": (0, 71), "recorder": (1, 74), "tuba": (2, 58), "piano": (3, 0)}
DRUM = {"kick": 36, "snare": 38, "hat": 42, "crash": 49, "cowbell": 56}
TPQ, MIDI_BPM = 480, 120
ticks = lambda s: int(round(s * TPQ * MIDI_BPM / 60))


def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def bend_msg(ch, semis):
    b = max(0, min(16383, int(8192 + semis / 2 * 8191)))
    return bytes([0xE0 | ch, b & 0x7F, b >> 7])


msgs = [(0, 0, bytes([0xC0 | ch, prog])) for ch, prog in GM.values()]
for name, (ch, _) in GM.items():
    msgs.append((0, 0, bytes([0xB0 | ch, 7, 100])))
for s, name in markers:
    msgs.append((ticks(s), 0, b"\xFF\x06" + vlq(len(name)) + name.encode()))
for e in events:
    if e["inst"] in DRUM:
        ch, key = 9, DRUM[e["inst"]]
    else:
        ch, key = GM[e["inst"]][0], int(e["p"])
        g = e["glide"] or [(0, 0)]
        msgs.append((ticks(e["t"]), 1, bend_msg(ch, g[0][1])))
        if e["glide"]:
            for k in range(1, 17):
                f = k / 16
                off = float(np.interp(f, [x for x, _ in g], [y for _, y in g]))
                msgs.append((ticks(e["t"] + f * e["d"]), 1, bend_msg(ch, off)))
    msgs.append((ticks(e["t"]), 2, bytes([0x90 | ch, key, max(1, int(e["v"] * 127))])))
    msgs.append((ticks(e["t"] + e["d"]), 0, bytes([0x80 | ch, key, 0])))
msgs.sort(key=lambda m: (m[0], m[1]))
title = b"Our Song (Final Version v3 REAL)"
trk = bytearray(b"\x00\xFF\x51\x03" + (60_000_000 // MIDI_BPM).to_bytes(3, "big"))
trk += b"\x00\xFF\x03" + vlq(len(title)) + title
last = 0
for tk, _, data in msgs:
    trk += vlq(tk - last) + data
    last = tk
trk += b"\x00\xFF\x2F\x00"
with open(sys.argv[1] + ".mid", "wb") as f:
    f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, TPQ))
    f.write(b"MTrk" + struct.pack(">I", len(trk)) + trk)

# ============================================================ cheap synth ===
out = np.zeros(int((TOTAL + 3) * SR))
hz = lambda p: 440.0 * 2 ** ((p - 69) / 12)


def env(n, a=0.01, r=0.05):
    e = np.ones(n)
    A, R = min(n, int(a * SR)), min(n, int(r * SR))
    if A:
        e[:A] = np.linspace(0, 1, A)
    if R:
        e[-R:] *= np.linspace(1, 0, R)
    return e


def phase(e, n, tt, vib=0.0, vib_rate=5.5):
    off = np.zeros(n)
    if e["glide"]:
        g = e["glide"]
        off = np.interp(tt / e["d"], [x for x, _ in g], [y for _, y in g])
    f = hz(e["p"] + off) * (1 + vib * np.sin(2 * np.pi * vib_rate * tt))
    return np.cumsum(f) / SR


for e in events:
    n = int(e["d"] * SR)
    tt = np.arange(n) / SR
    inst = e["inst"]
    if inst == "kazoo":
        ph = phase(e, n, tt, 0.012, 6.0)
        x = 2 * (ph % 1) - 1
        x = np.tanh(3 * x + 0.4 * np.sin(2 * np.pi * 41 * tt)) * 0.28 * env(n, 0.03, 0.05)
    elif inst == "recorder":
        ph = phase(e, n, tt, 0.003, 4.5)
        x = 0.38 * np.sin(2 * np.pi * ph) + 0.06 * np.sin(4 * np.pi * ph)
        x += 0.07 * np.random.randn(n) * np.exp(-tt * 18)       # breathy chiff
        x *= env(n, 0.03, 0.04)
    elif inst == "tuba":
        ph = phase(e, n, tt)
        x = sum(np.sin(2 * np.pi * k * ph) / k ** 1.3 for k in (1, 2, 3, 4, 5, 6)) * 0.22
        x += 0.05 * np.random.randn(n) * np.exp(-tt * 25)
        x *= env(n, 0.04, 0.12)
    elif inst == "piano":
        f = hz(e["p"])
        x = sum(np.sin(2 * np.pi * f * h * dt * tt) / h ** 1.5
                for h in (1, 2, 3) for dt in (1.0, 1.004)) * 0.06
        x *= np.exp(-tt * 1.4) * env(n, 0.003, 0.08)
    else:
        if inst == "kick":
            n = int(0.35 * SR); tt = np.arange(n) / SR
            x = 0.9 * np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 9)
        elif inst == "snare":
            n = int(0.2 * SR); tt = np.arange(n) / SR
            x = (0.45 * np.random.randn(n) + 0.3 * np.sin(2 * np.pi * 190 * tt)) * np.exp(-tt * 22)
        elif inst == "hat":
            n = int(0.06 * SR); tt = np.arange(n) / SR
            x = 0.25 * np.diff(np.random.randn(n + 1)) * np.exp(-tt * 70)
        elif inst == "crash":
            n = int(1.8 * SR); tt = np.arange(n) / SR
            x = 0.22 * np.diff(np.random.randn(n + 1)) * np.exp(-tt * 2.2)
        elif inst == "cowbell":
            n = int(0.4 * SR); tt = np.arange(n) / SR
            x = 0.25 * (np.sign(np.sin(2 * np.pi * 587 * tt)) + np.sign(np.sin(2 * np.pi * 845 * tt))) * np.exp(-tt * 12)
    i0 = int(e["t"] * SR)
    x = x[:len(out) - i0] * e["v"]
    out[i0:i0 + len(x)] += x

# gentle "home studio" master: soft limiter + a touch of hiss
out = np.tanh(out * 1.3)
out += 0.003 * np.random.randn(len(out))
out = (out / np.max(np.abs(out)) * 0.93 * 32767).astype(np.int16)
with wave.open(sys.argv[1] + ".wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())

print(f"{len(events)} notes, {TOTAL:.1f}s")
for s, name in markers:
    print(f"  {int(s // 60)}:{s % 60:04.1f}  {name}")
