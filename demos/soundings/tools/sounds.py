"""Write Soundings' sounds: demos/soundings/audio/*.wav.

    python demos/soundings/tools/sounds.py

Every sample is computed (numpy, a seeded generator), so the files are the
same bytes every run. Nothing is recorded and nothing is licensed.

A loop here closes on its own length, which is what Flint asks of one (it
plays first sample to last and starts again, with no crossfade): each tone
makes a whole number of cycles in the file, each noise bed is built in the
frequency domain (so it is periodic by construction), and a struck note
that would ring past the end wraps round to the start.

The files are all there is. The director's lamps used to follow a table of
each file's loudness written here (sounds.toml), because a script couldn't
ask the mixer how loud a source was; it can now (Flint#2101), so the table
is gone.
"""

import math
import os
import struct
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(DEMO, "audio")
TAU = 2.0 * math.pi


def times(seconds, rate):
    return np.arange(int(round(seconds * rate))) / rate


def periodic_noise(seconds, rate, seed, shape):
    """Noise whose spectrum is `shape(hz)`, periodic over the file."""
    n = int(round(seconds * rate))
    rng = np.random.default_rng(seed)
    spec = np.fft.rfft(rng.standard_normal(n))
    hz = np.fft.rfftfreq(n, 1.0 / rate)
    out = np.fft.irfft(spec * shape(hz), n)
    return out / np.max(np.abs(out))


def band(hz, lo, hi, slope=2.0):
    """A band-pass shape: flat between lo and hi, falling away outside."""
    safe = np.maximum(hz, 1e-6)
    low = 1.0 / (1.0 + (lo / safe) ** (2 * slope))
    high = 1.0 / (1.0 + (safe / hi) ** (2 * slope))
    return np.sqrt(low * high)


def add_wrapped(buf, start, note):
    """Add `note` into `buf` from sample `start`, wrapping past the end."""
    n = len(buf)
    idx = (start + np.arange(len(note))) % n
    np.add.at(buf, idx, note)


def struck(freq, seconds, rate, partials, attack=0.002):
    """A struck note: (ratio, amplitude, decay seconds) partials."""
    t = times(seconds, rate)
    v = np.zeros_like(t)
    for ratio, amp, decay in partials:
        if freq * ratio < rate * 0.45:
            v += amp * np.exp(-t / decay) * np.sin(TAU * freq * ratio * t)
    return v * np.minimum(1.0, t / attack)


def fade_out(v, rate, seconds):
    n = int(seconds * rate)
    v = v.copy()
    v[-n:] *= np.linspace(1.0, 0.0, n) ** 2
    return v


# ---------------------------------------------------------------------------
#  The sounds
# ---------------------------------------------------------------------------

# A bell's partials against its prime: the hum an octave under, the minor
# third (the tierce) that makes a bell sound like a bell, the fifth, the
# nominal an octave over, and the short bright ones of the strike.
BELL = [(0.5, 0.55, 2.4), (1.0, 1.0, 1.7), (1.2, 0.62, 1.2), (1.5, 0.30, 0.9),
        (2.0, 0.55, 0.75), (2.51, 0.22, 0.45), (3.0, 0.18, 0.32), (4.1, 0.10, 0.18), (5.4, 0.06, 0.1)]


def bell():
    """The one bell: every bell in the harbour is this file at a pitch."""
    rate = 32000
    v = struck(330.0, 2.6, rate, BELL, attack=0.0015)
    t = times(2.6, rate)
    rng = np.random.default_rng(3)
    v += 0.25 * rng.standard_normal(len(t)) * np.exp(-t / 0.004)      # the clapper
    return fade_out(v, rate, 0.25), rate


def ping():
    rate = 32000
    t = times(1.0, rate)
    f = 1320.0 * (1.0 + 0.004 * np.exp(-t / 0.05))
    phase = TAU * np.cumsum(f) / rate
    v = np.sin(phase) * np.exp(-t / 0.22) + 0.25 * np.sin(2.0 * phase) * np.exp(-t / 0.08)
    return fade_out(v * np.minimum(1.0, t / 0.003), rate, 0.1), rate


