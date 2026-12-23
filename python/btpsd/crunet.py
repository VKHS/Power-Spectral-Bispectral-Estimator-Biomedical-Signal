"""The shift-and-add network of the paper's Fig. 17 (central rotational unit), as a netlist.

``data/paper_fig17_blocks.csv`` and ``data/paper_fig17_wires.csv`` hold the blocks, wires and junction dots of the
published vector drawing (``python/scripts/extract_paper_fig17.py``).  This module joins the wires into nets, finds the
direction of every connection and evaluates the shift-and-add trees::

    d = load()                 # blocks, wires, dots
    inventory(d)               # how many multiplexers, shifters, adders and registers each section has
    nl = netlist(d)            # nets, drivers, open pins
    multiples(nl)              # {adder: c}: the adder puts out c * operand when its multiplexers select one operand
    operands(nl)               # {last adder of a tree: {net: weight}}: which operands it adds up, with which weights

``<< s`` multiplies by ``2**s``, a register passes the unshifted term (``x 1``), an adder sums its inputs.  The drawing marks
no signs, so every multiple is the plain sum; the output adders carry ``+/-`` by function (Re = a x - b y, Im = a y + b x).

Three places of the drawing need a reading before the directions are unique (``READINGS``; on the shared line of section 4
two adders and a multiplexer put out, taken here as one at a time).  In section 4 the ``<< 2`` and ``<< 1`` in front of the
adder of the 14 run into one line, taken as two inputs of this adder.  Five pins are left open in the print
(``Netlist.open_pins``).  ``docs/PAPER_NOTES.md`` lists all of them.
"""
from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .paperdata import DATA_DIR

__all__ = ["Block", "Drawing", "Netlist", "READINGS", "load", "inventory", "netlist", "multiples", "trees", "operands"]

#: how the places that the print leaves ambiguous are read (coordinates of the drawing, see the extraction script)
READINGS = {
    "crossing": ((91.85, 31.25),),  # section 1: the x10 line ends on the x50 line at a dot; read as two separate lines
    "downward": ((40.95, 188.55),),  # section 2: the link between two adders of the 16 + 2 + 32 tree runs downwards
    "shared line": ((64.24, 403.0),),  # section 4: two adders and a multiplexer put out on one line
}
TOUCH = 0.45  # a wire end this close to a block is connected to it
JOIN = 0.42  # a wire end this close to another wire is joined to it


