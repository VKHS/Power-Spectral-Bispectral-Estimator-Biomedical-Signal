"""The film on the trispectrum: a heartbeat as a lattice in space, and with four waves how such a picture comes about."""
from __future__ import annotations

import numpy as np
from _films import signal_of_waves, tricoherence_map, trispectrum_map
from _motion import Film, Space, cells, chapters, dial, line, square, strip

from btpsd import estimator as P
from btpsd import recordings as R

F1, F2, F3 = 12, 7, 3  # Hz; the fourth wave is their sum
F4 = F1 + F2 + F3
RATE = 512  # samples per second: one bin of the 512-point FFT is 1 Hz


# ---------------------------------------------------------------------------------------------------------------
# what is shown
# ---------------------------------------------------------------------------------------------------------------
def heartbeat():
    """Record 100, 45 s from 2:07 on at 90 samples per second: the squared tricoherence at every multiple of the heart rate.

    ``(ECG in mV, its rate, start and end in s, heart rate in Hz, Hz per bin, floors (multiple, bin), maps)``"""
    ecg = R.read_wfdb(R.DATA / "100").codes[:, 0].astype(float) / 200
    beats = np.asarray(R.read_wfdb_beats(R.DATA / "100.atr"))
    beats = (beats if beats.ndim == 1 else beats[:, 0]) / 360
    start, merge, size = 127.0, 4, 52
    end = start + 8 * 512 * merge / 360
    x = ecg[int(start * 360):int(end * 360)].reshape(-1, merge).mean(axis=1)
    inside = beats[(beats >= start) & (beats < end)]
    rate = (len(inside) - 1) / (inside[-1] - inside[0])
    step = 360 / merge / 512
    floors = [(m, int(round(m * rate / step))) for m in range(1, 8)]
    v = tricoherence_map(x, size, [k for _, k in floors])
    return ecg - np.median(ecg), 360.0, start, end, rate, step, floors, np.where(v > 0.1, v, 0)


def four_waves(locked: bool):
    """The record of four waves: ``(samples, phases)``; 100 s at 512 samples per second."""
    return signal_of_waves((F3, F2, F1, F4), (1.0, 0.8, 0.55, 0.4), locked, seconds=100, rate=RATE, seed=11)


# ---------------------------------------------------------------------------------------------------------------
# the film
# ---------------------------------------------------------------------------------------------------------------
W, H = 1200, 860
BOX = (768, 316, 368)  # left, top and side of the map at the right
FOOT = H - 46  # the sentence
A, B, C, D, E, END = 0.0, 12.0, 21.0, 30.0, 45.0, 50.0  # beginnings of the chapters


def head(film: Film, title: str, y: float = 226) -> str:
    return film.letter(title, 690, y, 28)


def say(film: Film, text: str, t0: float, t1: float, size: float = 27) -> str:
    assert film.letter.width(text, size) < W - 128, text
    return film.during(film.letter(text, 64, FOOT, size), t0, t1)


def sign(film: Film, text: str, x: float, y: float, size: float, color: str, align: float = 0.0) -> str:
    """A word on a piece of paper, so that no line runs through it."""
    w = film.letter.width(text, size)
    return f'<rect class="back" x="{x - align * w - 5:.1f}" y="{y - 0.86 * size:.1f}" width="{w + 10:.1f}" height="{1.14 * size:.1f}"/>' + film.letter(text, x, y, size, color, align)


def glass(side: float, cls: str = "glass") -> str:
    return f'<rect class="{cls}" x="{-side / 2:g}" y="{-side / 2:g}" width="{side:g}" height="{side:g}"/>'


def flat(film: Film, name: str, side: float) -> str:
    """A plate from the pile, seen from the front in the frame at the right."""
    x, y, s = BOX
    return f'<use href="#{name}" transform="translate({x + s / 2:g} {y + s / 2:g}) scale({s / side:.5f})"/>'