def horn():
    """A fog signal: two reeds a fourth apart, and the grunt it ends on."""
    rate = 22050
    seconds = 3.4
    t = times(seconds, rate)
    drop = 1.0 - 0.22 * np.clip((t - 2.55) / 0.5, 0.0, 1.0) ** 2
    v = np.zeros_like(t)
    for f0, amp in ((87.31, 1.0), (116.54, 0.8)):
        phase = TAU * np.cumsum(f0 * drop) / rate
        for k in range(1, 15):
            v += amp * np.sin(k * phase + 0.3 * k) / k ** 1.15
    env = np.minimum(1.0, t / 0.3) * np.clip((seconds - t) / 0.5, 0.0, 1.0) ** 1.5
    return v * env, rate


def hum():
    """The beacon's hum, a loop: every tone a whole number of cycles in 2 s."""
    rate = 22050
    t = times(2.0, rate)
    v = (np.sin(TAU * 110.0 * t) + 0.5 * np.sin(TAU * 220.0 * t + 0.4) + 0.28 * np.sin(TAU * 330.0 * t + 1.1)
         + 0.22 * np.sin(TAU * 164.5 * t) + 0.10 * np.sin(TAU * 440.0 * t))
    return v * (0.82 + 0.18 * np.sin(TAU * 1.0 * t)), rate


def sea():
    """The swell against the stone, a loop: two waves in eight seconds."""
    rate = 22050
    seconds = 8.0
    n = periodic_noise(seconds, rate, 11, lambda hz: band(hz, 90.0, 1400.0, 1.0) / np.sqrt(np.maximum(hz, 40.0)))
    hiss = periodic_noise(seconds, rate, 12, lambda hz: band(hz, 1800.0, 6000.0, 1.5))
    t = times(seconds, rate)
    ph = (t / 4.0) % 1.0
    swell = 0.35 + 0.65 * np.exp(-((ph - 0.42) / 0.2) ** 2) + 0.25 * np.exp(-((ph - 0.9) / 0.12) ** 2)
    wash = np.exp(-((ph - 0.55) / 0.16) ** 2)
    return n * swell + 0.22 * hiss * wash, rate


def rain():
    rate = 32000
    seconds = 4.0
    v = 0.55 * periodic_noise(seconds, rate, 21, lambda hz: band(hz, 1800.0, 9500.0, 1.5))
    rng = np.random.default_rng(22)
    for _ in range(90):
        f = rng.uniform(1800.0, 5200.0)
        t = times(0.03, rate)
        drop = np.sin(TAU * f * t * (1.0 + 4.0 * t)) * np.exp(-t / 0.006) * rng.uniform(0.25, 0.9)
        add_wrapped(v, int(rng.uniform(0, seconds) * rate), drop)
    return v, rate


def wind():
    rate = 22050
    seconds = 6.0
    low = periodic_noise(seconds, rate, 31, lambda hz: band(hz, 140.0, 520.0, 2.0))
    high = periodic_noise(seconds, rate, 32, lambda hz: band(hz, 500.0, 1300.0, 2.0))
    t = times(seconds, rate)
    gust = 0.55 + 0.3 * np.sin(TAU * t / 6.0) + 0.15 * np.sin(TAU * t / 3.0 + 1.0)
    whistle = 0.5 + 0.5 * np.sin(TAU * t / 2.0 + 0.6)
    return low * gust + 0.35 * high * gust * whistle, rate


def motor():
    """The tender's engine, a loop: 22 firings a second."""
    rate = 22050
    v = np.zeros(rate)
    rng = np.random.default_rng(41)
    t = times(0.07, rate)
    for k in range(22):
        thump = (np.sin(TAU * 92.0 * t) + 0.5 * np.sin(TAU * 184.0 * t) + 0.3 * rng.standard_normal(len(t))) * np.exp(-t / 0.014)
        add_wrapped(v, int(round(k * rate / 22.0)), thump * (1.0 if k % 2 == 0 else 0.8))
    return v, rate


def rotor():
    """The rotor's note, a loop: its pitch is the playback rate."""
    rate = 32000
    t = times(1.0, rate)
    v = np.zeros_like(t)
    for k in range(1, 12):
        v += np.sin(TAU * 165.0 * k * t + 0.7 * k) / k ** 1.25
    return v * (0.85 + 0.15 * np.sin(TAU * 6.0 * t)), rate


