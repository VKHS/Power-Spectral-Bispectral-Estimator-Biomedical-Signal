"""The film on the bispectrum: every half second gives one arrow per pair of frequencies, and averaging leaves only what keeps step."""
from __future__ import annotations

import numpy as np
from _films import signal_of_waves, spectra_12bit

from btpsd import estimator as P
from _motion import MM, Film, cells, chapters, line, square, strip

F1, F2 = 6, 10  # Hz; the third wave is their sum
F3 = F1 + F2
RATE = 512  # samples per second: one bin of the 512-point FFT is 1 Hz
W, H = 1200, 860
FOOT = H - 46
SIZE = 24  # bins on a side of the maps
COUNT = 64  # arrows
START = 1.0  # the first segment is complete
HOP = 0.5
END = 36.0
SHOWN = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 22, 26, 32, 40, 50, 64)  # numbers of arrows at which the maps are drawn


def three_waves(locked: bool):
    """40 s of the waves F1, F2 and F3 at 512 samples per second: ``(samples, phases)``."""
    return signal_of_waves((F1, F2, F3), (1.0, 0.8, 0.6), locked, seconds=40, rate=RATE, seed=11)


def arrows(x):
    """Triple products of the first COUNT half overlapping segments, 12-bit spectra: ``(products at F1, F2; reach[count][f1, f2])``.

    The reach of a point is the length of the sum of its products over the sum of their lengths: 1 when all point the same way."""
    f = spectra_12bit(x)[:COUNT]
    k1, k2 = np.meshgrid(np.arange(SIZE), np.arange(SIZE), indexing="ij")
    z = f[:, k1] * f[:, k2] * np.conj(f[:, k1 + k2])
    way = np.cumsum(np.abs(z), axis=0)
    reach = np.abs(np.cumsum(z, axis=0)) / np.where(way > 0, way, 1)
    reach[:, :2] = reach[:, :, :2] = 0  # the mean of the record
    return z[:, F1, F2], reach


def say(film: Film, text: str, t0: float, t1: float, size: float = 27) -> str:
    assert film.letter.width(text, size) < W - 128, (text, film.letter.width(text, size))
    return film.during(film.letter(text, 64, FOOT, size), t0, t1, 0.4)


def chain(film: Film, z, cx: float, cy: float, r: float, reach) -> str:
    """The arrows laid one behind the other.  The way along all of them always has the length ``r``, so the end lies on the circle
    when they form a straight line."""
    letter = film.letter
    out = [f'<circle class="glass" r="{r:g}"/><path class="rule" d="M{-r:g} 0H{r:g}M0 {-r:g}V{r:g}"/>']
    for n in range(1, len(z) + 1):
        t0 = START + (n - 1) * HOP
        t1 = t0 + HOP if n < len(z) else END
        way = np.abs(z[:n]).sum()
        p = np.concatenate([[0], np.cumsum(z[:n])]) / way * r
        q = np.stack([p.real, -p.imag], axis=1)
        d = [f"M{q[0, 0]:.1f} {q[0, 1]:.1f}" + "".join(f"L{a:.1f} {b:.1f}" for a, b in q[1:])]
        for a, b in zip(q, q[1:]):  # arrow heads, as long as there is room for them
            v = b - a
            size = np.hypot(*v)
            if size > 9:
                v = v / size
                s = min(9.0, 0.4 * size)
                side = np.array([-v[1], v[0]]) * 0.55 * s
                p0, p1 = b - v * s + side, b - v * s - side
                d.append(f"M{p0[0]:.1f} {p0[1]:.1f}L{b[0]:.1f} {b[1]:.1f}L{p1[0]:.1f} {p1[1]:.1f}")
        art = f'<path class="wire" d="{"".join(d)}"/>'
        if n > 1:  # the new arrow is put on, then the picture shrinks until the whole way fits again
            grow = min(way / np.abs(z[:n - 1]).sum(), 1.3)
            art = film.g(art, stretch=[(t0, (grow, grow)), (t0 + 0.3, (1, 1))])
        end = f'<circle class="mark" cx="{q[-1, 0]:.1f}" cy="{q[-1, 1]:.1f}" r="6.5"/>'
        art += end if n == 1 else film.g(end, stretch=[(t0, (grow, grow)), (t0 + 0.3, (1, 1))])
        words = letter(f"{n} arrow" + "s" * (n > 1), -r, r + 38, 20, "quiet") + letter(f"reach {reach[n - 1]:.2f}", r, r + 38, 20, "mark", 1)
        out.append(film.g(art + words, show=[(0, 0), (t0, 1)] + ([(t1, 0)] if t1 < END else [])))
    return f'<g transform="translate({cx:g} {cy:g})">{"".join(out)}</g>'


