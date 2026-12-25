"""``make reproduce``: every file has one origin, nothing passes because it was there before, and every deviation is found."""
import ast
import dataclasses
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import _environment as E  # noqa: E402
import _steps  # noqa: E402
import reproduce as R  # noqa: E402
from _steps import EXTERNAL, PARTS, PY, RECORDS, SCREENSHOTS, STEPS, Step, matches  # noqa: E402

ALL = [p for p in PARTS if p != "paper"]  # the article is not part of the repository

FILES = R.repository_files()
DOCUMENTS = [f for f in FILES if f.endswith(".md")]


# ---------------------------------------------------------------------------------------------------------------
# the list of steps against the repository
# ---------------------------------------------------------------------------------------------------------------
def test_every_file_has_one_origin():
    """Written by one step, or from outside, or a record, or by hand; and nothing by hand where results, data and drawings are."""
    by_hand = []
    for f in FILES:
        origins = [s.name for s in STEPS if matches(f, s.files)] + [p for p in EXTERNAL if matches(f, (p,))] + [p for p in (*SCREENSHOTS, *RECORDS) if p == f]
        assert len(origins) <= 1, (f, origins)
        if not origins:
            by_hand.append(f)
    computed = ("results/", "data/", "docs/figures/", "docs/paper_figures/", "sim/vectors/", "docs/demo/", "web/fonts/", "reproduce/report")
    left = [f for f in by_hand if f.startswith(computed) and Path(f).name not in ("README.md", "sources.json")]
    assert left == []


def test_no_step_names_a_file_that_does_not_exist():
    for s in STEPS:
        for p in s.files:
            assert any(matches(f, (p,)) for f in FILES), (s.name, p)
    for p in EXTERNAL:
        assert any(matches(f, (p,)) for f in FILES), p
    assert all((ROOT / f).is_file() for f in (*SCREENSHOTS, *RECORDS))


def test_every_generated_table_belongs_to_one_step():
    owned = [b for s in STEPS for b in s.blocks]
    assert len(owned) == len(set(owned))
    found = set()
    for f in DOCUMENTS:
        found |= set(re.findall(r"^<!-- ([a-z-]+)(?:: \w+)? -->$", (ROOT / f).read_text(encoding="utf-8"), re.M))
    assert found == set(owned)


def test_the_steps_can_be_run():
    assert len({s.name for s in STEPS}) == len(STEPS)
    assert {s.part for s in STEPS} == set(PARTS) and all(s.files or s.blocks or s.part in ("verilog", "recordings", "tests", "paper") for s in STEPS)
    for s in STEPS:
        for c in s.commands:
            assert c[0] in (PY, "make")
            assert c[0] == "make" or c[1] == "-m" or (ROOT / c[1]).is_file(), c
    assert _steps.select(["all"]) == [s for s in STEPS if s.part in ALL] and _steps.select(["all", "paper"]) == list(STEPS)
    assert [s.name for s in STEPS if s.part != "tests" and (s.files or s.blocks) and s.part in ALL][-1] == "reproduction guide"  # it counts all files
    order = [s.name for s in STEPS]
    assert max(order.index(n) for n in ("films", "large plots", "vectors", "higher orders")) < order.index("tags")  # the tags count what these steps write
    with pytest.raises(ValueError, match="unknown part nonsense"):
        _steps.select(["model", "nonsense"])


# ---------------------------------------------------------------------------------------------------------------
# a repository of three files
# ---------------------------------------------------------------------------------------------------------------
TABLE = "signal,value\nemg,9.184696411e-06\n"
PAGE = "# Page\n\n<!-- hw-table: small -->\n| 1 |\n<!-- /hw-table -->\n\nText by hand.\n"
MAKE = """
    from pathlib import Path
    assert not Path("results/t.csv").exists()          # deleted before the step runs
    Path("results/t.csv").write_text({table!r}, newline="\\n")
    page = Path("page.md").read_text()
    assert "| 1 |" not in page                         # emptied, too
    Path("page.md").write_text(page.replace("small -->\\n", "small -->\\n| 1 |\\n"), newline="\\n")
    {more}
"""


