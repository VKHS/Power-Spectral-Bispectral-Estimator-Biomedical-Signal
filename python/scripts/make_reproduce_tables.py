"""The tables of ``REPRODUCE.md`` and the README about ``make reproduce``.

    python python/scripts/make_reproduce_tables.py            # rewrites the marked tables
    python python/scripts/make_reproduce_tables.py --check    # exit status 1 if one of them is not current

A table sits between ``<!-- repro-table: NAME -->`` and ``<!-- /repro-table -->``.  Commands and files come from ``_steps.py``, versions
from ``reproduce/requirements.lock`` and ``environment.json``, times and results from ``reproduce/report.json``, the report of the last
complete run (``make reproduce PARTS=all``).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter

import _environment as E
from _common import ROOT
from _steps import EXTERNAL, PARTS, RECORDS, SCREENSHOTS, STEPS, matches, shown, step_of
from reproduce import clock, headline, repository_files, several_runs

from btpsd import compare as C

MARK = re.compile(r"(<!-- repro-table: (\w+) -->\n)(.*?)(<!-- /repro-table -->)", re.S)
REPORT = ROOT / "reproduce" / "report.json"
PAGES = ("README.md", "REPRODUCE.md")
NEEDS = {"model": "Python", "verilog": "Icarus Verilog, Verilator, g++", "hardware": "Yosys, nextpnr, Icarus Verilog, a C compiler",
         "recordings": "1 GB of downloads, Verilator, g++", "tests": "Python; Node.js for the browser's estimator",
         "paper": "the PDF of the article (`--pdf`), pdfplumber, PyMuPDF"}
OUTCOME = {"identical": "byte for byte", "same content": "the same content", "rounding": "equal up to the last printed digit", "redrawn": "drawn, not compared"}


def report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8"))


def table(header: list[str], rows: list[list], align: list[str]) -> str:
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "|".join(align) + "|"] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]) + "\n"


def minutes(seconds: float) -> str:
    if seconds < 90:
        return "a&nbsp;minute" if seconds >= 45 else f"{max(1, round(seconds))}&nbsp;s"
    return f"{round(seconds / 60)}&nbsp;min" if seconds < 5700 else f"{seconds / 3600:.1f}&nbsp;h"


def verdict(files: list[dict], failed: int = 0) -> str:
    """The result of some files in words."""
    kinds = Counter(f["outcome"] for f in files)
    bad = sum(n for k, n in kinds.items() if k not in C.GOOD)
    if bad or failed:
        return f"**{bad} differ, {failed} steps failed**"
    if not files:
        return "passed"
    return ", ".join(f"{n} {OUTCOME[k]}" for k, n in ((k, kinds[k]) for k in OUTCOME) if n)


def t_parts() -> str:
    r = report()
    seconds, failed = Counter(), Counter()
    for s in r["steps"]:
        seconds[s["part"]] += s["seconds"]
        failed[s["part"]] += s["exit"] != 0
    part_of = {s.name: s.part for s in STEPS} | {"documents": "model"}
    rows = []
    for p, what in PARTS.items():
        files = [f for f in r["files"] if part_of.get(f["step"]) == p]
        done = p in r["parts"]
        rows.append([f"`{p}`", what[0].upper() + what[1:], NEEDS[p], len(files) or "", minutes(seconds[p]) if done else "", verdict(files, failed[p]) if done else ""])
    return table(["Part", "What is computed again", "Needs", "Files", "Time", "Last complete run"], rows, ["---", "---", "---", "---:", "---:", "---"])


def t_run() -> str:
    r = report()
    m = r["machine"]
    rows = [["Result", f"**{headline(r)}**"], ["When, how long", f"{r['started']}, {clock(r['seconds'])} hours of computing{several_runs(r)}"],
            ["Where", f"{m['processor']}, {m['cores']} processors, {m['system']}, the frozen environment" + ("" if r["frozen"] else " with differences")],
            ["Of which state", f"commit `{r['commit'][:12]}`" + (", with local changes" if r["local_changes"] else "")],
            ["Before the run", f"{r['deleted']} files deleted, {sum(r['emptied'].values())} tables and lists in {len(r['emptied'])} documents emptied"]]
    return table(["", ""], rows, ["---", "---"])


def _command(s) -> str:
    return "<br>".join(f"`{shown(c)}`" for c in s.commands)


def t_steps() -> str:
    r = {s["name"]: s for s in report()["steps"]}
    files = report()["files"]
    rows = []
    for part in PARTS:
        for s in (s for s in STEPS if s.part == part):
            writes = "<br>".join(f"`{p}`" for p in s.files) or ("the generated tables of " + s.what.removeprefix("tables of ") if s.blocks and s.what.startswith("tables of ") else
                                                               "the block at the top of README.md" if s.blocks else "nothing: a check")
            rows.append([s.name, s.part, s.what, writes, _command(s), clock(r[s.name]["seconds"]) if s.name in r else "",
                         verdict([f for f in files if f["step"] == s.name], r[s.name]["exit"] != 0) if s.name in r else ""])
    return table(["Step", "Part", "What it computes", "What it writes", "Command", "Time", "Last complete run"], rows, ["---"] * 5 + ["---:", "---"])


def t_external() -> str:
    rows = [[f"`{p}`", what, check] for p, (what, check) in EXTERNAL.items()]
    rows.append(["`" + "`, `".join(SCREENSHOTS) + "`", "pictures of the interactive page and of the top picture, taken in Chrome", "nothing is computed from them"])
    return table(["Files", "What they are", "How to check them"], rows, ["---"] * 3)


def t_origins() -> str:
    files = repository_files()
    kinds = Counter("computed" if step_of(f) else "outside" if any(matches(f, (p,)) for p in EXTERNAL) else "screenshots" if f in SCREENSHOTS else
                    "record" if f in RECORDS else "hand" for f in files)
    return (f"Of the {len(files)} files of the repository, {kinds['computed']} are computed by the steps below, {kinds['outside']} come from outside "
            f"([section 8](#8-what-comes-from-outside)), {kinds['screenshots']} are screenshots, {kinds['record']} are the report of "
            f"the last complete run, and {kinds['hand']} were written by hand: the sources, the texts and the tests.\n")


def t_environment() -> str:
    facts = json.loads(E.FACTS.read_text(encoding="utf-8"))
    day = facts["archive"]
    image, digest = facts["image"].split("@sha256:")
    rows = [["Ubuntu", facts["system"].split()[1] + f", as its archive was on {day[:4]}-{day[4:6]}-{day[6:8]}"], ["Base image", f"`{image}`, SHA-256 `{digest[:12]}...`"],
            ["Python", facts["python"]]]
    rows += [[p, v] for p, v in E.locked().items() if p in facts["packages"]] + [[k, v] for k, v in facts["programs"].items()]
    rows.append(["Inter, the typeface of the figures", "4.0"])
    return table(["Component", "Version"], rows, ["---", "---"])


TABLES = {"parts": t_parts, "brief": t_parts, "run": t_run, "steps": t_steps, "external": t_external, "origins": t_origins, "environment": t_environment}


def filled(text: str) -> str:
    return MARK.sub(lambda m: m.group(1) + TABLES[m.group(2)]() + m.group(4), text)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    stale = []
    for page in PAGES:
        old = (ROOT / page).read_text(encoding="utf-8")
        new = filled(old)
        if new != old:
            stale.append(page)
            if not a.check:
                (ROOT / page).write_text(new, encoding="utf-8", newline="\n")
    print(("not current: " if a.check else "rewritten: ") + (", ".join(stale) or "nothing"))
    return 1 if a.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
