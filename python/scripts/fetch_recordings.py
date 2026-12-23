"""Fetch the public recordings that the experiments of ``docs/RECORDINGS.md`` use, and check every file.

    python python/scripts/fetch_recordings.py                 # everything (about 850 MB)
    python python/scripts/fetch_recordings.py --small         # one session, one night, one participant (about 80 MB; CI)
    python python/scripts/fetch_recordings.py bci2a cap       # some sources (bci2a, cap, mitdb, bsnb, emg3dc)
    python python/scripts/fetch_recordings.py --list          # what comes from where, under which licence

The files go to ``data/recordings/download`` (or to the folder in ``PSBE_RECORDINGS``), which git ignores.  Every address
names a fixed version, and the SHA-256 of each file is stored in ``data/recordings/sources.json``: a file that differs is
an error.  Files that are already there are checked and not fetched again.  The recordings belong to their authors; their
licences and the articles to cite are listed in ``data/recordings/README.md``.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import _common  # noqa: F401  (path to the package)

from btpsd import recordings as R

SMALL = {"bci2a": ["A09T.npz"], "cap": ["n16.edf"], "mitdb": ["100.hea", "100.dat", "100.atr"], "emg3dc": ["Participant1"]}


def get(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2.0 ** attempt)
    raise RuntimeError(f"no answer from {url}")


def members(source: R.Source, name: str) -> list[str]:
    """Files behind one entry of ``sources.json``: the file itself, or the 88 gesture files of a participant."""
    if source.key != "emg3dc":
        return [name]
    return [f"{name}/{part}/EMG/3dc_EMG_gesture_{rep}_{g}.txt" for part in ("train", "test") for rep in range(4) for g in range(11)]


def digest(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.read_bytes())
    return h.hexdigest()


def fetch(source: R.Source, name: str, folder: Path, pool: ThreadPoolExecutor) -> str:
    files = members(source, name)
    paths = [folder / source.key / f for f in files]
    if all(p.is_file() for p in paths) and digest(paths) == source.files[name]:
        return "present"
    got = list(pool.map(lambda f: get(source.base + f), files))
    if hashlib.sha256(b"".join(got)).hexdigest() != source.files[name]:
        raise RuntimeError(f"{source.key}/{name}: the SHA-256 differs from data/recordings/sources.json")
    for p, b in zip(paths, got):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    return f"fetched, {sum(map(len, got)) / 1e6:.1f} MB"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="*", help="of " + ", ".join(R.SOURCES))
    ap.add_argument("--small", action="store_true", help="the subset that CI checks")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    unknown = set(a.sources) - set(R.SOURCES)
    if unknown:
        ap.error(f"unknown source {', '.join(sorted(unknown))}")
    keys = a.sources or list(R.SOURCES)
    if a.list:
        for k in keys:
            s = R.SOURCES[k]
            print(f"{k}: {s.title}\n  licence {s.licence}{'; doi ' + s.doi if s.doi else ''}\n  {s.reference}\n  {len(s.files)} files at {s.base}")
        return 0
    folder = R.download_dir()
    with ThreadPoolExecutor(8) as pool:
        for k in keys:
            s = R.SOURCES[k]
            for name in SMALL.get(k, []) if a.small else s.files:
                print(f"{k}/{name}: {fetch(s, name, folder, pool)}", flush=True)
    print(f"all files match their SHA-256; they are in {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