@pytest.fixture
def small(tmp_path, monkeypatch):
    """Runs the command on a small repository; ``more`` is what its only script does besides its duty."""
    repo = tmp_path / "repo"
    (repo / "results").mkdir(parents=True)
    (repo / "results" / "t.csv").write_text(TABLE, encoding="utf-8", newline="\n")
    (repo / "page.md").write_text(PAGE, encoding="utf-8", newline="\n")
    (repo / "hand.txt").write_text("by hand\n", encoding="utf-8", newline="\n")
    steps = (Step("table", "model", "a table and a page", ((PY, "make.py"),), ("results/*.csv",), ("hw-table",)),)
    monkeypatch.setattr(_steps, "STEPS", steps)
    monkeypatch.setattr(R, "STEPS", steps)
    monkeypatch.setattr(R, "ROOT", repo)
    monkeypatch.setattr(E, "table", lambda: [{"name": "numpy", "frozen": "1", "here": "1", "same": True}])

    def go(table=TABLE, more="", *args):
        (repo / "make.py").write_text(textwrap.dedent(MAKE).format(table=table, more=more), encoding="utf-8")
        code = R.main(["--out", str(tmp_path / "out"), *args])
        report = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        return code, {f["file"]: f["outcome"] for f in report["files"]}, report, (tmp_path / "out" / "report.md").read_text(encoding="utf-8")

    go.repo, go.out = repo, tmp_path / "out"
    return go


def test_a_repository_that_comes_out_again(small):
    before = {p: p.read_bytes() for p in small.repo.rglob("*") if p.is_file()}
    code, files, report, text = small()
    assert code == 0 and files == {"page.md": "identical", "results/t.csv": "identical"}
    assert "**Everything came out again: 2 generated files, 2 identical.**" in text and report["deleted"] == 1 and report["emptied"] == {"page.md": 1}
    assert all(p.read_bytes() == b for p, b in before.items() if p.name != "make.py")  # the repository itself is not touched
    assert str(small.repo) not in text + json.dumps(report)  # and the report names no folder of the machine


def test_the_last_digit(small):
    code, files, _, text = small(TABLE.replace("411e", "412e"))
    assert code == 0 and files["results/t.csv"] == "rounding" and "`results/t.csv`: 1 number differs by one unit in the last digit" in text


@pytest.mark.parametrize("table, more, file, outcome, words", [
    (TABLE.replace("411e", "499e"), "", "results/t.csv", "different", "line 2: '9.184696411e-06' is now '9.184696499e-06'"),
    (TABLE, 'Path("results/t.csv").unlink()', "results/t.csv", "missing", "no step has written it"),
    (TABLE, 'Path("results/new.csv").write_text("1")', "results/new.csv", "additional", "the repository has no such file"),
    (TABLE, 'Path("page.md").write_text(Path("page.md").read_text().replace("hand", "HAND"))', "page.md", "different", "'HAND.\\n'"),
])
def test_a_deviation_is_found(small, table, more, file, outcome, words):
    code, files, _, text = small(table, more)
    assert code == 1 and files[file] == outcome and words in text and "did not come out again" in text
    if outcome == "different":
        assert (small.out / "different" / file).is_file()  # the new version, to look at


@pytest.mark.parametrize("more, words", [
    ('Path("hand.txt").write_text("by a script")', "table wrote hand.txt, which it does not name"),
    ('Path("hand.txt").unlink()', "table deleted hand.txt, which it does not name"),
    ('Path("other.txt").write_text("new")', "table wrote other.txt, which it does not name"),
    ("raise SystemExit(3)", "table: exit status 3, see logs/01_table.log"),
])
def test_a_step_that_does_something_else_is_an_error(small, more, words, capsys):
    code, files, report, text = small(TABLE, more)
    assert code == 1 and words in report["errors"] and words in text and report["result"] == "different"
    assert words in capsys.readouterr().out.partition("did not come out again")[0] or "exit status" in words  # at once, not only at the end


def test_a_step_may_bring_the_record_of_another_one_up_to_date(small, monkeypatch):
    steps = tuple(dataclasses.replace(s, also=("hand.txt",)) for s in _steps.STEPS)
    monkeypatch.setattr(_steps, "STEPS", steps)
    monkeypatch.setattr(R, "STEPS", steps)
    assert small(TABLE, 'Path("hand.txt").write_text("by a script")')[0] == 0
    for s in STEPS:
        for p in s.also:
            assert any(p in q.files for q in STEPS if q is not s) and not matches(p, s.files), (s.name, p)


