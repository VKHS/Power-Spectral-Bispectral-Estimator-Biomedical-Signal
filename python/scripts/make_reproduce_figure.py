"""The figure of ``REPRODUCE.md``: what one complete run of ``make reproduce`` computes, what came out again, and how long it took.

Drawn from ``reproduce/report.json``, the report of the last complete run, and from the list of steps in ``_steps.py``.  It is laid out for
the width of a page on GitHub and is not one of the numbered sheets.  Writes ``docs/figures/reproduction.svg`` and ``.png``."""
from __future__ import annotations

import json
from collections import Counter

from _common import FIGS, ROOT
from _steps import PARTS, STEPS, step_of
from reproduce import repository_files

from btpsd.viz import GRID, INK, PAL, Diagram, tint

from matplotlib.patches import Rectangle  # after btpsd.viz, which chooses the backend

REPORT = ROOT / "reproduce" / "report.json"
W, H = 112.0, 196.0
PART_COLOUR = {"model": "blue", "verilog": "aqua", "hardware": "orange", "recordings": "magenta", "tests": "violet", "paper": "green"}
#: outcome -> (colour, words of the legend)
SQUARE = {"identical": (PAL["blue"], "identical, byte for byte"), "same content": ("#9ec5f4", "same content: same pixels, or all but run times"),
          "rounding": (PAL["yellow"], "equal up to the last digit"), "different": (PAL["red"], "different")}
GROUPS = {"hardware": "hardware runs", "recordings": "recordings", "verilog": "simulation", "inputs": "vectors, data", "results": "experiments",
          "sheets": "figure sheets, SVG and PNG", "plots": "large single plots", "page": "tags, page", "documents": "documents",
          "paper": "article"}
ROWS = (("hardware", "recordings", "inputs", "results", "verilog"), ("sheets", "plots", "page", "documents", "paper"))


def group_of(f: dict) -> str:
    """The group of squares that a file belongs to."""
    name, part = f["file"], {s.name: s.part for s in STEPS}.get(f["step"], "model")
    if part != "model":
        return part
    if f["step"] == "documents":
        return "documents"
    if name.startswith("docs/figures/fig"):
        return "sheets"
    if "/panels/" in name:
        return "plots"
    if name.startswith("docs/"):
        return "page"
    return "results" if name.startswith("results/") else "inputs"


def duration(seconds: float) -> str:
    m = seconds / 60
    return f"{m / 60:.1f} hours" if m >= 90 else f"{m:.0f} minutes" if m >= 1.5 else "1 minute" if m >= 0.75 else f"{seconds:.0f} seconds"


def flow(D: Diagram, top: float, n: Counter, r: dict) -> None:
    """(a): sources, steps, results, drawings, and the comparison at the end."""
    h, gap, fs = 11.6, 2.7, 8.6
    x1, w1, x2, w2, x3, w3 = 3.6, 26.5, 34.6, 41.5, 80.6, 25.5
    ys = [top - h - i * (h + gap) for i in range(4)]
    by_hand = [f for f in repository_files() if f.endswith(".v") and step_of(f) is None]
    modules, benches = (sum(f.startswith(p) for f in by_hand) for p in (("rtl/", "modelcomposer/hdl/"), "tb/"))
    verilog = D.box(x1, ys[1], w1, 2 * h + gap, f"Verilog\n{modules} modules and\n{benches} testbenches,\nwritten by hand", kind="compute", fs=fs)
    recordings = D.box(x1, ys[2], w1, h, "Public recordings\n5 sources, 1 GB,\neach file by its SHA-256", kind="free", fs=fs - 0.6)
    python = D.box(x1, ys[3], w1, h, "Python model\nscripts with\nfixed seeds", kind="memory", fs=fs)
    steps = [D.box(x2, y, w2, h, t, kind=k, fs=f) for y, k, f, t in (
        (ys[0], "compute", fs, "Simulate\n9 testbenches in two simulators,\n25 configurations, 1 to 9 segments"),
        (ys[1], "rom", fs, "Synthesise, route, count\nYosys, nextpnr, gate level,\nclock cycles, switching activity"),
        (ys[2], "free", fs, "Fetch, check, evaluate\nten experiments on 5907 records,\nthe Verilog on ten signals"),
        (ys[3], "memory", fs, "Compute\nvectors, synthetic data, accuracy,\nhigher orders"))]
    results = [D.box(x3, y, w3, h, f"{n[g]} files\n{t}" if n[g] else "Not in this run", kind=k, fs=fs) for y, g, k, t in (
        (ys[0], "verilog", "compute", "cycle traces,\nstate and cycle counts"), (ys[1], "hardware", "rom", "area, timing, activity,\nreports of the tools"),
        (ys[2], "recordings", "free", "excerpts and\nresult tables"), (ys[3], "own", "memory", "vectors, data,\nresult tables"))]
    D.arrow([(verilog.x + w1, steps[0].l[1]), steps[0].l])
    D.arrow([(verilog.x + w1, steps[1].l[1]), steps[1].l])
    D.arrow([recordings.r, steps[2].l])
    D.arrow([python.r, steps[3].l])
    for s, q in zip(steps, results):
        D.arrow([s.r, q.l])
    y = ys[3] - 6.4 - h
    x = x3 + w3 + 1.9  # everything flows into the drawings and the documents, and all of it into the comparison
    for q in results:
        D.arrow([q.r, (x, q.r[1])], head=False)
    D.arrow([(x, results[0].r[1]), (x, ys[3] - 3.0), (x3 + w3 / 2, ys[3] - 3.0), (x3 + w3 / 2, y + h)])
    draw = D.box(x2 + 13.5, y, x3 + w3 - x2 - 13.5, h, f"Draw and write\n{n['sheets'] // 2} figure sheets, {n['plots']} large plots, tags, the page,\n"
                 f"{sum(r['emptied'].values())} tables and lists in {len(r['emptied'])} documents", kind="memory", fs=fs)
    came = sum(n[k] for k in ("identical", "same content", "rounding"))
    end = D.box(x1, y, x2 + 7.0 - x1, h, f"Compare with the stored files\n{came} of {n['all']} came out again,\npictures pixel by pixel", kind="control", fs=fs)
    D.arrow([draw.l, end.r])


