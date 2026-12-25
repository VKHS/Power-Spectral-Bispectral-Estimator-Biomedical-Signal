"""The films: the stored files, what the browser is told, the drawing in space, the lettering, and what the films say."""
from __future__ import annotations

import importlib
import itertools
import re
import sys
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import _motion as M  # noqa: E402
import make_films as F  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
GUIDE = (ROOT / "docs" / "FILMS.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


@cache
def drawn(name: str):
    """``(film, body, text of the light file)``"""
    module = importlib.import_module(f"_film_{name}")
    film, body = module.film()
    return film, body, film.svg(body, M.LIGHT, M.style(M.LIGHT), module.LABEL)


# ---------------------------------------------------------------------------------------------------------------
# the files
# ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", F.FILMS)
def test_the_stored_films_are_the_ones_that_the_script_draws(name):
    old, new = (ROOT / "docs" / "films" / f"{name}_light.svg").read_text(encoding="utf-8"), drawn(name)[2]
    number = r"-?\d+(?:\.\d+)?"
    assert re.sub(number, "#", old) == re.sub(number, "#", new), "run python python/scripts/make_films.py"
    x, y = (np.array(re.findall(number, v), dtype=float) for v in (old, new))
    assert np.max(np.abs(x - y)) <= 0.11  # the last digits may differ on another computer
    # the dark file is the same drawing in other colours
    dark = (ROOT / "docs" / "films" / f"{name}_dark.svg").read_text(encoding="utf-8")
    assert old != dark and re.sub(r"#[0-9a-f]{6}", "#", old) == re.sub(r"#[0-9a-f]{6}", "#", dark)


@pytest.mark.parametrize("name", F.FILMS)
def test_a_film_is_one_picture_that_needs_nothing(name):
    for mode in ("light", "dark"):
        text = (ROOT / "docs" / "films" / f"{name}_{mode}.svg").read_text(encoding="utf-8")
        root = ET.fromstring(text)
        assert root.tag == SVG + "svg" and root.get("role") == "img" and len(root.get("aria-label")) > 100
        assert not re.search(r"(href|src)=\"(?!#)|url\((?!#)|<script|<text|@import|<animate", text)
        assert "@media (prefers-reduced-motion:reduce){*{animation:none!important}}" in text and len(text) < 600_000
        names = {e.get("id") for e in root.iter() if e.get("id")}
        assert {h[1:] for e in root.iter() if (h := e.get("href"))} <= names and set(re.findall(r"url\(#(\w+)\)", text)) <= names


def test_the_pages_show_every_film_in_both_colours():
    for page, folder in ((GUIDE, ""), (README, "docs/")):
        for name in F.FILMS:
            assert f'srcset="{folder}films/{name}_dark.svg"><img src="{folder}films/{name}_light.svg" width="100%"' in page, name
    assert README.index("## Four films") < README.index("## Reproduce every number")
    for name in F.FILMS:
        film = drawn(name)[0]
        assert re.search(rf"\| {film.seconds:g} s \|.*`_film_{name}\.py`", GUIDE), name


# ---------------------------------------------------------------------------------------------------------------
# what the browser is told
# ---------------------------------------------------------------------------------------------------------------
def read_css(text: str) -> dict:
    """Class -> ``(seconds, usual pace, [(share of the time, declaration, pace)])``, read from the key frames without the engine."""
    out = {}
    for name, body in re.findall(r"@keyframes (k\d+)\{((?:[\d.]+%\{[^}]*\})+)\}", text):
        seconds, usual = re.search(rf"\.{name}\{{[^}}]*animation:{name} ([\d.]+)s ([\w-]+) infinite\}}", text).groups()
        keys = []
        for share, inner in re.findall(r"([\d.]+)%\{([^}]*)\}", body):
            value, _, pace = inner.partition(";animation-timing-function:")
            keys.append((float(share) / 100, value, pace or usual))
        out[name] = (float(seconds), keys)
    return out


@pytest.mark.parametrize("name", F.FILMS)
def test_the_key_frames_say_the_same_as_the_timeline(name):
    film, _, text = drawn(name)
    css = read_css(text)
    moving = [i for i, (_kind, keys) in enumerate(film.tracks) if len({k[1] for k in keys}) > 1]
    assert {int(k[1:]) for k in css} == set(moving) and len(css) > 50
    numbers = lambda s: np.array(re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", s.partition(":")[2]), dtype=float)  # noqa: E731
    rng = np.random.default_rng(1)
    for i in moving:
        kind = film.tracks[i][0]
        seconds, keys = css[f"k{i}"]
        assert seconds == film.seconds and keys[0][0] == 0 and keys[-1][0] == 1 and all(a[0] < b[0] for a, b in zip(keys, keys[1:]))
        for t in rng.uniform(0, seconds, 12):
            n = max(j for j, k in enumerate(keys) if k[0] <= t / seconds)
            if min(abs(t / seconds - k[0]) for k in keys) * seconds < 0.002:
                continue  # the percentages are rounded
            (a, u, pace), (b, v, _) = keys[n], keys[min(n + 1, len(keys) - 1)]
            wanted = film.value(f"k{i}", t)
            if kind == "show":
                assert u == "visibility:" + ("inherit" if wanted[0] > 0.5 else "hidden"), (i, t)
                continue
            share = 0.0 if pace == "step-end" else (t / seconds - a) / (b - a)
            if pace.startswith("cubic"):
                assert pace == "cubic-bezier(.45,0,.55,1)"
                share = M.smooth(share)
            got = numbers(u) + (numbers(v) - numbers(u)) * share
            wanted = numbers(M.KINDS[kind][1](wanted))
            limit = 0.02 if kind in ("matrix", "stretch") else 0.6
            assert np.max(np.abs(got - wanted)[:4]) <= limit and np.max(np.abs(got - wanted)) <= 0.6, (i, kind, t, got, wanted)


def test_the_smooth_pace_is_the_one_of_the_browser():
    # the way of an element with cubic-bezier(.45, 0, .55, 1), measured in Chromium 159
    for share, value in ((0.1, 0.0175761), (0.25, 0.120155), (0.4, 0.323802), (0.5, 0.5), (0.75, 0.879845)):
        assert abs(M.smooth(share) - value) < 2e-6, share
    u = np.linspace(0, 1, 101)
    v = np.array([M.smooth(a) for a in u])
    assert v[0] == 0 and v[-1] == 1 and np.all(np.diff(v) > 0) and np.allclose(v + v[::-1], 1, atol=1e-6)


# ---------------------------------------------------------------------------------------------------------------
# the drawing in space
# ---------------------------------------------------------------------------------------------------------------
def matrix(text: str | None):
    """Product of the transformations in an attribute or a declaration."""
    m = np.eye(3)
    for kind, inner in re.findall(r"(\w+)\(([^)]*)\)", text or ""):
        v = [float(a) for a in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", inner)]
        if kind == "translate":
            n = [[1, 0, v[0]], [0, 1, v[1] if len(v) > 1 else 0], [0, 0, 1]]
        elif kind == "scale":
            n = [[v[0], 0, 0], [0, v[-1], 0], [0, 0, 1]]
        elif kind == "rotate":
            c, s = np.cos(np.radians(v[0])), np.sin(np.radians(v[0]))
            n = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
        elif kind == "skewY":
            n = [[1, 0, 0], [np.tan(np.radians(v[0])), 1, 0], [0, 0, 1]]
        else:
            assert kind == "matrix", kind
            n = [[v[0], v[2], v[4]], [v[1], v[3], v[5]], [0, 0, 1]]
        m = m @ np.array(n)
    return m


def chain(film, inner: str, t: float):
    """Transformation of the innermost element of nested groups at the moment ``t``."""
    e, m = ET.fromstring(inner), np.eye(3)
    while True:
        m = m @ matrix(e.get("transform"))
        for c in (e.get("class") or "").split():
            if re.fullmatch(r"k\d+", c):
                m = m @ matrix(M.KINDS[film.tracks[int(c[1:])][0]][1](film.value(c, t)))
        if not len(e):
            return m
        e = e[0]


def test_a_turn_of_the_plates_is_a_turn_of_the_space():
    """Against the textbook way: turn about the vertical, then look down at a slant."""
    film = M.Film(800, 600, 10, 0)
    space = M.Space(film, 400, 300, [(0, 20, "linear"), (6, 75), (10, 30)], squeeze=0.42, rise=0.9)
    rng = np.random.default_rng(2)
    for t in (0, 1.7, 5.9, 7.3, 10):
        a = np.radians(film.value(film.track("turn", space.turn), t)[0])
        for u, v, h in rng.uniform(-150, 150, (5, 3)):
            turned = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]]) @ (u, v, h)  # clockwise from above
            x, y = 400 + turned[0], 300 - (0.42 * turned[1] + 0.9 * h)  # what is farther away stands higher in the picture
            assert np.allclose(space.at(u, v, h, t), (x, y))
            on_plate = chain(film, space.plate("<b/>", h), t) @ (u, -v, 1)
            assert np.allclose(on_plate[:2], (x, y), atol=0.1)
            foot = chain(film, space.upright("<b/>", u, v, h), t)
            assert np.allclose(foot[:2, 2], (x, y), atol=0.15) and np.allclose(foot[:2, :2], np.eye(2), atol=2e-3)  # upright, not stretched


