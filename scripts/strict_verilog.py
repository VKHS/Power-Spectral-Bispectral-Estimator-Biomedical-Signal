#!/usr/bin/env python3
"""Compile every testbench with slang, a front end that keeps to the letter of the language standard.

    pip install pyslang
    python scripts/strict_verilog.py

Icarus Verilog is lenient in places where Vivado and other tools stop, for example when a net is used above its declaration.
The source lists are those of sim/Makefile, the language is Verilog-2005, and slang's default warnings count as errors.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def source_lists() -> dict[str, list[str]]:
    """Target -> files (testbench first), read from sim/Makefile."""
    text = (ROOT / "sim" / "Makefile").read_text(encoding="utf-8")
    var: dict[str, str] = {}

    def expand(s: str) -> str:
        return re.sub(r"\$\((\w+)\)", lambda m: var[m.group(1)], s)

    for m in re.finditer(r"(?m)^(\w+)\s*:=\s*(.+)$", text):
        var[m.group(1)] = expand(m.group(2))
    return {m.group(1): expand(m.group(2)).split() for m in re.finditer(r"(?m)^(\w+)\s*:\s*;\s*\$\(call run,\w+,(.+)\)\s*$", text)}


def check(files: list[str]) -> bool:
    """True if slang accepts the files; its messages go to stderr."""
    from pyslang import driver

    d = driver.Driver()
    d.addStandardArgs()
    command = ["slang", "--std", "1364-2005", "-I", "rtl", "-I", "sim/vectors", "--timescale", "1ns/1ps", "-Wdefault", "-Werror", *files]
    return (d.parseCommandLine(" ".join(command), driver.CommandLineOptions()) and d.processOptions() and d.parseAllSources()
            and d.runFullCompilation(True))


def main() -> int:
    try:
        import pyslang  # noqa: F401
    except ModuleNotFoundError:
        print("strict_verilog: the front end is missing; install it with: pip install pyslang", file=sys.stderr)
        return 2
    os.chdir(ROOT)
    lists = source_lists()
    bad = [t for t, files in lists.items() if not check(files)]
    print(f"strict_verilog: {len(lists)} testbenches, {len({f for x in lists.values() for f in x})} files, "
          + (f"rejected: {', '.join(bad)}" if bad else "all accepted"))
    return 1 if bad or not lists else 0


if __name__ == "__main__":
    sys.exit(main())