def test_parts_that_ran_apart_make_one_report(small, tmp_path, capsys):
    _, _, good, _ = small()
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    other = dict(good, parts=["hardware"], files=[dict(good["files"][0], file="results/x.csv", step="synthesis")], steps=[dict(good["steps"][0], name="synthesis", part="hardware")])
    for change, code in (({}, 0), ({"commit": "0" * 40}, 1), ({"result": "different"}, 1)):
        a.write_text(json.dumps(good), encoding="utf-8")
        b.write_text(json.dumps(dict(other, **change)), encoding="utf-8")
        assert R.main(["--merge", str(a), str(b), "--out", str(tmp_path / "both")]) == code
    b.write_text(json.dumps(other), encoding="utf-8")
    R.main(["--merge", str(b), str(a), "--out", str(tmp_path / "both")])
    both = json.loads((tmp_path / "both" / "report.json").read_text(encoding="utf-8"))
    assert both["parts"] == ["model", "hardware"] and len(both["files"]) == 3 and both["seconds"] == pytest.approx(2 * good["seconds"], abs=0.11)
    assert "3 generated files, 3 identical" in capsys.readouterr().out
    assert both["runs"] == 2 and "in 2 runs of the same commit" in (tmp_path / "both" / "report.md").read_text(encoding="utf-8")


def test_a_report_says_when_its_runs_slowed_each_other_down(small, tmp_path, monkeypatch, capsys):
    _, _, good, _ = small()
    def merged(started, *seconds):  # noqa: E306
        paths = [tmp_path / f"{i}.json" for i in range(len(started))]
        for p, t, s in zip(paths, started, seconds):
            p.write_text(json.dumps(dict(good, started=f"2026-12-25 {t} UTC", seconds=s)), encoding="utf-8")
        R.main(["--merge", *map(str, paths), "--out", str(tmp_path / "all")])
        return json.loads((tmp_path / "all" / "report.json").read_text(encoding="utf-8"))["at_once"], (tmp_path / "all" / "report.md").read_text(encoding="utf-8")

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    n, text = merged(("10:20", "10:30", "11:50"), 8000, 3000, 60)  # the last one begins when the second one has ended
    assert n == 2 and "in 3 runs of the same commit, up to 2 at the same time on" in text and "so that each took longer than alone; the duration is their sum" in text
    n, text = merged(("10:20", "10:30"), 500, 3000)
    assert n == 1 and "at the same time" not in text and "in 2 runs of the same commit; the duration is their sum" in text
    monkeypatch.setenv("GITHUB_ACTIONS", "true")  # there every part has a machine of its own
    assert merged(("10:20", "10:30"), 8000, 3000)[0] == 1


def test_a_report_can_be_kept_as_the_one_of_the_guide(small):
    assert small(TABLE, "", "--store")[0] == 0
    for kept, name in zip(RECORDS, ("report.json", "report.md")):
        assert (small.repo / kept).read_bytes() == (small.out / name).read_bytes()


def test_update_takes_the_new_files_over(small):
    assert small(TABLE.replace("9.18", "8.18"), "", "--update")[0] == 0
    assert (small.repo / "results" / "t.csv").read_text(encoding="utf-8") == TABLE.replace("9.18", "8.18")
    assert (small.repo / "page.md").read_text(encoding="utf-8") == PAGE
    rows = [dict(file=k, outcome=k) for k in R.WORDS]
    assert R.to_take_over(rows) == ["rounding", "different", "additional", "undeclared"]


def test_single_steps_and_missing_tools(small, monkeypatch, capsys):
    assert small(TABLE, "", "--only", "table")[0] == 0
    with pytest.raises(SystemExit):
        R.main(["--only", "nothing", "--out", str(small.out)])
    monkeypatch.setattr(_steps, "STEPS", (Step("route", "hardware", "", ((PY, "make.py"),), tools=("no-such-router",)),))
    assert R.main(["--parts", "hardware", "--out", str(small.out)]) == 2
    assert "no-such-router is not installed; needed by: route" in capsys.readouterr().err
    monkeypatch.setattr(_steps, "STEPS", STEPS)
    with pytest.raises(SystemExit):
        R.main(["--parts", "paper", "--out", str(small.out)])
    assert "needs the article: --pdf FILE" in capsys.readouterr().err


