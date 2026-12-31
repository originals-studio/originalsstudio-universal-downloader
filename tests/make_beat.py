"""A 40 second beat with known answers: 128 BPM, F# minor, first beat at 0.300 s.   python make_beat.py OUT.wav"""
import sys
import wave

import numpy as np

SR, BPM, START = 44100, 128, 0.3
out = np.zeros(SR * 40)
rng = np.random.default_rng(3)


def put(t, y):
    i = int((START + t) * SR)
    y = y[:max(0, len(out) - i)]
    out[i:i + len(y)] += y


def tone(midi, length, amp, soft=1.0):
    t = np.arange(int(length * SR)) / SR
    f = 440 * 2 ** ((midi - 69) / 12)
    return amp * sum(np.sin(2 * np.pi * f * k * t) / k ** (1 + soft) for k in (1, 2, 3, 4)) * np.minimum(1, t / 0.005) * np.exp(-t * 1.6)


t = np.arange(int(0.18 * SR)) / SR
kick = 0.9 * np.sin(2 * np.pi * (50 * t + 90 * (1 - np.exp(-t * 40)) / 40)) * np.exp(-t * 18)
snare = 0.5 * rng.normal(size=len(t)) * np.exp(-t * 26)
hat = 0.12 * np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t * 90)
beat, step = 60 / BPM, 60 / BPM / 4
for bar in range(21):
    b = bar * 4 * beat
    chord = [(54, 57, 61), (50, 54, 57), (57, 61, 64), (52, 56, 59)][bar % 4]  # F#m D A E
    for n in chord:
        put(b, tone(n, 4 * beat, 0.10))
    put(b, tone(chord[0] - 12, 2 * beat, 0.3, 2))
    for s, n in ((0, 66), (3, 69), (6, 68), (8, 66), (11, 61), (14, 64)):
        put(b + s * step, tone(n, 2 * step, 0.12))
    for s in (0, 6, 8):
        put(b + s * step, kick)
    for s in (4, 12):
        put(b + s * step, snare)
    for s in range(0, 16, 2):
        put(b + s * step, hat)
out /= np.abs(out).max() * 1.15
with wave.open(sys.argv[1], "wb") as w:
    w.setparams((1, 2, SR, 0, "NONE", ""))
    w.writeframes((out * 32767).astype("<i2").tobytes())