def whistle():
    """The cutter's whistle, a loop: two reeds a major third apart and held
    steady, so that a change in its pitch can only be the cutter going past."""
    rate = 32000
    t = times(1.0, rate)
    v = np.zeros_like(t)
    for f0, amp in ((440.0, 1.0), (554.0, 0.7)):
        for k in range(1, 9):
            v += amp * np.sin(TAU * f0 * k * t + 0.5 * k) / k ** 1.4
    return v * (0.9 + 0.1 * np.sin(TAU * 5.0 * t)), rate


def clap():
    """A hand clap: short and sharp, so what comes back from the shore is heard apart from it."""
    rate = 32000
    t = times(0.22, rate)
    rng = np.random.default_rng(61)
    body = np.convolve(rng.standard_normal(len(t)), np.ones(6) / 6.0, mode="same")
    late = np.clip(t - 0.012, 0.0, None)
    v = body * np.exp(-t / 0.010) + 0.6 * body * np.exp(-late / 0.03) * (t >= 0.012)
    return v, rate


CLOCK_STEPS = 16
CLOCK_SECONDS = 2.0      # 120 beats a minute: a sixteenth is 0.125 s


def clock():
    """Two bars of sixteenths: a block on each beat, higher on the one."""
    rate = 32000
    v = np.zeros(int(CLOCK_SECONDS * rate))
    step = CLOCK_SECONDS / CLOCK_STEPS
    for i in range(CLOCK_STEPS):
        if i % 4 == 0:
            f = 1040.0 if i == 0 else 700.0
            t = times(0.11, rate)
            hit = (np.sin(TAU * f * t) + 0.4 * np.sin(TAU * f * 2.41 * t)) * np.exp(-t / 0.022)
        else:
            t = times(0.03, rate)
            hit = 0.32 * np.sin(TAU * 2600.0 * t) * np.exp(-t / 0.005)
        add_wrapped(v, int(round(i * step * rate)), hit * np.minimum(1.0, t / 0.0008))
    return v, rate


def music():
    """The tide organ's eight bars: a pad under an arpeggio, A minor, F, C, G."""
    rate = 32000
    seconds = 8.0
    v = np.zeros(int(seconds * rate))
    chords = [
        ([110.0, 220.0, 261.63, 329.63], [440.0, 523.25, 659.25, 880.0]),
        ([87.31, 220.0, 261.63, 349.23], [349.23, 440.0, 523.25, 698.46]),
        ([130.81, 196.0, 261.63, 329.63], [523.25, 659.25, 783.99, 1046.5]),
        ([98.0, 196.0, 246.94, 293.66], [392.0, 493.88, 587.33, 783.99]),
    ]
    order = [0, 1, 2, 3, 2, 1, 3, 2]
    for c, (pad, arp) in enumerate(chords):
        t = times(2.0, rate)
        env = np.clip(t / 0.25, 0.0, 1.0) * np.clip((2.0 - t) / 0.3, 0.0, 1.0)
        tone = np.zeros_like(t)
        for f0 in pad:
            for k in range(1, 9):
                tone += np.sin(TAU * f0 * k * t + 0.9 * k) / k ** 1.6
                tone += 0.5 * np.sin(TAU * f0 * 1.004 * k * t) / k ** 1.6
        add_wrapped(v, int(c * 2.0 * rate), 0.16 * tone * env)
        for i, which in enumerate(order):
            f0 = arp[which]
            t = times(1.1, rate)
            pluck = np.zeros_like(t)
            for k in range(1, 14):
                if f0 * k < 12000.0:
                    pluck += np.sin(TAU * f0 * k * t) * np.exp(-t * (2.2 + 1.3 * k)) / k
            add_wrapped(v, int((c * 2.0 + i * 0.25) * rate), 0.42 * pluck * np.minimum(1.0, t / 0.002))
    return v, rate


MORSE = {"F": "..-.", "L": ".-..", "I": "..", "N": "-.", "T": "-",
         "1": ".----", "2": "..---", "3": "...--"}


