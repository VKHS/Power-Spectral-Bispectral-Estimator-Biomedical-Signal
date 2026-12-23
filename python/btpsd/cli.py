"""``btpsd FILE``: the power spectrum and the bispectrum of a signal, from the command line.

    btpsd recording.csv --fs 250            columns of numbers; a time column gives --fs by itself
    btpsd night.edf --channel C4-A1 --from 3600 --to 3900
    btpsd --demo                            three artificial waves, in step and out of step

It prints what it finds and writes a picture and two tables.  Everything is computed in the words of the hardware (12 bits,
or --bits) and compared with double precision."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

from .analysis import Spectra, analyse
from .files import Channel, open_signal

__all__ = ["main", "report", "demo_signal"]


def demo_signal(locked: bool = True, seconds: int = 128, fs: float = 128.0) -> np.ndarray:
    """6, 10 and 16 Hz with wandering phases and a little noise; the phase of the third is the sum of the others, or its own."""
    rng = np.random.default_rng(5)
    n = int(seconds * fs)
    p = np.cumsum(rng.standard_normal((3, n)) * np.array([[1.0], [1.0], [2**0.5]]) * 0.075, axis=1)
    t = 2 * np.pi * np.arange(n) / fs
    third = p[0] + p[1] + 0.8 if locked else p[2]
    return np.cos(6 * t + p[0]) + np.cos(10 * t + p[1]) + 0.9 * np.cos(16 * t + third) + 0.2 * rng.standard_normal(n)


def report(s: Spectra, lowest: float = 0.0) -> str:
    """What the spectra show, in a few lines."""
    peaks = ", ".join(f"{f:.4g} Hz ({abs(db):.0f} dB lower)" if i else f"{f:.4g} Hz" for i, (f, db) in enumerate(s.peaks(3, lowest)))
    out = [f"power spectrum  {s.segments} segments of 1024 samples, {s.window} window, {s.wl} bits: {s.sqnr_db:.1f} dB against double precision",
           f"                strongest lines {peaks}",
           f"bispectrum      {s.frames} frames of 512 samples, pairs up to {len(s.b2) * s.df:.4g} Hz, gain {2**s.gain}"]
    for p in s.pairs(3, lowest):  # noise in the same frames stays below the limit in the whole plane, 19 times out of 20
        sure = "in step" if p["b2"] > p["limit_plane"] else "perhaps chance"
        sums = f"{p['f2']:.4g} + {p['f1']:.4g} = {p['sum']:.4g} Hz"
        out.append(f"                {sums:27s} squared bicoherence {p['b2']:.2f}, noise below {min(p['limit_plane'], 1):.2f}: {sure}")
    return "\n".join(out)


def _write(s: Spectra, stem: Path) -> list[Path]:
    a, b = (stem.with_name(f"{stem.name}_{n}.csv") for n in ("spectrum", "bispectrum"))
    with open(a, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["frequency_hz", "word", f"psd_{s.wl}bit", "psd_double"])
        w.writerows([f"{q:.6g}", int(n), f"{p:.6g}", f"{e:.6g}"] for q, n, p, e in zip(s.f, s.words, s.psd, s.psd_exact))
    with open(b, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["f1_hz", "f2_hz", "squared_bicoherence", "noise_limit_one_pair"])
        level = s.limit()
        w.writerows([f"{i * s.df:.6g}", f"{j * s.df:.6g}", f"{s.b2[i, j]:.4f}", f"{level[i, j]:.4f}"] for i in range(2, len(s.b2)) for j in range(2, i + 1))
    return [a, b]


def _choose(channels: list[Channel], wanted: str | None) -> Channel:
    if wanted is None:
        return channels[0]
    for c in channels:
        if c.name.lower() == wanted.lower():
            return c
    if wanted.isdigit() and 1 <= int(wanted) <= len(channels):
        return channels[int(wanted) - 1]
    raise ValueError(f"there is no channel {wanted!r}; the file has {', '.join(c.name for c in channels)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="btpsd", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="CSV or text, .npy, .wav, .edf, or the .hea of a PhysioNet record")
    ap.add_argument("--demo", action="store_true", help="two artificial signals instead of a file")
    ap.add_argument("--fs", type=float, help="samples per second, if the file does not tell")
    ap.add_argument("--channel", help="name or number (1, 2, ...); the first one otherwise")
    ap.add_argument("--list", action="store_true", help="list the channels and stop")
    ap.add_argument("--from", dest="start", type=float, default=0.0, metavar="S", help="start at this second")
    ap.add_argument("--to", dest="stop", type=float, metavar="S", help="stop at this second")
    ap.add_argument("--every", type=int, default=1, metavar="N", help="average N samples into one: finer lines, lower range")
    ap.add_argument("--lowest", type=float, default=0.0, metavar="HZ", help="report nothing below this frequency (drift)")
    ap.add_argument("--bits", type=int, default=12, choices=range(8, 25), metavar="8..24", help="word length (12)")
    ap.add_argument("--window", default="hann", choices=("hann", "hamming", "blackman", "rect"))
    ap.add_argument("--plane", type=int, default=64, metavar="N", help="the bispectrum covers N x N points, at most 128 (64)")
    ap.add_argument("--out", type=Path, default=Path("."), help="folder for the results (.)")
    ap.add_argument("--no-picture", action="store_true", help="tables only")
    a = ap.parse_args(argv)
    if not a.demo and not a.file:
        ap.print_help()
        return 2
    try:
        if a.demo:
            jobs = [(f"waves_{'in' if k else 'out_of'}_step", f"6, 10 and 16 Hz, {'in' if k else 'out of'} step", demo_signal(k), 128.0, "") for k in (True, False)]
        else:
            path = Path(a.file)
            channels = open_signal(path)
            if a.list:
                for i, c in enumerate(channels, 1):
                    x = c.read()
                    print(f"{i:3d}  {c.name}  {len(x)} samples" + (f" at {c.fs:g} Hz" if c.fs else "") + (f", {c.unit}" if c.unit else ""))
                return 0
            c = _choose(channels, a.channel)
            fs = a.fs or c.fs
            if not fs:
                raise ValueError("the file does not tell the sampling rate; give it with --fs")
            x = np.asarray(c.read(), dtype=float)[int(a.start * fs):None if a.stop is None else int(a.stop * fs)]
            gaps = ~np.isfinite(x)
            if gaps.any():
                print(f"note: {gaps.sum()} missing samples replaced by the mean")
                x = np.where(gaps, x[~gaps].mean() if (~gaps).any() else 0.0, x)
            jobs = [(path.stem, f"{path.name}, {c.name}", x, fs, c.unit)]
        a.out.mkdir(parents=True, exist_ok=True)
        for stem, title, x, fs, unit in jobs:
            if a.every > 1:
                x, fs = x[: len(x) // a.every * a.every].reshape(-1, a.every).mean(axis=1), fs / a.every
            s = analyse(x, fs, a.bits, a.window, a.plane)
            print(f"{title}: {len(x)} samples at {fs:g} Hz, {len(x) / fs:.1f} s")
            print(report(s, a.lowest))
            made = _write(s, a.out / stem)
            if not a.no_picture:
                try:
                    from .picture import picture
                except ImportError:
                    print("no picture: matplotlib is not installed (pip install matplotlib)")
                else:
                    picture(s, x, title, unit, a.lowest, a.start).savefig(a.out / f"{stem}.png", dpi=150)
                    made.insert(0, a.out / f"{stem}.png")
            print("wrote           " + ", ".join(str(p) for p in made))
    except BrokenPipeError:  # the reader of the output has seen enough
        sys.stderr.close()
        return 0
    except (OSError, ValueError) as err:
        print(f"btpsd: {err}", file=sys.stderr)
        return 1
    return 0