@dataclass(frozen=True)
class Block:
    id: int
    section: int
    kind: str  # mux, demux, shift, reg, add, out_add, out_reg, out_demux
    shift: int
    box: tuple[float, float, float, float]  # x0, y0, x1, y1 (y downwards)
    wide: str  # wide side of a trapezoid

    @property
    def centre(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.box
        return (x0 + x1) / 2, (y0 + y1) / 2


@dataclass
class Drawing:
    blocks: list[Block]
    wires: list[list[tuple[float, float]]]
    dots: list[tuple[float, float]]

    def section(self, s: int) -> "Drawing":
        top = [min(b.box[1] for b in self.blocks if b.section == k) for k in (1, 2, 3, 4)] + [1e9]
        lo, hi = (top[s - 1] - 4.5, top[s] - 4.5)
        mid = lambda w: (min(p[1] for p in w) + max(p[1] for p in w)) / 2  # noqa: E731
        return Drawing([b for b in self.blocks if b.section == s], [w for w in self.wires if lo <= mid(w) < hi],
                       [d for d in self.dots if lo <= d[1] < hi])


@dataclass
class Netlist:
    drawing: Drawing
    pieces: list[list[tuple[float, float]]]  # the wires, cut at the blocks they run behind
    nets: list[list[int]]  # pieces of each net
    pins: dict[int, dict[str, list[int]]]  # block id -> {"in": nets, "out": nets}
    drivers: dict[int, list[tuple[int, int]]]  # net -> [(block id or -1 for the commutator, output number)]
    inputs: list[int]  # nets that leave the input commutator, top to bottom
    roles: dict[int, str] = field(default_factory=dict)  # mux / demux of the upright trapezoids
    open_pins: list[tuple[int, str]] = field(default_factory=list)  # (block, what is missing)


def load(folder=DATA_DIR) -> Drawing:
    with open(folder / "paper_fig17_blocks.csv", newline="", encoding="utf-8") as f:
        blocks = [Block(int(r["id"]), int(r["section"]), r["kind"], int(r["shift"] or 0),
                        tuple(float(r[k]) for k in ("x0", "y0", "x1", "y1")), r["wide_side"]) for r in csv.DictReader(f)]
    wires, dots = [], []
    with open(folder / "paper_fig17_wires.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pts = [tuple(float(v) for v in p.split()) for p in r["points"].split(";")]
            if r["kind"] == "wire":
                wires.append(pts)
            else:
                dots.append(pts[0])
    return Drawing(blocks, wires, dots)


def inventory(d: Drawing) -> dict[int, Counter]:
    """Blocks per section: ``{section: Counter({"mux": .., "demux": .., "shift": .., "<<1": .., "reg": .., ...})}``."""
    out = {s: Counter() for s in (1, 2, 3, 4)}
    for b in d.blocks:
        out[b.section][b.kind] += 1
        if b.kind == "shift":
            out[b.section][f"<<{b.shift}"] += 1
    return out


# ---------------------------------------------------------------------------------------------------------------
# geometry
# ---------------------------------------------------------------------------------------------------------------
def _dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _near(p, w):
    return min(_dist(p, a, b) for a, b in zip(w, w[1:]))


def _covered(a, b, boxes):
    """Stretches of the segment a-b that lie inside a block, as parameter intervals."""
    out = []
    for x0, y0, x1, y1 in boxes:
        t0, t1 = 0.0, 1.0
        for p, q, lo, hi in ((a[0], b[0] - a[0], x0 + 0.12, x1 - 0.12), (a[1], b[1] - a[1], y0 + 0.12, y1 - 0.12)):
            if abs(q) < 1e-9:
                if not lo <= p <= hi:
                    t0, t1 = 1.0, 0.0
            else:
                u, v = sorted(((lo - p) / q, (hi - p) / q))
                t0, t1 = max(t0, u), min(t1, v)
        if t1 - t0 > 1e-6:
            out.append((t0, t1))
    merged = []
    for s in sorted(out):
        if merged and s[0] <= merged[-1][1] + 1e-6:
            merged[-1] = (merged[-1][0], max(merged[-1][1], s[1]))
        else:
            merged.append(s)
    return merged


def _cut(w, boxes):
    """Pieces of a wire outside the blocks."""
    pieces, cur = [], [w[0]]
    for a, b in zip(w, w[1:]):
        at = lambda t: (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))  # noqa: E731,B023
        pos = 0.0
        for t0, t1 in _covered(a, b, boxes):
            if t0 > pos + 1e-6:
                cur.append(at(t0))
            if len(cur) >= 2:
                pieces.append(cur)
            cur, pos = [at(t1)], t1
        if pos < 1.0 - 1e-6:
            cur.append(b)
    if len(cur) >= 2:
        pieces.append(cur)
    return [p for p in pieces if sum(math.dist(u, v) for u, v in zip(p, p[1:])) > 0.10]


def _side(box, p):
    d = {"left": abs(p[0] - box[0]), "right": abs(p[0] - box[2]), "top": abs(p[1] - box[1]), "bottom": abs(p[1] - box[3])}
    return min(d, key=d.get)


def _horizontal(w, p):
    """Does the wire run horizontally at its end next to ``p``?"""
    a, b = (w[0], w[1]) if math.dist(w[0], p) < math.dist(w[-1], p) else (w[-1], w[-2])
    return abs(a[1] - b[1]) < abs(a[0] - b[0])


# ---------------------------------------------------------------------------------------------------------------
# nets and directions
# ---------------------------------------------------------------------------------------------------------------
def netlist(d: Drawing) -> Netlist:
    boxes = [b.box for b in d.blocks]
    pieces = [p for w in d.wires for p in _cut(w, boxes)]
    parent = list(range(len(pieces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    crossing = lambda p: any(math.dist(p, c) < 0.8 for c in READINGS["crossing"])  # noqa: E731
    for i, w in enumerate(pieces):
        for p in (w[0], w[-1]):
            for j, v in enumerate(pieces):
                if i != j and _near(p, v) < JOIN and not (crossing(p) and _horizontal(w, p) != _horizontal(v, p)):
                    parent[find(i)] = find(j)
    for c in d.dots:
        if not crossing(c):
            hit = [i for i, w in enumerate(pieces) if _near(c, w) < TOUCH]
            for i in hit[1:]:
                parent[find(i)] = find(hit[0])
    groups = defaultdict(list)
    for i in range(len(pieces)):
        groups[find(i)].append(i)
    nets = sorted(groups.values(), key=lambda g: (min(p[1] for i in g for p in pieces[i]), min(p[0] for i in g for p in pieces[i])))

    # pins: (net, side, point) of every block, and the nets that start at the input commutator
    pins, commutator = defaultdict(list), {}
    for k, g in enumerate(nets):
        for i in g:
            for p in (pieces[i][0], pieces[i][-1]):
                touch = [b for b in d.blocks if b.box[0] - TOUCH <= p[0] <= b.box[2] + TOUCH and b.box[1] - TOUCH <= p[1] <= b.box[3] + TOUCH]
                touch = touch or [b for b in d.blocks if b.box[0] - 0.85 <= p[0] <= b.box[2] + 0.85
                                  and b.box[1] - 0.85 <= p[1] <= b.box[3] + 0.85][:1]
                for b in touch:
                    s = _side(b.box, p)
                    if not any(q[0] == k and q[1] == s and math.dist(q[2], p) < 1.0 for q in pins[b.id]):
                        pins[b.id].append((k, s, p))
                if -3.1 < p[0] < 0.7:
                    commutator[k] = min(p[1], commutator.get(k, 1e9))
    inputs = sorted(commutator, key=commutator.get)
    drivers: dict[int, list[tuple[int, int]]] = {k: [(-1, n)] for n, k in enumerate(inputs)}
    drivers = defaultdict(list, drivers)
    io: dict[int, dict[str, list[int]]] = {}
    roles: dict[int, str] = {}

    def settle(b, ins, outs):
        io[b.id] = {"in": [q[0] for q in ins], "out": [q[0] for q in outs]}
        for m, q in enumerate(outs):
            drivers[q[0]].append((b.id, m))

    todo = []
    for b in d.blocks:
        P = pins[b.id]
        if b.kind in ("shift", "reg", "out_reg"):
            settle(b, [q for q in P if q[1] != "right"], [q for q in P if q[1] == "right"])
        elif b.wide in ("left", "right"):
            wide = sorted((q for q in P if q[1] == b.wide), key=lambda q: q[2][1])
            narrow = [q for q in P if q[1] != b.wide]
            settle(b, *((wide, narrow) if b.wide == "left" else (narrow, wide)))
        else:
            todo.append(b)
    shared = {k for k, g in enumerate(nets) if any(_near(c, pieces[i]) < 0.5 for c in READINGS["shared line"] for i in g)}
    down = lambda P: [q for q in P if any(math.dist(q[2], c) < 4.0 for c in READINGS["downward"])]  # noqa: E731
    while todo:
        before = len(todo)
        for b in list(todo):
            P = pins[b.id]
            if b.wide:  # an upright trapezoid: a demultiplexer if its narrow side is driven
                wide = sorted((q for q in P if q[1] == b.wide), key=lambda q: q[2][0])
                narrow = [q for q in P if q[1] != b.wide]
                if drivers[narrow[0][0]]:
                    roles[b.id] = "demux"
                    settle(b, narrow, wide)
                elif all(drivers[q[0]] for q in wide):
                    roles[b.id] = "mux"
                    settle(b, wide, narrow)
                else:
                    continue
            else:
                free = [q for q in P if not drivers[q[0]]]
                if not free:
                    free = [q for q in P if q[1] == "right" and q[0] in shared]
                if len(free) > 1 and down(free) and down(free)[0][1] == "bottom":  # READINGS["downward"]: both outputs
                    settle(b, [q for q in P if q not in free], free)
                elif len(free) <= 1:
                    settle(b, [q for q in P if q not in free], free)
                else:
                    continue
            todo.remove(b)
        if len(todo) == before:
            raise ValueError(f"no direction for the blocks {[b.id for b in todo]}")
    missing = []
    for b in d.blocks:
        n_in = 2 if b.kind == "out_add" or b.kind == "mux" else 1
        if len(io[b.id]["in"]) < n_in:
            missing.append((b.id, "input"))
        if not io[b.id]["out"]:
            missing.append((b.id, "output"))
    return Netlist(d, pieces, nets, io, dict(drivers), inputs, roles, missing)


# ---------------------------------------------------------------------------------------------------------------
# the shift-and-add trees
# ---------------------------------------------------------------------------------------------------------------
def multiples(nl: Netlist) -> dict[int, int]:
    """``{adder id: c}`` for the inner adders: the output is ``c`` times the operand if every multiplexer (and every
    demultiplexer) in front of the tree delivers the same operand."""
    kind = {b.id: b for b in nl.drawing.blocks}
    memo: dict[int, int] = {}

    def net(k):
        total = 0
        for b, _ in nl.drivers.get(k, []):
            total += 1 if b < 0 or kind[b].wide else block(b)
        return total

    def block(i):
        if i not in memo:
            b = kind[i]
            memo[i] = sum(net(k) for k in nl.pins[i]["in"]) << (b.shift if b.kind == "shift" else 0)
        return memo[i]

    return {b.id: block(b.id) for b in nl.drawing.blocks if b.kind == "add"}


def trees(nl: Netlist) -> dict[int, int]:
    """The roots of the shift-and-add trees: ``multiples`` of the adders whose output leaves the tree (it feeds a
    multiplexer, a demultiplexer, an output adder or a further shift, or is left open)."""
    kind = {b.id: b.kind for b in nl.drawing.blocks}
    sinks = defaultdict(set)
    for i, p in nl.pins.items():
        for k in p["in"]:
            sinks[k].add(kind[i])
    out = {}
    for i, c in multiples(nl).items():
        seen = set().union(*(sinks[k] for k in nl.pins[i]["out"])) if nl.pins[i]["out"] else {"open"}
        if seen != {"add"}:
            out[i] = c
    return out


def operands(nl: Netlist) -> dict[int, dict[int, int]]:
    """``{adder id: {net: weight}}`` for the last adder of every tree: its output is the sum of weight x value over the nets.

    The nets are those that a switch or a line of the input commutator drives.  A tree with one net multiplies one operand
    by exactly ``trees(nl)[id]``.  In a tree with several nets the shifted copies come through different switches; there
    ``trees(nl)[id]`` is the sum of the weights, the multiple that is formed when all of them carry the same operand.
    """
    kind = {b.id: b for b in nl.drawing.blocks}

    def weights(i, scale):
        out = Counter()
        for k in nl.pins[i]["in"]:
            source = [b for b, _ in nl.drivers.get(k, [])]
            if any(b < 0 or kind[b].wide for b in source):
                out[k] += scale
            for b in source:
                if b >= 0 and not kind[b].wide:
                    out += weights(b, scale << (kind[b].shift if kind[b].kind == "shift" else 0))
        return out

    return {i: dict(weights(i, 1)) for i in trees(nl)}
