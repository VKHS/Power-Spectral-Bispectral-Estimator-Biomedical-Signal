"""Moving pictures as plain SVG: chart paper, lettering, a timeline, and flat plates in space.

A :class:`Film` is one loop.  Everything that moves is a group with one property, given by its values at some moments: a
shift, a turn, a stretch, a skew, an opacity, a visibility, or a whole matrix.  The browser interpolates between the
moments (CSS key frames, no script), and :meth:`Film.value` does the same in Python, so that the film can also be stopped
at any moment (:meth:`Film.svg` with ``at``) and tested without a browser.

:class:`Space` shows horizontal plates seen from above at a slant while they turn about the vertical.  In this projection
a turn of the whole space is a turn of every plate within its own plane, followed by a squeeze that never changes; so a
plain ``rotate`` moves everything exactly, at any angle and size, and the plates never change their order in depth.
"""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

__all__ = ["LIGHT", "DARK", "LEVELS", "MM", "Letters", "Film", "Space", "line", "mix", "cells", "ticks", "ramp", "smooth",
           "style", "strip", "dial", "square", "counter", "chapters", "STRIP"]

FONT = Path(__file__).resolve().parents[2] / "web" / "fonts" / "chart-lettering.ttf"
MM = 6  # pixels per millimetre of chart paper
LEVELS = 9  # colours between the paper and the strongest value
LIGHT = {"paper": "#ffffff", "mm": "#fae0dd", "cm": "#efb8b2", "ink": "#1c2b4a", "quiet": "#56647e", "rule": "#c9d1de", "pen": "#0a5fb4",
         "mark": "#8e2a93", "deep": "#0b2a5c", "glass": "#5c7699", "w1": "#0a5fb4", "w2": "#0b7a6b", "w3": "#a85a00", "w4": "#8e2a93"}
DARK = {"paper": "#131c2e", "mm": "#2b2536", "cm": "#573642", "ink": "#e6ebf5", "quiet": "#a3aec3", "rule": "#38445c", "pen": "#6db6f7",
        "mark": "#ea96e6", "deep": "#d3e9ff", "glass": "#8fa6c8", "w1": "#6db6f7", "w2": "#53cdb9", "w3": "#f2ab5c", "w4": "#ea96e6"}


# ---------------------------------------------------------------------------------------------------------------
# lettering, lines, cells
# ---------------------------------------------------------------------------------------------------------------
class Letters:
    """Text as outlines of the lettering, so that the picture looks the same everywhere; every glyph is stored once."""

    def __init__(self):
        self.font = TTFont(FONT)
        self.glyphs, self.cmap, self.em = self.font.getGlyphSet(), self.font.getBestCmap(), self.font["head"].unitsPerEm
        self.used: dict[str, str] = {}

    def width(self, text: str, size: float) -> float:
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.em

    def __call__(self, text: str, x: float, y: float, size: float = 17, color: str = "ink", align: float = 0.0) -> str:
        """``align``: 0 starts at x, 0.5 is centred on it, 1 ends there."""
        out, at, s = [], 0, size / self.em
        for c in text:
            name = self.cmap[ord(c)]
            if c != " ":
                if name not in self.used:
                    pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.0f}")
                    self.glyphs[name].draw(pen)
                    self.used[name] = f'<path id="g{len(self.used)}" d="{pen.getCommands()}"/>'
                out.append(f'<use href="#{self.used[name].split(chr(34))[1]}" x="{at:.0f}"/>')
            at += self.glyphs[name].width
        return f'<g class="{color}" transform="translate({x - align * at * s:.1f} {y:.1f}) scale({s:.5f} {-s:.5f})">{"".join(out)}</g>'


def line(points, cls: str) -> str:
    """Polyline in steps relative to the last point, tenths of a pixel."""
    q = np.round(np.asarray(points) * 10).astype(int)
    d = np.diff(q, axis=0)
    return f'<path class="{cls}" d="M{q[0, 0] / 10:g} {q[0, 1] / 10:g}l' + " ".join(f"{a / 10:g} {b / 10:g}" for a, b in d) + '"/>'


