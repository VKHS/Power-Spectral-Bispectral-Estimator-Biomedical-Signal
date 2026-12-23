"""Analysis of public recordings with the estimator (``docs/RECORDINGS.md``).

What a spectrum is used for: band powers, the median frequency of a muscle, the heart rate, the coupling of a rhythm with
its double, and classes of movements.  Every function takes spectra, so that the double-precision reference and the
integers of the hardware model go through the same lines.  Nothing here is tuned to a recording: bands, windows and rules
are fixed in the constants below.
"""

from __future__ import annotations

import numpy as np

from .bispectrum import BispecConfig, _windowed_spectra
from .reference import frame_signal, get_window

__all__ = ["decimate4", "freqs", "band_power", "median_frequency", "heart_rate", "contractions", "shrinkage_covariance", "lda",
           "kappa", "auc", "coupling_sums", "coupling_sums_fixed", "bicoherence_from", "bicoherence_level", "blinks", "scalp_map",
           "ALPHA", "SLEEP_BANDS", "IMAGERY_BANDS", "GESTURE_BANDS", "MU", "EMG_BAND_HZ"]

ALPHA = (8.0, 13.0)
MU = (8.0, 13.5)
SLEEP_BANDS = {"delta": (0.5, 4.0), "theta": (4.0, 8.0), "alpha": (8.0, 11.0), "sigma": (11.0, 16.0), "beta": (16.0, 30.0)}
IMAGERY_BANDS = ((8.0, 12.0), (12.0, 16.0), (16.0, 20.0), (20.0, 24.0), (24.0, 30.0))
GESTURE_BANDS = ((20.0, 60.0), (60.0, 110.0), (110.0, 170.0), (170.0, 250.0), (250.0, 450.0))
EMG_BAND_HZ = (20.0, 450.0)


