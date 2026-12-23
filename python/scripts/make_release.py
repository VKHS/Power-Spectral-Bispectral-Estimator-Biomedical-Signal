"""The files of a release: the Python package, the page, and the parts of the repository that are useful on their own.

    python python/scripts/make_release.py dist        # writes them into dist/
    python python/scripts/make_release.py dist --no-package    # without the wheel (it needs setuptools from PyPI)

GitHub attaches them to a release when it is published (.github/workflows/release.yml) and builds them on every push.  The zip
files are the same for the same content: sorted names, a fixed date."""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from btpsd import __version__  # noqa: E402

#: archive -> (what it is, files and folders)
PARTS = {
    "verilog": ("sources, testbenches and golden vectors", ("rtl", "tb", "sim/Makefile", "sim/vectors", "fpga", "scripts/lint_rtl.py")),
    "figures": ("the figure sheets as SVG and PNG, and the picture at the top of the README", ("docs/figures",)),
    "results": ("all result tables with their provenance, and the synthetic data set", ("results", "data/synthetic")),
}


def members(paths) -> list[Path]:
    out = []
    for p in paths:
        q = ROOT / p
        out += [q] if q.is_file() else [f for f in q.rglob("*") if f.is_file() and "__pycache__" not in f.parts]
    return sorted(out)


def pack(name: str, out: Path) -> Path:
    path = out / f"btpsd-{__version__}-{name}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in [*members(PARTS[name][1]), ROOT / "LICENSE"]:
            info = zipfile.ZipInfo(f"btpsd-{__version__}/{f.relative_to(ROOT).as_posix()}", (2024, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, f.read_bytes())
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("--no-package", action="store_true", help="without the Python package")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    if not a.no_package:
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--quiet", "--wheel-dir", str(a.out), str(ROOT)], check=True)
        shutil.rmtree(ROOT / "build", ignore_errors=True)
    shutil.copyfile(ROOT / "docs" / "demo" / "index.html", a.out / f"btpsd-{__version__}-demo.html")
    for name in PARTS:
        pack(name, a.out)
    files = sorted(p for p in a.out.iterdir() if p.is_file() and p.name.startswith("btpsd-"))
    (a.out / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files), encoding="utf-8")
    for p in files:
        print(f"{p.stat().st_size / 1e6:7.1f} MB  {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