def chapter_heart(film: Film) -> str:
    letter = film.letter
    ecg, rate, _, end, beat, step, floors, maps = heartbeat()
    side, gap = 356, 58
    space = Space(film, 336, 654, [(A, 22, "linear"), (B, 66)], 0.42, 1.0)
    top = maps.shape[1] * step
    pile, front = [], []
    hold = (B - A - 1.6) / len(floors)
    for n, (m, _k) in enumerate(floors):
        film.defs.append(f'<g id="heart{n}">{cells(maps[n], -side / 2, -side / 2, side)}</g>')
        t0, t1 = A + 1.0 + n * hold, A + 1.0 + (n + 1) * hold
        lit = [(A, 0)] if t0 > A else []
        lit += [(t0, 0), (t0 + 0.25, 1), (t1 - 0.1, 1), (min(t1 + 0.25, B), 0)]
        ring = film.g(f'<rect class="ring" x="{-side / 2:g}" y="{-side / 2:g}" width="{side}" height="{side}"/>', fade=lit)
        pile.append(space.plate(f'{glass(side)}<use href="#heart{n}"/>{ring}', n * gap))
        pile.append(space.upright(letter(f"{m}×", -14, 6, 19, "quiet", 1), -side / 2, -side / 2, n * gap))
        words = letter("the heart rate itself" if m == 1 else f"{m} times the heart rate", BOX[0] + BOX[2], BOX[1] - 16, 20, align=1)
        words = letter(f"f3 = {m * beat:.1f} Hz", BOX[0], BOX[1] - 16, 20, "mark") + words
        shown = ([(0, 0)] if t0 > 0 else []) + [(t0 if n else A, 1), (t1 if n < len(floors) - 1 else B, 0)]
        front.append(film.g(flat(film, f"heart{n}", side) + words, show=shown))
    names = "".join(space.upright(letter(text, 0, 6, 20, "quiet", 0.5), u, v, 0) for text, u, v in (("f1", 0, -side / 2 - 34), ("f2", side / 2 + 40, 0)))
    body = "".join(pile) + names + square(film, *BOX, top, "Hz", count=4) + "".join(front) + head(film, "The trispectrum of a heartbeat")
    body += letter("Floor by floor, from the 45 seconds before the pen", 690, 262, 20, "quiet")
    paper = strip(film, ecg, rate, end, A, B, "Electrocardiogram: 25 mm/s, 10 mm/mV", speed=25, gain=10, zero=0.68)
    return paper + film.during(body, A, B) + say(film, "Every multiple of the heart rate keeps step with all the others: a lattice in space.", A, B)


SPAN = 17  # bins 0 to 16 Hz on a side of the plates with the four waves
SIDE = 340
STEP = 19  # pixels of height per hertz


def spot(f: float) -> float:
    """Middle of the bin ``f`` on a plate."""
    return -SIDE / 2 + (f + 0.5) * SIDE / SPAN


def running(film: Film, t0: float, t1: float, begin: float, x0: float, x1: float, y0: float, lane: float, phases) -> str:
    """The four waves apart, in step with the paper: what stands under the pen there arrives at ``x1`` here."""
    speed, letter = 180, film.letter
    n = len(film.defs)
    film.defs.append(f'<clipPath id="lanes{n}"><rect x="{x0:g}" y="{y0 - lane:g}" width="{x1 - x0:g}" height="{6 * lane:g}"/></clipPath>')
    out = []
    t = np.arange(begin - (x1 - x0) / speed - 0.05, begin + t1 - t0 + 0.05, 1 / 170)
    for i, (f, words) in enumerate(((F3, f"{F3} Hz"), (F2, f"{F2} Hz"), (F1, f"{F1} Hz"), (F4, f"{F4} Hz"))):
        p = np.interp(t, np.arange(phases.shape[1]) / RATE, phases[i])
        y = y0 + i * lane + (22 if i == 3 else 0)
        wave = line(np.stack([x1 + (t - begin) * speed, y - 0.33 * lane * np.cos(2 * np.pi * f * t + p)], axis=1), f"w{i + 1}")
        out.append(f'<g clip-path="url(#lanes{n})">' + film.g(wave, shift=[(t0, (0, 0), "linear"), (t1, (-speed * (t1 - t0), 0))]) + "</g>")
        out.append(letter(("" if i == 0 else "+ " if i < 3 else "= ") + words, x0 - 16, y + 7, 23, f"t{i + 1}", 1))
    y = y0 + 2.5 * lane + 11
    out.append(f'<path class="rule" d="M{x0 - 108:g} {y:g}H{x1:g}"/>')
    return "".join(out)