def mix(a: str, b: str, u: float) -> str:
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * u):02x}" for x, y in zip(p, q))


def ramp(c: dict) -> str:
    """The classes ``c0`` for an empty cell and ``c1`` to ``c9``: from the paper over the colour of the pen to the darkest (on dark paper: the lightest) tone."""
    return f".c0{{fill:{mix(c['paper'], c['rule'], 0.38)}}}" + "".join(f".c{i}{{fill:{mix(c['paper'], c['pen'], i / LEVELS / 0.55) if i / LEVELS < 0.55 else mix(c['pen'], c['deep'], (i / LEVELS - 0.55) / 0.45)}}}"
                   for i in range(1, LEVELS + 1))


def cells(t, x0: float, y0: float, side: float, power: float = 0.8) -> str:
    """A square map as one path of rectangles per colour; the first axis runs to the right, the second one up; values 0 to 1, 0 is
    left out."""
    n, cell = t.shape[0], side / t.shape[0]
    k = np.where(t > 0, np.ceil(np.minimum(t, 1) ** power * LEVELS), 0).astype(int)
    out = []
    for lv in range(1, LEVELS + 1):
        done, open_runs = [], {}  # (first, end) -> the row in which the rectangle begins
        for j in range(n + 1):
            row = np.concatenate([[False], k[:, j] == lv, [False]]) if j < n else np.zeros(n + 2, bool)
            edge = np.flatnonzero(row[1:] != row[:-1])
            runs = set(zip(edge[::2].tolist(), edge[1::2].tolist()))
            for r in sorted(set(open_runs) - runs):
                done.append((open_runs.pop(r), j, *r))
            for r in runs - set(open_runs):
                open_runs[r] = j
        if done:
            d = "".join(f"M{x0 + i * cell:.1f} {y0 + side - top * cell:.1f}h{(e - i) * cell:.1f}v{(top - low) * cell:.1f}h{-(e - i) * cell:.1f}z" for low, top, i, e in sorted(done))
            out.append(f'<path class="c{lv}" d="{d}"/>')
    return "".join(out)


def ticks(top: float, count: int):
    raw = top / count
    p = 10.0 ** np.floor(np.log10(raw))
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw * 0.999)
    return [round(i * step, 6) for i in range(int(top / step + 1e-9) + 1)]


# ---------------------------------------------------------------------------------------------------------------
# timeline
# ---------------------------------------------------------------------------------------------------------------
EASE = (0.45, 0.0, 0.55, 1.0)  # the cubic Bezier curve of a "smooth" movement


def smooth(u: float) -> float:
    """What the browser makes of ``cubic-bezier(.45, 0, .55, 1)``: the way done after the share ``u`` of the time."""
    if u <= 0 or u >= 1:
        return min(max(u, 0.0), 1.0)
    x1, y1, x2, y2 = EASE
    lo, hi = 0.0, 1.0
    for _ in range(40):
        s = (lo + hi) / 2
        if 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s**3 < u:
            lo = s
        else:
            hi = s
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s**3


#: property -> (numbers in a value, CSS text of a value)
KINDS = {
    "shift": (2, lambda v: f"transform:translate({v[0]:.1f}px,{v[1]:.1f}px)"),
    "turn": (1, lambda v: f"transform:rotate({v[0]:.2f}deg)"),
    "stretch": (2, lambda v: f"transform:scale({v[0]:.4f},{v[1]:.4f})"),
    "skew": (1, lambda v: f"transform:skewY({v[0]:.2f}deg)"),
    "fade": (1, lambda v: f"opacity:{v[0]:.3g}"),
    "show": (1, lambda v: "visibility:" + ("inherit" if v[0] > 0.5 else "hidden")),
    "matrix": (6, lambda v: "transform:matrix(" + ",".join(f"{a:.4f}".rstrip("0").rstrip(".") for a in v[:4]) + f",{v[4]:.1f},{v[5]:.1f})"),
}


