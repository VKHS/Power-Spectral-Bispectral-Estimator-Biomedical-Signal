"""Read Fig. 17 of the paper (the central rotational unit) from its PDF: blocks, wires and junction dots.

    pip install pdfplumber
    python3 python/scripts/extract_paper_fig17.py path/to/paper.pdf

The figure is stored in the PDF as a vector drawing, so its blocks and wires can be read exactly instead of being
traced by eye.  The PDF is not part of the repository; the two files written here are:

``data/paper_fig17_blocks.csv``  one row per block: section (1 to 4, top to bottom), kind (``mux``, ``demux``, ``shift``,
                                 ``reg``, ``add``, ``out_add``, ``out_reg``, ``out_demux``), shift amount, bounding box and, for
                                 the trapezoids, the wide side
``data/paper_fig17_wires.csv``   one row per wire (a polyline ``x y; x y; ...``) or junction dot

Coordinates are points of the printed page, x from the right edge of the input commutator, y from the top of the
figure, y downwards.  How a block is recognised:

* blue boxes are shifters and registers; the label is read from the shapes of its glyphs (they are outlines, not text)
* salmon trapezoids are multiplexers (two connections on the wide side) and demultiplexers
* white circles are adders; white boxes are the output registers (and one register of section 4)
* wires are thin black polygons; they run behind the blocks, so ``btpsd.crunet`` cuts them at the block borders
"""
from __future__ import annotations

import csv
import math
import sys

from _common import DATA
from btpsd import crunet

SALMON, BLUE = (0.984, 0.898, 0.839), (0.871, 0.922, 0.969)
FRAME = (310.0, 217.0, 560.0, 692.0)  # the figure on its page
X0, Y0 = 329.53, 218.70  # right edge of the input commutator, top of the figure
SECTION_TOP = (0.0, 116.5, 234.5, 353.5)  # y of the first line of each section, relative to Y0
GLYPH_POINTS = {40: 1, 53: 2, 74: 3, 36: 4, 51: 5, 45: 6}  # path points of the digit that follows "<<"
SOURCE = "read from the vector drawing of Fig. 17, Integration 99 (2024) 102241"


def _colour(o):
    c = o.get("non_stroking_color")
    c = (c,) if isinstance(c, (int, float)) else tuple(c or ())
    return tuple(round(v, 3) for v in c)


def _box(o):
    return (o["x0"], o["top"], o["x1"], o["bottom"])


def _close(a, b, tol):
    return all(abs(p - q) < tol for p, q in zip(a, b))


def _unique(objects, tol=0.25):
    out = []
    for o in objects:
        if not any(_close(_box(o), _box(u), tol) for u in out):
            out.append(o)
    return out


def _inside(o, b, m=0.1):
    return o["x0"] >= b[0] - m and o["x1"] <= b[2] + m and o["top"] >= b[1] - m and o["bottom"] <= b[3] + m


def _points(o):
    if o["object_type"] == "curve":
        return [tuple(p) for p in o["pts"]]
    x0, y0, x1, y1 = _box(o)
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _centre_line(o):
    """Centre line of a thin polygon: its corner points, merged where the two sides of the line meet."""
    groups = []
    for p in _points(o):
        for g in groups:
            if math.dist(p, g[0]) < 0.36:
                g.append(p)
                break
        else:
            groups.append([p])
    mid = lambda v: (min(v) + max(v)) / 2  # noqa: E731
    return [(mid([p[0] for p in g]), mid([p[1] for p in g])) for g in groups]


def _wide_side(o):
    x0, y0, x1, y1 = _box(o)
    pts = _points(o)
    if y1 - y0 > x1 - x0:
        span = {s: [p[1] for p in pts if abs(p[0] - x) < 0.3] for s, x in (("left", x0), ("right", x1))}
    else:
        span = {s: [p[0] for p in pts if abs(p[1] - y) < 0.3] for s, y in (("top", y0), ("bottom", y1))}
    return max(span, key=lambda s: max(span[s]) - min(span[s]))