def test_slanted_shapes_keep_their_corners():
    film = M.Film(800, 600, 29, 0)
    space = M.Space(film, 400, 300, [(0, 22), (14.5, 68), (29, 22)])  # the turn of the film on the cube
    rng = np.random.default_rng(3)
    edge_on = 0
    for _ in range(12):
        p, q, r = (tuple(v) for v in rng.uniform(-160, 160, (3, 3)))
        face, edge = space.face(p, q, r, "part", 0, 29), space.edge(p, q, "mark", 0, 29)
        track = film.tracks[int(re.match(r'<g class="k(\d+)"', face).group(1))][1]
        edge_on += any(k[2] == "step" for k in track)
        for t in rng.uniform(0, 29, 25):
            corners = [space.at(*c, t) for c in (p, q, r)]
            for shape, points in ((face, ((0, 0), (space.UNIT, 0), (0, space.UNIT))), (edge, ((0, 0), (space.UNIT, 0)))):
                m = chain(film, shape, t)
                for local, corner in zip(points, corners):
                    assert np.hypot(*((m @ (*local, 1))[:2] - corner)) < 0.6, t
    assert edge_on >= 2  # some of them turned their edge to the reader on the way


# ---------------------------------------------------------------------------------------------------------------
# the lettering
# ---------------------------------------------------------------------------------------------------------------
def texts(film, root, t: float, solid: float = 0.6):
    """Every readable text at the moment ``t`` outside of the moving paper: ``(text, left, top, right, bottom)``."""
    letter = film.letter
    name = {use.split('"')[1]: glyph for glyph, use in letter.used.items()}
    back = {glyph: chr(code) for code, glyph in letter.cmap.items()}
    out = []

    def walk(e, m, seen):
        m = m @ matrix(e.get("transform"))
        for c in (e.get("class") or "").split():
            if re.fullmatch(r"k\d+", c):
                kind = film.tracks[int(c[1:])][0]
                v = film.value(c, t)
                if kind in ("fade", "show"):
                    seen *= v[0] if kind == "fade" else float(v[0] > 0.5)
                else:
                    m = m @ matrix(M.KINDS[kind][1](v))
        if seen < solid or e.get("clip-path"):
            return
        kids = list(e)
        if kids and all(k.tag == SVG + "use" and k.get("href")[1:] in name for k in kids):
            glyphs = [name[k.get("href")[1:]] for k in kids]
            right = max(float(k.get("x")) + letter.glyphs[g].width for k, g in zip(kids, glyphs))
            left = min(float(k.get("x")) for k in kids)
            box = (m @ np.array([[left, right, right, left], [-0.16 * letter.em] * 2 + [0.7 * letter.em] * 2, [1] * 4]))[:2]
            out.append(("".join(back[g] for g in glyphs), box[0].min(), box[1].min(), box[0].max(), box[1].max()))
            return
        for k in kids:
            walk(k, m, seen)

    walk(root, np.eye(3), 1.0)
    return out