def chapter_waves(film: Film) -> str:
    """Four waves whose angles add up."""
    phases = four_waves(True)[1]
    letter = film.letter
    body = head(film, "Four waves in step") + letter("The angles of three, one after the other,", 690, 262, 20, "quiet") + letter("always end where the fourth one points", 690, 288, 20, "quiet")
    body += running(film, B, C, BEGIN, 176, 630, 300, 118, phases)
    times = np.arange(B, C + 0.01, 0.3)
    at = ((BEGIN + times - B) * RATE).astype(int)
    body += dial(film, 906, 506, 150, [phases[i, at] for i in range(3)], phases[3, at], times)
    for i, f in enumerate((F3, F2, F1, F4)):
        body += letter(f"{f} Hz", 744 + i * 108, 722, 21, f"t{i + 1}", 0.5)
    return film.during(body, B, C) + say(film, f"{F3} + {F2} + {F1} = {F4} Hz, and the angles add up in the same way: the waves keep step.", B, C)


def chapter_place(film: Film, space: Space) -> str:
    """Three frequencies as a way through space."""
    letter = film.letter
    t1, t2, t3, t4 = C + 1.0, C + 2.6, C + 4.2, C + 5.4
    a, b, o = spot(F1), spot(F2), spot(0)
    behind, front = space.cube(SIDE, 16 * STEP, ["0", "4", "8", "12", "16"], [spot(f) for f in range(0, 17, 4)], [f * STEP for f in range(0, 17, 4)])

    def reveal(inner, t0, t1, across=True):
        return film.g(inner, stretch=[(t0, (0.001, 1) if across else (1, 0.001)), (t1, (1, 1))])

    way = (f'<g transform="translate({o:.1f} {-o:.1f})">' + reveal(f'<rect class="t3" y="-3.5" width="{a - o:.1f}" height="7"/>', t1, t2 - 0.2) + "</g>"
           + f'<g transform="translate({a:.1f} {-o:.1f})">' + reveal(f'<rect class="t2" x="-3" y="{o - b:.1f}" width="6" height="{b - o:.1f}"/>', t2, t3 - 0.2, False) + "</g>")
    body = behind + space.plate(way, 0)
    body += space.upright(reveal(f'<rect class="t1" x="-2.5" y="{-F3 * STEP * space.rise:.1f}" width="5" height="{F3 * STEP * space.rise:.1f}"/>', t3, t4 - 0.1, False), a, b, 0)
    dot = film.g('<circle class="t4" r="9"/>', stretch=[(t4 - 0.25, (0.001, 0.001)), (t4 + 0.05, (1.7, 1.7)), (t4 + 0.45, (1, 1))])
    body += front + space.upright(dot + film.g(sign(film, f"{F4} Hz", 18, -12, 23, "t4"), fade=[(t4, 0), (t4 + 0.4, 1)]), a, b, F3 * STEP)
    lines = ((t1, "t3", f"f1 = {F1} Hz", "along"), (t2, "t2", f"f2 = {F2} Hz", "across"), (t3, "t1", f"f3 = {F3} Hz", "up"), (t4, "t4", f"f1 + f2 + f3 = {F4} Hz", ""))
    for i, (t, color, words, way) in enumerate(lines):
        y = 330 + 78 * i + 26 * (i == 3)
        body += film.g(letter(words, 690, y, 42, color) + (letter(way, 930, y, 26, "quiet") if way else ""), fade=[(t, 0), (t + 0.5, 1)])
    body += head(film, "Three frequencies are a place")
    return film.during(body, C, D) + say(film, "Along, across and up: three frequencies lead to one place. The fourth is their sum.", C, D)


