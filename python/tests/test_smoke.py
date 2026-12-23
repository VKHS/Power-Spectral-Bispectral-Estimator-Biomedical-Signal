"""Tests of the smoke test itself: it passes on a healthy checkout, and it fails when the things it guards go stale."""
from __future__ import annotations

import dataclasses
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from btpsd import smoke

ROOT = Path(__file__).resolve().parents[2]
FAST = ["environment", "layout", "generated_rtl", "schedule", "fft_model", "psd_model", "bispectrum_model", "model_composer_files",
        "model_composer_model", "verilog_lint", "figure_framework"]


def _by_name(results):
    return {r.name: r for r in results}


def test_fast_checks_pass_on_the_checkout():
    res = _by_name(smoke.run_checks(FAST))
    assert set(res) == set(FAST)
    for name, r in res.items():
        assert r.status in ("PASS", "SKIP"), (name, r.detail)
    assert res["schedule"].status == "PASS" and "207" in res["schedule"].detail
    assert res["fft_model"].status == "PASS" and "bit-exact" in res["fft_model"].detail
    assert res["model_composer_files"].status == "PASS" and "current" in res["model_composer_files"].detail
    assert res["model_composer_model"].status == "PASS" and "one wrong word is caught" in res["model_composer_model"].detail


def test_golden_vectors_check_passes():
    r = _by_name(smoke.run_checks(["golden_vectors"]))["golden_vectors"]
    assert r.status == "PASS", r.detail
    assert "identical" in r.detail


def test_every_check_is_registered_once_and_documented():
    names = [n for n, _, _ in smoke.CHECKS]
    assert len(names) == len(set(names))
    assert {"environment", "layout", "generated_rtl", "golden_vectors", "schedule", "fft_model", "psd_model", "bispectrum_model",
            "bispectrum_theory", "trispectrum_theory", "trispectrum_model", "synthetic_dataset", "paper_structures",
            "model_composer_files", "model_composer_model", "verilog_lint", "icarus_testbenches", "xsim_testbenches",
            "figure_framework", "figures_present"} <= set(names)
    for _, _, meta in smoke.CHECKS:
        assert meta["doc"], "a check without a docstring"


def test_quick_skips_slow_checks_and_xsim_is_opt_in(monkeypatch):
    res = _by_name(smoke.run_checks(None, quick=True, xsim=False))
    assert "xsim_testbenches" not in res  # optional checks only run on request
    assert res["golden_vectors"].status == "SKIP" and res["icarus_testbenches"].status == "SKIP"
    monkeypatch.setattr(smoke.shutil, "which", lambda tool: None)  # on a computer with Vivado it would run for minutes
    assert "xsim_testbenches" in _by_name(smoke.run_checks(["xsim_testbenches"]))


def test_icarus_check_skips_without_the_tools_and_never_reports_a_pass_it_did_not_run(monkeypatch):
    short = ("cru", "bfly", "sq", "fft", "sg")  # about three seconds; `make smoke` and `make sim` run all ten testbenches
    assert set(short) < set(smoke.TESTBENCHES)
    monkeypatch.setattr(smoke, "TESTBENCHES", short)
    r = _by_name(smoke.run_checks(["icarus_testbenches"]))["icarus_testbenches"]
    if not all(shutil.which(t) for t in ("iverilog", "vvp", "make")):
        assert r.status == "SKIP" and "not found" in r.detail
        return
    assert r.status == "PASS" and re.findall(r"(\w+) [0-9.]+s", r.detail) == list(short), r.detail
    # a result that is right but takes another number of clock cycles is noticed
    measured = smoke._measured
    monkeypatch.setattr(smoke, "_measured", lambda t: [ln.replace("TRACE,fft,204,", "TRACE,fft,205,") for ln in measured(t)])
    r = _by_name(smoke.run_checks(["icarus_testbenches"]))["icarus_testbenches"]
    assert r.status == "FAIL" and r.detail.startswith("fft: the trace or the cycle counts differ"), r.detail
    monkeypatch.setattr(smoke, "_measured", measured)
    # a testbench that does not compile must not pass on the log of the run before it
    run = smoke._run
    monkeypatch.setattr(smoke, "_run", lambda cmd, **k: run([*cmd, "IV=false"], **k))
    r = _by_name(smoke.run_checks(["icarus_testbenches"]))["icarus_testbenches"]
    assert r.status == "FAIL" and r.detail.startswith("cru:"), r.detail


