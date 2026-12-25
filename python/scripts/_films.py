"""What the films compute alike: waves whose phases keep step or do not, and the coherence maps of the 12-bit model."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from btpsd import bispectrum as B  # noqa: E402
from btpsd import recordings as R  # noqa: E402


def signal_of_waves(freqs, sizes, locked: bool, seconds: float, rate: float, seed: int, offset: float = 0.0, wander: float = 0.9, noise: float = 0.12):
    """Cosines at ``freqs`` with the amplitudes ``sizes``, whose phases walk at random, ``wander`` radians in one second; the last frequency is the sum of the
    others, and with ``locked`` so is its phase, but for ``offset``.  Returns ``(samples, phases)``."""
    rng = np.random.default_rng(seed)
    n, count = int(seconds * rate), len(freqs)
    p = np.cumsum(rng.standard_normal((count, n)), axis=1) * wander / np.sqrt(rate) + rng.uniform(-np.pi, np.pi, (count, 1))
    p[-1] = p[:-1].sum(axis=0) + offset if locked else p[-1] * np.sqrt(count - 1)
    t = 2 * np.pi * np.arange(n) / rate
    x = sum(a * np.cos(f * t + q) for f, a, q in zip(freqs, sizes, p))
    return x + noise * rng.standard_normal(n), p


def spectra_12bit(x):
    """Windowed 512-point spectra of the 12-bit model, half overlapping segments, as the bispectrum engine sees them."""
    x, _ = R.to_full_scale(x)
    cfg = B.BispecConfig(wl=12)
    re, im = B._windowed_spectra(x, B.BispecConfig(wl=12, gain=B.spectral_gain(x, cfg)))
    return re.astype(float) + 1j * im


def above_chance(product, first, last, odds: float = 100):
    """Squared coherence above the level that independent phases exceed in one of ``odds`` cases, stretched to 0 ... 1."""
    d = (np.abs(first) ** 2).sum(axis=0) * (np.abs(last) ** 2).sum(axis=0)
    d = np.where(d > 0, d, 1.0)
    value = np.abs(product.sum(axis=0)) ** 2 / d
    level = np.minimum(0.999, np.log(odds) * (np.abs(product) ** 2).sum(axis=0) / d / 0.947)
    return np.clip((value - level) / (1 - level), 0, 1)


def tricoherence_map(x, size: int, planes) -> np.ndarray:
    """``[f3][f1, f2]`` for the bins ``planes`` of the third frequency and ``0 <= f1, f2 < size``, 12-bit spectra."""
    f = spectra_12bit(x)
    f1, f2 = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    pair = f[:, f1] * f[:, f2]
    out = []
    for f3 in planes:
        first, last = pair * f[:, [f3]][:, :, None], f[:, (f1 + f2 + f3) % 512]
        t = above_chance(first * np.conj(last), first, last)
        t[:2] = t[:, :2] = 0  # the mean of the record
        out.append(t if f3 >= 2 else np.zeros_like(t))
    return np.array(out)


def trispectrum_map(x, size: int, planes) -> tuple[np.ndarray, float]:
    """``([f3][f1, f2], largest)``: magnitude of the averaged triple product over its largest value on these planes, 12-bit spectra;
    0 where the four phases do not keep step more firmly than chance (:func:`above_chance`, one of 10 000 cases: the maps have
    thousands of cells)."""
    f = spectra_12bit(x)
    f1, f2 = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    pair = f[:, f1] * f[:, f2]
    out = []
    for f3 in planes:
        first, last = pair * f[:, [f3]][:, :, None], f[:, (f1 + f2 + f3) % 512]
        product = first * np.conj(last)
        t = np.where(above_chance(product, first, last, 1e4) > 0, np.abs(product.mean(axis=0)), 0)
        t[:2] = t[:, :2] = 0  # the mean of the record
        out.append(t if f3 >= 2 else np.zeros_like(t))
    out = np.array(out)
    largest = float(out.max())
    return out / largest if largest > 0 else out, largest
