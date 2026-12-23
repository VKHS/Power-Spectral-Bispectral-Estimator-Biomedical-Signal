"""Second reading of the paper: its ten tables and Fig. 17, compared with the copies in ``data/``, cell by cell and pixel by pixel.

    pip install pymupdf
    python python/scripts/check_paper_data.py path/to/paper.pdf

The files in ``data/`` were written with pdfplumber (``extract_paper_tables.py``, ``extract_paper_fig17.py``) or typed in.
This script does not use them to find anything: it reads the PDF with another library (MuPDF) and with rules of its own.

* A table row is the set of words at one height.  Its columns are found from the positions of the words in the header, so a
  number that stands one column further to the right is a difference, too.
* Fig. 17 is rendered at 12 pixels per point.  The wires of ``data/paper_fig17_wires.csv`` are drawn at the same scale, the
  areas of the blocks are left out, and every pixel of the one picture must have a pixel of the other next to it.

The PDF is not part of the repository.  The exit status is 1 if anything differs.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict

import numpy as np
from _common import DATA, ROOT  # noqa: F401  (puts python/ on the path)

from btpsd import paperdata as P

EMPTY = "-–—−"  # a dash of any length is an empty cell


def lines(page, tolerance: float = 2.0, x_max: float = 1e9) -> list[list[tuple[float, float, str]]]:
    """The words of a page as lines from top to bottom, each a list of ``(left, right, text)`` from left to right."""
    out: list[tuple[float, list]] = []
    for x0, y0, x1, y1, text, *_ in sorted(page.get_text("words"), key=lambda w: w[1] + w[3]):
        y = (y0 + y1) / 2
        if x0 > x_max:
            continue
        if not out or y - out[-1][0] > tolerance:
            out.append((y, []))
        out[-1][1].append((x0, x1, text))
    return [sorted(words) for _, words in out]


def caption_page(pdf, n: int):
    """The page on which ``Table n`` stands alone at the start of a line."""
    for page in pdf:
        if re.search(rf"(?m)^\s*Table {n}\s*$", page.get_text()):
            return page
    raise LookupError(f"Table {n} not found")


def number(text: str):
    return float(text.replace(",", "")) if re.fullmatch(r"[\d,]*\.?\d+", text) else text


def registers(pdf, n: int, clocks: range) -> dict[str, dict[int, int | None]]:
    """Table 1 or 2: every number under the clock whose header it is centred on."""
    rows = lines(caption_page(pdf, n), tolerance=1.2)
    head = next(r for r in rows if set(clocks) <= {int(t) for _, _, t in r if t.isdigit()})
    centre = {int(t): (a + b) / 2 for a, b, t in head if t.isdigit()}
    out = {}
    for row in rows:
        names = [t for _, _, t in row if re.fullmatch(r"R\d+", t)]
        if len(names) != 1:
            continue
        cells = {}
        for a, b, t in row:
            clock = min(clocks, key=lambda c: abs(centre[c] - (a + b) / 2))
            if t != names[0] and abs(centre[clock] - (a + b) / 2) < 14:
                assert clock not in cells, f"two entries for {names[0]} at clock {clock}"
                cells[clock] = None if t in EMPTY else number(t)
        out[names[0]] = cells
    return out


def rotations(pdf) -> list[tuple[str, tuple[float, ...]]]:
    """Table 6: angle label and the twelve numbers of every row, over all its pages; a missing factor of j is 1.

    Where an angle does not fit on one line, its denominator stands alone on the line below."""
    row = re.compile(r"(\d+)\s*\+\s*j\s?(\d*)\s+(\d\.\d+|0)" + r"\s+(\d+)" * 8 + r"\s+([\d.]+)")
    out = []
    for page in pdf:
        if not re.search(r"Appro\. angle|Table 6", page.get_text()):
            continue
        text = [" ".join(t for _, _, t in words) for words in lines(page)]
        for line, below in zip(text, [*text[1:], ""]):
            if m := row.search(line):
                label = re.sub(r"\s", "", line[:m.start()]).replace("𝜋", "π") + (below if line[:m.start()].rstrip().endswith("/") else "")
                out.append((label, tuple(float(v or 1) for v in m.groups())))
    return out


def columns(row, heads: dict[str, float], reach: float = 9.0) -> dict[str, object]:
    """The words of a row under the headers they are left-aligned with."""
    out = {}
    for a, _, t in row:
        name = min(heads, key=lambda h: abs(heads[h] - a))
        if abs(heads[name] - a) < reach:
            assert name not in out, (name, t)
            out[name] = number(t)
    return out


def compare(got: dict, want: dict) -> tuple[int, list[str]]:
    """Number of cells compared and the differences, also for cells that only one side has."""
    return len(want), [f"{k}: PDF {got.get(k, 'nothing')!r}, data {want.get(k, 'nothing')!r}"
                       for k in sorted(set(got) | set(want), key=str) if got.get(k, "nothing") != want.get(k, "nothing")]


def tables(pdf):
    """``(name, cells compared, differences)`` for every table."""
    for n, clocks, stored in ((1, range(16), P.table1()), (2, range(8, 23), P.table2())):
        flat = lambda t: {(r, c): t[r].get(c, "nothing") for r in t for c in clocks}  # noqa: E731
        yield f"Table {n}", *compare(flat(registers(pdf, n, clocks)), flat(stored))

    def two_lines(n: int, first: str, second: str) -> dict:
        """A table of two lines, names above values: ``{name: value}``."""
        rows = [" ".join(t for _, _, t in r) for r in lines(caption_page(pdf, n))]
        i = next(i for i, r in enumerate(rows) if r.startswith(first))
        assert rows[i + 1].startswith(second), rows[i + 1]
        a, b = rows[i][len(first):].split(), rows[i + 1][len(second):].split()
        assert len(a) == len(b), (a, b)
        return dict(zip(a, map(number, b)))

    yield "Table 3", *compare(two_lines(3, "FD filter taps", "SNR"), {str(k): v for k, v in P.table3().items()})
    yield "Table 4", *compare(two_lines(4, "Windowing", "F. response significant taps"), P.table4())

    rows = [[t for _, _, t in r] for r in lines(caption_page(pdf, 5))]
    i = next(i for i, r in enumerate(rows) if r == ["n", *"01234567"])
    got = {(name, n): t for name, r in (("tg", rows[i + 1]), ("angle", rows[i + 2])) for n, t in enumerate(r[-8:])}
    with (DATA / "paper_table5_dyadic_micro_rotations.csv").open(newline="", encoding="utf-8") as f:
        stored = [(int(r["n"]), r["printed_tg_wi"], r["printed_angle_token"]) for r in csv.DictReader(f)]
    yield "Table 5", *compare(got, {("tg", n): a for n, a, _ in stored} | {("angle", n): b for n, _, b in stored})

    keys = ("a", "b", "err", "n_mux", "n_add", "shift_size", "shift_num", "mem_buf", "r_n_add", "r_shift_size", "r_shift_num", "r_radius")
    got = {(n, k): v for n, (label, values) in enumerate(rotations(pdf), 1) for k, v in zip(("angle", *keys), (label, *values))}
    yield "Table 6", *compare(got, {(r["row"], k): float(r[k]) if k != "angle" else r["label"].replace(" ", "")
                                    for r in P.table6_printed() for k in ("angle", *keys)})

    yield "Table 7", *compare(two_lines(7, "Biomedical Signal", "Data code of the Test-bench"), P.table7())

    rows = lines(caption_page(pdf, 8))
    head = next(r for r in rows if r[0][2] == "Method")
    name = {"Radix-2/8": "Radix-2/8 FFT estimator", "Unrolled": "Unrolled CORDIC estimator", "Single": "Single CORDIC estimator",
            "Proposed": "Proposed hardware"}
    heads = {name.get(t, t): a for a, _, t in head if t in name or t.startswith("[")}
    got, signal = {}, None
    for r in rows[rows.index(head) + 1:]:
        if re.fullmatch(r"E[EOM]G-\d", r[0][2]):
            signal, window = r[0][2], 0
        elif signal is None or len(r) < 11 or not all(isinstance(number(t), float) for _, _, t in r):
            continue
        for method, v in columns([w for w in r if w[2] != signal], heads).items():
            got[signal, ("Rectangular", "Hamming", "Hann", "Blackman")[window], method] = v
        window += 1
    yield "Table 8", *compare(got, {(r["signal"], r["window"], r["method"]): r["sqnr_db"] for r in P.table8() if r["sqnr_db"] is not None})

    keys, got = ("dsp", "lut", "ff", "throughput_msps", "R", "freq_mhz", "power_mw", "latency_cycles", "pdp"), {}
    for r in (" ".join(t for _, _, t in r) for r in lines(caption_page(pdf, 9))):
        if m := re.fullmatch(r"(\[\d+\]|.*Estimator.*?) (\d+) (\d+) (\d+) (\d+) \(([\d.]*)R\) (\d+) (\d+) (\d+) ([\d,]+)", r):
            got.update({(m.group(1), k): number(v) for k, v in zip(keys, m.groups()[1:])})
    yield "Table 9", *compare(got, {(r["method"], k): float(r[k]) for r in P.table9() for k in keys})

    got, signal = {}, None
    for r in lines(caption_page(pdf, 10), x_max=290):
        words = [t for _, _, t in r]
        if re.fullmatch(r"E[EOM]G-\d", words[0]):
            signal = words.pop(0)
        if signal and len(words) == 6 and words[0] in "123":
            got.update({(signal, int(words[0]), wl): number(v) for wl, v in zip((10, 12, 14, 16, 18), words[1:])})
    yield "Table 10", *compare(got, {(r["signal"], r["case"], r["wl"]): r["sqnr_db"] for r in P.table10()})


def network(pdf, data=DATA, scale: float = 12.0, reach: int = 4) -> tuple[int, int, list[str]]:
    """Fig. 17: pixels of the print and of the drawn wires, and the pieces that have no counterpart within ``reach`` pixels."""
    import pymupdf
    from PIL import Image, ImageDraw
    from scipy import ndimage as nd

    x0, y0 = 329.53, 218.70  # origin of the stored coordinates on the page, in points
    page = next(p for p in pdf if "Fig. 17." in p.get_text() and len(p.get_drawings()) > 300)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=pymupdf.Rect(x0 - 3, y0 - 2.5, x0 + 210, y0 + 473), colorspace=pymupdf.csGRAY)
    ink = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width] < 140

    def at(x, y):
        return (x + x0) * scale - pix.x, (y + y0) * scale - pix.y

    blocks, wires = (Image.new("L", (pix.width, pix.height), 0) for _ in range(2))
    draw = ImageDraw.Draw(blocks)
    with (data / "paper_fig17_blocks.csv").open(newline="", encoding="utf-8") as f:
        for b in csv.DictReader(f):
            a, c, d, e = (float(b[k]) for k in ("x0", "y0", "x1", "y1"))
            draw.rectangle([*at(a - 0.35, c - (3.0 if b["kind"] == "out_reg" else 0.35)), *at(d + 0.4, e + 0.35)], fill=255)  # Re and Im stand above
    draw = ImageDraw.Draw(wires)
    with (data / "paper_fig17_wires.csv").open(newline="", encoding="utf-8") as f:
        for w in csv.DictReader(f):
            points = [at(*map(float, q.split())) for q in w["points"].split(";")]
            if w["kind"] == "dot":
                (x, y), = points
                draw.ellipse([x - 3.2, y - 3.2, x + 3.2, y + 3.2], fill=255)
            else:
                draw.line(points, fill=255, width=4)
    free = np.array(blocks) == 0
    free[:, :int(at(0, 0)[0]) + 3] = free[:, int(at(206.9, 0)[0]):] = False  # only what lies between the two commutators
    drawn = np.array(wires) > 0
    around = np.ones((3, 3), bool)
    pieces = []
    for text, here, there in (("printed, not in data/", ink & free, drawn), ("in data/, not printed", drawn & free, ink)):
        label, _ = nd.label(here & ~nd.binary_dilation(there, around, iterations=reach), around)
        for s in nd.find_objects(label):
            size = max(s[0].stop - s[0].start, s[1].stop - s[1].start) / scale
            if size > 0.6:
                pieces.append(f"{text}: {size:.1f} pt long at x = {(s[1].start + pix.x) / scale - x0:.1f}, y = {(s[0].start + pix.y) / scale - y0:.1f}")
    return int((ink & free).sum()), int((drawn & free).sum()), pieces


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    import pymupdf

    pdf = pymupdf.open(sys.argv[1])
    wrong = 0
    for name, cells, different in tables(pdf):
        print(f"{name:8s} {cells:5d} cells compared, {len(different)} different")
        for text in different[:20]:
            print("   ", text)
        wrong += len(different)
    printed, drawn, pieces = network(pdf)
    print(f"Fig. 17  {printed} printed and {drawn} drawn pixels of the wires compared, {len(pieces)} pieces without a counterpart")
    for text in pieces[:20]:
        print("   ", text)
    return 1 if wrong or pieces else 0


if __name__ == "__main__":
    sys.exit(main())