def test_xsim_check_fails_loudly_without_vivado():
    if shutil.which("xvlog"):
        pytest.skip("Vivado is installed here")
    r = _by_name(smoke.run_checks(["xsim_testbenches"]))["xsim_testbenches"]
    assert r.status == "FAIL" and "settings64.sh" in r.detail  # requested but impossible: a failure, not a skip


def test_a_stale_generated_file_is_detected(monkeypatch, tmp_path):
    g = smoke._script("gen_rtl")
    monkeypatch.setattr(g, "consts_vh", lambda: "// stale\n")
    r = _by_name(smoke.run_checks(["generated_rtl"]))["generated_rtl"]
    assert r.status == "FAIL" and "btpsd_consts.vh" in r.detail


def test_a_stale_vector_is_detected(monkeypatch):
    g = smoke._script("gen_vectors")
    real = g.write_all

    def tampered(out):
        s = real(out)
        p = Path(out) / "cru_wl16_out.mem"
        p.write_text(p.read_text(encoding="utf-8").replace("\n", "\n0", 1), encoding="utf-8")
        return s

    monkeypatch.setattr(g, "write_all", tampered)
    r = _by_name(smoke.run_checks(["golden_vectors"]))["golden_vectors"]
    assert r.status == "FAIL" and "cru_wl16_out.mem" in r.detail


def test_a_wrong_latency_constant_is_detected(monkeypatch):
    from btpsd import rtlmodel

    monkeypatch.setattr(rtlmodel, "LAT_BFLY", rtlmodel.LAT_BFLY + 1)
    r = _by_name(smoke.run_checks(["schedule"]))["schedule"]
    assert r.status == "FAIL" and "btpsd_params.vh" in r.detail


def test_exceptions_become_failures_not_crashes(monkeypatch):
    def boom():
        raise RuntimeError("boom")

    monkeypatch.setattr(smoke, "CHECKS", [("boom", boom, {"slow": False, "optional": False, "doc": "x"})])
    r = smoke.run_checks()[0]
    assert r.status == "FAIL" and "RuntimeError: boom" in r.detail