# ---------------------------------------------------------------------------------------------------------------
# nothing of the machine enters
# ---------------------------------------------------------------------------------------------------------------
def test_the_steps_see_none_of_the_settings_of_the_caller(tmp_path, monkeypatch):
    for k in ("PYTHONPATH", "PYTHONHASHSEED", "MATPLOTLIBRC", "MPLBACKEND", "LANG", "LC_NUMERIC", "MAKEFLAGS"):
        monkeypatch.setenv(k, "something")
    env = R.environment(tmp_path / "work", tmp_path)
    assert not {"PYTHONHASHSEED", "MATPLOTLIBRC", "MPLBACKEND", "LANG", "LC_NUMERIC", "MAKEFLAGS"} & set(env)
    assert env["PYTHONPATH"] == str(tmp_path / "work" / "python") and env["TZ"] == "UTC" and env["OPENBLAS_NUM_THREADS"] == "1"


def test_an_old_processor_gets_no_instructions_that_it_lacks(tmp_path):
    info = tmp_path / "cpuinfo"
    info.write_text("processor\t: 0\nflags\t\t: fpu sse4_2 avx avx2 fma\n", encoding="utf-8")
    assert E.same_arithmetic(info) == E.SAME_ARITHMETIC == E.same_arithmetic(tmp_path / "not there")
    for flags in ("flags\t\t: fpu sse4_2 avx\n", "Features\t: fp asimd\n"):
        info.write_text(flags, encoding="utf-8")
        assert set(E.SAME_ARITHMETIC) - set(E.same_arithmetic(info)) == {"OPENBLAS_CORETYPE"}


def test_no_setting_of_matplotlib_changes_a_drawing(tmp_path):
    """The stored figures once depended on two lines in the matplotlibrc of one machine."""
    pytest.importorskip("matplotlib")
    (tmp_path / "matplotlibrc").write_text("figure.dpi: 70\nsavefig.dpi: 91\ntext.hinting: force_autohint\nfont.size: 17\naxes.linewidth: 3\nlines.linewidth: 5\n"
                                           "axes.unicode_minus: False\nimage.interpolation: bilinear\nsvg.fonttype: none\n", encoding="utf-8")
    code = textwrap.dedent("""
        import hashlib, sys
        from btpsd import viz
        d = viz.Diagram(40, 20, "title")
        ax = d.fig.add_axes([0.1, 0.1, 0.4, 0.5]); ax.plot([0, 3], [-1, 2]); ax.imshow([[1, 2], [3, 4]], extent=(0, 3, -1, 2))
        d.box(25, 5, 10, 6, "box", "memory"); d.save(sys.argv[1])
        print(hashlib.sha256(open(sys.argv[1] + ".svg", "rb").read()).hexdigest(), hashlib.sha256(open(sys.argv[1] + ".png", "rb").read()).hexdigest())
    """)
    out = []
    for i, extra in enumerate(({}, {"MATPLOTLIBRC": str(tmp_path / "matplotlibrc")})):
        env = {k: v for k, v in os.environ.items() if k != "MATPLOTLIBRC"} | {"PYTHONPATH": str(ROOT / "python")} | extra
        r = subprocess.run([sys.executable, "-c", code, str(tmp_path / f"d{i}")], capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr[-2000:]
        out.append(r.stdout)
    assert out[0] == out[1]


def test_a_stored_picture_stays_if_the_new_one_is_the_same(tmp_path):
    viz = pytest.importorskip("btpsd.viz")
    from test_generated import _png

    p = tmp_path / "a.png"
    viz.write_picture(p, _png(9))
    viz.write_picture(p, _png(1))
    assert p.read_bytes() == _png(9)
    viz.write_picture(p, _png(1, change=2))
    assert p.read_bytes() == _png(1, change=2)


# ---------------------------------------------------------------------------------------------------------------
# the frozen environment
# ---------------------------------------------------------------------------------------------------------------
def test_the_locked_packages():
    locked = E.locked()
    text = E.LOCK.read_text(encoding="utf-8")
    entries = re.split(r"(?m)^(?=[a-z][A-Za-z0-9._-]*==)", text)[1:]
    assert len(entries) == len(locked) and all(e.count("--hash=sha256:") >= 1 for e in entries)
    number = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])  # noqa: E731
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").split():
        name, least = line.split(">=")
        assert number(locked[name]) >= number(least), name
    wanted = re.findall(r"(?m)^([a-z]+)(?:==(\S+))?$", (ROOT / "reproduce" / "requirements.in").read_text(encoding="utf-8"))
    assert all(name in locked and (not v or locked[name] == v) for name, v in wanted)


