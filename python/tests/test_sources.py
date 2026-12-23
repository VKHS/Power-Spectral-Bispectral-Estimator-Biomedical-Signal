"""Rules for the Python sources and the first steps of the README that keep the repository independent of the machine."""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = sorted([*(ROOT / "python").rglob("*.py"), *(ROOT / "scripts").glob("*.py")])
README = (ROOT / "README.md").read_text(encoding="utf-8")
NOT_FILES = {"Image", "pdfplumber", "pymupdf", "os"}  # their open() is another function


def _mode(call: ast.Call, position: int) -> str:
    for k in call.keywords:
        if k.arg == "mode":
            return ast.literal_eval(k.value)
    a = call.args[position:position + 1]
    return a[0].value if a and isinstance(a[0], ast.Constant) and isinstance(a[0].value, str) else "r"


def _text_access(call: ast.Call) -> bool:
    """True for a call that reads or writes a text file."""
    f = call.func
    if isinstance(f, ast.Name):
        return f.id == "open" and "b" not in _mode(call, 1)
    if not isinstance(f, ast.Attribute):
        return False
    if f.attr in ("read_text", "write_text"):
        return True
    return f.attr == "open" and not (isinstance(f.value, ast.Name) and f.value.id in NOT_FILES) and "b" not in _mode(call, 0)


def _problems(source: str) -> list[str]:
    tree = ast.parse(source)
    closed = {id(n) for w in ast.walk(tree) if isinstance(w, ast.With) for i in w.items for n in ast.walk(i.context_expr)}
    out = []
    for c in ast.walk(tree):
        if isinstance(c, ast.Call) and _text_access(c):
            if not any(k.arg == "encoding" for k in c.keywords):
                out.append(f"line {c.lineno}: no encoding")
            if ast.unparse(c.func).split(".")[-1] == "open" and id(c) not in closed:
                out.append(f"line {c.lineno}: opened outside a with statement")
    return out


def test_text_files_are_read_and_written_as_utf8_and_closed():
    """Without a named encoding Python takes that of the system: the files of this repository then fail on a plain C locale."""
    assert len(SOURCES) > 100
    found = {p.relative_to(ROOT).as_posix(): _problems(p.read_text(encoding="utf-8")) for p in SOURCES}
    assert {p: x for p, x in found.items() if x} == {}


def test_the_rule_finds_what_it_looks_for():
    assert _problems("p.read_text()") == ["line 1: no encoding"]
    assert _problems("p.write_text(t)\nwith open(p) as f: pass") == ["line 1: no encoding", "line 2: no encoding"]
    assert _problems("x = open(p, encoding='utf-8').read()") == ["line 1: opened outside a with statement"]
    assert _problems("with p.open('rb') as f: pass\nImage.open(p)\np.read_text(encoding='utf-8')") == []


def test_no_source_needs_a_newer_python_than_the_project_names():
    low = tuple(int(v) for v in re.search(r'requires-python = ">=(\d+)\.(\d+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")).groups())
    assert low == (3, 10) and sys.version_info >= low
    for p in SOURCES:
        ast.parse(p.read_text(encoding="utf-8"), filename=str(p), feature_version=low)


def test_the_versions_are_the_same_everywhere():
    req = dict(re.findall(r"(?m)^(\w+)>=([\d.]+)$", (ROOT / "requirements.txt").read_text(encoding="utf-8")))
    assert set(req) == {"numpy", "scipy", "matplotlib", "pytest", "pillow"}
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for name in ("numpy", "scipy", "matplotlib", "pytest"):
        assert f'"{name}>={req[name]}"' in project, name
    smoke = (ROOT / "python" / "btpsd" / "smoke.py").read_text(encoding="utf-8")
    for name in ("numpy", "scipy"):
        assert f"{name} {req[name]} or newer needed" in smoke, name
        assert f">= ({', '.join(req[name].split('.'))})" in smoke, name


def test_the_commands_of_the_quick_start_exist():
    start = README.split("## Work on the repository", 1)[1].split("\n## ", 1)[0]
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    phony = set(re.search(r"(?m)^\.PHONY:(.*)$", makefile).group(1).split())
    named = re.findall(r"(?m)^make (\w+)", start)
    assert len(named) >= 8 and set(named) <= phony
    for target in named:
        assert re.search(rf"(?m)^{target}:", makefile), target
        assert re.search(rf'(?m)^\t@echo "{target} ', makefile), f"make help does not explain {target}"
    for script in re.findall(r"python/scripts/\w+\.py", makefile):
        assert (ROOT / script).is_file(), script