def chapter_plates(film: Film, space: Space) -> str:
    """The pile of plates, read one by one; the gap above the plate in question travels upwards.  Then the six places alone."""
    letter = film.letter
    maps, _ = trispectrum_map(four_waves(True)[0], SPAN, range(SPAN))
    maps = np.where(maps > 0.1, maps, 0)
    assert trispectrum_map(four_waves(False)[0], SPAN, range(SPAN))[1] == 0, "the waves out of step must leave the plates empty"
    lift, t = 58, D + 1.0
    marks = {F3, F2, F1}
    starts = []
    for f3 in range(SPAN):
        starts.append(t)
        t += 1.45 if f3 in marks else 0.45 if maps[f3].max() > 0 else 0.32
    starts.append(t)
    done = t + 0.2  # every plate has been read
    assert done < E - 3.4, done
    pile, front = [], []
    x, y, s = BOX
    for f3 in range(SPAN):
        t0, t1 = starts[f3], starts[f3 + 1]
        lit = maps[f3].max() > 0
        inner = glass(SIDE, "thin")
        if lit:
            film.defs.append(f'<g id="wave{f3}">{cells(maps[f3], -SIDE / 2, -SIDE / 2, SIDE)}</g>')
            inner += film.g(f'<use href="#wave{f3}"/>', fade=[(D, 0), (t0, 0), (t0 + 0.2, 1), (E, 1), (E + 0.7, 0)])
        ring = film.g(f'<rect class="ring" x="{-SIDE / 2:g}" y="{-SIDE / 2:g}" width="{SIDE}" height="{SIDE}"/>', fade=[(D, 0), (t0, 0), (t0 + 0.12, 1), (t1, 1), (min(t1 + 0.12, E), 0)])
        moves = [(D, (0, 0)), (D + 0.8, (0, -lift)), (max(t0 - 0.12, D + 0.8), (0, -lift)), (t0 + 0.2, (0, 0))] if f3 else [(D, (0, 0))]
        plate = space.plate(inner + ring, f3 * STEP)
        if f3 % 4 == 0:
            plate += space.upright(letter(f"{f3}", -14, 6, 18, align=1), -SIDE / 2, -SIDE / 2, f3 * STEP)
        pile.append(film.g(plate, shift=moves) if f3 else plate)
        words = letter(f"f3 = {f3} Hz", x, y - 16, 21, "mark")
        if f3 in marks:
            one, two = sorted(marks - {f3}, reverse=True)
            words += letter(f"{one} + {two} + {f3} = {F4}", x + s, y - 16, 21, align=1)
            for p, q in ((one, two), (two, one)):
                px, py = x + (p + 0.5) * s / SPAN, y + s - (q + 0.5) * s / SPAN
                words += film.g(f'<circle class="ring" cx="{px:.1f}" cy="{py:.1f}" r="{2.2 * s / SPAN:.1f}"/>', fade=[(t0 + 0.15, 0), (t0 + 0.4, 1)])
        front.append(film.g((flat(film, f"wave{f3}", SIDE) if lit else "") + words, show=[(0, 0), (t0, 1), (t1 if f3 < SPAN - 1 else done, 0)]))
    body = "".join(pile)
    body += space.upright(letter("f1", -8, 34, 20, "quiet", 1), 0, -SIDE / 2, 0) + space.upright(letter("f2", 26, 26, 20, "quiet"), SIDE / 2, 0, 0)
    # the six places, each on a post
    color = {F3: "t1", F2: "t2", F1: "t3"}
    orders = [(F1, F2, F3), (F2, F1, F3), (F1, F3, F2), (F3, F1, F2), (F2, F3, F1), (F3, F2, F1)]
    posts, rows = "", ""
    for n, (p, q, r) in enumerate(orders):
        t0 = done + 0.5 + 0.28 * n
        soft = [(t0, 0), (t0 + 0.3, 1), (E, 1), (E + 0.5, 0)]
        posts += film.g(space.post(spot(p), spot(q), 0, r * STEP, "ring") + space.upright(sign(film, f"{n + 1}", 0, -34, 24, "mark", 0.5), spot(p), spot(q), r * STEP)
                        + space.plate(f'<circle class="mark" cx="{spot(p):.1f}" cy="{-spot(q):.1f}" r="4"/>', 0), fade=soft)
        yy = y + 24 + 50 * n
        row = letter(f"{n + 1}", x + 6, yy, 22, "mark") + "".join(letter(f"{v}", x + 112 + 100 * i, yy, 30, color[v], 1) for i, v in enumerate((p, q, r)))
        rows += film.g(row, fade=[(t0, 0), (t0 + 0.3, 1)])
    rows += "".join(letter(f"f{i + 1}", x + 112 + 100 * i, y - 26, 21, "quiet", 1) for i in range(3)) + f'<path class="rule" d="M{x - 6} {y - 12}h340"/>'
    right = "".join(front) + square(film, *BOX, 17, "Hz", count=4, shift=0.5) + head(film, "Plate by plate") + letter("Colour: size of the trispectrum", 690, 262, 20, "quiet")
    rows += head(film, f"Six orders, one sum: {F4} Hz")
    text = film.during(body, D, END) + film.g(posts, show=[(0, 0), (done, 1)]) + film.during(right, D, done + 0.3, 0.3) + film.during(rows, done + 0.2, E, 0.3)
    text += say(film, "The same four waves light six places: the three can stand in any order.", D, E)
    return text + film.during(two_spectra(film), E, END) + say(film, "The same waves out of step: the same power spectrum, but nothing in space.", E, END)


