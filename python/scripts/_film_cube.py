"""The film on the whole cube: what the pairs of Gaussian noise do, the 48 images of one coupling, and the one part in 72 that is enough."""
from __future__ import annotations

import numpy as np
from _films import above_chance
from _film_trispectrum import F1, F2, F3, F4, RATE, four_waves, sign

from btpsd import trispectrum as T
from _motion import Film, Space, cells, chapters

W, H = 1200, 860
FOOT = H - 46
A, A2, B, C, END = 0.0, 6.0, 12.0, 20.0, 29.0  # beginnings of the chapters; at A2 the first pair is taken off
SIDE, TALL, HALF = 420, 372, 32  # pixels of a plate and of the height, hertz from the middle to a face
RIGHT = 792


# ---------------------------------------------------------------------------------------------------------------
# what is shown
# ---------------------------------------------------------------------------------------------------------------
PAIRS = ((0, 1), (0, 2), (1, 2))


def noise_cube():
    """Gaussian noise, 32-point FFT at 64 samples per second (2 Hz per bin): the fourth moment, and what is left of it after one, two
    and three pair terms, divided by the powers.  Returns ``(floors in Hz, planes[pair][f3][f1, f2])`` for -30 ... 30 Hz: 2 in the
    middle of a plane and 1 beside it, wherever the fourth moment is above one half."""
    n = 32
    f, _, _ = T.segment_dfts(np.random.default_rng(5).standard_normal(64 * 400), L=n, hop=n // 2, window="hann")
    power = np.mean(np.abs(f) ** 2, axis=0)
    k = np.arange(-15, 16)
    k1, k2 = (a.ravel() for a in np.meshgrid(k, k, indexing="ij"))
    floors = np.arange(-14, 15, 2)
    states = np.empty((4, len(floors), 31, 31))
    for i, k3 in enumerate(floors):
        t = T.cumulant_terms(f, np.stack([k1, k2, np.full(k1.size, k3)], axis=1))
        size = np.sqrt(power[k1 % n] * power[k2 % n] * power[k3 % n] * power[(k1 + k2 + k3) % n])
        left = t["m4"]
        states[0, i] = (np.abs(left) / size).reshape(31, 31)
        for j, (a, b) in enumerate((("m12", "m34"), ("m13", "m24"), ("m14", "m23"))):
            left = left - t[a] * t[b]
            states[j + 1, i] = (np.abs(left) / size).reshape(31, 31)
        assert np.allclose(left, t["cum"])
    # every plane stands where two of the frequencies cancel, but for one bin at most, and goes with its own pair term
    k1, k2, k3 = np.meshgrid(k, k, floors, indexing="ij")
    planes = []
    for a, b in PAIRS:
        away = np.abs((k1, k2, k3)[a] + (k1, k2, k3)[b]).transpose(2, 0, 1)
        planes.append(np.where(states[0] > 0.5, np.maximum(2 - away, 0), 0))
    for j in range(4):
        rest = np.sum(planes[j:], axis=0) > 0 if j < 3 else np.zeros_like(states[0], bool)
        assert not (states[j] > 0.5)[~rest].any(), j
    return 2 * floors, planes


def images():
    """The 48 images of the coupling F1 + F2 = F4 - F3: ``[(f1, f2, f3)]``, three of the numbers F1, F2, F3, -F4 in any order and with
    both signs."""
    four = (F1, F2, F3, -F4)
    out = [(s * four[i], s * four[j], s * four[k]) for s in (1, -1) for i in range(4) for j in range(4) for k in range(4) if len({i, j, k}) == 3]
    assert len(set(out)) == 48 and all((-a, -b, -c) in out for a, b, c in out)
    return sorted(out, key=lambda p: (p[2], p[1], p[0]))


def wave_cube():
    """Trispectrum of the four waves in step, 64-point FFT at 64 samples per second, on the plates that hold the images:
    ``(floors, maps[f3][f1, f2])`` for -31 ... 31 Hz, magnitude over the largest where the four keep step more firmly than chance
    (one of 10 000 cases).  The marks which every single steady wave leaves on
    the planes of the pairs (two frequencies that cancel, but for 4 Hz at most) are left out; no image is nearer to them than 10 Hz."""
    n = 64
    x = four_waves(True)[0].reshape(-1, RATE // n).mean(axis=1)
    f, _, _ = T.segment_dfts(x, L=n, hop=n // 2, window="hann")
    k = np.arange(-31, 32)
    k1, k2 = (a.ravel() for a in np.meshgrid(k, k, indexing="ij"))
    floors = sorted({p[2] for p in images()})
    maps = []
    for k3 in floors:
        t = np.abs(T.cumulant_terms(f, np.stack([k1, k2, np.full(k1.size, k3)], axis=1))["cum"])
        near = (np.abs(k1 + k2) <= 4) | (np.abs(k1 + k3) <= 4) | (np.abs(k2 + k3) <= 4)
        first, last = f[:, k1 % n] * f[:, k2 % n] * f[:, [k3 % n]], f[:, (k1 + k2 + k3) % n]
        firm = above_chance(first * np.conj(last), first, last, 1e4) > 0
        maps.append(np.where(firm & ~near, t, 0).reshape(63, 63))
    maps = np.array(maps) / np.max(maps)
    maps = np.where(maps > 0.1, maps, 0)
    # every image is a peak of full size, and nothing stands anywhere else
    found = [(int(k[i]), int(k[j]), floors[m]) for m, i, j in np.argwhere(maps > 0)]
    peaks = {p for p in found if maps[floors.index(p[2]), p[0] + 31, p[1] + 31] > 0.6}
    assert peaks == set(images()) and all(min(max(abs(a - b) for a, b in zip(p, q)) for q in images()) <= 1 for p in found)
    return floors, maps


# ---------------------------------------------------------------------------------------------------------------
# the film
# ---------------------------------------------------------------------------------------------------------------
def place(f: float) -> float:
    return f / HALF * SIDE / 2


def height(f: float) -> float:
    return (f + HALF) / (2 * HALF) * TALL


def say(film: Film, text: str, t0: float, t1: float, size: float = 27) -> str:
    assert film.letter.width(text, size) < W - 128, (text, film.letter.width(text, size))
    return film.during(film.letter(text, 64, FOOT, size), t0, t1)


def plate(side: float, cls: str = "thin") -> str:
    return f'<rect class="{cls}" x="{-side / 2:g}" y="{-side / 2:g}" width="{side:g}" height="{side:g}"/>'


def bars(on, side: float, cls: str) -> str:
    """The marked cells of a square map, drawn in one colour."""
    text = cells(np.where(on, 1.0, 0.0), -side / 2, -side / 2, side)
    return text.replace('class="c9"', f'class="{cls}"')


def chapter_pairs(film: Film, space: Space) -> str:
    """Three planes of pairs, taken off one after the other."""
    letter = film.letter
    floors, planes = noise_cube()
    side = SIDE * 62 / 64
    off = [A2 + 0.5, A2 + 1.8, A2 + 3.1]
    out = []
    for i, f3 in enumerate(floors):
        inner = plate(SIDE)
        for j, color in enumerate(("t1", "t2", "t3")):
            v = planes[j][i][:, ::-1]
            both = f'<g opacity=".3">{bars(v == 1, side, color)}</g><g opacity=".85">{bars(v == 2, side, color)}</g>'
            inner += film.g(both, fade=[(0, 1), (off[j], 1), (off[j] + 1.0, 0)])
        out.append(space.plate(inner, height(f3)))
    for v in (-32, -16, 0, 16, 32):
        out.append(space.upright(letter(f"{v}".replace("-", "−"), -14, 6, 19, "ink", 1), -SIDE / 2, -SIDE / 2, height(v)))
    rows = [(None, "fourth moment", "ink"), *((off[j], f"− pair f{a + 1}, f{b + 1}", f"t{j + 1}") for j, (a, b) in enumerate(PAIRS)), (off[2] + 1.0, "= trispectrum", "ink")]
    right = letter("Gaussian noise", RIGHT, 150, 30)
    for n, (t, words, color) in enumerate(rows):
        row = letter(words, RIGHT, 236 + 62 * n + 26 * (n == 4), 36, color)
        right += row if t is None else film.g(row, fade=[(0, 0), (t, 0), (t + 0.4, 1)])
    text = say(film, "In Gaussian noise, every wave pairs with its own mirror image: three bright planes.", A, A2)
    text += say(film, "Take the three pairs off. What remains is the trispectrum, and here nothing remains.", A2, B)
    return film.during("".join(out) + right, A, B) + text


def chapter_images(film: Film, space: Space) -> str:
    """The images of one coupling, plate by plate; then the part of the cube that holds one of each."""
    letter = film.letter
    floors, maps = wave_cube()
    side = SIDE * 63 / 64
    first, pace = B + 0.7, 0.62
    out, rows = [], []
    own = (F1, F2, F3)
    y0 = 214
    for i, f3 in enumerate(floors):
        t = first + i * pace
        lit = film.g(cells(maps[i][:, ::-1], -side / 2, -side / 2, side), fade=[(B, 0), (t, 0), (t + 0.3, 1), (C + 0.6, 1), (C + 1.6, 0.3)])
        ring = film.g(f'<rect class="ring" x="{-SIDE / 2}" y="{-SIDE / 2}" width="{SIDE}" height="{SIDE}"/>', fade=[(B, 0), (t, 0), (t + 0.15, 1), (t + pace, 1), (t + pace + 0.3, 0)])
        out.append(space.plate(plate(SIDE, "glass") + lit + ring, height(f3)))
        yy = y0 + 44 * (len(floors) - 1 - i)
        row = letter(f"{f3}".replace("-", "−") + " Hz", RIGHT + 96, yy, 26, "mark", 1) + "".join(f'<rect class="pen" x="{RIGHT + 138 + 26 * j}" y="{yy - 16}" width="15" height="15"/>' for j in range(6))
        rows.append(film.g(row, fade=[(B, 0), (t, 0), (t + 0.25, 1)]))
        out.append(space.upright(letter(f"{f3}".replace("-", "−"), -14, 6, 19, "ink", 1), -SIDE / 2, -SIDE / 2, height(f3)))
    done = first + len(floors) * pace
    total = film.g(f'<path class="axis" d="M{RIGHT} {y0 + 44 * 7 + 20}h284"/>' + letter("8 × 6 = 48", RIGHT + 286, y0 + 44 * 7 + 66, 40, "ink", 1), fade=[(B, 0), (done, 0), (done + 0.4, 1)])
    right = letter("One coupling, 48 images", RIGHT, 150, 30) + "".join(rows) + total
    # the part that is enough: a tetrahedron
    corners = [(0, 0, 0), (HALF, 0, 0), (HALF / 3, HALF / 3, HALF / 3), (HALF, HALF, -HALF)]
    q = [(place(a), -place(b), height(c)) for a, b, c in corners]
    t0, t1 = C, END
    solid = "".join(space.face(q[a], q[b], q[c], "part", t0, t1) for a, b, c in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)))
    solid += "".join(space.edge(q[a], q[b], "mark", t0, t1) for a in range(4) for b in range(a))
    dot = space.upright('<circle class="mark" r="8"/>' + sign(film, "12, 7, 3", 20, -16, 24, "mark"), place(own[0]), -place(own[1]), height(own[2]))
    solid = film.g(solid + dot, show=[(0, 0), (C, 1)], fade=[(C, 0), (C + 0.8, 0), (C + 2.0, 1), (END - 0.5, 1), (END, 0)])
    last = letter("One part in 72 is enough", RIGHT, 150, 30) + letter("Triples of a 512-point FFT", RIGHT, 226, 22, "quiet")
    last += letter("134 217 728", RIGHT, 296, 46) + letter("in the whole cube", RIGHT, 330, 22, "quiet")
    last += film.g(letter("1 908 168", RIGHT, 414, 46, "mark") + letter("in the part in magenta", RIGHT, 448, 22, "quiet"), fade=[(C, 0), (C + 1.6, 0), (C + 2.2, 1)])
    grid = "".join(f'<rect class="{"mark" if n == 0 else "bar"}" x="{RIGHT + 1 + 24 * (n % 12)}" y="{506 + 24 * (n // 12)}" width="17" height="17"/>' for n in range(72))
    last += film.g(grid, fade=[(C, 0), (C + 1.6, 0), (C + 2.2, 1)])
    text = say(film, "Four waves in step, seen over all signs and orders: one coupling has 48 images.", B, C)
    text += say(film, "All 48 say the same. One part in 72 of the space holds one image of each coupling.", C, END)
    return film.during("".join(out), B, END) + solid + film.during(right, B, C) + film.during(last, C, END) + text


LABEL = ("A turning cube over all signs of three frequencies. With Gaussian noise three bright planes stand in it, the pairs; they are taken off and nothing remains. "
         "Four waves in step leave 48 images of one coupling. A magenta tetrahedron, one part in 72 of the cube, holds one of them and is enough.")


def film() -> tuple[Film, str]:
    f = Film(W, H, END, poster=C + 5)
    space = Space(f, 372, 584, [(0, 22), (END / 2, 68), (END, 22)], 0.42, 1.0)
    marks = ["−32", "−16", "0", "16", "32"]
    behind, front = space.cube(SIDE, TALL, marks, [place(v) for v in (-32, -16, 0, 16, 32)], [], size=19, flip=True)
    body = behind + chapter_pairs(f, space) + chapter_images(f, space) + front + chapters(f, [A, B, C], H - 22)
    return f, body
