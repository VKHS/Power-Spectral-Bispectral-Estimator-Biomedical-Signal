"""Are the generated files what the repository holds?

    make vectors synthetic experiments hos figures
    python python/scripts/compare_generated.py [commit]     # default: HEAD

The files in the working tree are compared with the commit. The text has to be the same, character by character. A number with
a decimal point or an exponent may differ by one unit in its last printed digit: the last bit of a floating-point result
depends on the processor (numpy takes other instructions with AVX-512 than with AVX2), and a value on the edge between two
roundings is then printed differently. A SHA-256 may differ if it belongs to a file that passes this comparison and is the new
one of that file. Not compared: the drawings, whose pixels depend on the version of matplotlib, their width in the README, and
the provenance files, which name the run. A missing or an additional file is an error in every case."""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIPPED = ("docs/figures/", "results/provenance.json", "results/hos_provenance.json")
TOLERANT = (".csv", ".json", ".md")  # the others (Verilog, test vectors) are integers and text
NUMBER = re.compile(r"[-+]?\d+\.\d+(?:[eE][-+]?\d+)?|[-+]?\d+[eE][-+]?\d+")
HASH = re.compile(r"\b[0-9a-f]{64}\b")
WIDTH = re.compile(r'(<img [^>]*?width=")\d+(")')


def unit(number: str) -> float:
    """The value of one unit in the last printed digit."""
    mantissa, _, exponent = number.lower().partition("e")
    return 10.0 ** (int(exponent or 0) - len(mantissa.partition(".")[2]))


def close(a: str, b: str) -> bool:
    """Two printed numbers that can come from the same value up to its last bits."""
    x, y = float(a), float(b)
    return a == b or abs(x - y) <= max(1.0001 * min(unit(a), unit(b)), 1e-12 * max(abs(x), abs(y)))


def compare_text(old: str, new: str, hashes: dict[str, str]) -> tuple[int, str]:
    """(numbers that differ within the rounding, first real difference or "")."""
    old, new = (WIDTH.sub(r"\1\2", s) for s in (old, new))
    token = re.compile(f"({HASH.pattern}|{NUMBER.pattern})")
    a, b = token.split(old), token.split(new)
    rounded = 0
    line = 1
    for i, (s, t) in enumerate(zip(a, b)):
        if s != t:
            if i % 2 and HASH.fullmatch(s):
                same = hashes.get(s) == t
            else:
                same = bool(i % 2) and not HASH.fullmatch(t) and close(s, t)
                rounded += same
            if not same:
                before = 0 if i % 2 else next((k for k, (u, v) in enumerate(zip(s, t)) if u != v), min(len(s), len(t)))
                return rounded, f"line {line + s[:before].count(chr(10))}: {s[before:before + 60]!r} is now {t[before:before + 60]!r}"
        line += s.count("\n")
    return (rounded, "") if len(a) == len(b) else (rounded, f"line {line}: the text ends differently")


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, stdout=subprocess.PIPE).stdout


def main(argv: list[str]) -> int:
    commit = argv[0] if argv else "HEAD"
    changed = [f for f in git("diff", "--name-only", "--diff-filter=M", "-z", commit).decode().split("\0") if f]
    errors = [f"{f}: missing" for f in git("diff", "--name-only", "--diff-filter=D", "-z", commit).decode().split("\0") if f]
    errors += [f"{f}: not in the commit" for f in git("diff", "--name-only", "--diff-filter=A", "-z", commit).decode().split("\0") if f]
    errors += [f"{f}: not in the commit" for f in git("ls-files", "--others", "--exclude-standard", "-z").decode().split("\0") if f]
    files = {f: (git("show", f"{commit}:{f}"), (ROOT / f).read_bytes()) for f in changed if not f.startswith(SKIPPED)}
    hashes = {hashlib.sha256(old).hexdigest(): hashlib.sha256(new).hexdigest() for old, new in files.values()}
    for f, (old, new) in files.items():
        if not f.endswith(TOLERANT):
            errors.append(f"{f}: differs")
            continue
        rounded, first = compare_text(old.decode("utf-8"), new.decode("utf-8"), hashes)
        if first:
            errors.append(f"{f}: {first}")
        elif rounded:
            print(f"{f}: {rounded} numbers differ by one unit in their last digit")
    n = git("ls-files", "-z").count(b"\0")
    print("\n".join(errors) if errors else f"{n} files compared: the generated files are what {commit} holds")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