def two_spectra(film: Film) -> str:
    """Power spectra of both records: they do not differ."""
    letter = film.letter
    L, T, R_, D_ = 760, 330, 1136, 640
    out = [head(film, "Out of step")]
    f = np.arange(2, 53)
    for y, words, cls in ((262, "in step", "words"), (292, "out of step", "exact")):
        x = four_waves(words == "in step")[0]
        s = P.psd_exact_welch(x[:len(x) // 512 * 512])[f]
        db = np.clip(10 * np.log10(s / s.max()), -40, 0)
        out.append(line(np.stack([L + f / 2 / 26 * (R_ - L), T - db / 40 * (D_ - T)], axis=1), cls))
        out.append(f'<path class="{cls}" d="M{L} {y - 6}h34"/>' + letter(words, L + 46, y, 20))
    for d in (0, -20, -40):
        y = T - d / 40 * (D_ - T)
        out.append(f'<path class="rule" d="M{L} {y:g}H{R_}"/>' + letter("0 dB" if d == 0 else f"−{-d}", L - 10, y + 6, 18, align=1))
    out.append(f'<path class="axis" d="M{L} {D_}H{R_}"/>')
    for i, v in enumerate((F3, F2, F1, F4)):
        px = L + v / 26 * (R_ - L)
        out.append(f'<path class="axis" d="M{px:.1f} {D_}v7"/>' + letter(f"{v}" + (" Hz" if i == 3 else ""), px, D_ + 29, 20, f"t{i + 1}", 0.5))
    out.append(letter("power spectrum", (L + R_) / 2, D_ + 62, 20, "quiet", 0.5))
    return "".join(out)


BEGIN = 40.0  # second of the record that stands under the pen when the four waves begin


def film() -> tuple[Film, str]:
    f = Film(W, H, END, poster=A + 5.6)
    space = Space(f, 340, 652, [(C, 24, "linear"), (E, 60), (END, 66)], 0.42, 1.0)
    x, y = four_waves(True)[0], four_waves(False)[0]
    body = strip(f, x, RATE, BEGIN, B, E, "Four waves in step, added up: 30 mm/s", 30, 5, 0.5, pen_rate=40, every=2)
    body += strip(f, y, RATE, BEGIN, E, END, "The same waves out of step: 30 mm/s", 30, 5, 0.5, pen_rate=40, every=2)
    body += chapter_heart(f) + chapter_waves(f) + chapter_place(f, space) + chapter_plates(f, space) + chapters(f, [A, B, C, D, E], H - 22)
    return f, body


LABEL = ("The trispectrum of an electrocardiogram as a pile of seven turning plates, a lattice in space. Then four waves of 3, 7, 12 and 22 hertz in step: "
         "three frequencies are a place in space, and plate by plate the same coupling lights six places. Out of step, all plates stay empty.")