class Film:
    """One loop of ``seconds``.  ``poster`` is the moment that stands still for readers who prefer less motion."""

    def __init__(self, width: int, height: int, seconds: float, poster: float):
        self.w, self.h, self.seconds, self.poster = width, height, seconds, poster
        self.letter = Letters()
        self.tracks: list[tuple[str, tuple]] = []
        self.known: dict = {}
        self.defs: list[str] = []

    # -- description
    def track(self, kind: str, keys) -> str:
        """Class of a movement.  ``keys``: ``(moment, value)`` or ``(moment, value, how)``; ``how`` leads to the next key:
        ``"smooth"`` (the default), ``"linear"`` or ``"step"``.  Before the first and after the last key the value stands."""
        size = KINDS[kind][0]
        out = []
        for key in keys:
            t, v, how = (*key, "step" if kind == "show" else "smooth")[:3]
            v = tuple(float(a) for a in (v if isinstance(v, (tuple, list, np.ndarray)) else (v,)))
            assert len(v) == size and how in ("smooth", "linear", "step"), key
            assert -1e-9 <= t <= self.seconds + 1e-9 and (not out or t >= out[-1][0] - 1e-9), (kind, key, out[-1:])
            t = min(max(float(t), 0.0), self.seconds)
            if len(out) == 1 and out[0][0] == t == 0:  # a jump at the very beginning is no jump
                out.clear()
            out.append((t, v, how))
        name = (kind, tuple(out))
        if name not in self.known:
            self.known[name] = len(self.tracks)
            self.tracks.append(name)
        return f"k{self.known[name]}"

    def g(self, inner: str, **moves) -> str:
        """``inner`` in one group per movement, the first one outside: ``film.g(x, fade=[...], shift=[...])``."""
        for kind, keys in reversed(moves.items()):
            inner = f'<g class="{self.track(kind, keys)}">{inner}</g>'
        return inner

    def during(self, inner: str, start: float, end: float, soft: float = 0.5) -> str:
        """Visible from ``start`` to ``end``, with a soft beginning and end inside of this time."""
        keys = [(0, 0)] if start > 0 else []
        keys += [(start, 0), (start + soft, 1), (end - soft, 1), (end, 0)]
        shown = ([(0, 0)] if start > 0 else []) + [(start, 1)] + ([(end, 0)] if end < self.seconds else [])
        return self.g(inner, show=shown, fade=keys)

    # -- evaluation
    def value(self, name: str, t: float) -> tuple[float, ...]:
        kind, keys = self.tracks[int(name[1:])]
        i = bisect_right([k[0] for k in keys], t) - 1
        if i < 0:
            return keys[0][1]
        if i == len(keys) - 1 or keys[i][2] == "step":
            return keys[i][1]
        (t0, a, how), (t1, b, _) = keys[i], keys[i + 1]
        u = (t - t0) / (t1 - t0)
        u = smooth(u) if how == "smooth" else u
        return tuple(p + (q - p) * u for p, q in zip(a, b))

    # -- output
    def css(self, at: float | None = None) -> str:
        """Key frames of all movements; with ``at`` the values of that moment, standing still."""
        out = []
        for n, (kind, keys) in enumerate(self.tracks):
            text = KINDS[kind][1]
            still = text(self.value(f"k{n}", self.poster if at is None else at))
            if at is not None or len({k[1] for k in keys}) == 1:
                out.append(f".k{n}{{{still}}}")
                continue
            keys = ([(0.0, keys[0][1], keys[0][2])] if keys[0][0] > 0 else []) + list(keys)
            if keys[-1][0] < self.seconds:
                keys.append((self.seconds, keys[-1][1], keys[-1][2]))
            usual = "step-end" if all(k[2] == "step" for k in keys[:-1]) else "linear"
            frames, last = {}, None
            for t, v, how in keys:  # two keys at one moment are a jump: the browser takes the later one from there on
                p = f"{100 * t / self.seconds:.3f}".rstrip("0").rstrip(".") + "%"
                if last is not None and p == last[0] and v != last[1]:
                    q = f"{100 * t / self.seconds - 0.001:.3f}%"
                    frames[q] = (last[1], "linear")
                frames[p] = (v, how)
                last = (p, v)
            body = []
            for p, (v, how) in frames.items():
                pace = "" if how == "linear" and usual == "linear" or how == "step" and usual == "step-end" or p == "100%" else (
                    ";animation-timing-function:" + {"smooth": "cubic-bezier(.45,0,.55,1)", "linear": "linear", "step": "step-end"}[how])
                body.append(f"{p}{{{text(v)}{pace}}}")
            out.append(f"@keyframes k{n}{{{''.join(body)}}}.k{n}{{{still};animation:k{n} {self.seconds:g}s {usual} infinite}}")
        return "".join(out)

    def svg(self, body: str, colors: dict, style: str, label: str, at: float | None = None) -> str:
        """The whole picture, moving or, with ``at``, stopped at that moment."""
        rest = "" if at is not None else "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" aria-label="{label}">'
                f'<style>{style}{ramp(colors)}{self.css(at)}{rest}</style><defs>{"".join(self.letter.used.values())}{"".join(self.defs)}'
                f'<clipPath id="all"><rect width="{self.w}" height="{self.h}" rx="6"/></clipPath></defs>'
                f'<g clip-path="url(#all)"><rect width="{self.w}" height="{self.h}" fill="{colors["paper"]}"/>{body}</g></svg>\n')


