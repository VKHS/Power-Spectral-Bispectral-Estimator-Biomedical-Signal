"""When is a generated file the stored one?  The rules of ``btpsd/compare.py`` and the command ``make compare``."""
import base64
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import compare_generated as G  # noqa: E402

from btpsd import compare as C  # noqa: E402


@pytest.mark.parametrize("a, b, same", [
    ("9.184696411e-06", "9.184696412e-06", True),  # AVX-512 and AVX2: the last digit of ten
    ("9.184696411e-06", "9.184696413e-06", False),
    ("9.99", "10.0", True), ("0.25", "0.2501", True), ("0.25", "0.2581", False),
    ("0.30000000000000004", "0.3", True), ("1.5", "-1.5", False), ("1.0e-3", "1.0e-2", False), ("-0.000", "0.000", True),
])
def test_one_unit_in_the_last_digit(a, b, same):
    assert C.close(a, b) is same and C.close(b, a) is same


def test_text_and_integers_are_exact():
    old = 'emg,512,1.250,7\neeg,64,2.5e-3,9\n<img src="a.png" width="662" alt="x">\n'
    assert C.compare_text(old, old.replace("1.250", "1.251").replace("2.5e-3", "2.4e-3").replace("662", "659")) == (2, "")
    for a, b in (("512", "513"), ("eeg", "ecg"), (",9", ",8"), ("1.250", "1.260"), ("1.250", "nan"), ('alt="x"', 'alt="y"'), ("a.png", "b.png")):
        assert C.compare_text(old, old.replace(a, b))[1], (a, b)
    assert "line 2" in C.compare_text(old, old.replace("eeg", "ecg"))[1]
    assert C.compare_text(old, old + "more 1.5\n")[1] and C.compare_text(old + "more 1.5\n", old)[1]


def _png(level: int, change: int = 0, size=(40, 30)) -> bytes:
    Image = pytest.importorskip("PIL.Image")
    im = Image.new("RGB", size, "#fcfcfb")
    for x in range(0, size[0], 3):
        im.putpixel((x, x % size[1]), (x, 90, 200))
    im.putpixel((5, 5), (200, 0, change))
    out = io.BytesIO()
    im.save(out, "PNG", compress_level=level)
    return out.getvalue()


def _svg(png: bytes, line: str = "M 0 0 L 9 9") -> bytes:
    name = hashlib.sha256(png).hexdigest()[:10]
    return (f'<svg viewBox="0 0 90 60"><image xlink:href="data:image/png;base64,\n{base64.encodebytes(png).decode()}" id="image{name}" width="40" height="30"/>'
            f'<path d="{line}"/></svg>').encode()


def test_a_picture_is_its_pixels():
    a, b, other = _png(9), _png(1), _png(9, change=1)
    assert a != b and C.outcome("docs/figures/f.png", a, a) == ("identical", "")
    assert C.outcome("docs/figures/f.png", a, b)[0] == "same content"  # another compression
    assert C.outcome("docs/figures/f.png", a, other) == ("different", "other pixels")  # one colour of one pixel, by one step
    assert C.outcome("docs/figures/f.png", a, other, frozen=False)[0] == "redrawn"
    assert C.outcome("docs/figures/f.png", a, _png(9, size=(60, 30)), frozen=False)[0] == "different"  # not even the size
    assert C.outcome("docs/figures/f.png", a, b"no picture", frozen=False)[0] == "different"
    # an SVG with a picture inside: the compression and the name made from it do not count, everything else does
    assert _svg(a) != _svg(b) and C.outcome("f.svg", _svg(a), _svg(b))[0] == "same content"
    assert C.outcome("f.svg", _svg(a), _svg(other))[0] == C.outcome("f.svg", _svg(a), _svg(a, "M 0 0 L 9 8"))[0] == "different"
    assert C.outcome("f.svg", _svg(a), _svg(a, "M 0 0 L 9 8"), frozen=False)[0] == "redrawn"


def test_a_list_of_picture_sizes_follows_the_pictures():
    f, a = "docs/figures/panels/manifest.json", b'[{"file": "a.png", "width": 772, "height": 468}]'
    b = a.replace(b"468", b"458")
    assert C.outcome(f, a, b, frozen=False)[0] == "redrawn" and C.outcome(f, a, b)[0] == "different"  # in the frozen environment every pixel counts
    assert C.outcome(f, a, b.replace(b"a.png", b"b.png"), frozen=False)[0] == "different"
    assert C.outcome("results/other.json", a, b, frozen=False)[0] == "different"


def test_every_time_in_the_stored_logs_is_known_as_one():
    """nextpnr prints some of its times under other names; two logs of a complete run counted as different for that reason once."""
    logs = sorted((ROOT / "results" / "hw").rglob("*.log.txt"))
    assert len(logs) > 10
    for p in logs:
        text = p.read_text(encoding="utf-8")
        assert "s" not in {ln[-1:] for ln in C.without_run_times(p.relative_to(ROOT).as_posix(), text).splitlines() if re.search(r"\d ?s$", ln)}, p.name