def collisions(film, body: str, times) -> set:
    root = ET.fromstring(f'<svg xmlns="{SVG[1:-1]}">{body}</svg>')
    out = set()
    for t in times:
        now = texts(film, root, t)
        out |= {(a[0], "outside") for a in now if a[1] < 2 or a[2] < 2 or a[3] > film.w - 2 or a[4] > film.h - 2}
        out |= {(a[0], b[0]) for a, b in itertools.combinations(now, 2)
                if min(a[3], b[3]) - max(a[1], b[1]) > 1.5 and min(a[4], b[4]) - max(a[2], b[2]) > 1.5}
    return out


@pytest.mark.parametrize("name", F.FILMS)
def test_no_word_covers_another_one_or_leaves_the_picture(name):
    film, body, _ = drawn(name)
    assert collisions(film, body, np.arange(0.1, film.seconds, 0.7)) == set()


def test_the_check_of_the_lettering_sees_mistakes():
    film, body, _ = drawn("cube")
    root = ET.fromstring(f'<svg xmlns="{SVG[1:-1]}">{body}</svg>')
    at = {w: (x0, y1) for w, x0, _y0, _x1, y1 in texts(film, root, 4.0)}
    x, y = at["fourthmoment"]
    wrong = body + film.letter("word", x + 5, y - 5, 20) + film.letter("border", film.w - 20, 400, 20)
    assert collisions(film, wrong, [4.0]) == {("fourthmoment", "word"), ("border", "outside")}