# ---------------------------------------------------------------------------------------------------------------
# plates in space
# ---------------------------------------------------------------------------------------------------------------
class Space:
    """Plates about the point (``cx``, ``cy``) of the picture, turning with ``turn`` (keys in degrees, clockwise from above).

    Coordinates are pixels on a plate, ``u`` to the right and ``v`` away from the reader before the turn, and the height
    ``h`` above the lowest plate.  ``squeeze`` is the sine of the slant from which the plates are seen, ``rise`` the pixels of
    the picture per pixel of height."""

    def __init__(self, film: Film, cx: float, cy: float, turn, squeeze: float = 0.42, rise: float = 0.9):
        self.film, self.cx, self.cy, self.squeeze, self.rise = film, cx, cy, squeeze, rise
        self.turn = [(*k, "smooth")[:3] for k in turn]
        self.back = [(t, -a, how) for t, a, how in self.turn]

    def plate(self, inner: str, h: float) -> str:
        """``inner`` is drawn on the plate at height ``h``, in picture coordinates: x = u, y = -v."""
        return f'<g transform="translate({self.cx:g} {self.cy - h * self.rise:.1f}) scale(1 {self.squeeze})">{self.film.g(inner, turn=self.turn)}</g>'

    def upright(self, inner: str, u: float, v: float, h: float) -> str:
        """``inner`` stands upright and faces the reader; its origin is the point (u, v, h)."""
        held = self.film.g(f'<g transform="scale(1 {1 / self.squeeze:.5f})">{inner}</g>', turn=self.back)
        return self.plate(f'<g transform="translate({u:.1f} {-v:.1f})">{held}</g>', h)

    def post(self, u: float, v: float, low: float, high: float, cls: str) -> str:
        return self.upright(f'<path class="{cls}" d="M0 0V{-(high - low) * self.rise:.1f}"/>', u, v, low)

    UNIT = 256  # length of the shapes below before they are stretched: about their size in the picture, so that edges stay sharp

    def _moving(self, points, t0: float, t1: float, pace: float):
        """Positions of the points at moments ``pace`` seconds apart, for shapes that are not parallel to the plates."""
        times = np.linspace(t0, t1, max(2, int(round((t1 - t0) / pace)) + 1))
        return [(float(t), [np.array(self.at(*p, t)) for p in points]) for t in times]

    def edge(self, p, q, cls: str, t0: float, t1: float, pace: float = 0.4, width: float = 2.4) -> str:
        """A straight line between two points (u, v, h) at any heights, from ``t0`` to ``t1``: a filled bar.  While it points almost
        at the reader and its direction changes quickly, it has more key frames."""
        def key(t, ends):
            a, b = ends
            d = b - a
            r = max(float(np.hypot(*d)), 1e-6)
            return t, (*(d / self.UNIT), -d[1] / r, d[0] / r, *a), "linear"

        coarse = [key(*m) for m in self._moving((p, q), t0, t1, pace)]
        keys = []
        for k, after in zip(coarse, coarse[1:]):
            same = k[1][2] * after[1][2] + k[1][3] * after[1][3]  # cosine of the angle between the two directions
            keys += [k] if same > np.cos(np.radians(5)) else [key(*m) for m in self._moving((p, q), k[0], after[0], 1 / 20)[:-1]]
        keys.append(coarse[-1])
        return self.film.g(f'<path class="{cls}" d="M0 {-width / 2:g}H{self.UNIT}V{width / 2:g}H0z"/>', matrix=keys)

    def face(self, p, q, r, cls: str, t0: float, t1: float, pace: float = 0.4) -> str:
        """A flat triangle in space.  While it (almost) turns its edge to the reader, where a browser could not interpolate the
        shape, it moves in steps of 1/30 s."""
        def key(t, corners, how):
            a, b, c = corners
            return t, (*((b - a) / self.UNIT), *((c - a) / self.UNIT), *a), how

        def flat(k):  # the sine of the angle between the two sides, with its sign
            a, b, c, d = k[1][:4]
            return (a * d - b * c) / max(np.hypot(a, b) * np.hypot(c, d), 1e-9)

        coarse = [key(t, corners, "linear") for t, corners in self._moving((p, q, r), t0, t1, pace)]
        keys = []
        for k, after in zip(coarse, coarse[1:]):
            if flat(k) * flat(after) > 0 and min(abs(flat(k)), abs(flat(after))) > 0.45:
                keys.append(k)
            else:
                keys += [key(t, corners, "step") for t, corners in self._moving((p, q, r), k[0], after[0], 1 / 30)[:-1]]
        return self.film.g(f'<path class="{cls}" d="M0 0H{self.UNIT}L0 {self.UNIT}z"/>', matrix=[*keys, coarse[-1]])

    def cube(self, side: float, height: float, marks, places, heights, names=("f1", "f2", "f3"), size: float = 18, flip: bool = False) -> tuple[str, str]:
        """An empty cube with its three scales, for turns between 0 and 90 degrees: what stands behind and what stands in front.

        ``marks``: the numbers, ``places`` where they stand on a plate, ``heights`` how high they stand.  With ``flip`` the second
        axis comes towards the reader."""
        letter, a = self.film.letter, side / 2
        sheet = f'<rect class="glass" x="{-a:g}" y="{-a:g}" width="{side:g}" height="{side:g}"/>'
        lines = "".join(f"M{p:.1f} {a:g}V{-a:g}M{-a:g} {-p:.1f}H{a:g}" for p in places)
        behind = self.plate(sheet + f'<path class="rule" d="{lines}"/>', 0) + self.post(-a, a, 0, height, "edge") + self.post(-a, -a, 0, height, "edge") + self.post(a, a, 0, height, "edge")
        for m, p in zip(marks, places):
            behind += self.upright(letter(m, -4, 27, size, align=0.7), p, -a, 0)
            if not (flip and m == marks[-1]):  # both scales end at the same corner: one number is enough
                behind += self.upright(letter(m, 12, 20, size), a, -p if flip else p, 0)
        for m, h in zip(marks, heights):
            behind += self.upright(f'<path class="axis" d="M0 0h-7"/>' + letter(m, -14, 6, size, align=1), -a, -a, h)
        behind += self.upright(letter(names[0], -8, 56, size + 2, "quiet", 1), 0, -a, 0) + self.upright(letter(names[1], 40, 42, size + 2, "quiet"), a, 0, 0)
        behind += self.upright(letter(names[2], -14, -22, size + 2, "quiet", 1), -a, -a, height)
        front = self.plate(sheet, height) + self.post(a, -a, 0, height, "edge")
        return behind, front

    def at(self, u: float, v: float, h: float, t: float) -> tuple[float, float]:
        """Where the point stands in the picture at the moment ``t``."""
        a = np.radians(self.film.value(self.film.track("turn", self.turn), t)[0])
        x, y = u * np.cos(a) + v * np.sin(a), u * np.sin(a) - v * np.cos(a)
        return self.cx + x, self.cy + self.squeeze * y - h * self.rise