def test_every_imported_package_is_in_the_frozen_environment():
    """h5py was missing once: the script that cuts the excerpts had run on one machine only, and long ago."""
    scripts = {(ROOT / c[1]) for s in STEPS if s.part != "paper" for c in s.commands if c[0] == PY and c[1] != "-m"}
    sources = sorted(scripts | set((ROOT / "python" / "btpsd").glob("*.py")) | set((ROOT / "python" / "scripts").glob("_*.py")) | set((ROOT / "python" / "tests").glob("*.py")))
    own = {p.stem for d in ("scripts", "tests", "btpsd") for p in (ROOT / "python" / d).glob("*.py")} | {"btpsd"} | {p.stem for p in (ROOT / "scripts").glob("*.py")}
    package = {"PIL": "pillow", "mpl_toolkits": "matplotlib"}
    python = set(sys.stdlib_module_names) | {"tomllib"}  # part of Python since 3.11
    for path in sources:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else []
            for top in {n.partition(".")[0] for n in names} - own - python:
                assert package.get(top, top.lower()) in E.locked(), (path.name, top)


def test_the_container_installs_what_the_steps_need():
    docker = (ROOT / "reproduce" / "Dockerfile").read_text(encoding="utf-8")
    facts = json.loads(E.FACTS.read_text(encoding="utf-8"))
    assert f"ARG ARCHIVE={facts['archive']}" in docker and "APT::Snapshot" in docker and "--require-hashes" in docker
    image = re.search(r"(?m)^FROM (ubuntu:noble-(\d{8})@sha256:[0-9a-f]{64})$", docker)  # noble is the name of Ubuntu 24.04
    assert facts["system"] == "Ubuntu 24.04" and facts["image"] == image.group(1) and image.group(2) <= facts["archive"][:8]
    installed = set(re.search(r"--no-install-recommends \\\n((?:.*\\\n)*?) && rm", docker).group(1).replace("\\", " ").split())
    package = {"vvp": "iverilog", "cc": "g++"}
    assert {package.get(t, t) for s in STEPS for t in s.tools} <= installed and {"fonts-inter", "nodejs", "python3-venv"} <= installed
    for k, v in E.SAME_ARITHMETIC.items():
        assert k == "MKL_NUM_THREADS" or f"{k}={v}" in docker or f'{k}="{v}"' in docker
    assert set(facts["packages"]) <= set(E.locked()) and set(facts["programs"]) == set(E.PROGRAMS)
    dev = json.loads((ROOT / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8"))
    assert (ROOT / ".devcontainer" / dev["build"]["dockerfile"]).resolve() == ROOT / "reproduce" / "Dockerfile"


def test_the_comparison_of_environments():
    rows = E.table()
    assert [r["name"] for r in rows][:3] == ["system", "processor", "Python"] and {r["name"] for r in rows} >= set(E.DRAWING) | set(E.PROGRAMS)
    same = [dict(r, same=True) for r in rows]
    assert E.frozen_drawings(same)
    assert not E.frozen_drawings([dict(r, same=r["name"] != "matplotlib") for r in same])
    assert E.frozen_drawings([dict(r, same=r["name"] != "Yosys") for r in same])  # draws nothing


def test_github_runs_every_part():
    text = (ROOT / ".github" / "workflows" / "reproduce.yml").read_text(encoding="utf-8")
    assert f'parts="{" ".join(ALL)}"' in text and '"model|verilog|hardware|recordings|tests"' in text
    assert "make container" in text and "make reproduce-container PARTS=${{ matrix.part }}" in text and "GITHUB_STEP_SUMMARY" in text
    assert "reproduce.py --merge reports/reproduction-*/report.json" in text and "name: reproduction-${{ matrix.part }}" in text
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "docker save btpsd-reproduce" in release and "docker load -i" in release and "make reproduce-container BUILD=no" in release
    make = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "python/scripts/reproduce.py --parts $(PARTS)" in make and "--network none" in make
    assert "/repository:$(ACCESS)" in make and "ACCESS = $(if $(findstring --update,$(ARGS))$(findstring --store,$(ARGS)),rw,ro)" in make
