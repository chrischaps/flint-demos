"""Write Cascade's chimes: demos/cascade/audio/chime_0.wav .. chime_7.wav.

    python demos/cascade/tools/sounds.py

Eight notes of A minor pentatonic, A4 to D6, rising as a marble goes down
the glockenspiel. Each is a struck metal bar: a few inharmonic partials
(a free bar's modes are near 1, 2.76, 5.40 and 8.93 times its fundamental),
the higher ones dying sooner, a 2 ms attack. Every sample is computed, so the
files are the same bytes every run.
"""

import math
import os
import struct
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "audio")
RATE = 44100
NOTES = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66]
PARTIALS = [(1.0, 1.0, 1.9), (2.76, 0.42, 0.8), (5.40, 0.20, 0.35), (8.93, 0.08, 0.18)]
SECONDS = 2.2


def chime(f0):
    n = int(RATE * SECONDS)
    out = []
    for i in range(n):
        t = i / RATE
        attack = min(1.0, t / 0.002)
        v = 0.0
        for ratio, amp, decay in PARTIALS:
            v += amp * math.exp(-t / decay) * math.sin(2 * math.pi * f0 * ratio * t)
        out.append(v * attack)
    peak = max(abs(x) for x in out)
    return [x / peak * 0.8 for x in out]


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for k, f0 in enumerate(NOTES):
        path = os.path.join(OUT, f"chime_{k}.wav")
        with wave.open(path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(RATE)
            wf.writeframes(b"".join(struct.pack("<h", int(x * 32767)) for x in chime(f0)))
        print(os.path.relpath(path))
