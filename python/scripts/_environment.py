"""The frozen environment of ``reproduce/`` against the one at hand.

``reproduce/requirements.lock`` holds the versions and checksums of the Python packages, ``reproduce/environment.json`` those of the
programs from the Ubuntu archive, the typeface and the kind of processor.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from importlib import metadata
from pathlib import Path

from _common import ROOT

LOCK = ROOT / "reproduce" / "requirements.lock"
FACTS = ROOT / "reproduce" / "environment.json"
#: what decides about the pixels of a drawing; only if all of these are the frozen ones, pictures are compared
DRAWING = ("processor", "numpy", "scipy", "matplotlib", "pillow", "contourpy", "typeface Inter")
#: program -> (command, pattern of its version)
PROGRAMS = {
    "Icarus Verilog": (("iverilog", "-V"), r"version (\S+)"),
    "Verilator": (("verilator", "--version"), r"Verilator (\S+)"),
    "Yosys": (("yosys", "-V"), r"Yosys (\S+)"),
    "nextpnr-ecp5": (("nextpnr-ecp5", "--version"), r"Version ([^)\s]+)"),
    "g++": (("g++", "-dumpfullversion"), r"(\S+)"),
    "Node.js": (("node", "--version"), r"v(\S+)"),
}
#: The same instructions on every x86-64 processor with AVX2: numpy and OpenBLAS choose them at run time, and AVX-512 rounds a last bit
#: differently now and then.  One thread, because the order of a parallel sum depends on the number of processors.
SAME_ARITHMETIC = {
    "NPY_DISABLE_CPU_FEATURES": "X86_V4 AVX512_ICL AVX512_SPR",
    "OPENBLAS_CORETYPE": "Haswell",
    "OPENBLAS_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
}


def same_arithmetic(cpuinfo: Path = Path("/proc/cpuinfo")) -> dict[str, str]:
    """:data:`SAME_ARITHMETIC`; without the choice for OpenBLAS on a processor that lacks AVX2 and would stop at the first product of
    matrices.  Its last digits may then differ, which the comparison allows."""
    try:
        avx2 = bool(re.search(r"(?m)^flags\b.*\bavx2\b", cpuinfo.read_text(encoding="utf-8")))
    except OSError:  # not Linux
        avx2 = True
    return {k: v for k, v in SAME_ARITHMETIC.items() if avx2 or k != "OPENBLAS_CORETYPE"}


def locked() -> dict[str, str]:
    """Python package -> locked version."""
    return dict(re.findall(r"(?m)^([A-Za-z0-9._-]+)==([^\s;\\]+)", LOCK.read_text(encoding="utf-8")))


def _version(package: str) -> str:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "-"


def _program(name: str) -> str:
    command, pattern = PROGRAMS[name]
    if not shutil.which(command[0]):
        return "-"
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "-"
    m = re.search(pattern, r.stdout + r.stderr)
    return m.group(1) if m else "?"


def _typeface() -> str:
    """The first eight digits of the SHA-256 of Inter-Regular, as matplotlib finds it."""
    try:
        from matplotlib import font_manager as fm

        found = {f.fname for f in fm.fontManager.ttflist if os.path.basename(f.fname) == "Inter-Regular.otf"} or \
            {f for f in fm.findSystemFonts() if os.path.basename(f) == "Inter-Regular.otf"}
        return hashlib.sha256(Path(sorted(found)[0]).read_bytes()).hexdigest()[:8] if found else "-"
    except Exception:  # noqa: BLE001  (no matplotlib, or one that cannot list its fonts)
        return "-"


def _system() -> str:
    try:
        return re.search(r'PRETTY_NAME="([^"]+)"', Path("/etc/os-release").read_text(encoding="utf-8")).group(1)
    except (OSError, AttributeError):
        return f"{platform.system()} {platform.release()}"


def _processor() -> str:
    try:
        return re.search(r"(?m)^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(encoding="utf-8")).group(1).strip()
    except (OSError, AttributeError):
        return platform.processor() or platform.machine()


def table() -> list[dict]:
    """Rows ``{"name", "frozen", "here", "same"}``: system, Python, packages, programs, typeface."""
    facts = json.loads(FACTS.read_text(encoding="utf-8"))
    system = _system()
    rows = [("system", facts["system"], system, system.startswith(facts["system"])),
            ("processor", facts["processor"], platform.machine().replace("AMD64", "x86_64"), None),
            ("Python", facts["python"], platform.python_version(), None)]
    rows += [(p, v, _version(p), None) for p, v in locked().items() if p in facts["packages"]]
    rows += [(p, v, _program(p), None) for p, v in facts["programs"].items()]
    rows += [("typeface Inter", facts["typeface"], _typeface(), None)]
    return [{"name": n, "frozen": f, "here": h, "same": f == h if s is None else s} for n, f, h, s in rows]


def frozen_drawings(rows: list[dict]) -> bool:
    return all(r["same"] for r in rows if r["name"] in DRAWING)


def machine() -> dict:
    out = {"system": _system(), "processor": _processor(), "cores": os.cpu_count()}
    try:
        out["memory_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (AttributeError, ValueError, OSError):
        pass
    return out