# ---------------------------------------------------------------------------------------------------------------
# what the films say
# ---------------------------------------------------------------------------------------------------------------
def test_the_fft_film_runs_on_the_clock_of_the_verilog():
    import _film_fft as A
    from btpsd.rtlmodel import LAT, stall_cycles
    from btpsd.schedule import bank_of, output_index, pass_addresses

    state, rtl = A.passes()  # compares the last words with the cycle-level model
    issue = rtl.issue_schedule(stall_cycles())
    assert len(issue) == 192 and issue[-1][0] + LAT == 207 == rtl.done_cycle and LAT == 12 and stall_cycles() == 4
    assert "207 cycles" in README and "all 192" not in README and "The other 191 pass" in README
    size = np.abs(state) / np.abs(state).max(axis=1, keepdims=True)
    bright = [(v > 0.04).sum() for v in size]
    assert bright[1] <= 3 * 64 and bright[2] <= 6 * 8 and bright[3] == 6  # 3 of 8 blocks, 6 rows, 6 words
    k = output_index(np.flatnonzero(size[3] > 0.04))
    assert sorted(np.where(k > 256, k - 512, k).tolist()) == [-16, -10, -6, 6, 10, 16]
    assert {int(v) % 8 for v in k} == {0, 2, 6}  # the remainders named in the guide
    a = pass_addresses(0)[A.SLOW]
    assert len({int(b) for b in bank_of(a)}) == 8 and A.SLOW == 19
    out = A.inside(state[0][a])[-1]  # compares with the butterfly of the model
    assert [A.ORDER[m] for m in np.flatnonzero(out > 0.04 * np.abs(state[1]).max())] == [0, 2, 6]
    # each row begins in another memory than the row before
    first = bank_of(8 * np.arange(64))
    assert np.all(first[1:] != first[:-1])
    # the times in the guide
    for text, t in (("0 to 9 s", A.GO), ("9 to 10 s", A.when(19)), ("10 to 20 s", A.when(19 + LAT)), ("20 to 30 s", A.when(207)), ("30 to 41 s", A.END)):
        assert f"| {text} |" in GUIDE and abs(int(text.split()[2]) - t) < 0.2, text