# ---------------------------------------------------------------------------------------------------------------
# what the films share: the chart recorder, a dial, a square map, the sentence and the chapter marks
# ---------------------------------------------------------------------------------------------------------------
def style(c: dict) -> str:
    """The classes of everything that is drawn, in the colours ``c``."""
    def stroke(color: str, width: float, opacity: float = 1) -> str:
        return f"stroke:{c[color]};stroke-width:{width:g}" + (f";stroke-opacity:{opacity:g}" if opacity < 1 else "")

    rules = {
        "path,rect,circle": "stroke-linejoin:round;stroke-linecap:round",
        # words and filled shapes
        ".ink,.dot,.now": f"fill:{c['ink']}", ".quiet": f"fill:{c['quiet']}", ".pen": f"fill:{c['pen']}", ".mark": f"fill:{c['mark']}",
        ".bar": f"fill:{c['rule']}", ".wipe": f"fill:{c['paper']}", ".back": f"fill:{c['paper']};fill-opacity:.86", ".part": f"fill:{c['mark']};fill-opacity:.13",
        # lines
        ".mm,.cm,.trace,.needle,.tip,.rule,.axis,.edge,.wire,.words,.exact,.ring,.next,.hand": "fill:none",
        ".mm": f"stroke:{c['mm']}", ".cm": stroke("cm", 1.3), ".trace,.wire,.exact": stroke("ink", 1.8), ".needle": stroke("ink", 3),
        ".tip": stroke("ink", 9) + ";vector-effect:non-scaling-stroke", ".rule": stroke("rule", 1.2), ".axis": stroke("ink", 1.4), ".edge": stroke("glass", 1.1, 0.75),
        ".words": stroke("pen", 6, 0.45), ".ring": stroke("mark", 2.4), ".next": stroke("mark", 1.3, 0.6), ".hand": stroke("mark", 2.6),
        # surfaces with a border: a few plates of glass, many plates of glass, a box
        ".glass": f"fill:{c['glass']};fill-opacity:.05;" + stroke("glass", 1, 0.5), ".thin": f"fill:{c['pen']};fill-opacity:.0125;" + stroke("glass", 1, 0.36),
        ".box": f"fill:{c['paper']};" + stroke("ink", 1.8),
    }
    for i in (1, 2, 3, 4):  # the waves, as lines and as filled shapes
        rules[f".w{i}"], rules[f".t{i}"] = "fill:none;" + stroke(f"w{i}", 2.6), f"fill:{c[f'w{i}']}"
    return "".join(f"{names}{{{rule}}}" for names, rule in rules.items())


