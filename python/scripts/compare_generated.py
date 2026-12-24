"""Are the generated files in the working tree what a commit holds?

    make vectors synthetic experiments hos figures
    python python/scripts/compare_generated.py [commit]     # default: HEAD

For work on the repository: the scripts write into the working tree, and this says which files have really changed, by the rules of
``btpsd/compare.py`` (text exactly, a floating-point number up to one unit in its last printed digit, a picture pixel by pixel in the
frozen environment and not at all with another version of matplotlib).  A missing or an additional file is an error in every case.
``make reproduce`` goes further: it works in a clean copy in which every generated file has been deleted first.
"""
from __future__ import annotations

import subprocess
import sys

import _environment as E
from _common import ROOT

from btpsd import compare as C


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, stdout=subprocess.PIPE).stdout


def names(*args: str) -> list[str]:
    return [f for f in git(*args, "-z").decode("utf-8").split("\0") if f]


def main(argv: list[str], frozen: bool | None = None) -> int:
    commit = argv[0] if argv else "HEAD"
    if frozen is None:
        frozen = E.frozen_drawings(E.table())
    errors = [f"{f}: missing" for f in names("diff", "--name-only", "--diff-filter=D", commit)]
    errors += [f"{f}: not in the commit" for f in names("diff", "--name-only", "--diff-filter=A", commit) + names("ls-files", "--others", "--exclude-standard")]
    files = {f: (git("show", f"{commit}:{f}"), (ROOT / f).read_bytes()) for f in names("diff", "--name-only", "--diff-filter=M", commit)}
    hashes = {C.sha256(old): C.sha256(new) for old, new in files.values()}
    for f, (old, new) in files.items():
        kind, detail = C.outcome(f, old, new, hashes, frozen)
        if kind not in C.GOOD:
            errors.append(f"{f}: {detail}")
        elif kind != "identical":
            print(f"{f}: {detail}")
    print("\n".join(errors) if errors else f"{len(names('ls-files'))} files compared: the generated files are what {commit} holds")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