def test_the_bispectrum_film():
    import _film_bispectrum as A
    from btpsd import estimator as E

    (x, _), (y, _) = A.three_waves(True), A.three_waves(False)
    (_, together), (_, apart) = A.arrows(x), A.arrows(y)
    assert together[:, A.F1, A.F2].min() > 0.98 and apart[-1, A.F1, A.F2] < 0.25
    fog = [(v[2:, 2:] ** 2 > 0.12).sum() for v in together]
    assert fog[0] == 22**2 and fog[-1] < 40  # everything is bright after one arrow
    f1, f2 = np.meshgrid(np.arange(A.SIZE), np.arange(A.SIZE), indexing="ij")
    near = (abs(f1 - 6) <= 3) & (abs(f2 - 10) <= 3)
    assert (together[-1] ** 2 * ~(near | near.T)).max() < 0.4 and (apart[-1] ** 2).max() < 0.4
    # the same power spectra
    p, q = (10 * np.log10(E.psd_exact_welch(v[: len(v) // 512 * 512])[[12, 20, 32]]) for v in (x, y))
    assert np.max(np.abs(p - q)) < 0.5
    assert A.END == 36 and "after 64 only what keeps step is left" in GUIDE and A.COUNT == 64


def test_the_trispectrum_film():
    import _film_trispectrum as A
    from _films import trispectrum_map
    from make_hero import spectra

    from btpsd import estimator as E

    x, y = A.four_waves(True)[0], A.four_waves(False)[0]
    maps, _ = trispectrum_map(x, A.SPAN, range(A.SPAN))
    places = {(int(a), int(b), int(c)) for c, a, b in np.argwhere(maps > 0.6)}
    assert places == set(itertools.permutations((12, 7, 3))) and trispectrum_map(y, A.SPAN, range(A.SPAN))[1] == 0
    assert spectra(x, 24, 1e4)[2].max() == 0 == spectra(y, 24, 1e4)[2].max()  # the bispectrum is empty in both cases
    p, q = (10 * np.log10(E.psd_exact_welch(v[: len(v) // 512 * 512])[[6, 14, 24, 44]]) for v in (x, y))
    assert np.max(np.abs(p - q)) < 0.6
    _, _, start, end, rate, step, floors, lattice = A.heartbeat()
    assert start == 127 and round(end - start, 1) == 45.5 and "from 2:07 on, 45.5 s at 90 samples" in GUIDE and [m for m, _ in floors] == list(range(1, 8))
    on, off = [], []
    for (m, _bin), v in zip(floors, lattice):
        for f1, f2 in np.ndindex(v.shape):
            if min(f1, f2) * step > 0.6 * rate:
                away = max(abs(f * step / rate - round(f * step / rate)) for f in (f1, f2))
                (on if away < 0.12 else off if away > 0.4 else []).append(v[f1, f2] > 0)
    assert np.mean(on) > 0.35 and np.mean(on) > 20 * np.mean(off)  # bright at the multiples of the heart rate, dark between them
    assert (A.A, A.B, A.C, A.D, A.E, A.END) == (0, 12, 21, 30, 45, 50)
    for a, b in itertools.pairwise((0, 12, 21, 30, 45, 50)):
        assert f"| {a} to {b} s |" in GUIDE


def test_the_cube_film():
    import _film_cube as A
    from btpsd.trispectrum import inner_count

    floors, planes = A.noise_cube()  # checks that every pair term takes its own plane off, and that nothing is left
    assert len(floors) == 15 and all((v > 0).any() for p in planes for v in p)
    floors, maps = A.wave_cube()  # checks that there are the 48 images and nothing else
    assert len(A.images()) == 48 and len(floors) == 8 and all((m > 0.6).sum() == 6 for m in maps)
    assert inner_count(512) == 1_908_168 and 512**3 == 134_217_728
    for page in (GUIDE, README):
        assert "1 908 168 products instead of 134 217 728" in page.replace("\n", " ")
    corners = np.array([(0, 0, 0), (0.5, 0, 0), (1 / 6, 1 / 6, 1 / 6), (0.5, 0.5, -0.5)])
    assert abs(abs(np.linalg.det(corners[1:])) / 6 - 1 / 72) < 1e-12
    inside = [p for p in A.images() if p[0] >= p[1] >= abs(p[2]) and sum(p) <= 32]
    assert inside == [(12, 7, 3)]
    assert (A.A, A.A2, A.B, A.C, A.END) == (0, 6, 12, 20, 29)


def test_the_picture_at_the_top():
    import make_hero as H

    assert len(H.SCENES) == 7 and H.SCENE == 6 and "Seven scenes of six seconds" in GUIDE and "| 42 s |" in GUIDE
    assert [s.space for s in H.SCENES] == ["", "", "", "", "waves", "waves", "heart"]