STRIP = 176  # height of the paper
NEEDLE = 96  # length of the needle


def strip(film: Film, x, rate: float, begin: float, t0: float, t1: float, title: str, speed: float = 30, gain: float = 5, zero: float = 0.55,
          clock: float | None = None, soft: float = 0.4, height: float = STRIP, pen_rate: float = 14, every: int = 1, width: float | None = None,
          needle: float = NEEDLE, size: float = 23) -> str:
    """The chart recorder from ``t0`` to ``t1``: at ``t0`` the sample at ``begin`` seconds stands under the pen.

    ``speed`` in mm/s, ``gain`` in mm per unit of ``x``, ``zero`` the height of the zero line as a share of the paper, ``clock`` what
    the label under the pen says at ``begin`` (seconds), ``pen_rate`` the positions of the pen per second; the trace is drawn
    through every ``every``-th sample.  ``width`` and ``needle`` make it a small recorder; ``size`` is the size of the title."""
    W, letter = film.w if width is None else width, film.letter
    pen, base = W - needle, round(height * zero)
    px = speed * MM / rate
    way = speed * MM * (t1 - t0)
    i = np.arange(max(int(begin * rate - pen / px) - 2, 0), min(int((begin + t1 - t0) * rate) + 2 + every, len(x)), every)
    trace = line(np.stack([pen + (i - begin * rate) * px, base - np.asarray(x)[i] * gain * MM], axis=1), "trace")
    clock = begin if clock is None else clock
    marks = "".join(letter(f"{int(s) // 60}:{int(s) % 60:02d}", pen + (s - clock) * speed * MM, height - 9, 17, "quiet", 0.5)
                    for s in range(int(np.ceil(clock - pen / speed / MM)), int(clock + t1 - t0) + 1) if s >= 0)
    n = len(film.defs)
    film.defs.append(f'<pattern id="paper{n}" width="30" height="30" patternUnits="userSpaceOnUse" x="{pen % 30}" y="{base % 30}">'
                     f'<path class="mm" d="{"".join(f"M{v} 0v30M0 {v}h30" for v in range(6, 30, 6))}"/><path class="cm" d="M0 0v30M0 0h30"/></pattern>'
                     f'<clipPath id="drawn{n}"><rect x="-10" y="0" width="{pen + 10}" height="{height}"/></clipPath>'
                     f'<clipPath id="sheet{n}"><rect width="{W}" height="{height}"/></clipPath>')
    run = [(t0, (0, 0), "linear"), (t1, (-way, 0))]
    grid = f'<rect x="-30" width="{W + way + 60:.0f}" height="{height}" fill="url(#paper{n})"/>'
    keys = max(2, int(round((t1 - t0) * pen_rate)))
    t = np.linspace(t0, t1, keys + 1)
    y = -np.interp(begin + t - t0, np.arange(len(x)) / rate, x) * gain * MM
    # the needle turns about its pivot at the right and stretches to the pen: a skew; a stroke that does not scale keeps the dot round
    arm = (f'<g transform="translate({W + 6} {base})">' + film.g(f'<path class="needle" d="M0 0H{pen - W - 6}"/><path class="tip" d="M{pen - W - 6} 0h.01"/>',
                                                                 skew=[(a, np.degrees(np.arctan2(-b, needle + 6)), "linear") for a, b in zip(t, y)]) + "</g>")
    body = (f'<g clip-path="url(#sheet{n})">' + film.g(grid + marks, shift=run) + f'<g clip-path="url(#drawn{n})">' + film.g(trace, shift=run) + "</g>" + arm + "</g>"
            + (f'<rect class="back" x="12" y="9" width="{letter.width(title, size) + 18:.0f}" height="{size + 8:g}"/>' + letter(title, 21, 9 + size, size) if title else "")
            + f'<path class="cm" d="M0 .6H{W}M0 {height}H{W}"/>')
    return film.during(body, t0, t1, soft)


