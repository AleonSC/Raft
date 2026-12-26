"""Generates the sounds of the day: the sea, the raft, the island and the shaft. (The Watcher's field has its own.)

    python Blender/make_sounds.py              # needs numpy and ffmpeg
    python Blender/make_sounds.py sea oars     # only some of them

They are meant to be dull and surreal. Dull: nothing bright in them, as if heard through a wall or with water
in the ears. Surreal: the sea breathes like a sleeper, steps on wood are answered from underneath, far-off
things sound backwards, and the shaft goes down and down without ever getting lower.
"""
import os
import subprocess
import sys
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Raft", "Art", "Sounds")
RATE = 44100
TAU = 2 * np.pi


# --- Building blocks ----------------------------------------------------------
# Everything is filtered as if it went round in a circle, so what is made as a loop stays one.

def clock(seconds):
    return np.arange(int(round(seconds * RATE))) / RATE


def noise(seconds):
    return rng.standard_normal(int(round(seconds * RATE)))


def shape(x, gain):
    """Filters by a curve: gain(frequencies) says how much of each to keep."""
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(np.fft.rfft(x) * gain(np.maximum(f, 1e-3)), len(x))


def band(x, low, high, steep=4):
    return shape(x, lambda f: 1 / np.sqrt((1 + (low / f) ** (2 * steep)) * (1 + (f / high) ** (2 * steep))))


def resonate(x, peaks):
    """Rings at some frequencies: (frequency, width, loudness)."""
    return shape(x, lambda f: sum(a / np.sqrt(1 + ((f - at) / wide) ** 2) for at, wide, a in peaks))


def unit(x):
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


def swell(t, start, peak, end, bend=2.0):
    """Up from start to peak and down again to end."""
    up = np.clip((t - start) / (peak - start), 0, 1)
    down = np.clip((end - t) / (end - peak), 0, 1)
    return (np.sin(up * np.pi / 2) ** bend) * (np.sin(down * np.pi / 2) ** bend)


def struck(t, modes, at=0.0, sag=0.0):
    """Something solid, hit: (frequency, seconds to die away, loudness). Its tones may sag as they die."""
    s = np.maximum(t - at, 0)
    out = sum(a * np.sin(TAU * f * (s - sag * s ** 2 / 2)) * np.exp(-s / d) for f, d, a in modes)
    return out * (1 - np.exp(-s / 0.0025)) * (t >= at)


def puff(t, at, rise, fall):
    s = np.maximum(t - at, 0)
    return (1 - np.exp(-s / rise)) * np.exp(-s / fall)


def smear(x, seconds, amount, dark=500):
    """A big dark room. Goes round in a circle, so leave silence at the end of what is not a loop."""
    t = clock(len(x) / RATE)
    tail = band(noise(len(x) / RATE), 70, dark, 2) * np.exp(-t / (seconds / 4)) * (1 - np.exp(-t / 0.02))
    wet = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(tail), len(x))
    return x + wet * (amount * np.sqrt(np.mean(x ** 2)) / (np.sqrt(np.mean(wet ** 2)) + 1e-12))


def wander(seconds, turns):
    """A slow drift between about -1 and 1 that ends where it began."""
    t = clock(seconds)
    return sum(np.sin(TAU * (k * t / seconds + rng.random())) / k ** 0.5 for k in turns) / len(turns) ** 0.5


def rub(t, rate, peaks, rough=0.25):
    """Wood or iron that sticks and slips so many times a second, and what it makes ring."""
    phase = np.cumsum(rate * (1 + rough * band(noise(len(t) / RATE), 1, 14, 1) * 6)) / RATE
    slips = np.diff(np.floor(phase), prepend=0) > 0
    return resonate(slips * rng.uniform(0.5, 1.0, len(t)), peaks)


