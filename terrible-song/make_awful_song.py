#!/usr/bin/env python3
"""'Ode to Regret' - a deliberately terrible song.
Writes a MIDI file and renders it with a cheap homemade synth to WAV (then ffmpeg -> mp3)."""
import struct, random, wave, sys
import numpy as np

random.seed(666)
SR = 44100
events = []  # (start_sec, dur_sec, midi_pitch(float), vel 0-1, instrument)

def note(t, d, p, v=0.8, inst="kazoo"):
    events.append((t, d, p, v, inst))

# --- Section 1: "intro" — tuba and recorder agree on nothing ---------------
t = 0.0
bpm = 97
for i in range(16):
    beat = 60 / bpm
    note(t, beat * 0.9, random.choice([36, 37, 41, 42]), 0.9, "tuba")       # random chromatic bass
    if i % 3 == 0:
        note(t + beat * 0.13, beat * 0.4, 72 + random.choice([0, 1, 6, 11]) + 0.37, 0.7, "recorder")  # sharp by 37 cents
    t += beat
    bpm += random.uniform(-9, 11)   # drunk tempo

# --- Section 2: the "melody" (Twinkle-ish shape, every 3rd note wrong) ----
melody = [60, 60, 67, 67, 69, 69, 67, None, 65, 65, 64, 64, 62, 62, 60, None]
beat = 0.42
for i, p in enumerate(melody):
    if p is not None:
        if i % 3 == 2:
            p += random.choice([-1, 1, 6])   # tritone where possible
        note(t, beat * 0.95, p + 12 + random.uniform(-0.3, 0.3), 0.85, "kazoo")
        note(t, beat * 0.95, p - 0.5, 0.6, "honky")    # piano a quarter tone flat
    # drummer plays on the wrong beats, slightly late
    if i % 2 == 1:
        note(t + 0.07, 0.1, 0, 0.9, "snare")
    if random.random() < 0.3:
        note(t + random.uniform(0, beat), 0.4, 0, 1.0, "cowbell")
    note(t, beat, 38, 0.8, "tuba")
    t += beat

# --- Section 3: awkward silence, then one cough-like cowbell ---------------
t += 2.2
note(t, 0.3, 0, 1.0, "cowbell")
t += 1.0

# --- Section 4: key change up a tritone, everyone plays at once -----------
for i in range(24):
    d = random.choice([0.15, 0.3, 0.45, 0.2])
    note(t, d, random.randint(66, 84) + 0.5, 0.75, "kazoo")
    note(t, d * 2, random.randint(40, 50), 0.7, "tuba")
    if i % 4 == 0:
        for c in (61, 62, 63, 66, 70):   # cluster "chord"
            note(t, 0.6, c, 0.4, "honky")
    if random.random() < 0.5:
        note(t, 0.1, 0, 0.9, "snare")
    t += d

# --- Section 5: bagpipe drone + recorder solo, out of breath ---------------
drone_start = t
note(drone_start, 9.0, 45.3, 0.6, "bagpipe")
note(drone_start, 9.0, 52.1, 0.5, "bagpipe")
for i in range(28):
    d = random.choice([0.12, 0.25, 0.25, 0.5, 0.9])
    if random.random() < 0.2:   # gasping for air
        t += 0.4
        continue
    note(t, d, 74 + random.choice([0, 2, 3, 5, 6, 8, 11, 13]) + random.uniform(-0.45, 0.45), 0.8, "recorder")
    t += d
t = max(t, drone_start + 9.0)

# --- Section 6: big finish — that goes on way too long ---------------------
for k in range(7):
    for c in (36, 48, 55, 61, 66, 71, 77):
        note(t, 0.35, c + k * 0.15, 0.8, "honky")
    note(t, 0.35, 0, 1.0, "snare")
    t += 0.5 + k * 0.08
note(t, 3.0, 30, 1.0, "tuba")
note(t, 3.0, 79.4, 0.7, "kazoo")
note(t, 0.6, 0, 1.0, "cowbell")
t += 3.2
note(t + 0.8, 0.15, 0, 0.6, "cowbell")   # one last one after everyone stopped
TOTAL = t + 1.6

# ============================ MIDI writer ==================================
GM = {"kazoo": (0, 64 + 7), "recorder": (1, 74), "tuba": (2, 58), "honky": (3, 3),
      "bagpipe": (4, 109), "snare": (9, None), "cowbell": (9, None)}
DRUM = {"snare": 38, "cowbell": 56}
TPQ, MIDI_BPM = 480, 120
def ticks(s): return int(round(s * TPQ * MIDI_BPM / 60))
def vlq(n):
    out = [n & 0x7F]; n >>= 7
    while n: out.append((n & 0x7F) | 0x80); n >>= 7
    return bytes(reversed(out))