def read(path: str):
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        page = next(p for p in pdf.pages if "Fig.17.Blockdiagram" in "".join(c["text"] for c in p.chars).replace(" ", ""))
        inside = lambda o: _inside(o, FRAME, 0.0)  # noqa: E731
        rects, curves = [o for o in page.rects if inside(o)], [o for o in page.curves if inside(o)]
    filled = lambda objs, c: [o for o in objs if o["fill"] and _colour(o) == c]  # noqa: E731
    size = lambda o: max(o["width"], o["height"])  # noqa: E731
    blue, white = _unique(filled(rects, BLUE)), _unique(filled(rects, (1.0,)))
    traps = _unique([o for o in filled(curves, SALMON) if size(o) > 3])
    circles = _unique(filled(curves, (1.0,)))
    black = filled(curves, (0.0,)) + filled(rects, (0.0,)) + filled(curves, (0,)) + filled(rects, (0,))
    black = _unique(black, 1e-6)

    def label(b):
        n = sorted(len(o["pts"]) for o in black if o["object_type"] == "curve" and _inside(o, b, 0.02) and size(o) < 2.6)
        digit = [GLYPH_POINTS[k] for k in n if k in GLYPH_POINTS]
        if n.count(8) == 2 and len(digit) == 1:
            return digit[0]
        assert 12 in n and 38 in n, (b, n)  # "REG"
        return 0

    blocks = []
    for o in blue:
        s = label(_box(o))
        blocks.append(["shift" if s else "reg", s, _box(o), ""])
    for o in white:
        assert label(_box(o)) == 0
        blocks.append(["out_reg" if o["x0"] > 505 else "reg", 0, _box(o), ""])
    for o in circles:
        blocks.append(["out_add" if o["x0"] > 500 else "add", "", _box(o), ""])
    for o in traps:
        side = _wide_side(o)
        blocks.append(["out_demux" if o["x0"] > 525 else "mux" if side == "left" else "demux" if side == "right" else "?", "",
                       _box(o), side])
    # "?": the five upright trapezoids; whether their narrow side is the input or the output follows from the wires (main)
    outputs = [b[2] for b in blocks if b[0] == "out_reg"]

    def lettering(o):
        """``Re``/``Im`` above the output registers, the names of the commutators and the two bus widths."""
        for b in outputs:
            if o["bottom"] <= b[1] + 0.15 and o["top"] >= b[1] - 2.9 and 0.3 < min(o["width"], o["height"]) and size(o) < 2.4 \
                    and 513.4 < o["x0"] and o["x1"] < 526.2:
                return True
        if (321.9 < o["x0"] and o["x1"] < 326.7) or (539.2 < o["x0"] and o["x1"] < 543.8):
            return True
        return o["top"] > 449 and o["bottom"] < 456 and (o["x1"] < 320 or o["x0"] > 546)

    wires, dots = [], []
    solid = [b[2] for b in blocks if b[0] not in ("mux", "demux", "out_demux", "?")]
    for o in curves:
        if o["fill"] and 0.45 < o["width"] < 0.62 and 0.45 < o["height"] < 0.62 and len(o["pts"]) <= 6:
            c = ((o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2)
            if not any(math.dist(c, d) < 0.3 for d in dots) and not any(_inside(o, b) for b in solid):
                dots.append(c)
    for o in black:
        if any(_inside(o, b) for b in solid) or any(_close(_box(o), b[2], 0.4) for b in blocks):
            continue  # lettering inside a block, or the outline of a block
        if lettering(o) or o["height"] > 400 or (0.40 < o["width"] < 0.75 and 0.40 < o["height"] < 0.75):
            continue  # lettering, the commutator outlines, the outlines of the dots
        line = _centre_line(o)
        if len(line) >= 2:
            wires.append(line)
    return blocks, wires, dots


def main() -> int:
    blocks, wires, dots = read(sys.argv[1])
    section = lambda y: sum(y - Y0 >= t for t in SECTION_TOP)  # noqa: E731
    blocks.sort(key=lambda b: (section((b[2][1] + b[2][3]) / 2), round(b[2][1], 1), b[2][0]))
    wires.sort(key=lambda p: (min(q[1] for q in p), min(q[0] for q in p)))
    dots.sort(key=lambda p: (p[1], p[0]))
    rel = lambda p: (p[0] - X0, p[1] - Y0)  # noqa: E731
    d = crunet.Drawing([crunet.Block(i, section((b[1] + b[3]) / 2), kind, shift or 0, (*rel(b[:2]), *rel(b[2:])), side)
                        for i, (kind, shift, b, side) in enumerate(blocks)], [[rel(q) for q in w] for w in wires], [rel(q) for q in dots])
    for i, role in crunet.netlist(d).roles.items():
        blocks[i][0] = role
    with open(DATA / "paper_fig17_blocks.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "section", "kind", "shift", "x0", "y0", "x1", "y1", "wide_side", "source"])
        for i, (kind, shift, b, side) in enumerate(blocks):
            w.writerow([i, section((b[1] + b[3]) / 2), kind, shift, *(f"{v:.2f}" for v in (b[0] - X0, b[1] - Y0, b[2] - X0, b[3] - Y0)),
                        side, SOURCE])
    with open(DATA / "paper_fig17_wires.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["kind", "points", "source"])
        for kind, items in (("wire", wires), ("dot", [[d] for d in dots])):
            for pts in items:
                w.writerow([kind, "; ".join(f"{x - X0:.2f} {y - Y0:.2f}" for x, y in pts), SOURCE])
    print(f"{len(blocks)} blocks, {len(wires)} wires, {len(dots)} dots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
