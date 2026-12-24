"""Store what the testbenches measured: the trace lines of ``make sim`` as CSV files under ``results/``.

    make sim                                       # Icarus Verilog, about four minutes; writes sim/work/*.log
    python python/scripts/store_simulation.py

The self-checking testbenches in ``tb/`` print ``TRACE``, ``OCC`` and ``HIST`` lines next to their pass/fail output (see the comments in
the testbenches); the Model Composer testbenches print ``MC`` lines with the clock cycles to ``done``.  This script checks that every
testbench passed and writes

    results/rtl_trace_fft512.csv         per-cycle signals of the first 512-point transform
    results/rtl_trace_squarer.csv        per-cycle signals of three squarer examples
    results/rtl_state_occupancy.csv      cycles per state of the top levels and engines (whole testbench run)
    results/rtl_squarer_wait_hist.csv    residence time of the PSD engine in W_S, binned by floor(log2(cycles))
    results/rtl_mc_cycles.csv            clock cycles to ``done`` of the Model Composer wrapper and of the self-test
    results/rtl_sim_provenance.json      how the numbers were made

These files hold what the *RTL simulation* measured; nothing in them comes from the Python models.  A cycle trace does not depend on
the simulator: Verilator prints the same lines (``make verilator``).
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

from _common import RESULTS, ROOT
from btpsd.rtlparse import RTL_DIR, parse_all

LOGS = ("cru", "bfly", "sq", "fft", "psd", "bsp", "mc", "mcb", "sg", "st")  # the targets of sim/Makefile, in its order
LINE = re.compile(r"^(TRACE|OCC|HIST),(.*?)\s*$")
MC_RUN = re.compile(r"^MC,run,(\d+),cycles_from_start_to_done,(\d+)\s*$")
MC_SELFTEST = re.compile(r"^MC,selftest,cycles_from_reset_to_done,(\d+)\s*$")
EXPECTED_TESTBENCHES = ["tb_bispectrum_top", "tb_bt_psd_mc", "tb_bt_psd_selftest", "tb_cru_rotate", "tb_fft512_mem",
                        "tb_mag_sq_odd", "tb_psd_top", "tb_r8_butterfly", "tb_sig_gen"]
MODULE_OF = {"psd_top": "bt_psd_top", "psd_engine": "psd_engine", "bsp_top": "bt_bispectrum_top",
             "bsp_engine": "bispectrum_engine"}


def simulator(iverilog: str = "iverilog") -> str:
    """The first line of ``iverilog -V``, for the record of a simulation."""
    return subprocess.run([iverilog, "-V"], capture_output=True, text=True, check=True).stdout.splitlines()[0].strip()


def _write(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"wrote {path.relative_to(RESULTS.parent)} ({len(rows)} rows)")


def main() -> int:
    work = ROOT / "sim" / "work"
    absent = [t for t in LOGS if not (work / f"{t}.log").is_file()]
    if absent:
        print(f"no log of {', '.join(absent)} in sim/work: run make sim first", file=sys.stderr)
        return 1
    text = "\n".join((work / f"{t}.log").read_text(errors="replace", encoding="utf-8") for t in LOGS)
    fft, sq, occ, hist = [], [], [], []
    mc_run: dict[int, list[int]] = {}  # tb_bt_psd_mc runs twice (sources and bundle): the counts must agree
    selftest: list[int] = []
    for ln in text.splitlines():
        m = MC_RUN.search(ln)
        if m:
            mc_run.setdefault(int(m.group(1)), []).append(int(m.group(2)))
            continue
        m = MC_SELFTEST.search(ln)
        if m:
            selftest.append(int(m.group(1)))
            continue
        m = LINE.search(ln)
        if not m:
            continue
        kind, rest = m.group(1), m.group(2).split(",")
        if kind == "TRACE" and rest[0] == "fft":
            fft.append([int(v) for v in rest[1:]])
        elif kind == "TRACE" and rest[0] == "sq":
            sq.append([int(v) for v in rest[1:]])
        elif kind == "OCC":
            occ.append((rest[0], int(rest[1]), int(rest[2])))
        elif kind == "HIST":
            hist.append((int(rest[1]), int(rest[2])))

    results = sorted({m.group(1) for m in re.finditer(r"TB_RESULT: PASS (\w+)", text)})
    failed = re.findall(r"TB_RESULT: FAIL.*", text)
    if failed or results != EXPECTED_TESTBENCHES:
        print(f"testbench results: passed {results}, failed {failed}", file=sys.stderr)
        return 1
    if not (fft and sq and occ and hist):
        print("the logs have no trace lines", file=sys.stderr)
        return 1
    if sorted(mc_run) != [0, 1] or len(selftest) != 1 or any(len(set(v)) != 1 for v in mc_run.values()):
        print(f"the logs have no consistent MC cycle lines: runs {mc_run}, self-test {selftest}", file=sys.stderr)
        return 1

    mods = parse_all(RTL_DIR)
    fft_states = {v: k for k, v in mods["fft512_mem"].states.items()}
    _write(RESULTS / "rtl_trace_fft512.csv", ["cycle", "ld_en", "start", "busy", "done", "iss_v", "iss_p", "iss_b", "st", "state"],
           [r + [fft_states[r[-1]]] for r in fft])
    _write(RESULTS / "rtl_trace_squarer.csv", ["example", "cycle", "start", "busy", "done", "re", "im", "p"], sq)
    rows = []
    for tb, value, cycles in occ:
        names = {v: k for k, v in mods[MODULE_OF[tb]].states.items()}
        rows.append([tb, MODULE_OF[tb], value, names[value], cycles])
    _write(RESULTS / "rtl_state_occupancy.csv", ["testbench", "module", "state_value", "state", "cycles"], rows)
    _write(RESULTS / "rtl_squarer_wait_hist.csv", ["log2_bin", "cycles_from", "cycles_to", "bins"],
           [[k, 2 ** k, 2 ** (k + 1) - 1, n] for k, n in hist])
    _write(RESULTS / "rtl_mc_cycles.csv", ["testbench", "run", "measure", "cycles"],
           [["tb_bt_psd_mc", r, "cycles_from_start_to_done", mc_run[r][0]] for r in sorted(mc_run)]
           + [["tb_bt_psd_selftest", 0, "cycles_from_reset_to_done", selftest[0]]])

    prov = {
        "what": "Measurements of the RTL simulation (Icarus Verilog) of the self-checking testbenches in tb/; "
                "nothing here comes from the Python models",
        "commands": ["make sim", "python python/scripts/store_simulation.py"],
        "simulator": simulator(),
        "testbenches_passed": results,
        "fft512_first_issue_to_done_cycles": sorted({int(v) for v in re.findall(r"transform took (\d+) cycles", text)}),
        "files": {
            "rtl_trace_fft512.csv": "tb_fft512_mem, chunk 0: signals sampled at the rising edge, cycle 0 = start high",
            "rtl_trace_squarer.csv": "tb_mag_sq_odd, directed examples (3, -5), (0, 0), (-4, 2): cycle 0 = start high",
            "rtl_state_occupancy.csv": "tb_psd_top (WL = 12, 4 chunks, 3 segments, one clear) and tb_bispectrum_top "
                                       "(WL = 12, 5 frames, one clear), cycles per state from reset release to the last result",
            "rtl_squarer_wait_hist.csv": "tb_psd_top, bins by floor(log2(cycles in W_S)) per visit",
            "rtl_mc_cycles.csv": "tb_bt_psd_mc (WL = 12, 4 chunks; run 0: a sample in every cycle, run 1: a sample every third "
                                 "cycle, counted from the first idle cycle of the feed loop; the run on the sources and the run "
                                 "on the include-free bundle print the same counts) and tb_bt_psd_selftest (counted from reset)",
        },
    }
    out = RESULTS / "rtl_sim_provenance.json"
    out.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(RESULTS.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
