"""Write the number of tests into the texts that state it: README.md (twice) and docs/ARCHITECTURE.md (with the parts they belong to).

    python python/scripts/count_tests.py

``python/tests/test_front_page.py`` compares the texts with the tests that pytest collects, whenever all of them run."""
from __future__ import annotations

import collections
import re
import subprocess
import sys

from _common import ROOT

#: what a group of test files is about -> python/tests/test_<name>.py
GROUPS = {
    "on the model, windows and tables": "windows estimator cordic bispectrum schedule_r8fft paperdata fdfilter fixedpoint reference paper_window_stems vectors_stress squarer",
    "on the transliteration": "rtlmodel",
    "on the structure and lint of the Verilog": "rtl_structure rtlparse_ports lint_rtl",
    "on the simulation results": "sim_results",
    "on the data behind the figures and studies": "fft_study fft_sheets spectral_study example_sheets",
    "on the configuration matrix": "rtl_matrix",
    "on the Model Composer pack and its guide": "mcmodel mc_docs siggen gen_mc mc_sheets matlab_static mc_wrapper_protocol",
    "on the smoke test": "smoke",
    "on the README's large single plots and the repository's authorship, licence and citation": "readme_panels",
    "on the hardware runs": "hw_results",
    "on the higher-order spectra and the synthetic data set": "trispectrum",
    "on Figs. 3 and 17 and Tables 1, 2 and 6 of the paper": "paper_items",
    "on the recorded signals and the tags": "recordings tags",
    "on the JavaScript estimator and the interactive page": "demo",
    "on the call, the readers and the command for own signals": "analysis",
    "on the front page, the notebook and the pages for contributors": "front_page",
    "on the films": "films",
    "on the Markdown pages": "markdown",
    "on other installations: text encoding, versions, quick start, fonts, drawing with older matplotlib": "viz sources",
    "on the reproduction, the comparison of files and the frozen environment": "generated reproduce",
}
README = ((r"\*\*Python model\*\*: (\d+) tests", "**Python model**: {} tests"), (r"python/tests/ {8}(\d+) tests:", "python/tests/        {} tests:"))
ARCHITECTURE = r"`python/tests/`, (\d+) tests in all \((.*?)\); independent"


def collected() -> collections.Counter:
    """Test file -> number of its tests."""
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "python/tests"], cwd=ROOT, stdout=subprocess.PIPE, text=True).stdout
    return collections.Counter(re.findall(r"(?m)^python/tests/test_(\w+)\.py::", out))


def main() -> int:
    n = collected()
    names = [f for files in GROUPS.values() for f in files.split()]
    if sorted(names) != sorted(n):
        print(f"no group for {sorted(set(n) - set(names))}, no tests in {sorted(set(names) - set(n))}", file=sys.stderr)
        return 1
    total = sum(n.values())
    text = ", ".join(f"{sum(n[f] for f in files.split())} {words}" for words, files in GROUPS.items())
    page = ROOT / "docs" / "ARCHITECTURE.md"
    page.write_text(re.sub(ARCHITECTURE, lambda m: f"`python/tests/`, {total} tests in all ({text}); independent", page.read_text(encoding="utf-8")), encoding="utf-8")
    page = ROOT / "README.md"
    s = page.read_text(encoding="utf-8")
    for pattern, new in README:
        assert len(re.findall(pattern, s)) == 1, pattern
        s = re.sub(pattern, new.format(total), s)
    page.write_text(s, encoding="utf-8")
    print(f"{total} tests: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
