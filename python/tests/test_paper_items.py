"""Figs. 3 and 17 and Tables 1, 2 and 6 of the paper: the data, the rule, the netlist, the sheets fig46 to fig53 and the guide."""
from __future__ import annotations

import html
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from btpsd import crunet as X
from btpsd import paperdata
from btpsd import regseq as Q

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))

pytest.importorskip("matplotlib")
import make_paper_figures as F  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.text import Text  # noqa: E402

from btpsd import viz  # noqa: E402

GUIDE = (ROOT / "docs" / "ESTIMATOR_EXPLAINED.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
NOTES = (ROOT / "docs" / "PAPER_NOTES.md").read_text(encoding="utf-8")
STEMS = {"fig46": "fig46_estimator_explained", "fig47": "fig47_estimator_steps", "fig48": "fig48_register_arrays",
         "fig49": "fig49_register_timeline", "fig50": "fig50_cru_network", "fig51": "fig51_cru_rotation",
         "fig52": "fig52_table6_pairs", "fig53": "fig53_table6_cost"}


@pytest.fixture(scope="module")
def net():
    return X.netlist(X.load())


@pytest.fixture(scope="module")
def table6():
    return paperdata.table6_printed()


@pytest.fixture(scope="module")
def words():
    """Every string drawn on a sheet, as the scripts draw it today: ``{"fig46": Counter, ...}``."""
    out = {}
    for name, fn in F.SHEETS.items():
        seen = {}
        viz.SAVE_HOOK = lambda d, stem, seen=seen: seen.update(d=d, stem=stem)
        try:
            fn()
        finally:
            viz.SAVE_HOOK = None
        assert seen["stem"].name == STEMS[name]
        out[name] = Counter(t.get_text() for t in seen["d"].fig.findobj(Text) if t.get_text())
        plt.close(seen["d"].fig)
    return out


def _rows(section: str, header: str) -> list[list[str]]:
    """Cells of the first table under a heading of the guide whose header starts with ``header``."""
    text = GUIDE.split(section, 1)[1].split(f"\n| {header}", 1)[1]
    lines = [ln for ln in text.split("\n\n", 1)[0].split("\n")[2:]]
    return [[c.strip() for c in re.split(r"(?<!\\)\|", ln)[1:-1]] for ln in lines]


# ---------------------------------------------------------------------------------------------------------------
# Tables 1 and 2
# ---------------------------------------------------------------------------------------------------------------
def test_the_register_tables_follow_one_rule():
    for seq in (1, 2):
        off = {d["register"]: d for d in Q.deviations(seq)}
        assert not any(d["clock_off"] for d in off.values()), "every clock follows the rule"
        for r in Q.runs(seq):
            k, i = r["k"], r["i"]
            assert r["register"] == 64 * (seq - 1) + 8 * k + i
            assert r["first_clock"] == (i if seq == 1 else 8 + k)
            if r["second"] is None:
                assert seq == 2 and i == 7, "Table 2 ends before the last column is replaced"
            else:
                assert r["second_clock"] == (8 if seq == 1 else 16 + i)
            if r["register"] not in off:
                assert r["first"] == 64 * k + 8 * i
                assert r["second"] in (None, 4 * r["first"] + 1 if i else r["first"] + 1)


def test_the_guide_lists_every_printed_address_that_leaves_the_rule():
    listed = {}
    for table, regs, text in _rows("### 2.5", "Table | Registers"):
        ids = [int(v) for v in re.findall(r"`R(\d+)`", regs)]
        if "second group" in regs:
            for r, (printed, rule) in zip(ids, re.findall(r"(\d+) for (\d+)", text)):
                listed[(int(table), r, "second_off")] = int(printed) - int(rule)
            continue
        amount = int(re.match(r"(\d+) (?:lower|higher)", text).group(1)) * (-1 if "lower" in text else 1)
        lo, hi = ids[:2]
        for r in range(lo, hi + 1):
            listed[(int(table), r, "first_off")] = amount
        reg, printed, rule = re.search(r"`R(\d+)`: (\d+) for (\d+)", text).groups()
        run = {r["register"]: r for r in Q.runs(int(table))}[int(reg)]
        assert run["first"] == int(printed) and Q.first_group(run["k"], run["i"]) == int(rule)
        if "except" in text:
            reg, printed, rule = (int(v) for v in re.search(r"except `R(\d+)`: (\d+) for (\d+)", text).groups())
            listed[(int(table), reg, "first_off")] = printed - rule
    got = {(seq, d["register"], key): d[key] for seq in (1, 2) for d in Q.deviations(seq) for key in ("first_off", "second_off") if d[key]}
    assert listed == got
    assert {seq: len(Q.deviations(seq)) for seq in (1, 2)} == {1: 19, 2: 43}
    second = [r["second"] for seq in (1, 2) for r in Q.runs(seq) if r["second"]]
    assert "reach 2001 and 2017" in GUIDE and max(second[:64]) == 2001 and max(second[64:]) == 2017


def test_the_word_that_the_guide_follows():
    first, second = {r["register"]: r for r in Q.runs(1)}, {r["register"]: r for r in Q.runs(2)}
    a, b = first[19], second[83]
    assert (a["first"], a["first_clock"], a["k"], a["i"]) == (152, 3, 2, 3)
    assert (b["first"], b["first_clock"], b["second"], b["second_clock"]) == (152, 10, 609, 19)
    row = [r["first"] for r in second.values() if r["k"] == 2]
    others = "128, 136, 144, 160, 168, 176 and 184"
    assert [Q.first_group(2, i) for i in range(8) if i != 3] == [int(v) for v in re.findall(r"\d+", others)] and others in GUIDE
    assert {r["first_clock"] for r in second.values() if r["k"] == 2} == {10} and row[3] == 152
    assert "| 3 | leaves bank `M_3` and enters `R19` (Table 1) |" in GUIDE and "`R83` takes the word 609" in GUIDE
    assert (Q.runs(1)[19]["first"], Q.runs(1)[19]["second"], Q.runs(1)[19]["second_clock"]) == (152, 609, 8)  # section 6 of the guide


# ---------------------------------------------------------------------------------------------------------------
# Fig. 17
# ---------------------------------------------------------------------------------------------------------------
def test_the_drawing_of_fig17_is_complete():
    d = X.load()
    assert (len(d.blocks), len(d.wires), len(d.dots)) == (370, 556, 50)
    assert "370 blocks" in (ROOT / "data" / "README.md").read_text()
    n = Counter(b.kind for b in d.blocks)
    assert set(n) == {"mux", "demux", "shift", "reg", "add", "out_add", "out_reg", "out_demux"}, "no multiplier"
    assert max(b.shift for b in d.blocks) == 6 and "no shift is larger than 6 places" in GUIDE
    inv = X.inventory(d)
    keys = ("mux", "demux", "shift", "reg", "add", "out_add")
    for sec, *cells in _rows("### 3.2", "Section | MUX"):
        want = [n[k] for k in keys] if sec == "all" else [inv[int(sec)][k] for k in keys]
        assert [int(c) for c in cells] == want, sec
    assert n["out_reg"] == 2 * n["out_add"] == 2 * n["out_demux"]


def test_the_wires_of_fig17_join_to_a_netlist(net):
    kind = {b.id: b for b in net.drawing.blocks}
    assert len(net.inputs) == 52
    # two lines have more than one driver, both in section 4: the shared line, and the <<2 and <<1 that enter the adder of the 14
    several = sorted(sorted((kind[b].section, kind[b].kind, kind[b].shift) for b, _ in v) for v in net.drivers.values() if len(v) > 1)
    assert several == [[(4, "add", 0), (4, "add", 0), (4, "mux", 0)], [(4, "shift", 1), (4, "shift", 2)]]
    assert [(kind[b].section, kind[b].kind, what) for b, what in net.open_pins] == [
        (2, "out_add", "input"), (2, "add", "output"), (3, "mux", "input"), (4, "out_add", "input"), (4, "add", "output")]
    # the upright trapezoids: the kind in the data is the direction that the wires give
    upright = {b.id: b.kind for b in net.drawing.blocks if b.wide in ("top", "bottom")}
    assert upright == net.roles and len(upright) == 5
    # nothing feeds itself: every adder has a finite multiple
    assert all(0 < c < 512 for c in X.multiples(net).values())


def test_the_trees_form_the_multiples_that_the_guide_lists(net, table6):
    kind = {b.id: b for b in net.drawing.blocks}
    by = {s: set() for s in (1, 2, 3, 4)}
    for i, c in X.trees(net).items():
        by[kind[i].section].add(c)
    for sec, text in _rows("### 3.3", "Section | Multiples"):
        assert [int(v) for v in re.findall(r"\d+", text)] == sorted(by[int(sec)]), sec
    values = set().union(*by.values())
    known = {r[k] for r in table6 for k in "ab"}
    rest = sorted(values - known)
    assert len(values) == 24 and len(values & known) == 19
    assert "These are 24 different numbers, and 19 of them are coefficients `a` or `b` of Table 6" in GUIDE
    assert f"(the others are {', '.join(str(v) for v in rest[:-1])} and {rest[-1]})" in GUIDE
    assert "71 adders form 24 different multiples, 28 more join them" in README


def test_the_127_is_made_of_seven_copies_and_one_tree_can_feed_another(net):
    kind = {b.id: b for b in net.drawing.blocks}
    sinks = {}
    for i, p in net.pins.items():
        for k in p["in"]:
            sinks.setdefault(k, []).append(i)
    mult = X.multiples(net)
    root = next(i for i, c in mult.items() if c == 127)

    def leaves(i):
        out = []
        for k in net.pins[i]["in"]:
            for b, _ in net.drivers.get(k, []):
                out += leaves(b) if b >= 0 and kind[b].kind == "add" else [b]
        return out

    assert sorted((kind[b].kind, kind[b].shift) for b in leaves(root)) == [("reg", 0)] + [("shift", s) for s in range(1, 7)]
    def cone(i):
        """The blocks of a tree: everything in front of an adder up to the next switch."""
        out, todo = {i}, [i]
        while todo:
            for k in net.pins[todo.pop()]["in"]:
                for b, _ in net.drivers.get(k, []):
                    if b >= 0 and not kind[b].wide and b not in out:
                        out.add(b)
                        todo.append(b)
        return out

    # from the 3 of section 3 through switches only to the tree that forms 10: 3 x 10 = 30
    cones = {a: cone(a) for a in mult}
    found = set()
    for i, c in mult.items():
        if c == 3 and kind[i].section == 3:
            todo, seen = list(net.pins[i]["out"]), set()
            while todo:
                k = todo.pop()
                for b in set(sinks.get(k, [])) - seen:
                    seen.add(b)
                    if kind[b].wide:
                        todo += net.pins[b]["out"]
                    else:
                        found |= {mult[a] for a in mult if b in cones[a]}
    assert 10 in found and "the 3 and the 10 of section 3 make 30" in GUIDE


# ---------------------------------------------------------------------------------------------------------------
# Table 6
# ---------------------------------------------------------------------------------------------------------------
def test_the_example_rotation():
    e = F.example_rotation()
    r = e["row"]
    assert (r["row"], r["label"], e["a"], e["b"], r["r_radius"]) == (45, "45π/512", 25, 7, 26)
    z = complex(25, 7) * complex(300, 200)
    exact = complex(300, 200) * np.exp(1j * 45 * math.pi / 512)
    assert (e["re"], e["im"]) == (z.real, z.imag) == (6100, 7100)
    assert abs(complex(e["re_exact"], e["im_exact"]) - exact) < 1e-9
    assert f"gives {z.real / 26:.1f} + j{z.imag / 26:.1f}. The exact rotation is\n   {exact.real:.1f} + j{exact.imag:.1f}" in GUIDE
    off, length = abs(z / 26 - exact), abs(complex(300, 200))
    assert f"{off:.1f} off on a vector of length {length:.0f}, or {100 * off / length:.1f} %" in GUIDE
    assert f"or {math.degrees(e['angle']):.2f} degrees" in GUIDE and f"It points to {math.degrees(e['pair_angle']):.2f} degrees, " in GUIDE
    assert f"{abs(e['angle'] - e['pair_angle']):.3f} rad away" in GUIDE and f"= {e['length']:.2f}`" in GUIDE
    inside = {(a, b) for a in range(1, 25) for b in range(1, 12) if abs(math.atan2(b, a) - e["angle"]) <= 0.01}
    assert {(7, 2), (11, 3)} <= inside
    assert (r["n_mux"], r["n_add"], r["shift_size"], r["shift_num"], r["mem_buf"], r["r_n_add"], r["r_shift_size"], r["r_shift_num"]) == (4, 3, 13, 3, 2, 4, 20, 7)
    cells = {name: val for name, _, val in _rows("### 4.1", "Column | Meaning")}
    assert [cells[k] for k in ("Number of MUXs", "Number of Adder", "Shifting size", "Shifting Number", "Memory Buffer Number",
                               "Radius scale: Adders, Shifting size, Number", "Appr. Radius size")] == ["4", "3", "13", "3", "2", "4, 20, 7", "26"]


def test_the_pairs_stand_on_eleven_values_of_a(table6):
    fam = Counter(r["a"] for r in table6)
    assert len(table6) == 128 and len(fam) == 11 and sum(fam[a] for a in (25, 50, 100, 127)) == 108
    assert "uses only eleven values of `a`, and four of them (25, 50, 100 and 127) serve 108 of the 128 rotations" in GUIDE
    assert "The 128 pairs use only eleven values of `a`" in README
    off = [r for r in F.table6_rows() if not r["ok"]]
    want = [r for r in table6 if abs(math.atan2(r["b"], r["a"]) - r["k_label"] * math.pi / 512) > 0.01]
    assert [r["row"] for r in off] == [r["row"] for r in want] and len(off) == 26
    assert Counter(r["a"] for r in off)[127] == 13
    assert "the 26 rows whose printed pair and printed angle are more than 0.01 rad apart, 13 of them at `a = 127`" in GUIDE
    assert sum(bool(r["flag"]) for r in table6) == 27
    assert "in 27 of 128 rows the angle of `(a, b)` differs from the label by more than 1.6 steps of pi/512 (in 26 of them by more than the stated 0.01 rad" in NOTES


def test_separate_rotations_against_the_shared_network(table6):
    total, fig17 = F.table6_totals()
    assert total == {k: sum(r[k] for r in table6) for k in total}
    keys = {"MUXs and DEMUXs": "n_mux", "Adders": "n_add", "Shifts": "shift_num", "Registers": "mem_buf"}
    rows = _rows("### 4.3", "Resource | 128")
    assert len(rows) == 4
    for name, separate, shared, ratio in rows:
        inner, out = fig17[keys[name]]
        assert int(separate) == total[keys[name]]
        assert shared == (f"{inner} + {out} = {inner + out}" if out else str(inner))
        assert ratio == f"{total[keys[name]] / (inner + out):.1f}"
    assert f"adds {total['r_n_add']} adders and {total['r_shift_num']:,}".replace(",", " ") + " shifts" in GUIDE
    assert (f"take {total['n_add']} adders and {total['shift_num']} shifts. The shared network of Fig. 17 has\n"
            f"{sum(fig17['n_add'])} adders and {sum(fig17['shift_num'])} shifts") in README

    def mean(key, a=None):
        v = [r[key] for r in table6 if a is None or r["a"] == a]
        return min(v), max(v), sum(v) / len(v)

    lo, hi, m = mean("n_add")
    lo2, hi2, m2 = mean("r_n_add")
    assert f"takes {lo} to {hi} adders, {m:.1f} on average, and its radius\nscaling {lo2} to {hi2}, {m2:.1f} on average" in GUIDE
    assert f"{mean('n_add', 127)[2]:.1f} adders on average\nfor `a = 127`, but {mean('n_add', 25)[2]:.1f} for `a = 25`" in GUIDE
    assert mean("shift_num")[1] == 6


def test_the_notes_list_the_radii_that_do_not_fit(table6):
    bad = [r for r in table6 if abs(math.hypot(r["a"], r["b"]) - r["r_radius"]) > 1]
    item = next(ln for ln in NOTES.split("\n") if ln.startswith("| 18 |"))
    assert [(int(a), int(b), int(p)) for a, b, p in re.findall(r"\((\d+) \+ j(\d+)\) (\d+)", item)] == [(r["a"], r["b"], r["r_radius"]) for r in bad]
    expected = [int(v) for v in re.search(r"radii (\d+), (\d+), (\d+) and (\d+)", item).groups()]
    assert expected == [round(math.hypot(r["a"], r["b"])) for r in bad]
    top = max(table6, key=lambda r: r["err"])
    assert (top["label"], top["err"]) == ("99π/512", 0.029) and "prints 0.029 for 99 pi/512" in item


# ---------------------------------------------------------------------------------------------------------------
# the sheets
# ---------------------------------------------------------------------------------------------------------------
def test_the_sheets_exist_and_are_catalogued_and_shown():
    figs = ROOT / "docs" / "figures"
    catalogue = (figs / "README.md").read_text()
    assert list(F.SHEETS) == list(STEMS)
    for short, stem in STEMS.items():
        assert (figs / f"{stem}.png").is_file() and (figs / f"{stem}.svg").is_file(), stem
        assert f"| `{stem}` |" in catalogue
        assert f"](docs/figures/{stem}.png)\\\n`{short}` " in README, short
        assert GUIDE.count(f"](figures/{stem}.png)") == 1, short
    assert len(list(figs.glob("fig*.png"))) == 53 and "Fifty-three sheets" in catalogue and "Fifty-three figure sheets" in README
    assert "The 53 sheets in `docs/figures/`" in README and "make_paper_figures.py" in (ROOT / "Makefile").read_text()


def test_the_stored_sheets_carry_the_words_the_script_draws(words):
    """The SVG files keep their text as text, so a stale sheet shows."""
    for short, stem in STEMS.items():
        svg = (ROOT / "docs" / "figures" / f"{stem}.svg").read_text(encoding="utf-8")
        svg = html.unescape(svg)
        for w in words[short]:
            for part in w.split("\n"):
                assert part.strip() in svg, (short, part)


def test_the_estimator_sheets_show_every_block_of_fig3(words):
    w = words["fig46"]
    for k in range(1, 10):
        assert w[f"M_{k}"] == 1
    for k in range(16):
        assert w[f"R{8 * k} ... R{8 * k + 7}"] == 1
    for k in range(2, 7):
        assert w[f"Controller_{k}"] == 1
    assert len(F.BLOCKS_OF_FIG3) == 13
    guide = [[c for c in row] for row in _rows("### 1.1", "No. | Block")]
    assert [int(r[0]) for r in guide] == list(range(1, 14))
    for (name, job), row in zip(F.BLOCKS_OF_FIG3, guide):
        assert w[name] >= 1 and w[job] == 1
        assert row[1].replace("`", "").replace(" to ", " ... ").split(" ... ")[0].lower().startswith(name.split(" ... ")[0].lower()[:6])
    for n, title in enumerate(("Load a chunk", "Run three passes", "Keep the spectrum", "Even bins", "Odd bins", "Window, square, add"), start=1):
        assert words["fig47"][title] == 1 and words["fig47"][str(n)] == 1


def test_the_register_sheets_show_every_printed_address(words):
    want = Counter()
    for seq in (1, 2):
        for r in Q.runs(seq):
            want[str(r["first"])] += 1
            if r["second"] is not None:
                want[str(r["second"])] += 1
            want[f"R{r['register']}"] += 1
    got = words["fig49"]
    clocks = Counter(str(c) for seq in (1, 2) for c in Q.CLOCKS[seq])
    for w, n in want.items():
        assert got[w] == n + (clocks[w] if w.isdigit() else 0), w
    marks = Counter(f"{d[k]:+d}".replace("-", "−") for seq in (1, 2) for d in Q.deviations(seq) for k in ("first_off", "second_off") if d[k])
    for w, n in marks.items():
        assert got[w] == n, w
    for k in range(8):
        for i in range(8):
            a = 64 * k + 8 * i
            assert words["fig48"][str(a)] >= 2, "each address stands in both arrays"


def test_the_network_sheet_numbers_every_tree(words, net):
    w = words["fig50"]
    n = Counter(b.kind for b in net.drawing.blocks)
    for s in range(1, 7):
        assert w[f"<<{s}"] >= sum(b.kind == "shift" and b.shift == s for b in net.drawing.blocks)
    assert w["Re"] >= n["out_add"] and w["Im"] >= n["out_add"]
    for c, k in Counter(X.trees(net).values()).items():
        assert w[str(c)] >= k, c
    inv = X.inventory(net.drawing)
    for s in (1, 2, 3, 4):
        c = inv[s]
        assert w[f"{c['mux'] + c['demux']} MUX/DEMUX, {c['shift']} shifts, {c['add'] + c['out_add']} adders"] == 1


def test_the_table6_sheets_show_the_numbers_of_the_table(words, table6):
    w51, w52, w53 = words["fig51"], words["fig52"], words["fig53"]
    for v in ("6 100", "7 100", "234.6", "273.1", "exact 234.1", "exact 274.2", "4 800", "2 400", "−200", "−300"):
        assert w51[v] >= 1, v
    fam = Counter(r["a"] for r in table6)
    for a in (50, 100, 127):
        assert w52[f"a = {a}: {fam[a]} rows"] == 1
    assert w52["further off (26 rows)"] >= 1 and w52["Four values of a cover 108 of 128 rows"] == 1
    total, fig17 = F.table6_totals()
    for k, (inner, out) in fig17.items():
        assert w53[str(total[k])] == 1 and w53[f"{total[k] / (inner + out):.1f} × fewer"] == 1
        assert w53[f"{inner + out} = {inner} + {out}" if out else str(inner)] == 1
    for a in fam:
        for key in ("n_mux", "n_add", "shift_num", "mem_buf", "r_n_add", "r_shift_num"):
            v = [r[key] for r in table6 if r["a"] == a]
            assert w53[f"{sum(v) / len(v):.1f}"] >= 1
