"""One call for a recording: its power spectrum, its bispectrum, and which pairs of frequencies keep step.

    from btpsd import analyse
    s = analyse(x, fs=250)            # x: samples in any unit
    s.f, s.psd                        # Hz and unit^2/Hz, from 12-bit words
    s.sqnr_db                         # their accuracy against double precision
    s.b2[i, j], s.limit(i, j)         # squared bicoherence at i, j times s.fs / 512, and what noise stays below
    s.pairs(3)                        # the pairs that stand out most

The words are those of the hardware (:mod:`btpsd.estimator`, :mod:`btpsd.bispectrum`): the record is freed of its mean and
multiplied by a power of two, split into chunks of 512 samples and transformed once.  Long records are worked off in blocks."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .bispectrum import BispecConfig, _windowed_spectra
from .estimator import HwConfig, hw_power_scale, psd_exact_welch, psd_fixed
from .fixedpoint import rshift
from .metrics import sqnr_db
from .recordings import to_full_scale
from .windows import window as window_samples

__all__ = ["Spectra", "analyse"]

CHUNK, SEGMENT, HOP = 512, 1024, 256
BLOCK = 256  # chunks or frames that are worked off at a time
OVERLAP = 0.947  # half-overlapped Hann frames count as this share of independent ones


@dataclass
class Spectra:
    """Result of :func:`analyse`.  ``psd`` and ``psd_exact``: one-sided densities in unit^2/Hz at ``f``."""

    fs: float
    wl: int
    window: str
    f: np.ndarray
    psd: np.ndarray
    psd_exact: np.ndarray
    sqnr_db: float
    segments: int
    words: np.ndarray  # the integers behind ``psd``
    frames: int
    gain: int  # the windowed spectra were multiplied by 2**gain before they were rounded
    b2: np.ndarray  # squared bicoherence of the words, 0 .. 1, at (i, j) * fs / 512
    noise: np.ndarray = field(repr=False)  # its mean for noise in frames of the same strength

    @property
    def df(self) -> float:
        """Hz between two points of ``b2``."""
        return self.fs / CHUNK

    def limit(self, i=None, j=None, p: float = 0.05, points: int = 1):
        """What noise without coupling exceeds with probability ``p`` at the largest of ``points`` pairs."""
        level = -np.log(1 - (1 - p) ** (1.0 / points)) * self.noise
        return level if i is None else float(level[i, j])

    def peaks(self, n: int = 3, lowest: float = 0.0) -> list[tuple[float, float]]:
        """The ``n`` strongest lines above ``lowest`` Hz: ``(Hz, dB below the strongest)``; a line is the largest of 13 neighbours."""
        k0 = max(3, int(np.ceil(lowest / self.fs * SEGMENT)))
        p = self.psd_exact
        near = np.array([p[max(k - 6, 0):k + 7].max() for k in range(len(p))])
        k = np.array([k for k in range(k0, len(p)) if p[k] == near[k] and p[k] > 0], dtype=int)
        k = k[np.argsort(-p[k], kind="stable")][:n]
        return [(float(self.f[i]), float(10 * np.log10(p[i] / p[k[0]]))) for i in k]

    def pairs(self, n: int = 3, lowest: float = 0.0) -> list[dict]:
        """The ``n`` pairs that stand out most from the noise, at least five bins apart, ``f1 >= f2 >= lowest``."""
        size = len(self.b2)
        lo = max(4, int(np.ceil(lowest / self.df)))
        z = np.where(np.tri(size, dtype=bool), self.b2 / self.noise, 0.0)
        z[:lo] = z[:, :lo] = 0.0
        every = self.limit(points=size * size // 2)
        out = []
        for _ in range(n):
            i, j = np.unravel_index(int(np.argmax(z)), z.shape)
            if z[i, j] <= 0:
                break
            out.append({"f1": i * self.df, "f2": j * self.df, "sum": (i + j) * self.df, "b2": float(self.b2[i, j]),
                        "limit_pair": self.limit(i, j), "limit_plane": float(every[i, j])})
            z[max(i - 4, 0):i + 5, max(j - 4, 0):j + 5] = 0.0
        return out


def analyse(x, fs: float, wl: int = 12, window: str = "hann", size: int = 64) -> Spectra:
    """Power spectrum and bispectrum of the samples ``x`` in ``wl``-bit words; at least 1024 samples.

    ``size``: the bispectrum covers ``f1, f2 < size * fs / 512`` (at most 128)."""
    x = np.asarray(x, dtype=float).ravel()
    if len(x) < SEGMENT:
        raise ValueError(f"the estimator needs at least {SEGMENT} samples, the signal has {len(x)}")
    if not np.all(np.isfinite(x)):
        raise ValueError("the signal contains values that are not numbers")
    if not 1 <= size <= 128:
        raise ValueError("size must lie in 1 .. 128")
    if np.ptp(x) == 0:
        raise ValueError("the signal is constant")
    y, k = to_full_scale(x)

    # power spectrum: blocks that share one chunk
    cfg = HwConfig(wl=wl, window=window)
    chunks = len(y) // CHUNK
    acc, exact, S = np.zeros(SEGMENT, dtype=np.int64), np.zeros(SEGMENT), 0
    for a in range(0, chunks - 1, BLOCK):
        part = y[a * CHUNK:min(a + BLOCK + 1, chunks) * CHUNK]
        r = psd_fixed(part, cfg)
        acc += r.acc
        exact += r.S * psd_exact_welch(part, window)
        S += r.S
    shift = int(np.ceil(np.log2(S)))
    words = rshift(acc, shift, cfg.rounding)
    exact /= S
    model = words * hw_power_scale(wl, S, shift)
    w = window_samples(window, SEGMENT, periodic=True)
    density = 2.0 * SEGMENT / (fs * float(np.sum(w**2))) * 4.0 ** -int(k)

    # bispectrum: the largest gain that fits, then the sums of the triple products
    frames = 1 + (len(y) - CHUNK) // HOP

    def spectra(gain: int):
        c = BispecConfig(wl=wl, window=window, gain=gain)
        for a in range(0, frames, BLOCK):
            n = min(BLOCK, frames - a)
            yield _windowed_spectra(y[a * HOP:(a + n - 1) * HOP + CHUNK], c)

    peak = max(max(int(np.abs(re).max()), int(np.abs(im).max())) for re, im in spectra(0)) + 1
    gain = max(0, min(BispecConfig().win_frac - 1, int(np.floor(np.log2((1 << (wl - 1)) / peak)))))
    f1, f2 = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    num, d12, d3, each = np.zeros((size, size), dtype=complex), *(np.zeros((size, size)) for _ in range(3))
    for re, im in spectra(gain):
        F = re.astype(float) + 1j * im
        for part in np.array_split(F, max(1, len(F) * size * size // 2**20)):
            a, c = part[:, f1] * part[:, f2], part[:, f1 + f2]
            t = a * np.conj(c)
            num += t.sum(axis=0)
            each += (np.abs(t) ** 2).sum(axis=0)
            d12 += (np.abs(a) ** 2).sum(axis=0)
            d3 += (np.abs(c) ** 2).sum(axis=0)
    d = d12 * d3
    some = np.where(d > 0, d, 1.0)
    half = SEGMENT // 2
    return Spectra(fs=float(fs), wl=wl, window=window, f=np.arange(half) * fs / SEGMENT, psd=model[:half] * density, psd_exact=exact[:half] * density,
                   sqnr_db=sqnr_db(exact[:half], model[:half]), segments=S, words=words[:half], frames=frames, gain=gain,
                   b2=np.where(d > 0, np.abs(num) ** 2 / some, 0.0), noise=np.where(d > 0, each / some / OVERLAP, 1.0))