def dial(film: Film, cx: float, cy: float, r: float, angles, last, times, names=(1, 2, 3)) -> str:
    """Angles added up on one dial: every hand starts from the direction of the one before; the pointer outside is the last wave.

    ``angles``: one row per hand, in radians against the clock; ``last``: the pointer's angle; one column per moment of ``times``.
    When the waves keep step, the longest hand always points at the pointer."""
    def keys(a):
        return [(t, -float(np.degrees(v)), "smooth") for t, v in zip(times, a)]

    inner = ""
    count = len(angles)
    for n in range(count - 1, -1, -1):  # the innermost group holds the longest hand
        ro = r * (0.34 + 0.56 * (n + 1) / count)
        hand = f'<path class="w{names[n]}" d="M0 0H{ro:.1f}M{ro - 9:.1f} -5.5L{ro:.1f} 0L{ro - 9:.1f} 5.5"/>'
        inner = film.g(hand + inner, turn=keys(angles[n]))
    pointer = film.g(f'<path class="t4" d="M{r + 3:.1f} 0l17 -9v18z"/>', turn=keys(last))
    face = f'<circle class="rule" r="{r:.1f}"/><path class="rule" d="M{-r:.1f} 0H{r:.1f}M0 {-r:.1f}V{r:.1f}"/>'
    return f'<g transform="translate({cx:g} {cy:g})">{face}{inner}{pointer}</g>'