# ---------------------------------------------------------------------------
# preparation and features
# ---------------------------------------------------------------------------
def decimate4(codes) -> np.ndarray:
    """Every fourth sample of the sum of four neighbours: one adder, and zeros of the response at the frequencies that
    fold to 0 Hz.  Used for the 1 kHz EEG (its sensor stops at 48 Hz) and for the 360 Hz ECG."""
    x = np.asarray(codes)
    return x[: len(x) // 4 * 4].reshape(-1, 4, *x.shape[1:]).sum(axis=1)


def freqs(fs: float, n: int = 1024) -> np.ndarray:
    return np.arange(n) * fs / n


def _bins(fs: float, lo: float, hi: float, n: int) -> slice:
    """Bins with ``lo <= f < hi``."""
    return slice(int(np.ceil(lo * n / fs - 1e-9)), int(np.ceil(hi * n / fs - 1e-9)))


def band_power(P, fs: float, lo: float, hi: float) -> np.ndarray:
    """Sum of the bins with ``lo <= f < hi`` (last axis)."""
    P = np.asarray(P, dtype=float)
    return P[..., _bins(fs, lo, hi, P.shape[-1])].sum(axis=-1)


def median_frequency(P, fs: float, lo: float = EMG_BAND_HZ[0], hi: float = EMG_BAND_HZ[1]) -> np.ndarray:
    """Frequency that halves the power between ``lo`` and ``hi``, interpolated between bins."""
    P = np.atleast_2d(np.asarray(P, dtype=float))
    n = P.shape[-1]
    b = _bins(fs, lo, hi, n)
    c = np.cumsum(P[:, b], axis=1)
    half = c[:, -1] / 2
    i = np.array([np.searchsorted(row, h) for row, h in zip(c, half)])
    before = np.where(i > 0, c[np.arange(len(c)), np.maximum(i - 1, 0)], 0.0)
    part = (half - before) / P[:, b][np.arange(len(c)), i]
    return (b.start + i - 0.5 + part) * fs / n


def heart_rate(P, fs: float, lo: float = 40.0, hi: float = 180.0, harmonics: int = 10) -> np.ndarray:
    """Beats per minute from the comb of lines in the spectrum of an ECG.

    For every candidate the mean level (dB) at its harmonics is compared with the level half-way between them; the
    candidate with the largest difference wins.  A thousandth of the mean power is added to empty bins.
    """
    P = np.atleast_2d(np.asarray(P, dtype=float))
    n = P.shape[-1]
    f = freqs(fs, n)[: n // 2]
    cand = np.arange(lo, hi, 0.1) / 60.0
    h = np.arange(1, harmonics + 1)
    on, off = cand[:, None] * h, cand[:, None] * (h + 0.5)
    first = cand * 0.5
    out = []
    for row in P[:, : n // 2]:
        L = 10 * np.log10(row + 1e-3 * row[1:].mean())
        gaps = np.concatenate([np.interp(first, f, L)[:, None], np.interp(off, f, L)], axis=1)
        out.append(cand[(np.interp(on, f, L).mean(axis=1) - gaps.mean(axis=1)).argmax()] * 60.0)
    return np.array(out)


def contractions(x, fs: float, smooth_s: float = 0.25, level: float = 0.3, shortest_s: float = 1.0) -> list[tuple[int, int]]:
    """Start and end of the bursts of an EMG: moving RMS above ``level`` times its 95th percentile."""
    x = np.asarray(x, dtype=float)
    n = int(smooth_s * fs)
    c = np.concatenate([[0.0], np.cumsum((x - x.mean()) ** 2)])
    rms = np.sqrt((c[n:] - c[:-n]) / n)
    on = np.concatenate([[False], rms > level * np.percentile(rms, 95), [False]])
    edge = np.flatnonzero(np.diff(on.astype(int)))
    return [(int(a) + n // 2, int(b) + n // 2) for a, b in zip(edge[::2], edge[1::2]) if b - a >= shortest_s * fs]


# ---------------------------------------------------------------------------
# classes
# ---------------------------------------------------------------------------
def shrinkage_covariance(X) -> np.ndarray:
    """Covariance of the rows of ``X`` (zero mean) shrunk towards a multiple of the identity (Ledoit and Wolf, 2004)."""
    X = np.asarray(X, dtype=float)
    n, p = X.shape
    S = X.T @ X / n
    mu = np.trace(S) / p
    d2 = np.sum((S - mu * np.eye(p)) ** 2)
    b2 = min(d2, (np.sum((X**2).T @ (X**2)) / n - np.sum(S**2)) / n)
    a = b2 / d2 if d2 > 0 else 1.0
    return (1 - a) * S + a * mu * np.eye(p)


def lda(train, labels, test) -> np.ndarray:
    """Linear discriminant analysis with a shrunk covariance: classes of the rows of ``test``."""
    train, test, labels = np.asarray(train, float), np.asarray(test, float), np.asarray(labels)
    m, s = train.mean(axis=0), train.std(axis=0)
    train, test = (train - m) / s, (test - m) / s
    classes, idx = np.unique(labels, return_inverse=True)
    M = np.array([train[idx == c].mean(axis=0) for c in range(len(classes))])
    W = np.linalg.solve(shrinkage_covariance(train - M[idx]), M.T)
    return classes[(test @ W - 0.5 * np.sum(M.T * W, axis=0)).argmax(axis=1)]


def kappa(confusion) -> float:
    """Cohen's kappa of a confusion matrix (counts)."""
    C = np.asarray(confusion, dtype=float)
    n = C.sum()
    po, pe = np.trace(C) / n, np.sum(C.sum(axis=0) * C.sum(axis=1)) / n**2
    return float((po - pe) / (1 - pe))


def auc(high, low) -> float:
    """Probability that a value of ``high`` exceeds one of ``low`` (area under the ROC curve)."""
    h, w = np.asarray(high)[:, None], np.asarray(low)[None, :]
    return float(np.mean((h > w) + 0.5 * (h == w)))


# ---------------------------------------------------------------------------
# coupling of a rhythm with its double
# ---------------------------------------------------------------------------
def coupling_sums(F, f1, f2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(sum F1 F2 F3*, sum |F1 F2|^2, sum |F3|^2)`` over the frames of ``F`` (frames, 512) at bins ``f1, f2``."""
    a = F[:, f1] * F[:, f2]
    c = F[:, np.asarray(f1) + np.asarray(f2)]
    return (a * np.conj(c)).sum(axis=0), (np.abs(a) ** 2).sum(axis=0), (np.abs(c) ** 2).sum(axis=0)


def coupling_sums_fixed(x, cfg: BispecConfig, f1, f2):
    """:func:`coupling_sums` of the words that the fixed-point engine multiplies (windowed spectra after the gain)."""
    re, im = _windowed_spectra(x, cfg)
    return coupling_sums(re.astype(float) + 1j * im, f1, f2)


def frame_spectra(x, hop: int = 256) -> np.ndarray:
    """Hann-windowed 512-point spectra in double precision."""
    return np.fft.fft(frame_signal(np.asarray(x, dtype=float), 512, hop) * get_window("hann", 512), axis=1)


def bicoherence_from(num, d12, d3) -> np.ndarray:
    """Squared bicoherence of :func:`coupling_sums` results, 0 .. 1."""
    d = np.asarray(d12) * np.asarray(d3)
    return np.where(d > 0, np.abs(num) ** 2 / np.where(d > 0, d, 1.0), 0.0)


def bicoherence_level(frames: int, points: int = 1, p: float = 0.05) -> float:
    """Squared bicoherence that noise without coupling exceeds with probability ``p`` at the largest of ``points`` points.

    The squared bicoherence of ``K`` independent frames is exponential with mean ``1/K``.  Frames of a Hann window that
    overlap by half count as 0.947 of their number (the correlation of their spectra is 1/6, its square 1/36 per side).
    """
    return float(-np.log(1 - (1 - p) ** (1.0 / points)) / (0.947 * frames))


# ---------------------------------------------------------------------------
# eyes and head
# ---------------------------------------------------------------------------
def blinks(eog_uv, fs: float, height: float = 100.0) -> int:
    """Number of deflections of the vertical EOG above ``height`` microvolts, 0.5 to 10 Hz, at least 0.3 s apart."""
    from scipy import signal

    b, a = signal.butter(2, [0.5, 10.0], "band", fs=fs)
    y = signal.filtfilt(b, a, np.asarray(eog_uv, dtype=float))
    return len(signal.find_peaks(np.abs(y), height=height, distance=int(0.3 * fs))[0])


def scalp_map(xy, values, n: int = 121, radius: float = 1.0) -> np.ndarray:
    """Values at the electrodes ``xy`` on an ``n x n`` grid over ``[-radius, radius]^2``: thin-plate spline, NaN outside the head."""
    xy, v = np.asarray(xy, dtype=float), np.asarray(values, dtype=float)

    def phi(d2):
        return np.where(d2 > 0, 0.5 * d2 * np.log(np.where(d2 > 0, d2, 1.0)), 0.0)

    m = len(xy)
    K = phi(np.sum((xy[:, None] - xy[None]) ** 2, axis=-1))
    A = np.block([[K, np.ones((m, 1)), xy], [np.ones((1, m)), np.zeros((1, 3))], [xy.T, np.zeros((2, 3))]])
    w = np.linalg.solve(A, np.concatenate([v, np.zeros(3)]))
    g = np.linspace(-radius, radius, n)
    X, Y = np.meshgrid(g, g)
    P = np.stack([X.ravel(), Y.ravel()], axis=1)
    Z = phi(np.sum((P[:, None] - xy[None]) ** 2, axis=-1)) @ w[:m] + w[m] + P @ w[m + 1:]
    return np.where(X**2 + Y**2 <= radius**2, Z.reshape(n, n), np.nan)
