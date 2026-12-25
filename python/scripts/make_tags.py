"""Large artifact tags for the top of the README: one card per artifact of the repository, linked to it.

    python python/scripts/make_tags.py           # docs/figures/tags/*.svg and the block between the marks in README.md
    python python/scripts/make_tags.py --check   # exit 1 if a tag or the block is out of date

Every number on a tag is counted from the files of the repository when the tag is drawn (:func:`facts`);
``python/tests/test_tags.py`` counts again.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from _common import FIGS, RESULTS, ROOT

TAGS = FIGS / "tags"
BLOCK = re.compile(r"(<!-- artifact-tags -->\n).*?(<!-- /artifact-tags -->)", re.S)
W, H = 8.6, 2.05  # inches; shown at half the width of the README column


def _rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _n(v: int) -> str:
    return f"{v:,}".replace(",", " ") if v >= 10000 else str(v)


def facts() -> dict[str, int]:
    """What the tags state, counted from the files."""
    import _environment as E
    import run_rtl_matrix as M
    from btpsd import compare, smoke, synthetic
    from btpsd import recordings as R

    rtl, sqnr = _rows(RESULTS / "rec_rtl.csv"), _rows(RESULTS / "rec_sqnr_records.csv")
    matrix, segments = _rows(RESULTS / "rtl_config_matrix.csv"), _rows(RESULTS / "rtl_segment_counts.csv")
    again = json.loads((ROOT / "reproduce" / "report.json").read_text(encoding="utf-8"))
    assert all(r["result"] == "PASS" for r in rtl + matrix + segments) and len(matrix) == len(M.configurations())
    assert again["result"] == "reproduced" and all(f["outcome"] in compare.GOOD for f in again["files"])
    return {
        "testbenches": len(list((ROOT / "tb").glob("tb_*.v"))),
        "rtl_runs": len(rtl) + len(matrix) + len(segments),
        "recorded_words": sum(int(r["words_checked"]) for r in rtl),
        "records": len(sqnr),
        "sources": len(R.SOURCES),
        "excerpts": len(R.excerpts()),
        "sheets": len(list(FIGS.glob("fig*.png"))),
        "panels": len(json.loads((FIGS / "panels" / "manifest.json").read_text(encoding="utf-8"))),
        "synthetic": len(synthetic.RECORDS),
        "vectors": len(list((ROOT / "sim" / "vectors").glob("*.mem"))),
        "smoke": sum(not m["optional"] for _, _, m in smoke.CHECKS),
        "synth": len(_rows(RESULTS / "hw_synth_xc7.csv")),
        "pnr": len(_rows(RESULTS / "hw_pnr_ecp5.csv")),
        "tables": len(list(RESULTS.glob("*.csv"))),
        "paper_figures": len(list((ROOT / "docs" / "paper_figures").glob("paperfig*.*"))),
        "reproduced": len(again["files"]),
        "fixed": len([p for p in E.locked() if p != "colorama"]) + len(json.loads(E.FACTS.read_text(encoding="utf-8"))["programs"]),
        "guides": len([p for p in (ROOT / "docs").glob("*.md") if p.name != "README.md"]),
        "films": len(list((ROOT / "docs" / "films").glob("*_light.svg"))),
    }


@dataclass(frozen=True)
class Tag:
    name: str
    number: str
    unit: str
    title: str
    text: tuple[str, str]
    link: str
    colour: str


def tags(f: dict[str, int]) -> list[Tag]:
    return [
        Tag("recordings", _n(f["records"]), "recorded signals", "Public recordings", ("EEG, EOG, EMG, ECG and sleep from five sources;", f"{f['excerpts']} excerpts included, checksums for the rest"), "docs/RECORDINGS.md", "blue"),
        Tag("experiments", "8", "questions to recordings", "Experiments", ("closed eyes, imagined movements, sleep,", "a tiring muscle, gestures, the heartbeat"), "#experiments-on-recorded-signals", "orange"),
        Tag("reproduce", str(f["reproduced"]), "files come out again", "Reproducible", ("one command deletes every result and figure,", "computes it again and compares it"), "REPRODUCE.md", "green"),
        Tag("environment", str(f["fixed"]), "versions fixed", "Frozen environment", ("Docker or Codespaces: Ubuntu 24.04, Yosys,", "nextpnr, two simulators, Python packages"), "reproduce/", "violet"),
        Tag("verilog", str(f["rtl_runs"]), "simulated configurations", "Verilog, bit for bit", (f"two top levels, {f['testbenches']} testbenches, two simulators;", f"{_n(f['recorded_words'])} words on recordings, none differs"), "rtl/", "aqua"),
        Tag("hardware", str(f["synth"]), "synthesised configurations", "Hardware runs", (f"Yosys and nextpnr: area, {f['pnr']} routed runs, timing,", "clock cycles and switching activity"), "docs/HARDWARE.md", "orange"),
        Tag("synthetic", str(f["synthetic"]), "synthetic records", "Data with known answers", ("coupled and uncoupled signals, references", "and golden outputs for third and fourth order"), "data/synthetic/", "yellow"),
        Tag("vectors", str(f["vectors"]), "vector files", "Golden vectors", ("inputs and expected words of every block", "for your own simulator or board"), "sim/vectors/", "aqua"),
        Tag("smoke", str(f["smoke"]), "checks, one command", "Smoke test", ("make smoke: sources, models, data sets,", "the paper's tables, testbenches, figures"), "python/btpsd/smoke.py", "red"),
        Tag("figures", str(f["sheets"]), "figure sheets", "Figures", (f"PNG and SVG, and {f['panels']} large single plots;", f"the paper's {f['paper_figures']} figures with their counterparts"), "docs/figures/", "magenta"),
        Tag("guides", str(f["guides"]), "guides", "Explanations", (f"{f['films']} films; the FFT, the estimator, the", "trispectrum, hardware, recordings, the paper"), "docs/", "blue"),
        Tag("results", str(f["tables"]), "result tables", "Results with provenance", ("CSV files with versions and SHA-256;", "the model's are computed again on every push"), "results/", "aqua"),
    ]


def draw(t: Tag, folder: Path) -> Path:
    from matplotlib.patches import FancyBboxPatch, Rectangle

    from btpsd import viz

    plt, ink = viz.plt, viz.INK
    col = viz.PAL[t.colour]
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    box = FancyBboxPatch((0.05, 0.05), W - 0.10, H - 0.10, boxstyle="round,pad=0,rounding_size=0.16", fc="#ffffff", ec="none")
    ax.add_patch(box)
    left = Rectangle((0, 0), 2.95, H, fc=viz.tint(col, 0.80), ec="none")
    bar = Rectangle((0, 0), 0.24, H, fc=col, ec="none")
    for r in (left, bar):
        ax.add_patch(r)
        r.set_clip_path(box)
    ax.add_patch(FancyBboxPatch((0.05, 0.05), W - 0.10, H - 0.10, boxstyle="round,pad=0,rounding_size=0.16", fc="none", ec=col, lw=2.2))
    ax.text(1.60, 1.19, t.number, fontsize=43 if len(t.number) < 6 else 36, fontweight="bold", color=ink, ha="center", va="center")
    ax.text(1.60, 0.42, t.unit, fontsize=13.5, color=ink, ha="center", va="center")
    ax.text(3.22, 1.68, "ARTIFACT", fontsize=10.5, fontweight="bold", color=viz.INK2, ha="left", va="center")
    ax.text(3.22, 1.27, t.title, fontsize=24, fontweight="bold", color=ink, ha="left", va="center")
    for i, line in enumerate(t.text):
        ax.text(3.22, 0.78 - 0.34 * i, line, fontsize=15.5, color=viz.INK2, ha="left", va="center")
    for x in ax.texts:  # where Inter is not installed, another typeface takes its place, often a wider one
        centred = x.get_ha() == "center"
        room = (2 * (2.95 - 1.60) if centred else W - 0.15 - 3.22) * fig.dpi
        x.set_fontsize(x.get_fontsize() * min(1.0, room / x.get_window_extent().width))
    out = folder / f"tag_{t.name}.svg"
    viz.write_picture(out, viz.render(fig, "svg", transparent=True))
    plt.close(fig)
    return out


def block(all_tags: list[Tag]) -> str:
    """Two tags per row, each linked to its artifact."""
    cells = [f"<a href=\"{t.link}\"><img src=\"docs/figures/tags/tag_{t.name}.svg\" width=\"49%\" alt=\"{html.escape(alt(t))}\"></a>" for t in all_tags]
    return "\n<p>\n" + "\n".join(" ".join(cells[i:i + 2]) for i in range(0, len(cells), 2)) + "\n</p>\n\n"


def alt(t: Tag) -> str:
    return f"{t.title}: {t.number} {t.unit}; {' '.join(t.text)}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    readme = ROOT / "README.md"
    all_tags = tags(facts())
    old = readme.read_text(encoding="utf-8")
    new = BLOCK.sub(lambda m: m.group(1) + block(all_tags) + m.group(2), old)
    if a.check:
        stale = [] if new == old else ["README.md"]
        with tempfile.TemporaryDirectory() as tmp:
            stale += [t.name for t in all_tags if draw(t, Path(tmp)).stat().st_size == 0 or not (TAGS / f"tag_{t.name}.svg").is_file()]
        print("stale: " + (", ".join(stale) or "nothing"))
        return 1 if stale else 0
    TAGS.mkdir(parents=True, exist_ok=True)
    for t in all_tags:
        draw(t, TAGS)
    readme.write_text(new, encoding="utf-8")
    print(f"{len(all_tags)} tags in {TAGS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
