"""Readers for signals that somebody already has: CSV and text files, NumPy arrays, WAV, EDF, and the records of PhysioNet."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

__all__ = ["Channel", "open_signal"]


@dataclass(frozen=True)
class Channel:
    name: str
    unit: str
    fs: float  # samples per second, 0 if the file does not tell
    read: Callable[[], np.ndarray]


def open_signal(path) -> list[Channel]:
    """The channels of a file; the ending of its name decides how it is read."""
    path = Path(path)
    kind = path.suffix.lower()
    reader = {".npy": _numpy, ".wav": _wav, ".edf": _edf, ".hea": _wfdb}.get(kind, _text)
    channels = reader(path)
    if not channels:
        raise ValueError(f"{path.name}: no column of numbers was found")
    return channels


def _columns(x: np.ndarray, fs: float, names=None, unit: str = "") -> list[Channel]:
    return [Channel(names[c] if names else f"channel {c + 1}", unit, fs, lambda c=c: x[:, c]) for c in range(x.shape[1])]


def _text(path: Path) -> list[Channel]:
    lines = [ln for ln in path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if ln.strip() and not re.match(r"\s*[#%]", ln)]
    sample = lines[len(lines) // 2] if lines else ""
    mark = next((c for c in (";", "\t", ",") if c in sample), None)  # otherwise blanks

    def cut(line: str) -> list[str]:
        return [t.strip().strip("\"'") for t in (line.split(mark) if mark else line.split())]

    def number(t: str) -> float:
        try:
            return float(t.replace(",", ".") if mark == ";" else t)  # 1,5;2,5 has decimal commas
        except ValueError:
            return np.nan

    names = None
    while lines and all(np.isnan(number(t)) for t in cut(lines[0])):  # names, perhaps a second line with units
        line = cut(lines.pop(0))
        names = names or line
    rows = [[number(t) for t in cut(ln)] for ln in lines]
    if not rows:
        return []
    width = max(len(r) for r in rows[:50])
    x = np.array([(r + [np.nan] * width)[:width] for r in rows]).reshape(-1, width)
    keep = [c for c in range(width) if np.isfinite(x[:, c]).sum() > 0.9 * len(x)]
    label = [names[c] if names and c < len(names) and names[c] else f"column {c + 1}" for c in keep]
    x, fs = x[:, keep], 0.0
    if len(keep) > 1 and len(x) > 1:  # a first column that rises evenly is the time
        t = x[:, 0]
        d = (t[-1] - t[0]) / (len(t) - 1)
        if d > 0 and np.all(np.abs(t - t[0] - np.arange(len(t)) * d) < 2.5 * d):
            if d != 1:  # otherwise sample numbers
                fs = float(f"{(1000 if re.search(r'(?i)(?<![a-z])ms(?![a-z])|milli', label[0]) else 1) / d:.5g}")
            x, label = x[:, 1:], label[1:]
    return _columns(x, fs, label)


def _numpy(path: Path) -> list[Channel]:
    x = np.load(path, allow_pickle=False).astype(float)
    x = x.reshape(len(x), -1)
    return _columns(x if x.shape[0] >= x.shape[1] else x.T, 0.0)


def _wav(path: Path) -> list[Channel]:
    from scipy.io import wavfile

    fs, x = wavfile.read(path)
    x = x.reshape(len(x), -1).astype(float) - (128 if x.dtype == np.uint8 else 0)
    return _columns(x, float(fs))


def _edf(path: Path) -> list[Channel]:
    raw = path.read_bytes()
    ns, records, duration, head = int(raw[252:256]), int(raw[236:244]), float(raw[244:252]), int(raw[184:192])
    pos = 256

    def fields(width: int) -> list[str]:
        nonlocal pos
        out = [raw[pos + i * width:pos + (i + 1) * width].decode("ascii", "replace").strip() for i in range(ns)]
        pos += ns * width
        return out

    names, _, unit = fields(16), fields(80), fields(8)
    pmin, pmax, dmin, dmax = ([float(v) for v in fields(8)] for _ in range(4))
    fields(80)
    per = [int(v) for v in fields(8)]
    size = sum(per)
    n = (len(raw) - head) // 2 // size
    n = min(n, records) if records > 0 else n
    x = np.frombuffer(raw, dtype="<i2", offset=head, count=n * size).reshape(n, size)
    at = np.concatenate([[0], np.cumsum(per)])
    return [Channel(names[c], unit[c], per[c] / duration,
                    lambda c=c: (x[:, at[c]:at[c + 1]].ravel() - dmin[c]) * (pmax[c] - pmin[c]) / (dmax[c] - dmin[c]) + pmin[c])
            for c in range(ns) if "annotations" not in names[c].lower()]


def _wfdb(path: Path) -> list[Channel]:
    from .recordings import read_wfdb

    rec = read_wfdb(path.with_suffix(""))
    return [Channel(rec.labels[c], rec.unit, float(rec.fs), lambda c=c: rec.codes[:, c] * rec.lsb[c]) for c in range(rec.codes.shape[1])]