def test_command_line_exit_status_and_listing():
    p = subprocess.run([sys.executable, str(ROOT / "python" / "scripts" / "smoke_test.py"), "--list"], capture_output=True, text=True)
    assert p.returncode == 0 and "fft_model" in p.stdout and "[slow, optional]" in p.stdout
    p = subprocess.run([sys.executable, str(ROOT / "python" / "scripts" / "smoke_test.py"), "--only", "nonsense"], capture_output=True, text=True)
    assert p.returncode == 2 and "unknown check" in p.stdout
    p = subprocess.run([sys.executable, str(ROOT / "python" / "scripts" / "smoke_test.py"), "--only", "schedule,fft_model"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and "2 passed, 0 failed" in p.stdout


def test_xsim_script_is_well_formed():
    s = (ROOT / "sim" / "xsim_smoke.sh").read_text(encoding="utf-8")
    assert s.startswith("#!/usr/bin/env bash") and "NOT EXECUTED" in s
    for tb in ("tb_cru_rotate", "tb_r8_butterfly", "tb_mag_sq_odd", "tb_fft512_mem", "tb_psd_top", "tb_bispectrum_top",
               "tb_bt_psd_mc", "tb_sig_gen", "tb_bt_psd_selftest"):
        assert tb in s
    # the same source lists as sim/Makefile
    mk = (ROOT / "sim" / "Makefile").read_text(encoding="utf-8")
    for token in ("rtl/ram_1r1w.v", "rtl/r8_butterfly.v", "rtl/fft512_mem.v", "rtl/mag_sq_odd.v", "rtl/psd_engine.v", "rtl/bt_psd_top.v",
                  "rtl/bispectrum_engine.v", "rtl/bt_bispectrum_top.v", "modelcomposer/hdl/bt_psd_mc.v",
                  "modelcomposer/hdl/bt_psd_mc_bundle.v", "modelcomposer/hdl/sig_gen.v", "modelcomposer/hdl/sig_rom.v",
                  "modelcomposer/hdl/bt_psd_selftest.v"):
        assert token in s and token in mk
    bash = shutil.which("bash")
    if bash:
        assert subprocess.run([bash, "-n", str(ROOT / "sim" / "xsim_smoke.sh")]).returncode == 0
        p = subprocess.run([bash, str(ROOT / "sim" / "xsim_smoke.sh")], capture_output=True, text=True, env={"PATH": "/nonexistent"})
        assert p.returncode == 2 and "settings64.sh" in p.stderr


def test_both_simulation_scripts_work_in_a_folder_with_a_space_in_its_name(tmp_path):
    root = tmp_path / "my copy"
    for d in ("rtl", "tb", "sim/vectors", "modelcomposer/hdl"):
        shutil.copytree(ROOT / d, root / d)
    for f in ("sim/Makefile", "sim/xsim_smoke.sh"):
        shutil.copy(ROOT / f, root / f)
    # stand-ins for the compilers that look for every file and folder they are given; the simulator reads one vector file
    tools = tmp_path / "tools"
    tools.mkdir()
    look = 'for f in "$@"; do case "$f" in *.v|*/*.v|-I*) [ -e "${f#-I}" ] || { echo "missing: $f"; exit 1; };; esac; done\n'
    passed = '[ -s sim/vectors/cru_wl16_in.mem ] || exit 1\necho "TB_RESULT: PASS"\n'
    for name, body in {"iverilog": look, "xvlog": look, "xelab": "", "vvp": passed, "xsim": passed}.items():
        (tools / name).write_text("#!/bin/sh\n" + body, encoding="utf-8")
        (tools / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}
    assert (root / "sim" / "vectors" / "cru_wl16_in.mem").is_file()
    for command in (["make", "-C", str(root / "sim"), "all"], ["bash", str(root / "sim" / "xsim_smoke.sh")]):
        if shutil.which(command[0]) is None:
            continue
        r = subprocess.run(command, capture_output=True, text=True, env=env, cwd=tmp_path)
        assert r.returncode == 0 and r.stdout.count("TB_RESULT: PASS") >= len(smoke.TESTBENCHES), (r.stdout + r.stderr)[-1500:]
        (root / "rtl" / "cru_rotate.v").rename(root / "rtl" / "away.v")  # the stand-ins do look
        assert subprocess.run(command, capture_output=True, env=env, cwd=tmp_path).returncode != 0
        (root / "rtl" / "away.v").rename(root / "rtl" / "cru_rotate.v")


def test_smoke_testbench_list_matches_the_makefile_and_the_xsim_script():
    mk = (ROOT / "sim" / "Makefile").read_text(encoding="utf-8")
    all_line = re.search(r"(?m)^all:\s*(.+)$", mk).group(1).split()
    assert tuple(all_line) == smoke.TESTBENCHES
    for t in smoke.TESTBENCHES:
        assert re.search(rf"(?m)^{t}:\s", mk), f"no target {t} in sim/Makefile"
    xs = (ROOT / "sim" / "xsim_smoke.sh").read_text(encoding="utf-8")
    default = re.search(r"\|\| TARGETS=\(([^)]*)\)", xs).group(1).split()
    assert tuple(default) == smoke.TESTBENCHES
    for t in smoke.TESTBENCHES:
        assert f"[{t}]=" in xs


def test_a_stale_model_composer_file_is_detected(monkeypatch):
    g = smoke._script("gen_mc")
    real = g.bundle_text
    monkeypatch.setattr(g, "bundle_text", lambda *a, **k: real(*a, **k) + "// stale\n")
    r = _by_name(smoke.run_checks(["model_composer_files"]))["model_composer_files"]
    assert r.status == "FAIL" and "bt_psd_mc_bundle.v" in r.detail and "gen_mc.py" in r.detail


def test_the_bispectrum_peak_is_compared_up_to_its_symmetry(monkeypatch):
    """B(f1, f2) = B(f2, f1): which of the two equal points comes first is a matter of rounding, a wrong frequency is not."""
    import numpy as np

    from btpsd import bispectrum as B

    direct = B.bispectrum_direct
    monkeypatch.setattr(B, "bispectrum_direct", lambda *a, **k: direct(*a, **k).T)
    r = _by_name(smoke.run_checks(["bispectrum_model"]))["bispectrum_model"]
    assert r.status == "PASS" and "peak at (f1, f2) = (32, 104)" in r.detail, r.detail
    monkeypatch.setattr(smoke, "BSP_MIN_DB", -300.0)  # leave only the comparison of the peaks
    monkeypatch.setattr(B, "bispectrum_direct", lambda *a, **k: np.roll(direct(*a, **k), 1, axis=0))
    r = _by_name(smoke.run_checks(["bispectrum_model"]))["bispectrum_model"]
    assert r.status == "FAIL" and "peak at" in r.detail, r.detail


def test_a_changed_table_or_drawing_of_the_paper_is_detected(monkeypatch):
    from btpsd import crunet, paperdata

    r = _by_name(smoke.run_checks(["paper_structures"]))["paper_structures"]
    assert r.status == "PASS" and "45 + 21 of 128" in r.detail and "24 multiples" in r.detail, r.detail
    table1, load = paperdata.table1, crunet.load

    def late():
        t = table1()
        t["R3"] = {clock: None if clock == 3 else word for clock, word in t["R3"].items()}
        return t

    monkeypatch.setattr(paperdata, "table1", late)
    r = _by_name(smoke.run_checks(["paper_structures"]))["paper_structures"]
    assert r.status == "FAIL" and "leaves the rule" in r.detail, r.detail
    monkeypatch.setattr(paperdata, "table1", table1)

    def other_shift():
        d = load()
        n = next(n for n, b in enumerate(d.blocks) if b.kind == "shift")
        d.blocks[n] = dataclasses.replace(d.blocks[n], shift=d.blocks[n].shift + 3)
        return d

    monkeypatch.setattr(crunet, "load", other_shift)
    r = _by_name(smoke.run_checks(["paper_structures"]))["paper_structures"]
    assert r.status == "FAIL" and "Fig. 17" in r.detail, r.detail


def test_a_wrong_generator_constant_is_detected(monkeypatch):
    from btpsd import siggen

    monkeypatch.setattr(siggen, "TAPS", 0x80200002)  # not a maximal-length polynomial: the state sequence repeats early
    r = _by_name(smoke.run_checks(["model_composer_model"]))["model_composer_model"]
    assert r.status == "FAIL" and "LFSR repeats" in r.detail, r.detail


def test_the_stored_cycle_counts_cover_the_testbenches_that_measure_something():
    n = {t: len(smoke._measured(t)) for t in smoke.TESTBENCHES}
    assert n == {"cru": 0, "bfly": 0, "sq": 42, "fft": 217, "psd": 27, "bsp": 20, "mc": 2, "mcb": 2, "sg": 0, "st": 1}
    assert "OCC,bsp_top,2,1285" in smoke._measured("bsp")  # one more cycle per copied frame would change this line
