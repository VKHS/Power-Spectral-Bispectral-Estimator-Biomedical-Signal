"""The picture of :func:`btpsd.analyse`: signal on chart paper, power spectrum, bispectrum."""

from __future__ import annotations

import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

from .analysis import Spectra

__all__ = ["picture"]

ink, pen, mark, quiet = "#1c2b4a", "#0a5fb4", "#8e2a93", "#56647e"


def picture(s: Spectra, x, title: str = "", unit: str = "", lowest: float = 0.0, start: float = 0.0) -> Figure:
    """Figure of the record ``x`` (its last 1500 samples; it begins at ``start`` s), its power spectrum and its bispectrum.

    White in the plane is no more than noise reaches in 99 of 100 cases; the ring marks the pair that stands out most."""
    x, fs, unit = np.asarray(x, dtype=float), s.fs, {"uV": "µV"}.get(unit, unit)
    fig = Figure(figsize=(12, 7.4), facecolor="white")
    grid = fig.add_gridspec(2, 2, height_ratios=(1, 1.7), width_ratios=(1.45, 1), left=0.07, right=0.94, top=0.93, bottom=0.085, hspace=0.42, wspace=0.17)
    a = fig.add_subplot(grid[0, :])
    n = min(len(x), 1500)
    t = start + np.arange(len(x) - n, len(x)) / fs
    a.plot(t, x[-n:], color=ink, lw=1.0)
    a.set_xlim(t[0], t[-1])
    a.minorticks_on()
    a.grid(True, which="minor", color="#fae0dd", lw=0.6)
    a.grid(True, which="major", color="#efb8b2", lw=0.9)
    a.set_axisbelow(True)
    a.set_title(title, loc="left", color=ink, fontsize=14)
    a.set_xlabel("time in s, the end of the record" if n < len(x) else "time in s", color=ink)
    a.set_ylabel(unit or "signal", color=ink)
    b = fig.add_subplot(grid[1, 0])
    per = f"{unit}²/Hz" if unit else "1/Hz"
    top, low = s.psd_exact[3:].max(), max(np.percentile(s.psd_exact[3:], 2), s.psd_exact[3:].max() * 1e-8)
    b.semilogy(s.f[1:], np.maximum(s.psd[1:], low / 1e3), color=pen, lw=2.0, label=f"{s.wl}-bit words")
    b.semilogy(s.f[1:], s.psd_exact[1:], color=ink, lw=0.8, label="double precision")
    b.set_ylim(low / 4, top * 3)
    b.set_xlim(0, s.f[-1])
    b.set_xlabel("frequency in Hz", color=ink)
    b.set_ylabel(f"power density in {per}", color=ink)
    b.set_title("Power spectrum", loc="left", color=ink, fontsize=14)
    b.legend(frameon=False, loc="upper right")
    b.grid(True, axis="y", color="#c9d1de", lw=0.6)
    c = fig.add_subplot(grid[1, 1])
    level = np.minimum(s.limit(p=0.01), 0.999)
    z = np.clip((s.b2 - level) / (1 - level), 0, 1)
    z[:2] = z[:, :2] = 0
    edge = len(z) * s.df
    im = c.imshow(z.T, origin="lower", extent=(0, edge, 0, edge), cmap=LinearSegmentedColormap.from_list("chart", ["white", pen, "#0b2a5c"]), vmin=0, vmax=1, interpolation="nearest")
    pairs = s.pairs(1, lowest)
    if pairs:
        p = pairs[0]
        c.plot(p["f1"] + s.df / 2, p["f2"] + s.df / 2, "o", mfc="none", mec=mark, mew=2, ms=11)
        for f in sorted({p["f1"], p["f2"], p["sum"]}):
            b.axvline(f, color=mark, lw=1.0, ls=(0, (4, 3)), zorder=0)
    c.set_xlabel("$f_1$ in Hz", color=ink)
    c.set_ylabel("$f_2$ in Hz", color=ink)
    c.set_title("Bispectrum", loc="left", color=ink, fontsize=14)
    bar = fig.colorbar(im, ax=c, fraction=0.045, pad=0.03, ticks=[0, 1])
    bar.ax.set_yticklabels(["noise", "1"])
    bar.set_label("squared bicoherence", color=quiet, labelpad=-18)
    return fig