def squares(D: Diagram, top: float, files: list[dict]) -> None:
    """(b): one square per file, eight in a column."""
    pitch, side, tall = 2.2, 1.8, 8
    for r, row in enumerate(ROWS):
        x, y = 4.0, top - r * (tall * pitch + 8.6)
        for g in row:
            fs = sorted((f for f in files if group_of(f) == g), key=lambda f: f["file"])
            if not fs:  # the report of a run without this part
                continue
            width = max(1, -(-len(fs) // tall)) * pitch
            wide = width > 28
            D.text(x, y + 1.0, str(len(fs)), fs=11.0, color=INK, ha="left", va="bottom", bold=True)
            D.text(x + (1.45 * len(str(len(fs))) + 0.9 if wide else 0), y + (1.1 if wide else 3.7), GROUPS[g], fs=7.8, ha="left", va="bottom")
            for i, f in enumerate(fs):
                D.ax.add_patch(Rectangle((x + (i // tall) * pitch, y - (i % tall + 1) * pitch + (pitch - side)), side, side,
                                         fc=SQUARE.get(f["outcome"], SQUARE["different"])[0], ec="none", zorder=3))
            x += max(width, 9.6) + 3.2


def legend(D: Diagram, y: float, n: Counter) -> None:
    x = 4.0
    for k, (fill, words) in SQUARE.items():
        count = n[k] if k != "different" else sum(n[q] for q in ("different", "missing", "additional"))
        if count or k == "different":
            D.ax.add_patch(Rectangle((x, y), 1.8, 1.8, fc=fill, ec="none", zorder=3))
            D.text(x + 2.7, y + 0.9, f"{count} {words}", fs=7.8, ha="left")
            x += 6.6 + 0.88 * len(f"{count} {words}")


def times(D: Diagram, x: float, top: float, w: float, r: dict) -> None:
    """(c): the parts as bars, each step a piece."""
    parts = [p for p in PARTS if p in r["parts"]]
    total = {p: sum(s["seconds"] for s in r["steps"] if s["part"] == p) for p in parts}
    longest = max(total.values())
    pitch = min(6.0, 31.0 / len(parts))
    h = 0.72 * pitch
    for i, p in enumerate(parts):
        y, at, colour = top - h - i * pitch, x, PAL[PART_COLOUR.get(p, "blue")]
        D.text(x - 1.5, y + h / 2, p, fs=8.8, color=INK, ha="right")
        for k, s in enumerate(s for s in r["steps"] if s["part"] == p):
            ww = w * s["seconds"] / longest
            D.ax.add_patch(Rectangle((at, y), ww, h, fc=tint(colour, 0.35 if k % 2 else 0.0), ec="#ffffff", lw=0.6, zorder=3))
            if ww > 1.0 * len(s["name"]):
                D.text(at + ww / 2, y + h / 2, s["name"], fs=7.0, color=INK if k % 2 or p == "recordings" else "#ffffff")
            at += ww
        D.text(at + 1.3, y + h / 2, duration(total[p]), fs=8.4, color=INK, ha="left")
    D.ax.plot([x, x], [top - pitch * len(parts) + pitch - h - 0.8, top + 0.8], color=GRID, lw=0.8, zorder=1)


def main() -> None:
    r = json.loads(REPORT.read_text(encoding="utf-8"))
    files = r["files"]
    n = Counter(f["outcome"] for f in files) + Counter(group_of(f) for f in files)
    n["all"], n["own"] = len(files), n["inputs"] + n["results"]
    parts = r["parts"] if set(PARTS) - {"paper"} - set(r["parts"]) else ["all", *(p for p in r["parts"] if p == "paper")]
    parts = parts[0] if len(parts) == 1 else f'"{" ".join(parts)}"'
    D = Diagram(W, H, "Everything again, from the sources", subtitle=f"make reproduce PARTS={parts}, {r['started'][:10]}: every generated file is deleted first, "
                "computed again and compared with the stored one")
    D.card(1.5, 106.0, W - 3.0, 81.5)
    D.panel(3.6, 184.0, "(a)", "What is computed, and from what", fs=10.0)
    flow(D, 180.4, n, r)
    D.card(1.5, 42.0, W - 3.0, 62.0)
    D.panel(3.6, 100.6, "(b)", f"One square for each of the {len(files)} files", fs=10.0)
    squares(D, 91.0, files)
    legend(D, 44.2, n)
    D.card(1.5, 1.5, W - 3.0, 38.5)
    busy = f", up to {r['at_once']} parts at the same time" if r.get("at_once", 1) > 1 else ""
    D.panel(3.6, 36.6, "(c)", f"How long the parts took, one piece per step ({r['machine']['cores']} processors{busy})", fs=10.0)
    times(D, 19.0, 33.0, 70.0, r)
    D.save(FIGS / "reproduction")


if __name__ == "__main__":
    main()
