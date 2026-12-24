"""Shared helpers for the scripts in this folder."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
RESULTS = ROOT / "results"
DATA = ROOT / "data"
FIGS = ROOT / "docs" / "figures"
VECTORS = ROOT / "sim" / "vectors"


def simulated_by(record: Path = RESULTS / "rtl_sim_provenance.json") -> str:
    """The simulator behind stored RTL results, for the text of a sheet: ``Icarus Verilog 12.0``."""
    return re.sub(r"^(Icarus Verilog) version (\S+).*$", r"\1 \2", json.loads(record.read_text(encoding="utf-8"))["simulator"])


def rtl_simulation(tag: str) -> str:
    """Output of one testbench on the RTL as it stands now (``make -C sim <tag>``); an error unless it passes."""
    r = subprocess.run(["make", "-C", "sim", tag], cwd=ROOT, capture_output=True, text=True)
    if r.returncode or "TB_RESULT: PASS" not in r.stdout:
        raise RuntimeError(f"make -C sim {tag} failed:\n{(r.stdout + r.stderr)[-3000:]}")
    return r.stdout