def morse(text, hz, unit=0.06):
    """Keyed tone. Returns the samples, the rate and the key-down spans."""
    rate = 32000
    spans = []
    at = 0.04
    for letter in text:
        for mark in MORSE[letter]:
            length = unit * (1 if mark == "." else 3)
            spans.append((at, at + length))
            at += length + unit
        at += unit * 2
    seconds = at - unit * 3 + 0.08
    t = times(seconds, rate)
    key = np.zeros_like(t)
    for a, b in spans:
        key += np.clip((t - a) / 0.004, 0.0, 1.0) * np.clip((b - t) / 0.004, 0.0, 1.0)
    v = key * (np.sin(TAU * hz * t) + 0.18 * np.sin(TAU * hz * 2.0 * t) + 0.08 * np.sin(TAU * hz * 3.0 * t))
    return v, rate, spans


def knock():
    rate = 32000
    t = times(0.28, rate)
    rng = np.random.default_rng(51)
    v = (np.sin(TAU * 190.0 * t) * np.exp(-t / 0.035) + 0.6 * np.sin(TAU * 437.0 * t) * np.exp(-t / 0.02)
         + 0.4 * rng.standard_normal(len(t)) * np.exp(-t / 0.003))
    return v, rate


def plink():
    rate = 32000
    v = struck(1760.0, 0.7, rate, [(1.0, 1.0, 0.16), (2.76, 0.5, 0.07), (5.4, 0.25, 0.03)], attack=0.0008)
    return fade_out(v, rate, 0.1), rate


def thud():
    rate = 22050
    t = times(0.4, rate)
    rng = np.random.default_rng(52)
    f = 58.0 + 60.0 * np.exp(-t / 0.03)
    noise = np.convolve(rng.standard_normal(len(t)), np.ones(24) / 24.0, mode="same")
    v = np.sin(TAU * np.cumsum(f) / rate) * np.exp(-t / 0.09) + 1.6 * noise * np.exp(-t / 0.02)
    return v, rate


def two_tone(a, b):
    rate = 32000
    t = times(0.42, rate)
    first = np.sin(TAU * a * t) * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.09)
    late = np.clip(t - 0.14, 0.0, None)
    second = np.sin(TAU * b * late) * np.clip(late / 0.004, 0, 1) * np.exp(-late / 0.11) * (t >= 0.14)
    return fade_out(first + second, rate, 0.05), rate


# name: (maker, peak, loops)
SOUNDS = {
    "bell": (bell, 0.8, False),
    "ping": (ping, 0.7, False),
    "horn": (horn, 0.8, False),
    "hum": (hum, 0.5, True),
    "sea": (sea, 0.55, True),
    "rain": (rain, 0.5, True),
    "wind": (wind, 0.55, True),
    "motor": (motor, 0.6, True),
    "rotor": (rotor, 0.45, True),
    "whistle": (whistle, 0.5, True),
    "clap": (clap, 0.85, False),
    "clock": (clock, 0.7, True),
    "music": (music, 0.6, True),
    "knock": (knock, 0.8, False),
    "plink": (plink, 0.7, False),
    "thud": (thud, 0.85, False),
    "enter": (lambda: two_tone(660.0, 990.0), 0.6, False),
    "exit": (lambda: two_tone(990.0, 660.0), 0.6, False),
}
CALLS = {"signal": ("FLINT", 700.0), "call_1": ("1", 560.0), "call_2": ("2", 700.0), "call_3": ("3", 880.0)}


def save(name, v, rate, peak):
    v = v / np.max(np.abs(v)) * peak
    path = os.path.join(OUT, f"{name}.wav")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(np.round(v * 32767.0).astype("<i2").tobytes())
    return v, os.path.getsize(path)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    total = 0
    made = []
    for name, (maker, peak, loops) in SOUNDS.items():
        v, rate = maker()
        made.append((name, v, rate, peak, loops, None))
    for name, (text, hz) in CALLS.items():
        v, rate, spans = morse(text, hz)
        made.append((name, v, rate, 0.6, False, (text, spans)))
    for name, v, rate, peak, loops, keyed in made:
        v, size = save(name, v, rate, peak)
        total += size
        print(f"{name:8s} {len(v) / rate:5.2f} s  {rate} Hz  {size / 1024:6.0f} KB{'  loop' if loops else ''}")
    print(f"{len(made)} sounds, {total / 1024 / 1024:.2f} MB")
