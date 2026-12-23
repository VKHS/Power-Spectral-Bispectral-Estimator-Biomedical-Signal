"""The comparison behind the CI job `regenerate`: it accepts the rounding of a last digit and nothing else."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import compare_generated as G  # noqa: E402


@pytest.mark.parametrize("a, b, same", [
    ("9.184696411e-06", "9.184696412e-06", True),  # AVX-512 and AVX2: the last digit of ten
    ("9.184696411e-06", "9.184696413e-06", False),
    ("9.99", "10.0", True), ("0.25", "0.2501", True), ("0.25", "0.2581", False),
    ("0.30000000000000004", "0.3", True), ("1.5", "-1.5", False), ("1.0e-3", "1.0e-2", False), ("-0.000", "0.000", True),
])
def test_one_unit_in_the_last_digit(a, b, same):
    assert G.close(a, b) is same and G.close(b, a) is same


def test_text_and_integers_are_exact():
    old = 'emg,512,1.250,7\neeg,64,2.5e-3,9\n<img src="a.png" width="662" alt="x">\n'
    assert G.compare_text(old, old.replace("1.250", "1.251").replace("2.5e-3", "2.4e-3").replace("662", "659"), {}) == (2, "")
    for a, b in (("512", "513"), ("eeg", "ecg"), (",9", ",8"), ("1.250", "1.260"), ("1.250", "nan"), ('alt="x"', 'alt="y"'), ("a.png", "b.png")):
        assert G.compare_text(old, old.replace(a, b), {})[1], (a, b)
    assert "line 2" in G.compare_text(old, old.replace("eeg", "ecg"), {})[1]
    assert G.compare_text(old, old + "more 1.5\n", {})[1] and G.compare_text(old + "more 1.5\n", old, {})[1]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    if not shutil.which("git"):
        pytest.skip("needs git")
    table = b"signal,value\nemg,9.184696411e-06\n"
    (tmp_path / "t.csv").write_bytes(table)
    (tmp_path / "m.json").write_text(json.dumps({"t.csv": hashlib.sha256(table).hexdigest()}), encoding="utf-8")
    (tmp_path / "r.v").write_text("assign x = 16'd3;\n", encoding="utf-8")
    (tmp_path / "docs" / "figures").mkdir(parents=True)
    (tmp_path / "docs" / "figures" / "f.svg").write_text("<svg/>", encoding="utf-8")
    for args in (["init", "-q"], ["add", "--all"], ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", "commit", "-qm", "t"]):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True)
    monkeypatch.setattr(G, "ROOT", tmp_path)
    return tmp_path


def _write(repo, value):
    table = f"signal,value\nemg,{value}\n".encode()
    (repo / "t.csv").write_bytes(table)
    (repo / "m.json").write_text(json.dumps({"t.csv": hashlib.sha256(table).hexdigest()}), encoding="utf-8")


def test_a_rounded_digit_and_its_checksum_pass(repo, capsys):
    assert G.main([]) == 0
    _write(repo, "9.184696412e-06")
    (repo / "docs" / "figures" / "f.svg").write_text("<svg></svg>", encoding="utf-8")  # drawings are not compared
    assert G.main([]) == 0 and "t.csv: 1 numbers differ" in capsys.readouterr().out


@pytest.mark.parametrize("change, message", [
    (lambda r: _write(r, "9.184696421e-06"), "t.csv: line 2"),
    (lambda r: (r / "m.json").write_text(json.dumps({"t.csv": "0" * 64}), encoding="utf-8"), "m.json: line 1"),  # not the file's checksum
    (lambda r: (r / "r.v").write_text("assign x = 16'd4;\n", encoding="utf-8"), "r.v: differs"),
    (lambda r: (r / "new.csv").write_text("1\n", encoding="utf-8"), "new.csv: not in the commit"),
    (lambda r: (r / "docs" / "figures" / "f.svg").unlink(), "f.svg: missing"),
])
def test_everything_else_is_an_error(repo, capsys, change, message):
    change(repo)
    assert G.main([]) == 1 and message in capsys.readouterr().out


def test_the_ci_job_uses_it():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "make vectors synthetic experiments hos figures" in ci and "python/scripts/compare_generated.py" in ci
