"""Compute and draw the repository again, from its sources, and say file by file whether the result is what is stored.

    python python/scripts/reproduce.py                             # the part "model": everything that Python computes and draws
    python python/scripts/reproduce.py --parts verilog hardware    # other parts: model, verilog, hardware, recordings, tests, or all
    python python/scripts/reproduce.py --only "place and route"    # single steps; --list shows them
    python python/scripts/reproduce.py --parts paper --pdf article.pdf    # what was read from the article (pip install pdfplumber pymupdf)
    python python/scripts/reproduce.py --update                    # for a change of your own: take the new files over
    python python/scripts/reproduce.py --merge a/report.json b/report.json    # one report of parts that ran apart
    python python/scripts/reproduce.py --parts all --store        # keep the report as the one that REPRODUCE.md shows

What happens:

1. The files of the repository are copied to a temporary folder.  Yours are not touched.
2. There, every file that the chosen steps write is deleted, and every generated table in the documents is emptied.  So nothing can pass
   just because it was there before.
3. The steps run in order (``_steps.py`` lists them), with one thread and the same processor instructions on every x86-64 machine.
4. Each new file is compared with the stored one by the rules of ``btpsd/compare.py``: identical, the same content, numbers equal up to
   their last printed digit, or different.  A file that a step should have written and did not, and a file that it wrote and should not
   have, are errors as well.
5. ``reproduction/report.md`` and ``report.json`` say what came out; ``reproduction/different/`` holds the new version of every file that
   differs, ``reproduction/logs/`` what the steps printed.

The exit status is 0 if everything came out again, or was taken over by ``--update``.  ``REPRODUCE.md`` is the guide.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from importlib.util import find_spec
from pathlib import Path

import _environment as E
from _common import ROOT
from _steps import PARTS, PDF, PY, RECORDS, STEPS, Step, matches, select, shown

from btpsd import compare as C

NOT_COPIED = ("reproduction", "sim/work", "data/recordings/download", ".git", ".venv", "venv", "build", "dist", ".pytest_cache", ".ruff_cache")
WORDS = {"identical": "identical", "same content": "same content", "rounding": "equal up to the last digit", "redrawn": "drawn, not compared",
         "different": "DIFFERENT", "missing": "MISSING", "additional": "ADDITIONAL", "undeclared": "UNDECLARED"}


# ---------------------------------------------------------------------------------------------------------------
# the copy
# ---------------------------------------------------------------------------------------------------------------
def git(*args: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.quotepath=off", "-C", str(ROOT), *args], capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def repository_files() -> list[str]:
    """Files of the repository: what git knows or would add; without git (a downloaded archive) everything but the working folders."""
    if (ROOT / ".git").exists() and shutil.which("git"):
        found = [f for f in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0") if f]
        if found:
            return sorted(f for f in set(found) if (ROOT / f).is_file())
    out = []
    for folder, sub, names in os.walk(ROOT):
        here = Path(folder).relative_to(ROOT).as_posix()
        here = "" if here == "." else here + "/"
        sub[:] = [d for d in sub if here + d not in NOT_COPIED and d != "__pycache__" and not d.endswith(".egg-info")]
        out += [here + n for n in names if not n.endswith(".pyc")]
    return sorted(out)


def copy(files: list[str], target: Path) -> None:
    for f in files:
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, target / f)


def block_pattern(names) -> re.Pattern:
    return re.compile(r"(<!-- (" + "|".join(map(re.escape, names)) + r")(?:: \w+)? -->\n)(.*?)(<!-- /\2 -->)", re.S)


def clear(files: list[str], steps: list[Step], work: Path) -> tuple[int, dict[str, int]]:
    """Delete what the steps write; returns the number of deleted files and, per document, the number of emptied tables."""
    gone = [f for f in files if any(matches(f, s.files) for s in steps)]
    for f in gone:
        (work / f).unlink()
    names = [b for s in steps for b in s.blocks]
    emptied = {}
    if names:
        pattern = block_pattern(names)
        for f in files:
            if f.endswith(".md") and (work / f).is_file():
                text, n = pattern.subn(lambda m: m.group(1) + m.group(4), (work / f).read_text(encoding="utf-8"))
                if n:
                    (work / f).write_text(text, encoding="utf-8", newline="\n")
                    emptied[f] = n
    return len(gone), emptied


def state(work: Path) -> dict[str, tuple[int, int]]:
    out = {}
    for folder, sub, names in os.walk(work):
        here = Path(folder).relative_to(work).as_posix()
        here = "" if here == "." else here + "/"
        sub[:] = [d for d in sub if here + d not in NOT_COPIED and d != "__pycache__" and not d.endswith(".egg-info")]
        for n in names:
            s = os.stat(os.path.join(folder, n))
            out[here + n] = (s.st_mtime_ns, s.st_size)
    return out


# ---------------------------------------------------------------------------------------------------------------
# the steps
# ---------------------------------------------------------------------------------------------------------------
def environment(work: Path, temp: Path) -> dict[str, str]:
    """Nothing of the caller's settings that could change a result: no PYTHONPATH, no matplotlibrc, no language, no time zone."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "MPL", "MATPLOTLIB", "LC_", "OPENBLAS", "NPY_"))
           and k not in ("LANG", "LANGUAGE", "MAKEFLAGS", "MAKELEVEL", "MFLAGS")}
    env.update(E.same_arithmetic(), PYTHONPATH=str(work / "python"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", LC_ALL="C.UTF-8", TZ="UTC",
               MPLCONFIGDIR=str(temp / "matplotlib"), PY=sys.executable)
    env.setdefault("PSBE_RECORDINGS", str(ROOT / "data" / "recordings" / "download"))
    return env


def missing_tools(steps: list[Step]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for s in steps:
        for t in s.tools:
            if not shutil.which(t):
                out.setdefault(t, []).append(s.name)
    return out


def run(step: Step, work: Path, env: dict[str, str], log: Path, pdf: Path | None = None) -> tuple[int, float]:
    t0 = time.monotonic()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8") as f:
        for c in step.commands:
            f.write(f"$ {shown(c)}\n")
            f.flush()
            code = subprocess.run([{PY: sys.executable, PDF: str(pdf)}.get(a, a) for a in c], cwd=work, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
            if code:
                f.write(f"\nexit status {code}\n")
                return code, time.monotonic() - t0
    return 0, time.monotonic() - t0


# ---------------------------------------------------------------------------------------------------------------
# the comparison
# ---------------------------------------------------------------------------------------------------------------
PICTURES: dict[tuple, tuple[str, str]] = {}  # verdicts on pictures: to decode them takes most of the time of a comparison


def outcome(f: str, a: bytes, b: bytes, hashes: dict[str, str], frozen: bool) -> tuple[str, str]:
    if not f.endswith(C.PICTURES):
        return C.outcome(f, a, b, hashes, frozen)
    key = (f, C.sha256(a), C.sha256(b), frozen)
    if key not in PICTURES:
        PICTURES[key] = C.outcome(f, a, b, hashes, frozen)
    return PICTURES[key]


def judge(files: list[str], steps: list[Step], documents: dict[str, int], stored: Path, work: Path, frozen: bool) -> list[dict]:
    """One row per file that the steps write, and per document whose tables they fill."""
    after = state(work)
    rows, pairs = [], []
    for f in sorted(set(files) | set(after)):
        step = next((s for s in steps if matches(f, s.files)), None)
        if step is None and f not in documents:
            continue
        name = step.name if step else "documents"
        if f not in after:
            rows.append(dict(file=f, step=name, outcome="missing", detail="no step has written it"))
        elif f not in files:
            rows.append(dict(file=f, step=name, outcome="additional", detail="the repository has no such file"))
        else:
            pairs.append((f, name, (stored / f).read_bytes(), (work / f).read_bytes()))
    hashes = {C.sha256(a): C.sha256(b) for _, _, a, b in pairs if a != b}
    for f, name, a, b in pairs:
        kind, detail = outcome(f, a, b, hashes, frozen)
        rows.append(dict(file=f, step=name, outcome=kind, detail=detail, sha256=C.sha256(b)))
    return sorted(rows, key=lambda r: r["file"])


def to_take_over(result: list[dict]) -> list[str]:
    """What ``--update`` copies: every new file with another content, but no picture that only another version of matplotlib has drawn."""
    return [r["file"] for r in result if r["outcome"] not in ("identical", "same content", "redrawn", "missing")]


def undeclared(before: dict, after: dict, step: Step, documents: dict[str, int], stored: Path, work: Path) -> list[str]:
    """Files that a step changed although it does not name them.  Writing a file again as it was is no change."""
    out = []
    for f in sorted(set(before) | set(after)):
        if before.get(f) == after.get(f) or matches(f, step.files + step.also) or (step.blocks and f in documents):
            continue
        if f in after and (stored / f).is_file() and C.outcome(f, (stored / f).read_bytes(), (work / f).read_bytes())[0] in C.GOOD:
            continue
        out.append(f)
    return out


# ---------------------------------------------------------------------------------------------------------------
# the report
# ---------------------------------------------------------------------------------------------------------------
def clock(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def summary(kinds: Counter) -> str:
    return ", ".join(f"{kinds[k]} {WORDS[k]}" for k in WORDS if kinds[k]) or "no files"


def markdown(r: dict) -> str:
    lines = ["# Reproduction report", "", f"**{headline(r)}**", "", "| | |", "|---|---|", f"| Commit | `{r['commit'] or 'unknown (no git)'}`{', with local changes' if r['local_changes'] else ''} |",
              f"| Started | {r['started']} |", f"| Duration | {clock(r['seconds'])} |",
              f"| Parts | {', '.join(r['parts'])}{several_runs(r)} |",
              f"| Machine | {r['machine']['processor']}, {r['machine']['cores']} processors, {r['machine']['system']} |",
              f"| Environment | {'the frozen one of `reproduce/`' if r['frozen'] else 'another than the frozen one: see the table at the end'} |",
              f"| Before the run | {r['deleted']} files deleted, {sum(r['emptied'].values())} tables and lists in {len(r['emptied'])} documents emptied |", ""]
    lines += ["## Steps", "", "| Step | Part | What it computes | Files | Result | Time |", "|---|---|---|---:|---|---:|"]
    for s in r["steps"]:
        mine = Counter(f["outcome"] for f in r["files"] if f["step"] == s["name"])
        text = f"FAILED, exit status {s['exit']}: `logs/{s['log']}`" if s["exit"] else summary(mine) if mine else "passed"
        lines.append(f"| {s['name']} | {s['part']} | {s['what']} | {sum(mine.values()) or ''} | {text} | {clock(s['seconds'])} |")
    doc = [f for f in r["files"] if f["step"] == "documents"]
    if doc:
        lines.append(f"| documents | model | {', '.join(f['file'] for f in doc)} | {len(doc)} | {summary(Counter(f['outcome'] for f in doc))} | |")
    left = r["left_out"]
    if left:
        lines += ["", "Left out: " + "; ".join(f"{k} ({v})" for k, v in left.items()) + "."]
    bad = [f for f in r["files"] if f["outcome"] not in C.GOOD]
    if bad or r["errors"]:
        lines += ["", "## What did not come out again", ""] + [f"* {e}" for e in r["errors"]]
        lines += [f"* `{f['file']}` ({f['step']}): {WORDS[f['outcome']]}, {f['detail']}" for f in bad[:200]]
        if len(bad) > 200:
            lines.append(f"* and {len(bad) - 200} more, see `report.json`")
    near = [f for f in r["files"] if f["outcome"] == "rounding"]
    if near:
        lines += ["", "## Equal up to the last digit", ""] + [f"* `{f['file']}`: {f['detail']}" for f in near]
    lines += ["", "## Environment", "", "| | Frozen | Here |", "|---|---|---|"]
    lines += [f"| {e['name']} | {e['frozen']} | {e['here']}{'' if e['same'] else ' (differs)'} |" for e in r["environment"]]
    return "\n".join(lines) + "\n"


def several_runs(r: dict) -> str:
    """How a report came about that ``--merge`` made of several."""
    if r.get("runs", 1) == 1:
        return ""
    busy = f", up to {r['at_once']} at the same time on {r['machine']['cores']} processors, so that each took longer than alone" if r.get("at_once", 1) > 1 else ""
    return f"; in {r['runs']} runs of the same commit{busy}; the duration is their sum"


def headline(r: dict) -> str:
    """The result in one sentence."""
    kinds = Counter(f["outcome"] for f in r["files"])
    n = len(r["files"])
    if r["result"] == "reproduced":
        return f"Everything came out again: {n} generated files, {summary(kinds)}." if n else "All steps passed."
    bad, failed = sum(kinds[k] for k in kinds if k not in C.GOOD), sum(s["exit"] != 0 for s in r["steps"])
    if bad or failed or not r["errors"]:
        return f"{bad} of {n} files did not come out again, {failed} step{'s' * (failed != 1)} failed."
    return f"Not reproduced: {r['errors'][0]}."


def at_once(reports: list[dict]) -> int:
    """How many of the runs overlapped, at most.  On GitHub every part has a machine of its own, so they do not slow each other down."""
    if os.environ.get("GITHUB_ACTIONS"):
        return 1
    spans = [(t := calendar.timegm(time.strptime(r["started"], "%Y-%m-%d %H:%M UTC")), t + r["seconds"]) for r in reports]
    return max(sum(a <= start < b for a, b in spans) for start, _ in spans)


def merge(reports: list[dict]) -> dict:
    """One report of parts that ran apart, for example on five machines of GitHub."""
    order = {s.name: i for i, s in enumerate(STEPS)}
    one = lambda values, default: values[0] if len(set(values)) == 1 else default  # noqa: E731
    machines = [r["machine"] for r in reports]
    files = {f["file"]: f for r in reports for f in r["files"]}
    rows = {e["name"]: e for r in reports for e in r["environment"]}
    for r in reports:  # a difference on any of the machines counts
        rows.update({e["name"]: e for e in r["environment"] if not e["same"]})
    out = dict(result=one([r["result"] for r in reports], "different"), commit=one([r["commit"] for r in reports], ""),
               runs=sum(r.get("runs", 1) for r in reports), at_once=at_once(reports), local_changes=any(r["local_changes"] for r in reports), started=min(r["started"] for r in reports),
               seconds=round(sum(r["seconds"] for r in reports), 1), parts=[p for p in PARTS if any(p in r["parts"] for r in reports)],
               frozen=all(r["frozen"] for r in reports),
               machine=dict(system=one([m["system"] for m in machines], "several systems"), processor="; ".join(dict.fromkeys(m["processor"] for m in machines)),
                            cores=one([m["cores"] for m in machines], "several")),
               environment=[rows[e["name"]] for e in reports[0]["environment"]], deleted=sum(r["deleted"] for r in reports),
               emptied={k: v for r in reports for k, v in r["emptied"].items()},
               steps=sorted((s for r in reports for s in r["steps"]), key=lambda s: order.get(s["name"], len(order))),
               left_out={k: v for r in reports for k, v in r["left_out"].items()}, errors=[e for r in reports for e in r["errors"]],
               files=[files[f] for f in sorted(files)])
    if len({r["commit"] for r in reports}) > 1:
        out["errors"].append("the parts belong to different commits")
        out["result"] = "different"
    return out


def write(report: dict, out: Path, store: bool = False) -> None:
    """``report.json`` and ``report.md`` in ``out``; with ``store`` also as the record in ``reproduce/`` that the guide shows."""
    out.mkdir(parents=True, exist_ok=True)
    for name, text in zip(("report.json", "report.md"), (json.dumps(report, indent=1, ensure_ascii=False) + "\n", markdown(report))):
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        if store:
            target = ROOT / next(r for r in RECORDS if r.lower().endswith(name))
            target.parent.mkdir(exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
    if os.environ.get("GITHUB_ACTIONS"):  # shown on the page of the run
        print(f"::{'notice' if report['result'] == 'reproduced' else 'error'} title={', '.join(report['parts'])}::{headline(report)}")


# ---------------------------------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parts", nargs="+", default=["model"], metavar="PART", help=", ".join(PARTS) + ", or all (default: model)")
    ap.add_argument("--only", nargs="+", default=None, metavar="STEP", help="these steps instead of whole parts")
    ap.add_argument("--pdf", type=Path, default=None, help="the article, for the part paper")
    ap.add_argument("--list", action="store_true", help="show the steps and exit")
    ap.add_argument("--out", type=Path, default=ROOT / "reproduction", help="folder of the report (default: reproduction/)")
    ap.add_argument("--work", type=Path, default=None, help="folder of the copy; it is kept (default: a temporary folder)")
    ap.add_argument("--update", action="store_true", help="take over every new file that differs from the stored one")
    ap.add_argument("--store", action="store_true", help="keep the report in reproduce/ as the one that the guide shows")
    ap.add_argument("--merge", nargs="+", type=Path, default=None, metavar="REPORT", help="make one report out of several report.json")
    a = ap.parse_args(argv)
    if a.list:
        for s in STEPS:
            print(f"{s.part:11s} {s.name:26s} {'; '.join(shown(c) for c in s.commands)}")
        return 0
    if a.merge:
        report = merge([json.loads(p.read_text(encoding="utf-8")) for p in a.merge])
        write(report, a.out, a.store)
        print(headline(report))
        return 0 if report["result"] == "reproduced" else 1
    try:
        steps = [s for s in STEPS if s.name in a.only] if a.only else select([p for q in a.parts for p in re.split(r"[ ,]+", q) if p])
    except ValueError as e:
        ap.error(str(e))
    if a.only and len(steps) != len(set(a.only)):
        ap.error(f"unknown step: {', '.join(set(a.only) - {s.name for s in STEPS})}; --list shows them")
    if any(PDF in c for s in steps for c in s.commands) and not (a.pdf and a.pdf.is_file()):
        ap.error("the part paper needs the article: --pdf FILE")
    left_out = {s.name: f"no module {m}" for s in steps for m in s.modules if not find_spec(m)}
    steps = [s for s in steps if s.name not in left_out]
    absent = missing_tools(steps)
    if absent:
        for t, names in absent.items():
            print(f"{t} is not installed; needed by: {', '.join(names)}", file=sys.stderr)
        print("Ubuntu 24.04 has all of them (REPRODUCE.md); the container of reproduce/ has them installed.", file=sys.stderr)
        return 2

    out = a.out.resolve()
    for old in ("logs", "different"):
        shutil.rmtree(out / old, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    rows, machine = E.table(), E.machine()
    frozen = E.frozen_drawings(rows)
    files = repository_files()
    temp = Path(tempfile.mkdtemp(prefix="btpsd-"))
    work = a.work.resolve() if a.work else temp / "work"
    if a.work and work.exists() and any(work.iterdir()):
        ap.error(f"{work} is not empty")
    stored = temp / "stored"
    started, t0 = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), time.monotonic()
    try:
        copy(files, stored)
        copy(files, work)
        deleted, emptied = clear(files, steps, work)
        print(f"{len(files)} files copied, {deleted} of them deleted, {sum(emptied.values())} tables in {len(emptied)} documents emptied"
              + ("; the frozen environment" if frozen else "; not the frozen environment: drawings are made, but not compared"))
        print(f"on {machine['processor']}, {machine['cores']} processors, {machine['system']}", flush=True)
        env = environment(work, temp)
        done, errors = [], []
        before = state(work)
        for i, s in enumerate(steps):
            log = f"{i + 1:02d}_{s.name.replace(' ', '_')}.log"
            code, seconds = run(s, work, env, out / "logs" / log, a.pdf and a.pdf.resolve())
            after = state(work)
            if code:
                errors.append(f"{s.name}: exit status {code}, see logs/{log}")
            strangers = [f"{s.name} {'wrote' if f in after else 'deleted'} {f}, which it does not name" for f in undeclared(before, after, s, emptied, stored, work)]
            errors += strangers
            before = after
            sofar = judge(files, steps[:i + 1], {}, stored, work, frozen)  # a record may name checksums of files from earlier steps
            kinds = Counter(r["outcome"] for r in sofar if r["step"] == s.name)
            print(f"[{i + 1:2d}/{len(steps)}] {s.name:26s} {clock(seconds):>8s}  " + (f"FAILED, see {log}" if code else summary(kinds) if s.files else "passed"), flush=True)
            for text in strangers:
                print(f"         {text}", flush=True)
            done.append(dict(name=s.name, part=s.part, what=s.what, commands=[shown(c) for c in s.commands], seconds=round(seconds, 1), exit=code, log=log))
        result = judge(files, steps, emptied, stored, work, frozen)
        bad = [r for r in result if r["outcome"] not in C.GOOD]
        for r in bad:
            if (work / r["file"]).is_file():
                (out / "different" / r["file"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(work / r["file"], out / "different" / r["file"])
        report = dict(result="reproduced" if not bad and not errors else "different", commit=git("rev-parse", "HEAD").strip(),
                      local_changes=bool(git("status", "--porcelain").strip()), started=started, seconds=round(time.monotonic() - t0, 1),
                      parts=[p for p in PARTS if any(s.part == p for s in steps)], frozen=frozen, machine=machine, environment=rows, deleted=deleted,
                      emptied=emptied, steps=done, left_out=left_out, errors=errors, files=result)
        write(report, out, a.store)
        if a.update:
            new = to_take_over(result)
            for f in new:
                shutil.copy2(work / f, ROOT / f)
            print(f"{len(new)} files taken over")
            others = sum(r["outcome"] == "redrawn" for r in result)
            if others:
                print(f"{others} pictures stay as they are, because this is another version of matplotlib than the frozen one: "
                      "make reproduce-container ARGS=--update takes over those that have changed")
        print("\n" + headline(report))
        for e in errors + [f"{r['file']}: {WORDS[r['outcome']]}, {r['detail']}" for r in bad][:40]:
            print("  " + e)
        print(f"report: {out.name}/report.md")
        updated = a.update and not errors and all(r["outcome"] != "missing" for r in bad)
        return 0 if report["result"] == "reproduced" or updated else 1
    finally:
        shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