def square(film: Film, x: float, y: float, side: float, top: float, unit: str, names=("f1", "f2"), count: int = 4, size: float = 18, low: float = 0.0, shift: float = 0.0, corner: bool = False) -> str:
    """Frame and scales of a square map from ``low`` to ``top``; ``shift`` moves the marks, 0.5 into the middle of a cell of 1.  The
    name of the second axis stands beside its scale or, with ``corner``, at its upper end.  An empty name is left out."""
    letter = film.letter
    out = [f'<rect class="axis" x="{x:g}" y="{y:g}" width="{side:g}" height="{side:g}"/>']
    marks = [v for v in ticks(top, count)] if low == 0 else [low, low / 2, 0, top / 2, top]
    for f in marks:
        v = (f + shift - low) / (top - low) * side
        text = f"{f:g}".replace("-", "−")
        out.append(f'<path class="axis" d="M{x + v:.1f} {y + side:g}v7M{x:g} {y + side - v:.1f}h-7"/>')
        out.append(letter(text, x + v, y + side + 27, size, align=0.5))
        out.append(letter(text, x - 13, y + side - v + 6, size, align=1))
    if names[0]:
        out.append(letter(f"{names[0]} in {unit}", x + side / 2, y + side + 52, size + 1, "quiet", 0.5))
    if names[1]:
        out.append(letter(names[1], x - 13, y + 14, size + 1, "quiet", 1) if corner else letter(names[1], x - 50, y + side / 2 + 6, size + 1, "quiet", 1))
    return "".join(out)


def counter(film: Film, times, x: float, y: float, size: float, color: str = "ink", until: float | None = None) -> str:
    """A number that counts up from 0: ``times[n]`` is the moment at which it becomes ``n``.  It ends at ``x``."""
    letter, end = film.letter, film.seconds if until is None else until
    step = max(letter.width(str(d), size) for d in range(10)) * 1.02
    out = []
    for place in range(len(str(len(times) - 1))):
        for d in range(10):
            keys = [(0.0, 0)]
            for n, t in enumerate(times):
                on = n // 10**place % 10 == d and (place == 0 or n >= 10**place)
                if on != (keys[-1][1] == 1):
                    keys.append((t, int(on)))
            if len(keys) > 1:
                if keys[-1][1] == 1 and end < film.seconds:
                    keys.append((end, 0))
                out.append(film.g(letter(str(d), x - (place + 0.5) * step, y, size, color, 0.5), show=keys))
    return "".join(out)


def chapters(film: Film, marks: list[float], y: float, left: float = 64) -> str:
    """A thin line of the whole film at the foot of the picture, one piece per chapter; the dark part is what has been shown."""
    W, gap = film.w - 2 * left, 8
    ends = [*marks[1:], film.seconds]
    total = film.seconds
    out = []
    for a, b in zip(marks, ends):
        x0, w = left + a / total * W, (b - a) / total * W - gap
        fill = film.g(f'<rect class="now" width="{w:.1f}" height="4" rx="2"/>', stretch=[(a, (0.0001, 1), "linear"), (b, (1, 1))])
        out.append(f'<rect class="bar" x="{x0:.1f}" y="{y:g}" width="{w:.1f}" height="4" rx="2"/><g transform="translate({x0:.1f} {y:g})">{fill}</g>')
    return "".join(out)