def test_only_the_run_times_of_a_run_may_differ():
    csv = b"tag,lut,yosys_seconds\nxc7_fft,7879,25\n"
    assert C.outcome("results/hw_synth_xc7.csv", csv, csv.replace(b",25", b",31"))[0] == "same content"
    assert C.outcome("results/hw_synth_xc7.csv", csv, csv.replace(b"7879", b"7880"))[0] == "different"
    assert C.outcome("results/other.csv", csv, csv.replace(b",25", b",31"))[0] == "different"  # a column of that name elsewhere is a result
    log = b"Info: Router1 time 2.95s\nInfo: HeAP Placer Time: 1.20s\nInfo:   of which spreading cells: 0.67s\nInfo: Checksum: 0xa62f0fa6\n"
    path = "results/hw/ecp5/a.log.txt"
    assert C.outcome(path, log, log.replace(b"2.95", b"13.1").replace(b"1.20", b"0.90").replace(b"0.67", b"1.1"))[0] == "same content"
    assert C.outcome(path, log, log.replace(b"0xa62f0fa6", b"0xa62f0fa7"))[0] == "different"
    run = {"date": "2026-12-23", "numpy": "2.5.3", "seeds": [0, 1], "runtime_s": 24.3}
    new = dict(run, date="2027-01-01", numpy="2.6.0", runtime_s=9.1)
    old, new = (json.dumps(v).encode() for v in (run, new))
    assert C.outcome("results/provenance.json", old, new)[0] == "same content"
    assert C.outcome("results/provenance.json", old, new.replace(b"[0, 1]", b"[0, 2]"))[0] == "different"


def test_verilog_and_vectors_have_no_tolerance():
    assert C.outcome("rtl/a.v", b"assign x = 1.50;\n", b"assign x = 1.51;\n") == ("different", "line 1: '0;\\n' is now '1;\\n'")
    assert C.outcome("sim/vectors/x.mem", b"0a1\n0a2\n", b"0a1\n0a3\n")[0] == "different"
    assert C.outcome("data/recordings/x.dat", b"\xff\x00\x01", b"\xff\x00\x02")[0] == "different"


# ---------------------------------------------------------------------------------------------------------------
@pytest.fixture
def repo(tmp_path, monkeypatch):
    if not shutil.which("git"):
        pytest.skip("needs git")
    table = b"signal,value\nemg,9.184696411e-06\n"
    (tmp_path / "t.csv").write_bytes(table)
    (tmp_path / "m.json").write_text(json.dumps({"t.csv": hashlib.sha256(table).hexdigest()}), encoding="utf-8")
    (tmp_path / "r.v").write_text("assign x = 16'd3;\n", encoding="utf-8")
    (tmp_path / "docs" / "figures").mkdir(parents=True)
    (tmp_path / "docs" / "figures" / "f.png").write_bytes(_png(9))
    for args in (["init", "-q"], ["add", "--all"], ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", "commit", "-qm", "t"]):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True)
    monkeypatch.setattr(G, "ROOT", tmp_path)
    return tmp_path


def _write(repo, value):
    table = f"signal,value\nemg,{value}\n".encode()
    (repo / "t.csv").write_bytes(table)
    (repo / "m.json").write_text(json.dumps({"t.csv": hashlib.sha256(table).hexdigest()}), encoding="utf-8")


def test_a_rounded_digit_and_its_checksum_pass(repo, capsys):
    assert G.main([], frozen=True) == 0
    _write(repo, "9.184696412e-06")
    (repo / "docs" / "figures" / "f.png").write_bytes(_png(1))
    assert G.main([], frozen=True) == 0 and "t.csv: 1 number differs" in capsys.readouterr().out
    (repo / "docs" / "figures" / "f.png").write_bytes(_png(9, change=7))
    assert G.main([], frozen=False) == 0 and "not compared" in capsys.readouterr().out
    assert G.main([], frozen=True) == 1 and "f.png: other pixels" in capsys.readouterr().out


@pytest.mark.parametrize("change, message", [
    (lambda r: _write(r, "9.184696421e-06"), "t.csv: line 2"),
    (lambda r: (r / "m.json").write_text(json.dumps({"t.csv": "0" * 64}), encoding="utf-8"), "m.json: line 1"),  # not the file's checksum
    (lambda r: (r / "r.v").write_text("assign x = 16'd4;\n", encoding="utf-8"), "r.v: line 1"),
    (lambda r: (r / "new.csv").write_text("1\n", encoding="utf-8"), "new.csv: not in the commit"),
    (lambda r: (r / "docs" / "figures" / "f.png").unlink(), "f.png: missing"),
])
def test_everything_else_is_an_error(repo, capsys, change, message):
    change(repo)
    assert G.main([], frozen=False) == 1 and message in capsys.readouterr().out
