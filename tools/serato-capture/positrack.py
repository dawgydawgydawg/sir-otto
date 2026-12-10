#!/usr/bin/env python3
"""Position-coded test track for measuring how DJ software moves a deck.

Every sample of the track says where in the track it is, so a recording of the
software's audio output shows the deck's exact position at every moment
(scratches, backspins, cue jumps, motor starts and stops), whatever the speed
or direction.

  L = A * env(n) * sin(phi(n))     phi(n) = 2*pi*1000*n/44100   (1 kHz carrier)
  R = A * env(n) * cos(phi(n))     env(n) = 0.25 + 0.5*frac(n / (8*44100))

* fine position:   atan2(L, R) gives n modulo 44.1 samples; unwrapped it follows
                   any motion slower than 22x normal speed, forwards or backwards.
* coarse position: the envelope ramps over 8 s, so |(L, R)| / gain places n
                   within the 8-s cycle; the 1 kHz phase then refines it.
* gain:            measured from the envelope while the deck plays (the level must
                   not be touched during a test: no gain, EQ or fader moves).

Usage:
  positrack.py make OUT.wav [seconds]       write the track (24-bit stereo 44.1 kHz)
  positrack.py selftest                      simulate scratches + a cue jump, decode
"""
import math, struct, sys, wave

FS = 44100
F0 = 1000.0
CYCLE = 8 * FS          # envelope period (samples)
A = 0.5                 # peak level: 0.375 full scale at the top of the ramp (-8.5 dBFS)


def env(n):
    return 0.25 + 0.5 * ((n / CYCLE) % 1.0)


def sample(n):
    """Track content at (fractional) position n, as the source file holds it."""
    e = A * env(n)
    p = 2 * math.pi * F0 * n / FS
    return e * math.sin(p), e * math.cos(p)


def make(path, seconds=240):
    total = int(seconds * FS)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(FS)
        chunk = bytearray()
        for n in range(total):
            l, r = sample(n)
            for v in (l, r):
                i = max(-8388608, min(8388607, int(round(v * 8388607))))
                chunk += struct.pack("<i", i)[:3]
            if len(chunk) >= 1 << 20:
                w.writeframes(bytes(chunk)); chunk = bytearray()
        w.writeframes(bytes(chunk))


PERIOD = FS / F0        # 44.1 samples per carrier turn


def decode(frames, gain):
    """frames: list of (L, R) as recorded; gain: recorded level / file level.
    Returns the track position (samples) for each recorded sample. Positions
    after a jump are exact within the 8-s envelope cycle (n mod CYCLE is right;
    which cycle is a guess: the one nearest the previous position)."""
    out = []
    prev = None
    z1 = z2 = None
    for l, r in frames:
        z = complex(r, l)
        ph = math.atan2(l, r) / (2 * math.pi) * PERIOD          # n mod 44.1
        amp = abs(z) / (A * gain)
        coarse_in_cycle = (amp - 0.25) / 0.5 * CYCLE             # n mod CYCLE
        jump = prev is None
        if not jump:
            fine = prev + ((ph - prev) + PERIOD / 2) % PERIOD - PERIOD / 2
            c = coarse_in_cycle + round((prev - coarse_in_cycle) / CYCLE) * CYCLE
            # a seek shows as a break in the smooth rotation of (R, L) or as the
            # envelope disagreeing with the tracked position by more than 0.1 s
            if z1 is not None and z2 is not None and abs(z2) > 0:
                pred = z1 * (z1 / z2)
                if abs(z - pred) > 0.2 * abs(z1):
                    jump = True
            if abs(c - fine) > 0.1 * FS:
                jump = True
        if jump:
            base = coarse_in_cycle if prev is None else \
                coarse_in_cycle + round((prev - coarse_in_cycle) / CYCLE) * CYCLE
            pos = base + ((ph - base) + PERIOD / 2) % PERIOD - PERIOD / 2
        else:
            pos = fine
        out.append(pos); prev = pos; z2, z1 = z1, z
    return out


def selftest():
    # a deck path: play, slow scratch, fast reverse, hold, jump to a cue, play
    path, n, t = [], 100000.0, 0
    def run(speed_fn, seconds):
        nonlocal n, t
        for i in range(int(seconds * FS)):
            n += speed_fn(i / FS); path.append(n); t += 1
    run(lambda s: 1.0, 0.5)
    run(lambda s: 3 * math.sin(2 * math.pi * 2 * s), 1.0)      # scratch +-3x
    run(lambda s: -8.0, 0.2)                                    # fast backspin
    run(lambda s: 0.0, 0.3)                                     # hand holds the platter
    n = 250000.0                                                # cue jump (unknown to the decoder)
    run(lambda s: 1.0, 0.3)
    n -= 0.15 * FS                                              # short jump back (rapid cue tap)
    run(lambda s: 1.0, 0.3)
    gain = 0.8
    rec = [tuple(gain * v for v in sample(p)) for p in path]
    # 24-bit quantisation, as on the wire
    rec = [(round(l * 8388607) / 8388607, round(r * 8388607) / 8388607) for l, r in rec]
    dec = decode(rec, gain)
    # positions are exact modulo the 8-s envelope cycle
    err = max(abs((a - b + CYCLE / 2) % CYCLE - CYCLE / 2) for a, b in zip(dec, path))
    print(f"{len(path)} samples, max position error {err:.4f} samples")
    assert err < 0.05, "decode failed"
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "make":
        make(sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 240)
    elif len(sys.argv) == 2 and sys.argv[1] == "selftest":
        selftest()
    else:
        print(__doc__); sys.exit(1)
