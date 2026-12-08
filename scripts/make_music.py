"""Synthesize an original, bright pop-style loop for the website. No samples or outside music are used.

Run from the project folder:  python scripts/make_music.py   (writes assets/pop_loop.wav)
"""
import wave
from pathlib import Path

import numpy as np

SR = 32000
BPM = 124
BEAT = 60 / BPM
STEP = BEAT / 2  # eighth note
BARS = 16
LOOP_SECONDS = BARS * 4 * BEAT
OUT = Path(__file__).resolve().parent.parent / "assets" / "pop_loop.wav"


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def bell(midi, dur=0.5):
    t, f = tt(dur), hz(midi)
    wave_ = (np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 9)
             + 0.25 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 14))
    env = np.minimum(t / 0.004, 1) * np.exp(-t * 6.5)
    return wave_ * env


def pluck(midi, dur=0.3):
    t, f = tt(dur), hz(midi)
    wave_ = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return wave_ * np.minimum(t / 0.003, 1) * np.exp(-t * 11)


def bass(midi, dur=0.45):
    t, f = tt(dur), hz(midi)
    wave_ = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)
    return wave_ * np.minimum(t / 0.005, 1) * np.exp(-t * 4.5)


def kick(dur=0.22):
    t = tt(dur)
    freq = 45 + 90 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 16)


def bright_noise(dur, rng):
    """White noise with the lows removed (difference of neighbours), exactly int(dur * SR) samples long."""
    return np.diff(rng.standard_normal(int(dur * SR) + 1))


def hat(rng, dur=0.06):
    return bright_noise(dur, rng) * np.exp(-tt(dur) * 75)


def clap(rng, dur=0.16):
    n = bright_noise(dur, rng)
    t = tt(dur)
    return n * (np.exp(-t * 28) + 0.6 * np.exp(-np.maximum(t - 0.012, 0) * 28) * (t > 0.012))


# C major pop progression: C G Am F, with a different ending the second time around
CHORDS = {"C": (48, [0, 4, 7]), "G": (43, [0, 4, 7]), "Am": (45, [0, 3, 7]), "F": (41, [0, 4, 7])}
PROGRESSION = ["C", "G", "Am", "F"] * 2 + ["F", "C", "G", "Am", "F", "C", "G", "G"]
# Two bouncy two-bar-feel motifs per chord, as MIDI notes on eighth-note steps (None = rest)
MOTIF_A = {"C": [76, None, 79, 76, 72, None, 76, 79], "G": [74, None, 79, 74, 71, None, 74, 79],
           "Am": [76, None, 81, 76, 72, None, 76, 81], "F": [77, None, 81, 77, 72, None, 77, 81]}
MOTIF_B = {"C": [72, 76, 79, 84, 79, 76, 79, None], "G": [71, 74, 79, 83, 79, 74, 79, None],
           "Am": [72, 76, 81, 84, 81, 76, 81, None], "F": [72, 77, 81, 84, 81, 77, 81, None]}

rng = np.random.default_rng(7)
total = int((LOOP_SECONDS + 2.5) * SR)  # extra tail, folded back onto the start for a seamless loop
mix = np.zeros(total)


def put(sound, start_seconds, gain):
    i = int(start_seconds * SR)
    mix[i:i + len(sound)] += sound[:max(0, total - i)] * gain


for bar, name in enumerate(PROGRESSION):
    root, shape = CHORDS[name]
    base_t = bar * 4 * BEAT
    motif = (MOTIF_A if (bar % 2 == 0) else MOTIF_B)[name]
    for step in range(8):
        t0 = base_t + step * STEP
        if motif[step] is not None:
            lead = bell(motif[step])
            put(lead, t0, 0.42)
            put(lead, t0 + 3 * STEP, 0.14)  # sparkly echo
        arp = root + 24 + shape[[0, 1, 2, 1][step % 4]]
        put(pluck(arp), t0, 0.16)
        put(hat(rng), t0, 0.02 if step % 2 == 0 else 0.04)
    for beat in range(4):
        t0 = base_t + beat * BEAT
        if beat in (0, 2):
            put(kick(), t0, 0.55)
            put(bass(root + 12 * (beat == 2)), t0, 0.5)
        else:
            put(clap(rng), t0, 0.05)
            put(bass(root + 7), t0 + STEP, 0.3)

# fold the tail back onto the start so the loop has no gap or click
n = int(LOOP_SECONDS * SR)
loop = mix[:n].copy()
tail = mix[n:]
loop[:len(tail)] += tail
loop -= loop.mean()
loop = loop / np.max(np.abs(loop)) * 0.85
# short fade at both ends to avoid clicks
fade = int(0.01 * SR)
loop[:fade] *= np.linspace(0, 1, fade)
loop[-fade:] *= np.linspace(1, 0, fade)

OUT.parent.mkdir(exist_ok=True)
with wave.open(str(OUT), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((loop * 32767).astype(np.int16).tobytes())
print(f"wrote {OUT} ({LOOP_SECONDS:.1f} seconds, {OUT.stat().st_size / 1e6:.1f} MB)")