def maps(film: Film, reach, x: float, y: float, side: float) -> str:
    """The map of all pairs of frequencies, drawn again when arrows have come; the colour is the square of the reach.  Both orders of
    two frequencies give the same value, so one half of the map is stored and shown twice."""
    out = []
    upper = np.arange(SIZE)[:, None] <= np.arange(SIZE)[None, :]
    for i, n in enumerate(SHOWN):
        v = reach[n - 1] ** 2
        v = np.where(v > 0.12, v, 0)
        t0 = START + (n - 1) * HOP
        keys = [(0, 0), (t0, 0), (t0 + 0.2, 1)]
        if i < len(SHOWN) - 1:  # the next map comes over this one before this one goes
            t1 = START + (SHOWN[i + 1] - 1) * HOP
            keys += [(t1 + 0.2, 1), (t1 + 0.45, 0)]
        assert np.allclose(v, v.T)
        name = f"half{len(film.defs)}"
        film.defs.append(f'<g id="{name}">{cells(np.where(upper, v, 0), 0, 0, side)}</g>')
        out.append(film.g(f'<use href="#{name}"/><use href="#{name}" transform="matrix(0 -1 -1 0 {side:g} {side:g})"/>', fade=keys))
    return f'<g transform="translate({x:g} {y:g})">{"".join(out)}</g>'


def spectrum(film: Film, x, left: float, right: float, top: float, foot: float) -> str:
    """Power spectrum of the record over 0 ... 24 Hz."""
    letter = film.letter
    f = np.arange(2, 2 * SIZE + 1)
    s = P.psd_exact_welch(x[:len(x) // 512 * 512])[f]
    db = np.clip(10 * np.log10(s / s.max()), -40, 0)
    px = left + f / 2 / SIZE * (right - left)
    out = line(np.stack([px, top - db / 40 * (foot - top)], axis=1), "wire") + f'<path class="axis" d="M{left:g} {foot:g}H{right:g}"/>'
    for i, v in enumerate((F1, F2, F3)):
        a = left + v / SIZE * (right - left)
        out += f'<path class="axis" d="M{a:.1f} {foot:g}v7"/>' + letter(f"{v} Hz", a, foot + 27, 19, ("t1", "t2", "t4")[i], 0.5)
    return out + letter("power", left, top + 14, 19, "quiet") + letter("spectrum", left, top + 36, 19, "quiet")


def row(film: Film, top: float, title: str, locked: bool, last: bool) -> str:
    letter = film.letter
    x, _ = three_waves(locked)
    z, reach = arrows(x)
    left, wide, high = 64, 436, 150
    begin = 2.5  # seconds of empty paper in front of the record, so that its first sample is written at the first moment
    paper = strip(film, np.concatenate([np.zeros(int(begin * RATE)), x]), RATE, begin, 0, END, "", 30, 3.6, 0.5, clock=0, soft=0.01, height=high, pen_rate=30, every=3, width=wide, needle=44)
    second = 30 * MM  # one second of paper under the bell of the window
    pen = wide - 44
    u = np.linspace(0, 1, 41)
    bell = np.stack([pen - second + u * second, high - 0.5 - np.sin(np.pi * u) ** 2 * (high - 12)], axis=1)
    beats = [(START + n * HOP, n) for n in range(COUNT)]
    flash = [(0, 0)]
    for t, _ in beats:
        flash += [(t - 0.02, 0.25 if t > START else 0), (t, 1), (t + 0.42, 0.25)]
    bell = film.g(f'<path class="part" d="M{pen - second} {high}' + "".join(f"L{a:.1f} {b:.1f}" for a, b in bell) + 'z"/>', fade=flash)
    out = letter(title, left, top + 26, 30) + f'<g transform="translate({left} {top + 46})">{paper}{bell}</g>'
    out += spectrum(film, x, left, left + wide, top + 222, top + 312)
    out += letter(f"arrows at {F1} and {F2} Hz", 652, top + 26, 21, "mark", 0.5) + chain(film, z, 652, top + 174, 118, reach[:, F1, F2])
    mx, my, side = 846, top + 38, 288
    out += letter("reach of all pairs", mx + side / 2, top + 26, 21, "ink", 0.5)
    out += maps(film, reach, mx, my, side) + square(film, mx, my, side, SIZE, "Hz", ("f1", "f2") if last else ("", "f2"), count=4, shift=0.5, corner=True)
    cell = side / SIZE
    for a, b in ((F1, F2), (F2, F1)):
        out += f'<circle class="ring" cx="{mx + (a + 0.5) * cell:.1f}" cy="{my + side - (b + 0.5) * cell:.1f}" r="{2.65 * cell:.1f}"/>'
    return out


def film() -> tuple[Film, str]:
    f = Film(W, H, END, poster=30.0)
    marks = [0.0, 7.0, 15.0, 24.0, 31.0]
    body = row(f, 28, "In step", True, False) + row(f, 404, "Out of step", False, True)
    text = [f"Two records with waves of {F1}, {F2} and {F3} Hz. In the upper one they keep step.",
            f"Every half second adds one arrow. Its angle is the phase at {F1} + {F2} − {F3} Hz.",
            "In step, the arrows make a straight line. Out of step, they curl up.",
            "Each point of the map has its own arrows. Averaging clears the fog.",
            "The power spectra are the same. Only the bispectrum tells the two apart."]
    body += "".join(say(f, words, a, b) for words, a, b in zip(text, marks, [*marks[1:], END]))
    return f, body + chapters(f, marks, H - 22)


LABEL = ("Two records with waves of 6, 10 and 16 hertz, above in step, below out of step. Every half second adds one arrow and clears the map of the bispectrum a "
         "little more. In step the arrows make a straight line and one bright spot stays; out of step they curl up and nothing stays.")
