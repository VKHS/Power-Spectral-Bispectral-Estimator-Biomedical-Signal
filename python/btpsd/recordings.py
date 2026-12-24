"""Public biomedical recordings: where they come from, how their files are read, and how they enter the estimator.

Five published sources, described in ``docs/RECORDINGS.md``:

=========  ==================================================================  =============================
key        recording                                                           licence
=========  ==================================================================  =============================
bci2a      BCI Competition IV, data set 2a (set 001-2014 of the database that  CC BY-ND 4.0
           the paper cites): EEG and EOG of nine people on two days
cap        CAP Sleep Database, record n16: EEG of one night                    ODC-BY 1.0
mitdb      MIT-BIH Arrhythmia Database, record 100: ECG with its annotations   ODC-BY 1.0
bsnb       biosignalsnotebooks: EMG of a biceps that tires, and of bursts      MIT
emg3dc     3DC data set: EMG of eleven hand gestures of 22 people              none stated, cite the article
=========  ==================================================================  =============================

``data/recordings`` holds short excerpts, unchanged, where the licence allows it.  The complete files are fetched by
``python/scripts/fetch_recordings.py``, each at a fixed version and checked by its SHA-256.

Nothing here fits or tunes the estimator to a recording.  A record enters it as words of its converter, less their mean,
multiplied by a power of two (a shift) so that the largest one uses the top bit: :func:`to_full_scale`.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

__all__ = ["Source", "SOURCES", "EEG_2A", "EOG_2A", "GESTURES", "HEAD_2A", "Recording", "read_bci2a", "read_edf", "read_wfdb",
           "read_wfdb_beats", "write_wfdb", "read_3dc", "excerpts", "read_excerpt", "to_full_scale", "records", "download_dir",
           "sha256", "DATA"]

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "recordings"

#: electrodes of data set 2a in the order of its files, and their places on the head (x to the right, y to the front, head radius 1)
EEG_2A = ("Fz", "FC3", "FC1", "FCz", "FC2", "FC4", "C5", "C3", "C1", "Cz", "C2", "C4", "C6",
          "CP3", "CP1", "CPz", "CP2", "CP4", "P1", "Pz", "P2", "POz")
EOG_2A = ("EOG-left", "EOG-central", "EOG-right")
_GRID = {"C5": (-3, 0), "C3": (-2, 0), "C1": (-1, 0), "Cz": (0, 0), "C2": (1, 0), "C4": (2, 0), "C6": (3, 0),
         "Fz": (0, 2), "FC3": (-2, 1), "FC1": (-1, 1), "FCz": (0, 1), "FC2": (1, 1), "FC4": (2, 1),
         "CP3": (-2, -1), "CP1": (-1, -1), "CPz": (0, -1), "CP2": (1, -1), "CP4": (2, -1),
         "P1": (-1, -2), "Pz": (0, -2), "P2": (1, -2), "POz": (0, -3)}
#: 3.5 cm between neighbours on a head of about 17.5 cm radius along the scalp from the crown to the ear line
HEAD_2A = {k: (0.2 * x, 0.2 * y) for k, (x, y) in _GRID.items()}
GESTURES = ("no motion", "radial deviation", "wrist flexion", "ulnar deviation", "wrist extension", "supination", "pronation",
            "power grip", "open hand", "chuck grip", "pinch grip")


@dataclass(frozen=True)
class Source:
    key: str
    title: str
    base: str  # address of the files at the fixed version; a file is at base + name
    licence: str
    reference: str
    doi: str
    files: dict = field(default_factory=dict, repr=False)  # name -> SHA-256
    also: tuple = ()  # other addresses of the same files: asked if the first one does not answer or has another file
    official: str = ""  # the list of checksums that the owner of the data publishes


def _sources() -> dict[str, Source]:
    if not (DATA / "sources.json").exists():  # installed as a package, without the data of the repository
        return {}
    with open(DATA / "sources.json", encoding="utf-8") as f:
        return {k: Source(key=k, **{**v, "also": tuple(v.get("also", ()))}) for k, v in json.load(f).items()}


SOURCES = _sources()


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download_dir() -> Path:
    """Folder of the complete files (``PSBE_RECORDINGS``, else ``data/recordings/download``, which git ignores)."""
    import os

    return Path(os.environ.get("PSBE_RECORDINGS") or DATA / "download")


@dataclass
class Recording:
    """Samples of one file as they were stored: ``codes`` (converter words) with the factor ``lsb`` to physical units."""

    fs: float
    labels: tuple
    codes: np.ndarray  # (samples, channels), integers
    lsb: np.ndarray  # physical units per code, one per channel
    unit: str
    events: list = field(default_factory=list)  # (sample, code, length)

    def channel(self, label: str) -> np.ndarray:
        return self.codes[:, self.labels.index(label)]


# ---------------------------------------------------------------------------
# readers
# ---------------------------------------------------------------------------
def read_bci2a(path) -> Recording:
    """One session of data set 2a (numpy archive with ``s, etyp, epos, edur``; 250 Hz, 22 EEG and 3 EOG channels).

    The amplifier had 12-bit words over +-100 uV (EEG) and +-1 mV (EOG); every stored value is a whole multiple of the
    step, so the words come back exactly.  Samples marked as missing in the original files (100 between two runs) stand
    far outside that range and become the code -32768.
    """
    with np.load(path) as z:
        s, etyp, epos, edur = (np.asarray(z[k]) for k in ("s", "etyp", "epos", "edur"))
    lsb = np.array([200.0 / 4096] * 22 + [2000.0 / 4096] * 3)
    codes = np.round(s / lsb)
    if np.any(codes * lsb != s):
        raise ValueError(f"{path}: samples off the 12-bit grid")
    codes = np.where((codes < -2048) | (codes > 2047), -32768, codes).astype(np.int32)
    ev = [(int(p) - 1, int(t), int(d)) for p, t, d in zip(epos.ravel(), etyp.ravel(), edur.ravel())]
    return Recording(250.0, EEG_2A + EOG_2A, codes, lsb, "uV", ev)


def read_edf(path) -> Recording:
    """European Data Format, all signals at the same rate."""
    raw = Path(path).read_bytes()
    n_rec, dur, ns = int(raw[236:244]), float(raw[244:252]), int(raw[252:256])
    pos = 256

    def fields(width: int) -> list[str]:
        nonlocal pos
        out = [raw[pos + i * width:pos + (i + 1) * width].decode("ascii").strip() for i in range(ns)]
        pos += ns * width
        return out

    labels = fields(16)
    fields(80)
    unit = fields(8)
    pmin, pmax, dmin, dmax = (np.array([float(v) for v in fields(8)]) for _ in range(4))
    fields(80)
    spr = [int(v) for v in fields(8)]
    fields(32)
    if len(set(spr)) != 1 or len(set(unit)) != 1:
        raise ValueError("signals with different rates or units")
    x = np.frombuffer(raw, dtype="<i2", offset=pos, count=n_rec * ns * spr[0]).reshape(n_rec, ns, spr[0])
    codes = np.moveaxis(x, 1, 2).reshape(-1, ns).astype(np.int32)
    return Recording(spr[0] / dur, tuple(labels), codes, (pmax - pmin) / (dmax - dmin), unit[0])


_GAIN = re.compile(r"([\d.eE+-]+)(?:\((-?\d+)\))?(?:/(\S+))?$")  # codes per unit (baseline) / unit


def read_wfdb(stem) -> Recording:
    """A record in the WFDB format of PhysioNet: header ``stem.hea`` and one signal file in format 16 or 212; baseline removed.

    The header gives the first word and the 16-bit sum of every signal; both must match.
    """
    text = Path(f"{stem}.hea").read_text(encoding="utf-8").split("\n")
    head = [ln.split() for ln in text if ln.strip() and not ln.startswith("#")]
    ns, fs, n = int(head[0][1]), float(head[0][2]), int(head[0][3])
    rows = head[1:1 + ns]
    if len({(r[0], r[1]) for r in rows}) != 1 or rows[0][1] not in ("16", "212"):
        raise ValueError(f"{stem}: expected one signal file in format 16 or 212")
    raw = Path(stem).with_name(rows[0][0]).read_bytes()
    if rows[0][1] == "16":
        x = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    else:  # two 12-bit words in three bytes
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        x = np.stack([b[:, 0] | ((b[:, 1] & 0x0F) << 8), b[:, 2] | ((b[:, 1] & 0xF0) << 4)], axis=1).ravel()
        x = np.where(x > 2047, x - 4096, x)
    x = x[: n * ns].reshape(n, ns)
    base, lsb, unit = [], [], []
    for c, r in enumerate(rows):
        if x[0, c] != int(r[5]) or (int(x[:, c].sum()) - int(r[6])) % 65536:
            raise ValueError(f"{stem}: signal {c} does not match its header")
        gain, zero, u = _GAIN.match(r[2]).groups()
        base.append(int(zero) if zero else int(r[4]))
        lsb.append(1.0 / float(gain))
        unit.append(u or "mV")
    return Recording(fs, tuple(" ".join(r[8:]) for r in rows), x - np.array(base), np.array(lsb), unit[0])


def write_wfdb(stem, fs: int, codes, gain: float, unit: str, bits: int, label: str, notes=()) -> None:
    """One signal as a WFDB record in format 16 (little-endian 16-bit words); ``gain`` in codes per unit."""
    stem = Path(stem)
    x = np.asarray(codes)
    if x.min() < -32768 or x.max() > 32767:
        raise ValueError("codes outside 16 bits")
    stem.with_suffix(".dat").write_bytes(x.astype("<i2").tobytes())
    total = (int(x.sum()) + 32768) % 65536 - 32768
    lines = [f"{stem.name} 1 {fs} {len(x)}", f"{stem.name}.dat 16 {gain:.8g}(0)/{unit} {bits} 0 {int(x[0])} {total} 0 {label}"]
    stem.with_suffix(".hea").write_text("\n".join(lines + [f"# {t}" for t in notes]) + "\n", encoding="utf-8")


#: annotation codes of PhysioNet that stand for a heartbeat
_BEATS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 25, 30, 34, 35, 38, 41}


def read_wfdb_beats(path) -> np.ndarray:
    """Sample numbers of the heartbeats in a PhysioNet annotation file."""
    w = np.frombuffer(Path(path).read_bytes(), dtype="<u2")
    t, i, beats = 0, 0, []
    while i < len(w):
        code, step = int(w[i]) >> 10, int(w[i]) & 0x3FF
        if code == 0 and step == 0:
            break
        if code == 59:  # SKIP: a long interval in the next two words, high half first
            hi, lo = int(w[i + 1]), int(w[i + 2])
            v = (hi << 16) | lo
            t += v - (1 << 32) if v >> 31 else v
            i += 3
            continue
        if code == 63:  # AUX: a note of `step` bytes
            i += 1 + (step + 1) // 2
            continue
        if code in (60, 61, 62):  # NUM, SUB, CHN
            i += 1
            continue
        t += step
        if code in _BEATS:
            beats.append(t)
        i += 1
    return np.array(beats, dtype=np.int64)


def read_3dc(path) -> np.ndarray:
    """``(samples, 10)`` integers of one gesture file of the 3DC data set (1 kHz)."""
    return np.loadtxt(path, delimiter=",", ndmin=2, usecols=range(10)).astype(np.int32)


# ---------------------------------------------------------------------------
# excerpts that are part of the repository
# ---------------------------------------------------------------------------
def excerpts() -> dict[str, dict]:
    """Name -> source, channel, first sample and description of each excerpt (``data/recordings/excerpts.json``)."""
    with open(DATA / "excerpts.json", encoding="utf-8") as f:
        return json.load(f)


def read_excerpt(name: str) -> Recording:
    """One excerpt of ``data/recordings`` with its events (sample, name)."""
    rec = read_wfdb(DATA / name)
    rec.events = [tuple(e) for e in excerpts()[name].get("events", [])]
    return rec


# ---------------------------------------------------------------------------
# into the estimator
# ---------------------------------------------------------------------------
def to_full_scale(codes, axis=-1) -> tuple[np.ndarray, np.ndarray]:
    """``(x, k)`` with ``x = (codes - mean) * 2**k`` and the largest ``|x|`` in ``[1/2, 1)`` along ``axis``.

    In hardware this is a subtraction and a shift.  ``k`` undoes it: a spectrum of ``x`` is ``4**k`` times that of the codes.
    """
    x = np.asarray(codes, dtype=float)
    x = x - x.mean(axis=axis, keepdims=True)
    peak = np.max(np.abs(x), axis=axis, keepdims=True)
    k = np.where(peak > 0, -np.floor(np.log2(np.where(peak > 0, peak, 1.0))) - 1, 0).astype(int)
    return x * np.exp2(k), np.squeeze(k, axis=axis)


def records(x, chunks: int, start: int = 0) -> np.ndarray:
    """Consecutive records of ``chunks`` 512-sample chunks, ``(records, 512 * chunks, ...)``; the rest is left out."""
    x = np.asarray(x)[start:]
    n = 512 * chunks
    return x[: len(x) // n * n].reshape(-1, n, *x.shape[1:])