def save(name, x, peak=0.7, loop=False):
    """x is one channel, or two for left and right."""
    x = np.atleast_2d(x)
    x = x - x.mean(axis=1, keepdims=True)
    if not loop:
        edge = np.linspace(0, 1, int(0.006 * RATE))
        x[:, :len(edge)] *= edge
        fade = np.linspace(1, 0, int(0.05 * RATE)) ** 2
        x[:, -len(fade):] *= fade
    x = x * peak / np.abs(x).max()
    # Loops in the best quality: anything less makes them click where they start over.
    data = (x.T * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", str(len(x)), "-i", "-",
                    "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                    "-c:a", "libvorbis", "-q:a", "10" if loop else "5", os.path.join(OUT, name + ".ogg")], input=data, check=True)


# --- Loops --------------------------------------------------------------------

def sea():
    """Breathes in, breathes out, waits. Four breaths, none quite like the others."""
    seconds, breaths = 32.0, 4
    t = clock(seconds)
    sides = []
    middle = noise(seconds)
    for side in range(2):
        x = 0.7 * middle + 0.7 * noise(seconds)
        bed = unit(band(x, 50, 190, 2))
        breath_in = unit(band(x, 260, 620, 3))
        breath_out = unit(band(x, 130, 380, 3))
        out = 0.55 * bed
        for i in range(breaths):
            at = (t - i * seconds / breaths - 0.05 * side) % seconds
            size = (1.0, 0.8, 1.1, 0.7)[i]
            out += size * (0.34 * swell(at, 0.2, 2.6, 3.5) * breath_in + 0.95 * swell(at, 2.9, 4.1, 7.8) * breath_out)
        sides.append(out)
    save("sea", np.array(sides), 0.7, loop=True)


def hum():
    """A chord that nobody plays, a little out of tune with itself, each note coming and going."""
    seconds = 40.0
    t = clock(seconds)
    sides = np.zeros((2, len(t)))
    for f, loud in ((110.0, 1.0), (164.2, 0.8), (221.3, 0.55), (246.1, 0.42), (329.0, 0.25), (415.7, 0.12)):
        for side in range(2):
            pitch = round((f + (0.35 if side else -0.35)) * seconds) / seconds     # whole turns, to fit the loop
            wow = 1.6 * wander(seconds, (3, 7, 11))
            tone = np.sin(TAU * pitch * t + wow) + 0.25 * np.sin(2 * TAU * pitch * t + 2 * wow)
            sides[side] += loud * tone * (0.55 + 0.45 * np.tanh(1.4 * wander(seconds, (1, 2, 3))))
    air = [0.35 * unit(band(noise(seconds), 90, 260, 2)) for _ in range(2)]
    save("hum", np.array([band(s, 60, 420, 2) + a for s, a in zip(sides, air)]), 0.6, loop=True)


def shaft():
    """Air in a deep pipe, and a tone that sinks for ever: as it goes under, the same one comes in above."""
    seconds = 28.0
    t = clock(seconds)
    sinking = np.zeros(len(t))
    phase = 0.0
    for octave in range(5, -1, -1):
        start = 27.5 * 2 ** octave
        turns = start * seconds / np.log(2) * (1 - 2 ** (-t / seconds))
        height = octave - t / seconds
        sinking += np.exp(-((height - 2.4) / 1.05) ** 2) * np.sin(TAU * (turns + phase))
        phase = (phase + start * seconds / np.log(2) / 2) % 1.0                     # the next one takes over from here
    air = unit(resonate(noise(seconds), [(74, 5, 1), (148, 8, 0.7), (223, 10, 0.5), (371, 16, 0.25)]))
    air *= 0.7 + 0.3 * wander(seconds, (2, 3, 5))
    save("shaft", band(0.75 * unit(sinking) + 0.8 * air, 45, 480, 2), 0.7, loop=True)


def murmur():
    """People talking inside the closed chest. No word of it can be made out, because it runs backwards."""
    seconds = 18.0
    t = clock(seconds)
    out = np.zeros(len(t))
    for voice, low in enumerate((92, 118, 141)):
        pitch = low * (1 + 0.10 * wander(seconds, (5, 9, 14, 23)))
        pitch *= np.ceil(pitch.sum() / RATE) / (pitch.sum() / RATE)                 # whole turns, to fit the loop
        phase = np.cumsum(pitch) / RATE
        buzz = sum(np.sin(TAU * k * phase) / k for k in range(1, 9))
        spoken = np.zeros(len(t))
        at = rng.uniform(0, 1.5)
        while at < seconds - 0.4:
            long = rng.uniform(0.12, 0.34)
            vowel = resonate(buzz, [(rng.uniform(260, 620), 60, 1), (rng.uniform(800, 1100), 90, 0.35)])
            spoken += vowel * swell(t, at, at + 0.7 * long, at + long, 1.2) * rng.uniform(0.4, 1)
            at += long * rng.uniform(0.8, 1.2) + (rng.uniform(0.5, 1.6) if rng.random() < 0.22 else 0)
        out += unit(spoken) * (0.65 + 0.35 * wander(seconds, (1, 2, 3)))
    out = band(smear(out, 1.2, 0.5, 350), 80, 330, 2)
    save("murmur", out[::-1].copy(), 0.6, loop=True)


# --- Walking ------------------------------------------------------------------

def steps():
    for i in range(4):
        t = clock(0.95)
        k = rng.uniform(0.92, 1.08)
        plank = [(118 * k, 0.07, 1.0), (207 * k, 0.05, 0.8), (331 * k, 0.035, 0.45), (489 * k, 0.02, 0.2)]
        foot = struck(t, plank) + 0.5 * unit(band(noise(0.95), 60, 330)) * puff(t, 0, 0.004, 0.030)
        # Somebody under the deck takes the same step, a moment later.
        below = struck(t, [(f * 0.74, d * 2.2, a) for f, d, a in plank[:2]], at=rng.uniform(0.27, 0.33), sag=0.5)
        save(f"step_wood{i}", band(foot, 50, 560, 2) + 0.24 * band(below, 50, 230, 2), 0.7)
    for i in range(4):
        t = clock(0.42)
        grains = 1 + 0.8 * unit(band(noise(0.42), 20, 70, 1))
        sand = unit(band(noise(0.42), 150, 480, 3)) * np.clip(grains, 0.1, 3) * swell(t, 0, 0.07, 0.30, 1.5)
        thud = struck(t, [(94, 0.05, 1.0), (151, 0.03, 0.6)], at=0.02)
        save(f"step_sand{i}", 0.35 * sand + 0.8 * thud, 0.6)
    for i in range(4):
        t = clock(0.9)
        slosh = unit(band(noise(0.9), 120, 460, 2)) * (swell(t, 0, 0.09, 0.4) + 0.5 * swell(t, 0.25, 0.42, 0.85))
        save(f"step_water{i}", 0.4 * slosh + 0.35 * bubbles(t, 7, 0.05, 0.6), 0.6)


def bubbles(t, count, first, last, low=130, high=360):
    out = np.zeros(len(t))
    for _ in range(count):
        s = np.maximum(t - rng.uniform(first, last), 0)
        f, d = rng.uniform(low, high), rng.uniform(0.03, 0.08)
        out += rng.uniform(0.3, 1) * np.sin(TAU * f * (s + 1.6 * s ** 2)) * np.exp(-s / d) * (1 - np.exp(-s / 0.006))
    return out


def falls():
    t = clock(1.1)
    x = struck(t, [(71, 0.14, 1.0), (133, 0.10, 0.9), (214, 0.06, 0.5)], sag=0.6)
    save("land", band(x + 0.4 * unit(band(noise(1.1), 60, 260)) * puff(t, 0, 0.006, 0.05), 35, 380, 2), 0.75)

    # Under water, and then not: the plunge, and the ears coming clear.
    t = clock(3.2)
    plunge = struck(t, [(63, 0.32, 1.0), (109, 0.25, 0.8)], sag=0.25)
    rush = unit(band(noise(3.2), 60, 300, 2)) * (puff(t, 0, 0.02, 0.5) + 0.25 * swell(t, 1.0, 2.1, 2.4, 3))
    save("overboard", plunge + 0.55 * rush + 0.35 * bubbles(t, 38, 0.1, 1.9, 90, 300), 0.8)

    # Off the ladder into the sky: air going past faster and faster, on a note that sinks, and then nothing.
    t = clock(3.5)
    rise = np.clip(t / 3.25, 0, 1) ** 2.2 * (t < 3.25)
    note = np.cumsum(190 * 2 ** (-1.3 * t / 3.5)) / RATE
    x = unit(band(noise(3.5), 90, 420, 2)) * 0.8 + 0.7 * np.sin(TAU * note) + 0.4 * np.sin(TAU * 1.507 * note)
    save("fall", band(x * rise, 50, 450, 2), 0.7)


# --- The raft and the oars ----------------------------------------------------

def timbers():
    for i in range(5):
        seconds = rng.uniform(1.5, 2.3)
        t = clock(seconds + 0.7)
        slow, fast = rng.uniform(15, 21), rng.uniform(30, 44)
        rate = slow + (fast - slow) * swell(t, 0, rng.uniform(0.4, 0.7) * seconds, seconds, 1)
        k = rng.uniform(0.85, 1.12)
        groan = rub(t, rate, [(143 * k, 7, 1), (236 * k, 9, 0.8), (391 * k, 13, 0.4), (577 * k, 20, 0.15)])
        groan = unit(groan) * swell(t, 0, 0.45 * seconds, seconds, 1.4)
        save(f"creak{i}", band(smear(groan, 1.0, 0.45, 350), 70, 620, 2), 0.6)
    for i in range(3):
        t = clock(1.2)
        slap = unit(band(noise(1.2), 90, 380, 2)) * (puff(t, 0.02, 0.02, 0.11) + 0.35 * swell(t, 0.25, 0.5, 1.1))
        hollow = struck(t, [(83, 0.10, 0.8), (139, 0.06, 0.4)], at=0.02)
        save(f"lap{i}", 0.4 * slap + 0.6 * hollow + 0.35 * bubbles(t, 9, 0.05, 0.8), 0.6)

    t = clock(2.4)
    boom = struck(t, [(73, 0.38, 1.0), (124, 0.28, 1.0), (197, 0.16, 0.6), (302, 0.08, 0.25)], sag=0.12)
    save("bump", band(smear(boom, 1.8, 0.35, 260), 35, 380, 2), 0.8)

    t = clock(2.6)
    drag = unit(band(noise(2.6), 70, 420, 2)) * np.clip(1 + 0.6 * unit(band(noise(2.6), 6, 22, 1)), 0.1, 3)
    save("beach", drag * swell(t, 0, 0.35, 2.4, 1.5) + 1.2 * struck(t, [(68, 0.28, 1), (117, 0.2, 0.8)], at=0.05), 0.7)


def oars():
    for i in range(3):
        t = clock(1.7)
        drop = struck(t, [(76, 0.09, 1.0), (118, 0.06, 0.6)], sag=1.0)
        pull = unit(band(noise(1.7), 80, 330, 2)) * (0.8 * puff(t, 0, 0.012, 0.08) + 0.55 * swell(t, 0.1, 0.65, 1.55))
        save(f"oar_dip{i}", 0.7 * drop + 0.5 * pull + 0.3 * bubbles(t, 12, 0.1, 1.2, 100, 280), 0.65)
    for i in range(2):
        t = clock(0.6)
        k = (1.0, 0.89)[i]
        knock = struck(t, [(132 * k, 0.06, 1), (219 * k, 0.045, 0.6), (368 * k, 0.03, 0.25)])
        save(f"oar_knock{i}", band(knock + 0.3 * struck(t, [(148 * k, 0.05, 1)], at=0.11), 60, 480, 2), 0.6)

    t = clock(1.9)
    pair = [(121, 0.13, 1.0), (203, 0.09, 0.6), (334, 0.06, 0.3)]
    x = struck(t, pair) + 0.7 * struck(t, [(f * 1.13, d, a) for f, d, a in pair], at=0.19)
    x += 0.35 * struck(t, [(f * 0.8, d, a) for f, d, a in pair], at=0.52, sag=0.3)
    save("oars", band(smear(x, 1.2, 0.3, 320), 60, 520, 2), 0.65)


# --- Far away -----------------------------------------------------------------

def far():
    """Something out there that is not there."""
    # A sunken bell. It is heard dying away first, backwards, and then being struck.
    t = clock(5.0)
    bell = [(98, 1.6, 1.0), (117.5, 1.3, 0.7), (196.7, 1.0, 0.5), (263, 0.8, 0.3), (392, 0.5, 0.12)]
    toll = struck(t, bell, sag=0.004)
    x = np.concatenate([0.8 * toll[::-1], toll])
    save("far0", band(smear(x, 4, 0.5, 300), 60, 330, 2), 0.6)

    # A ship's horn whose pitch gives way.
    t = clock(9.0)
    phase = np.cumsum(123 * 2 ** (-0.32 * np.clip((t - 1.5) / 6, 0, 1) ** 2)) / RATE
    horn = sum(np.sin(TAU * k * phase * d) / k for k in (1, 2, 3) for d in (0.997, 1.004)) * swell(t, 0.2, 2.4, 6.6)
    save("far1", band(smear(horn, 4, 0.6, 300), 60, 300, 2), 0.6)

    # A crowd letting out one breath.
    t = clock(9.0)
    crowd = np.zeros(len(t))
    for _ in range(14):
        start = rng.choice((131, 156, 196, 233)) * rng.uniform(0.985, 1.015)
        phase = np.cumsum(start * 2 ** (-0.22 * t / 9 + 0.006 * np.sin(TAU * rng.uniform(3, 5) * t))) / RATE
        begin = rng.uniform(0, 1.2)
        crowd += sum(np.sin(TAU * k * phase + rng.random() * 6) / k for k in (1, 2, 3)) * swell(t, begin, begin + 2.4, begin + 6)
    crowd = resonate(crowd, [(330, 60, 1), (560, 90, 0.4)])
    save("far2", band(smear(unit(crowd), 4, 0.6, 350), 90, 400, 2), 0.6)


# --- The map ------------------------------------------------------------------

def map_sounds():
    t = clock(1.8)
    crumple = np.zeros(len(t))
    for _ in range(46):
        at = rng.beta(1.6, 2.2) * 1.5
        crumple += rng.uniform(0.2, 1) * puff(t, at, 0.003, rng.uniform(0.006, 0.03))
    save("paper", unit(band(noise(1.8), 200, 620, 3)) * crumple * swell(t, 0, 0.4, 1.75, 0.7), 0.5)

    # The island: a chord that is drawn in from nowhere, stands there, and goes slightly flat.
    t = clock(10.0)
    x = np.zeros(len(t))
    for f, a in ((82.4, 0.9), (123.1, 1.0), (185.6, 0.7), (207.0, 0.5), (311.8, 0.25)):
        for d in (0.996, 1.0, 1.005):
            phase = np.cumsum(f * d * 2 ** (-0.09 * np.clip((t - 2.6) / 6, 0, 1))) / RATE
            x += a * np.sin(TAU * (phase + rng.random()))
    drawn_in = np.clip(t / 2.5, 0, 1) ** 2.6 * np.exp(-np.maximum(t - 2.5, 0) / 1.9)
    x = unit(x) * drawn_in + 0.25 * unit(band(noise(10.0), 100, 350, 2)) * np.clip(t / 2.5, 0, 1) ** 4 * (t < 2.5)
    save("reveal", band(smear(x, 5, 0.45, 320), 60, 420, 2), 0.7)


# --- The chest and the shaft --------------------------------------------------

def chest():
    t = clock(2.2)
    rate = 11 + 26 * swell(t, 0, 1.1, 2.0, 1)
    hinge = rub(t, rate, [(187, 5, 1), (301, 6, 0.8), (467, 9, 0.5), (689, 14, 0.2)], 0.35)
    save("hinge", band(smear(unit(hinge) * swell(t, 0, 0.9, 2.0, 1.2), 1.2, 0.4, 350), 80, 680, 2), 0.6)

    # The lid lands, and the thud carries on downwards where there should be a bottom.
    t = clock(4.2)
    thud = struck(t, [(82, 0.16, 1.0), (151, 0.11, 1.0), (239, 0.07, 0.6)])
    under = struck(t, [(103, 0.75, 1.0), (155, 0.6, 0.7)], at=0.24, sag=0.17)
    save("lid", band(smear(thud + 0.55 * under, 3, 0.45, 260), 45, 420, 2), 0.8)

    # The shaft breathes out into one's face.
    t = clock(5.0)
    air = resonate(noise(5.0), [(74, 9, 1), (148, 14, 0.8), (223, 20, 0.6), (371, 40, 0.35)])
    save("exhale", band(unit(air) * swell(t, 0.05, 1.5, 4.8, 1.6), 50, 460, 2), 0.6)

    for i in range(4):
        t = clock(1.5)
        k = (1.0, 0.94, 1.06, 0.89)[i]
        rung = struck(t, [(147 * k, 0.09, 1.0), (233 * k, 0.07, 0.5), (389 * k, 0.04, 0.2)])
        pipe = struck(t, [(74, 0.32, 0.4), (148, 0.24, 0.3), (223, 0.16, 0.15)], at=0.012)
        save(f"rung{i}", band(smear(rung + pipe, 1.2, 0.3, 300), 50, 460, 2), 0.6)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for number, make in enumerate((sea, hum, shaft, murmur, steps, falls, timbers, oars, far, map_sounds, chest)):
        if len(sys.argv) > 1 and make.__name__ not in sys.argv:
            continue
        rng = np.random.default_rng(100 + number)       # each on its own, so that changing one leaves the rest alone
        make()
        print(make.__name__)