msgs = []
for ch, prog in GM.values():
    if prog is not None:
        msgs.append((0, 0, bytes([0xC0 | ch, prog])))
for (s, d, p, v, inst) in events:
    ch = GM[inst][0]
    if inst in DRUM:
        key, bend = DRUM[inst], None
    else:
        key = int(round(p)); cents = p - key
        bend = int(8192 + cents / 2 * 8192)   # +/-2 semitone range
        bend = max(0, min(16383, bend))
        msgs.append((ticks(s), 1, bytes([0xE0 | ch, bend & 0x7F, bend >> 7])))
    msgs.append((ticks(s), 2, bytes([0x90 | ch, key, max(1, int(v * 127))])))
    msgs.append((ticks(s + d), 0, bytes([0x80 | ch, key, 0])))
msgs.sort(key=lambda m: (m[0], m[1]))
trk = bytearray(b"\x00\xFF\x51\x03" + (60_000_000 // MIDI_BPM).to_bytes(3, "big"))
trk += b"\x00\xFF\x03" + vlq(13) + b"Ode to Regret"
last = 0
for tk, _, data in msgs:
    trk += vlq(tk - last) + data; last = tk
trk += b"\x00\xFF\x2F\x00"
with open(sys.argv[1] + ".mid", "wb") as f:
    f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, TPQ))
    f.write(b"MTrk" + struct.pack(">I", len(trk)) + trk)

# ============================ cheap synth ==================================
out = np.zeros(int((TOTAL + 2) * SR))
def hz(p): return 440 * 2 ** ((p - 69) / 12)
def env(n, a=0.01, r=0.05):
    e = np.ones(n); A = min(n, int(a * SR)); R = min(n, int(r * SR))
    if A: e[:A] = np.linspace(0, 1, A)
    if R: e[-R:] *= np.linspace(1, 0, R)
    return e

for (s, d, p, v, inst) in events:
    n = int(d * SR); tt = np.arange(n) / SR; f = hz(p)
    if inst == "kazoo":      # buzzy saw + nasal wobble
        vib = 1 + 0.02 * np.sin(2 * np.pi * 6.3 * tt)
        ph = np.cumsum(f * vib / SR)
        x = 2 * (ph % 1) - 1
        x = np.tanh(4 * x + 0.5 * np.sin(2 * np.pi * 37 * tt)) * 0.35
        x *= env(n, 0.03, 0.04)
    elif inst == "recorder":  # breathy sine + noise
        x = 0.4 * np.sin(2 * np.pi * f * tt * (1 + 0.004 * np.sin(2 * np.pi * 4 * tt)))
        x += 0.12 * np.random.randn(n) * env(n, 0.002, 0.9 * d)
        x *= env(n, 0.05, 0.05)
    elif inst == "tuba":     # flatulent square with pitch droop
        ph = np.cumsum(f * (1 - 0.03 * tt / max(d, 0.01)) / SR)
        x = 0.45 * np.sign(np.sin(2 * np.pi * ph)) * env(n, 0.04, 0.1)
        x += 0.1 * np.random.randn(n) * np.exp(-tt * 20)
    elif inst == "honky":    # out-of-tune piano: 3 detuned strings
        x = sum(np.sin(2 * np.pi * f * dt * tt) for dt in (1, 1.012, 0.985)) * 0.15
        x *= np.exp(-tt * 3) * env(n, 0.002, 0.05)
    elif inst == "bagpipe":
        ph = np.cumsum(f * np.ones(n) / SR)
        x = 0.25 * (2 * (ph % 1) - 1) + 0.15 * np.sign(np.sin(2 * np.pi * 2.01 * ph))
        x *= env(n, 0.8, 0.5)
    elif inst == "snare":
        n = int(0.2 * SR); tt = np.arange(n) / SR
        x = 0.7 * np.random.randn(n) * np.exp(-tt * 25)
    elif inst == "cowbell":
        n = int(0.5 * SR); tt = np.arange(n) / SR
        x = 0.5 * (np.sign(np.sin(2 * np.pi * 587 * tt)) + np.sign(np.sin(2 * np.pi * 845 * tt))) * np.exp(-tt * 9)
    i0 = int(s * SR)
    x = x * v
    out[i0:i0 + len(x)] += x[:len(out) - i0]

# "mastering": clip it hard, then add 60 Hz hum and tape hiss
out = np.clip(out * 1.6, -0.8, 0.8)
tt = np.arange(len(out)) / SR
out += 0.03 * np.sin(2 * np.pi * 60 * tt) + 0.008 * np.random.randn(len(out))
out = (out / np.max(np.abs(out)) * 0.95 * 32767).astype(np.int16)
with wave.open(sys.argv[1] + ".wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print(f"{len(events)} notes, {TOTAL:.1f}s of suffering")
