"""Figure sheets fig54 to fig63: the estimator on public recordings (``docs/RECORDINGS.md``).

    python python/scripts/make_recording_figures.py [--only fig54,fig58]

Curves and maps come from ``results/rec_*.csv`` (``run_recordings.py``, ``run_recordings_rtl.py``) and from the excerpts in
``data/recordings``, which run through the model here; nothing is downloaded.  "double" is the Welch reference in double
precision (black), "WL = 12" the bit-accurate model of the hardware (coloured).  Values of the paper are hollow black diamonds.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict

import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, Polygon
from scipy.spatial import ConvexHull

from _common import DATA, FIGS, RESULTS
from _sheet import PAPER, card, cmap_blue, cmap_div, labels, legend

from btpsd import bispectrum as B
from btpsd import estimator as E
from btpsd import recordings as R
from btpsd import recstudy as S
from btpsd.metrics import snr_complex_db
from btpsd.viz import GRID, INK, INK2, MUTED, PAL, Diagram, fill_between, style_axes, tint

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (PAL[k] for k in ("blue", "orange", "aqua", "yellow", "magenta", "green",
                                                                             "violet", "red"))
KIND_COL = {"EEG": BLUE, "EOG": ORANGE, "EMG": AQUA, "ECG": MAGENTA, "sleep EEG": VIOLET}
KIND_MARK = {"EEG": "o", "EOG": "s", "EMG": "^", "ECG": "D", "sleep EEG": "v"}
SIGNALS = (("eeg1", "EEG"), ("eeg2", "EEG"), ("eeg3", "EEG"), ("eog1", "EOG"), ("eog2", "EOG"), ("eog3", "EOG"), ("emg1", "EMG"),
           ("emg2", "EMG"), ("emg3", "EMG"), ("ecg1", "ECG"))
WL12 = E.HwConfig(wl=12)
UV = "\u00b5V"


def read(name: str) -> list[dict]:
    with open(RESULTS / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def col(rows, key) -> np.ndarray:
    return np.array([float(r[key]) for r in rows])


def db(v, floor=1e-9):
    return 10 * np.log10(np.maximum(v, floor))


def cmap_night():
    """Dark to light for the spectrograms (one hue, monotone lightness)."""
    return LinearSegmentedColormap.from_list("night", ["#07172c", "#0d366b", "#184f95", "#3987e5", "#9ec5f4", "#e9f3fe"])


def cbar(D, im, x, y, h, label=None, ticks=None, w=1.5, fs=5.6):
    cax = D.fig.add_axes([x / D.w, y / D.h, w / D.w, h / D.h], zorder=4)
    cb = D.fig.colorbar(im, cax=cax, ticks=ticks)
    cb.outline.set_visible(False)
    cax.tick_params(labelsize=fs, length=1.5, width=0.5, colors=INK2, pad=1.2)
    if label:
        cax.set_ylabel(label, fontsize=fs, color=INK2, labelpad=2)
    return cax


def both_spectra(codes, fs, window="hann"):
    """Frequencies and the one-sided spectra (double, WL = 12) of one record of converter words, in words squared per bin."""
    x, k = R.to_full_scale(codes)
    ref = E.psd_exact_welch(x, window)
    hw = E.psd_fixed(x, E.HwConfig(wl=12, window=window)).to_float()
    return S.freqs(fs)[:512], ref[:512] / 4.0**k, hw[:512] / 4.0**k


def head(ax, lw=0.9, colour=INK2):
    ax.add_patch(Circle((0, 0), 1.0, fc="none", ec=colour, lw=lw, zorder=5))
    ax.add_patch(Polygon([(-0.13, 0.985), (0, 1.13), (0.13, 0.985)], closed=False, fill=False, ec=colour, lw=lw, zorder=5))
    for s in (-1, 1):
        t = np.linspace(-0.45, 0.45, 20)
        ax.plot(s * (1.0 + 0.07 * np.cos(t / 0.45 * np.pi / 2)), 0.25 * np.sin(t / 0.45 * np.pi / 2), color=colour, lw=lw, zorder=5)
    ax.set_xlim(-1.18, 1.18)
    ax.set_ylim(-1.1, 1.18)
    ax.set_aspect("equal")
    ax.axis("off")


def scalp(ax, values, vmin, vmax, cmap, marks=(), ms=1.6):
    """Interpolated map over the 22 electrodes, cut a little outside the outermost ones."""
    xy = np.array([R.HEAD_2A[e] for e in R.EEG_2A])
    im = ax.imshow(S.scalp_map(xy, values, 141), origin="lower", extent=(-1, 1, -1, 1), vmin=vmin, vmax=vmax, cmap=cmap, interpolation="bilinear", zorder=2)
    out = np.array([R.HEAD_2A[e] for e in ("Fz", "FC4", "C6", "CP4", "P2", "POz", "P1", "CP3", "C5", "FC3", "Fz")])
    corner = [(x + 0.17 * np.cos(t), y + 0.17 * np.sin(t)) for x, y in out[:-1] for t in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
    edge = Polygon(np.array(corner)[ConvexHull(corner).vertices], closed=True, fc="none", ec=MUTED, lw=0.5, zorder=3)
    ax.add_patch(edge)
    im.set_clip_path(edge)
    ax.plot(xy[:, 0], xy[:, 1], "o", ms=ms, mfc=INK, mec="none", zorder=6)
    for e in marks:
        i = R.EEG_2A.index(e)
        ax.plot(*xy[i], "o", ms=ms * 2.6, mfc="none", mec=INK, mew=0.9, zorder=7)
    head(ax)
    return im


# ---------------------------------------------------------------------------------------------------------------
# fig54: the signals
# ---------------------------------------------------------------------------------------------------------------
SPAN = {"EEG": 45.0, "EOG": 30.0, "EMG": 400.0, "ECG": 60.0}  # frequency range shown, Hz


def signal_plot(ax, name, kind):
    rec = R.read_excerpt(name)
    d = R.excerpts()[name]
    v = (rec.codes[:4096, 0] - rec.codes[:4096, 0].mean()) * rec.lsb[0]
    t = np.arange(4096) / rec.fs
    ax.plot(t, v, color=KIND_COL[kind], lw=0.55)
    ax.set_xlim(0, t[-1])
    ax.margins(y=0.06)
    labels(ax, "time (s)", "\u00b5V" if d["unit"] == "uV" else d["unit"], fs=6.4)


def psd_plot(ax, name, kind):
    rec = R.read_excerpt(name)
    f, ref, hw = both_spectra(rec.codes[:4096, 0], rec.fs)
    keep = (f > 0) & (f <= SPAN[kind])
    scale = rec.lsb[0] ** 2
    ax.plot(f[keep], db(ref[keep] * scale), color=INK, lw=1.5, alpha=0.85, label="double")
    ax.plot(f[keep], db(np.where(hw[keep] > 0, hw[keep] * scale, np.nan)), color=KIND_COL[kind], lw=0.9, label="hardware model, 12 bits")
    ax.set_xlim(0, SPAN[kind])
    labels(ax, "frequency (Hz)", "PSD (dB)", fs=6.4)
    legend(ax, loc="upper right", fs=5.8)


def fig54_recordings():
    table = R.excerpts()
    people = {"bci2a": "BCI Competition IV 2a", "bsnb": "biosignalsnotebooks", "mitdb": "MIT-BIH Arrhythmia"}
    W, H = 212, 236
    D = Diagram(W, H, "Ten recorded signals from public databases, and their power spectra",
                subtitle="4096 samples each (8 chunks, 7 segments of 1024), Hann window.  Black: Welch estimate in double precision; colour: the "
                         "bit-accurate model of the hardware with 12-bit words.")
    for i, (name, kind) in enumerate(SIGNALS):
        x, y = 1.5 + (i % 2) * 105.0, H - 53.0 - (i // 2) * 45.6
        d = table[name]
        no = sum(1 for n, k in SIGNALS[: i + 1] if k == kind)
        where = f"{people[d['source']]}, {d['file'].split('.')[0]}, {d['channel']}; {d['fs_hz']} Hz, {d['converter_bits']}-bit converter"
        card(D, x, y, 103.5, 44.0, f"({chr(97 + i)})", f"{kind}-{no}: {d['what']}", where, plot=False)
        signal_plot(D.inset(x + 9.0, y + 6.6, 51.5, 28.0, fs=6.4), name, kind)
        psd_plot(D.inset(x + 70.0, y + 6.6, 31.0, 28.0, fs=6.4), name, kind)
    D.save(FIGS / "fig54_recordings")


# ---------------------------------------------------------------------------------------------------------------
# fig55: accuracy
# ---------------------------------------------------------------------------------------------------------------
def density(v, grid, width=0.9):
    return np.exp(-0.5 * ((grid[:, None] - v[None]) / width) ** 2).mean(axis=1)


def accuracy_ridges(ax, rows, k=1.0):
    """Distribution of the SQNR per kind of signal at WL = 10 and 12, and the paper's Table 8."""
    paper = [r for r in csv.DictReader((DATA / "paper_table8_sqnr_wl10.csv").read_text(encoding="utf-8").splitlines())
             if r["method"] == "Proposed hardware" and r["window"] == "Hann"]
    g = np.linspace(-12, 42, 400)
    kinds = list(KIND_COL)
    for i, kind in enumerate(kinds):
        y0 = len(kinds) - 1 - i
        sel = [r for r in rows if r["kind"] == kind]
        for key, face, edge in (("hann_wl10", "#ffffff", MUTED), ("hann_wl12", tint(KIND_COL[kind], 0.45), KIND_COL[kind])):
            v = col(sel, key)
            p = density(v, g)
            p = 0.8 * p / p.max()
            fill_between(ax, g, y0, y0 + p, fc=face, ec=edge, lw=0.9 * k, alpha=0.88, zorder=3 + (key == "hann_wl12"))
            m = np.median(v)
            ax.plot([m, m], [y0, y0 + np.interp(m, g, p)], color=INK if key == "hann_wl12" else MUTED, lw=1.1 * k, zorder=6)
        m = np.median(col(sel, "hann_wl12"))
        ax.text(41.5, y0 + 0.44, f"{len(sel)} records\nmedian {m:.1f} dB", fontsize=5.6 * k, color=INK, ha="right", va="center", linespacing=1.3)
        for r in paper:
            if r["signal"].split("-")[0] == kind:
                ax.plot(float(r["sqnr_db"]), y0 + 0.13, **{**PAPER, "ms": 5.0 * k, "mew": 1.0 * k}, zorder=8)
    ax.set_yticks(range(len(kinds)))
    ax.set_yticklabels(kinds[::-1])
    ax.set_ylim(-0.06, len(kinds) - 0.08)
    ax.set_xlim(-12, 42)
    labels(ax, "SQNR of the power spectrum (dB)", None, fs=6.2 * k)


def fig55_accuracy():
    rows = read("rec_sqnr_records")
    summ = {(r["kind"], r["case"]): r for r in read("rec_sqnr")}
    W, H = 190, 142
    D = Diagram(W, H, f"Accuracy on {len(rows)} recorded signals: with 12-bit words the six-tap merge sets the limit, not the word length",
                subtitle="SQNR of the bit-accurate model against the Welch estimate in double precision; every record has 4096 samples and is shifted so "
                         "that its largest sample uses the top bit.")
    card(D, 1.5, 2.0, 91.0, 130.0, "(a)", "Each kind of signal, Hann window", "coloured: 12-bit words; white: 10-bit words; diamonds: the paper's Table 8, "
         "WL = 10, its own excerpts", plot=False)
    ax = D.inset(16.0, 11.0, 73.0, 106.0, fs=6.6)
    accuracy_ridges(ax, rows)
    ax._redraw = lambda ax, k: (ax.clear(), _axes_again(ax), accuracy_ridges(ax, rows, k), ax.tick_params(labelsize=6.2 * k))

    card(D, 94.5, 69.0, 94.0, 63.0, "(b)", "Word length", "median and middle half of the records, Hann window; dashed: the merge alone, in double precision", plot=False)
    ax = D.inset(104.0, 76.5, 54.0, 42.0, fs=6.4)
    for kind, c in KIND_COL.items():
        q = {p: np.array([float(summ[kind, f"hann_wl{w}"][p]) for w in (8, 10, 12, 14, 16)]) for p in ("p25", "median", "p75")}
        fill_between(ax, (8, 10, 12, 14, 16), q["p25"], q["p75"], color=c, alpha=0.10, lw=0)
        ax.plot((8, 10, 12, 14, 16), q["median"], "-", color=c, marker=KIND_MARK[kind], ms=4.0, lw=1.3, label=kind)
        ax.plot((14.6, 16.4), [float(summ[kind, "hann_merge"]["median"])] * 2, "--", color=c, lw=0.9)
    ax.set_xticks((8, 10, 12, 14, 16))
    labels(ax, "word length (bits)", "median SQNR (dB)", fs=6.2)
    legend(ax, loc="lower right", fs=6.0)
    ax = D.inset(166.0, 76.5, 20.0, 42.0, fs=6.4)
    cases = [("EEG", ORANGE), ("EOG", ORANGE), ("ECG", ORANGE)]
    for i, (kind, _) in enumerate(cases):
        a, b = (float(summ[kind, c]["median"]) for c in ("hann_wl12_unshifted", "hann_wl12"))
        ax.plot([i, i], [a, b], color=KIND_COL[kind], lw=1.6)
        ax.plot(i, a, "o", ms=4.6, mfc="#ffffff", mec=KIND_COL[kind], mew=1.2)
        ax.plot(i, b, "o", ms=4.6, color=KIND_COL[kind])
    ax.set_xticks(range(3))
    ax.set_xticklabels([k for k, _ in cases])
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylim(10, 25)
    ax.set_title("input shift, WL = 12\nopen: converter words\nas they are", fontsize=5.8, color=INK, loc="left", pad=3)

    card(D, 94.5, 2.0, 94.0, 65.0, "(c)", "Windows", "median SQNR at WL = 12; bars from the 25th to the 75th percentile", plot=False)
    ax = D.inset(104.0, 9.5, 82.0, 45.0, fs=6.4)
    order = ("rect", "hamming", "hann", "blackman")
    for i, kind in enumerate(KIND_COL):
        for j, w in enumerate(order):
            r = summ[kind, f"{w}_wl12"]
            x = i + (j - 1.5) * 0.19
            ax.plot([x, x], [float(r["p25"]), float(r["p75"])], color=KIND_COL[kind], lw=4.6, alpha=0.30, solid_capstyle="butt")
            ax.plot(x, float(r["median"]), "o", color=KIND_COL[kind], ms=4.2)
            ax.text(x, float(r["p75"]) + 0.45, {"rect": "rectangular", "hamming": "Hamming", "hann": "Hann", "blackman": "Blackman"}[w], fontsize=5.4, color=INK2,
                    ha="center", rotation=90, va="bottom")
    ax.set_xticks(range(5))
    ax.set_xticklabels(list(KIND_COL))
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(12, 33)
    labels(ax, None, "SQNR (dB)", fs=6.2)
    D.save(FIGS / "fig55_accuracy")


def _axes_again(ax):
    """The look of a sheet's axes after ``clear`` (for plots that are drawn a second time at README size)."""
    style_axes(ax)
    ax.patch.set_facecolor("#ffffff")


# ---------------------------------------------------------------------------------------------------------------
# fig56: eyes closed and open
# ---------------------------------------------------------------------------------------------------------------
STATE_COL = {"closed": BLUE, "open": ORANGE}


def eyes_data():
    rec = R.read_excerpt("eeg_eyes")
    x = S.decimate4(rec.codes[:, 0])
    ev = [(s / 1000.0, name) for s, name in rec.events] + [(len(x) / 250.0, "")]
    return x, [(a, b, name) for (a, name), (b, _) in zip(ev, ev[1:])]


def state_bar(ax, spans, y0, y1, text=True, fs=6.0):
    for a, b, name in spans:
        ax.axvspan(a, b, ymin=y0, ymax=y1, color=STATE_COL[name], lw=0)
        if text and b - a > 10:
            ax.text((a + b) / 2, (y0 + y1) / 2, name, transform=ax.get_xaxis_transform(), fontsize=fs, color="#ffffff", ha="center",
                    va="center", fontweight="bold")


def fig56_eyes():
    x, spans = eyes_data()
    n, hop = 1024, 256
    starts = np.arange(0, len(x) - n + 1, hop)
    recs, k = R.to_full_scale(np.array([x[s:s + n] for s in starts]))
    P, f = E.psd_fixed_many(recs, WL12)
    H = P * f / 4.0 ** k[:, None]
    rows, psd, summ = read("rec_eyes"), read("rec_eyes_psd"), {r["arithmetic"]: r for r in read("rec_eyes_summary")}
    W, H_ = 190, 150
    D = Diagram(W, H_, "Eyes closed, eyes open: the alpha rhythm in a four-minute EEG, seen by the 12-bit estimator",
                subtitle="One channel of EEG at 250 Hz (sum of four samples at 1 kHz); records of 1024 samples (4.1 s) every 256 samples; the "
                         "subject marked when the eyes opened and closed (biosignalsnotebooks).")
    card(D, 1.5, 86.0, 187.0, 54.0, "(a)", "Spectrogram from the integers of the hardware model", "power per bin, dB; the bar on top shows the eyes", plot=False)
    ax = D.inset(11.0, 93.0, 166.0, 34.0, grid=False, fs=6.6)
    c = np.median(db(H[:, 4:124]))
    im = ax.imshow(db(H[:, :124]).T, origin="lower", aspect="auto", extent=(starts[0] / 250 + 2.048 - 0.512, starts[-1] / 250 + 2.048 + 0.512, 0, 124 * 250 / 1024),
                   cmap=cmap_night(), vmin=c - 14, vmax=c + 22, interpolation="nearest")
    state_bar(ax, spans, 0.92, 1.0)
    ax.set_xlim(0, spans[-1][1])
    labels(ax, "time (s)", "frequency (Hz)", fs=6.4)
    cbar(D, im, 179.0, 93.0, 34.0, "dB")
    card(D, 1.5, 2.0, 110.0, 82.0, "(b)", "Alpha power, 8 to 13 Hz, record by record", "black: double precision; coloured: 12-bit hardware model", plot=False)
    ax = D.inset(11.0, 9.5, 98.0, 60.0, fs=6.6)
    t, a, b = col(rows, "time_s"), col(rows, "alpha_db_double"), col(rows, "alpha_db_wl12")
    base = np.median(a[[r["eyes"] == "open" for r in rows]])
    ax.plot(t, a - base, color=INK, lw=2.0, alpha=0.8, label="double")
    ax.plot(t, b - base, color=GREEN, lw=1.0, label="hardware model, 12 bits")
    state_bar(ax, spans, 0.0, 0.055, fs=5.6)
    ax.set_xlim(0, spans[-1][1])
    ax.set_ylim(-7.5, 15)
    labels(ax, "time (s)", "alpha power against the median with open eyes (dB)", fs=6.4)
    legend(ax, loc="upper right", fs=6.2, ncols=2)
    card(D, 113.5, 2.0, 75.0, 82.0, "(c)", "Average spectra of the two states", f"closed eyes: {float(summ['wl12']['closed_minus_open_db']):.1f} dB more alpha; "
         f"single records told apart with AUC = {float(summ['wl12']['auc']):.3f}", plot=False)
    ax = D.inset(122.5, 9.5, 63.0, 60.0, fs=6.6)
    ax.axvspan(*S.ALPHA, color=GRID, lw=0, alpha=0.7)
    ref0 = max(col([r for r in psd if r["eyes"] == "closed"], "psd_db_double"))
    for st in ("closed", "open"):
        q = [r for r in psd if r["eyes"] == st]
        fr = col(q, "frequency_hz")
        ax.plot(fr, col(q, "psd_db_double") - ref0, color=INK, lw=2.0, alpha=0.8)
        ax.plot(fr, col(q, "psd_db_wl12") - ref0, color=STATE_COL[st], lw=1.0, label=f"eyes {st}")
    ax.set_xlim(0, 40)
    ax.text(10.5, -31.2, "alpha", fontsize=6.0, color=INK2, ha="center")
    ax.set_ylim(-32, 2)
    labels(ax, "frequency (Hz)", "PSD (dB re the alpha peak)", fs=6.4)
    legend(ax, loc="upper right", fs=6.2)
    D.save(FIGS / "fig56_eyes")


# ---------------------------------------------------------------------------------------------------------------
# fig57: imagined movements
# ---------------------------------------------------------------------------------------------------------------
IMAGERY = ("left_hand", "right_hand", "feet", "tongue")


def imagery_maps(arithmetic: str, band: str) -> np.ndarray:
    """Mean over the nine people: each class against the mean of the other three, dB, (4, 22)."""
    rows = [r for r in read("rec_imagery_power") if r["arithmetic"] == arithmetic and r["band"] == band]
    v = np.array([[float(r[f"db_{c}"]) for c in IMAGERY] for r in rows]).reshape(-1, 22, 4).mean(axis=0).T
    return v - (v.sum(axis=0) - v) / 3


def dumbbells(ax, names, left, right, colour, chance=None, k=1.0):
    y = np.arange(len(names))[::-1]
    ax.hlines(y, np.minimum(left, right), np.maximum(left, right), color=colour, lw=2.0 * k, alpha=0.45)
    ax.plot(left, y, "o", ms=5.2 * k, mfc="#ffffff", mec=INK, mew=1.2 * k, label="double", zorder=4)
    ax.plot(right, y, "o", ms=4.2 * k, color=colour, label="hardware model, 12 bits", zorder=5)
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_ylim(-0.7, len(names) - 0.3)
    if chance:
        ax.axvline(chance, color=RED, lw=1.0 * k, ls="--")


def confusion(ax, C, names, fs=5.6, short=None):
    P = 100 * C / C.sum(axis=1, keepdims=True)
    ax.imshow(P, cmap=cmap_blue(), vmin=0, vmax=100, aspect="auto")
    for i in range(len(C)):
        for j in range(len(C)):
            if P[i, j] >= 0.5:
                ax.text(j, i, f"{P[i, j]:.0f}", ha="center", va="center", fontsize=fs, color="#ffffff" if P[i, j] > 55 else INK)
    ax.set_xticks(range(len(C)))
    ax.set_yticks(range(len(C)))
    ax.set_xticklabels(short or names)
    ax.set_yticklabels(names)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)


def fig57_imagery():
    acc = read("rec_imagery")
    A = defaultdict(dict)
    for r in acc:
        A[r["arithmetic"]][r["session"]] = float(r["accuracy"])
    people = sorted(A["double"])
    conf = [r for r in read("rec_imagery_confusion") if r["arithmetic"] == "wl12"]
    C = np.array([[int(r[f"as_{c}"]) for c in IMAGERY] for r in conf])
    trials = sum(int(r["trials"]) for r in acc if r["arithmetic"] == "double")
    W, H = 190, 168
    D = Diagram(W, H, "Imagined movements: the estimator sees which hand, the feet or the tongue a person thinks of moving",
                subtitle=f"BCI Competition IV, data set 2a: nine people, {trials} trials without a mark, 22 electrodes; one 1024-sample segment (4.1 s) from "
                         "the cue on, common average reference, Hann window.")
    card(D, 1.5, 77.0, 187.0, 81.0, "(a)", "Where the 8 to 12 Hz power falls and rises", "each imagined movement against the mean of the other three, average "
         "over nine people; upper row: double precision, lower row: 12-bit hardware model", plot=False)
    M = {a: imagery_maps(a, "mu") for a in ("double", "wl12")}
    v = float(np.ceil(max(np.abs(m).max() for m in M.values()) * 10) / 10)
    for j, c in enumerate(IMAGERY):
        for i, a in enumerate(("double", "wl12")):
            ax = D.inset(18.0 + j * 39.0, 110.5 - i * 31.5, 33.0, 31.5, grid=False)
            im = scalp(ax, M[a][j], -v, v, cmap_div(), marks=("C3", "C4") if j < 2 else ("Cz",))
        D.text(34.5 + j * 39.0, 143.6, c.replace("_", " "), fs=7.6, color=INK, bold=True)
    D.text(9.5, 126.0, "double", fs=7.0, color=INK, rot=90)
    D.text(9.5, 94.5, "12 bits", fs=7.0, color=BLUE, rot=90)
    cbar(D, im, 178.5, 86.0, 46.0, "dB against the other three", ticks=(-v, 0, v))
    card(D, 1.5, 2.0, 62.0, 73.0, "(b)", "Recognition, person by person", "four classes; dashed: chance; five runs to learn, one to test", plot=False)
    ax = D.inset(15.0, 9.5, 45.0, 50.0, fs=6.4)
    dumbbells(ax, people, 100 * np.array([A["double"][p] for p in people]), 100 * np.array([A["wl12"][p] for p in people]), BLUE, 25)
    ax.set_xlim(20, 85)
    labels(ax, "trials recognised (%)", None, fs=6.2)
    legend(ax, loc="lower right", fs=5.6)
    card(D, 65.5, 2.0, 58.0, 73.0, "(c)", "Word length", "mean and standard error over nine people", plot=False)
    ax = D.inset(75.0, 9.5, 46.0, 50.0, fs=6.4)
    wl = (8, 10, 12, 14, 16)
    Z = 100 * np.array([[A[f"wl{w}"][p] for p in people] for w in wl])
    d = 100 * np.array([A["double"][p] for p in people])
    ax.axhline(d.mean(), color=INK, lw=1.4, label=f"double: {d.mean():.1f} %")
    ax.errorbar(wl, Z.mean(axis=1), Z.std(axis=1, ddof=1) / 3, color=BLUE, marker="o", ms=5, lw=1.4, capsize=2.5, label="hardware model")
    ax.axhline(25, color=RED, lw=1.0, ls="--", label="chance")
    for w, z in zip(wl, Z.mean(axis=1)):
        ax.text(w, z - 6.8, f"{z:.1f}", fontsize=6.0, ha="center", color=INK)
    ax.set_xticks(wl)
    ax.set_ylim(20, 78)
    labels(ax, "word length (bits)", "trials recognised (%)", fs=6.2)
    legend(ax, loc="upper left", fs=6.0)
    card(D, 125.5, 2.0, 63.0, 73.0, "(d)", "What is taken for what", f"12-bit model, {C.sum()} trials, % of each row", plot=False)
    names = [c.replace("_", " ") for c in IMAGERY]
    ax = D.inset(142.0, 12.0, 44.0, 47.0, grid=False, fs=6.4)
    confusion(ax, C, names, fs=7.0)
    labels(ax, "recognised as", None, fs=6.2)
    D.save(FIGS / "fig57_imagery")


# ---------------------------------------------------------------------------------------------------------------
# fig58: the mu rhythm and its double
# ---------------------------------------------------------------------------------------------------------------
def coupling_plane(key):
    rows = read("rec_coupling_plane")
    Z = np.zeros((64, 64))
    for r in rows:
        i, j = int(r["bin1"]), int(r["bin2"])
        Z[i, j] = Z[j, i] = float(r[key])
    return Z


def plane_map(ax, Z, vmax, cmap=None):
    e = 63.5 * 250 / 512
    im = ax.imshow(Z.T, origin="lower", extent=(-0.24, e, -0.24, e), cmap=cmap or cmap_blue(), vmin=0, vmax=vmax, interpolation="nearest")
    labels(ax, "f1 (Hz)", "f2 (Hz)", fs=6.4)
    ax.set_xticks((0, 5, 10, 15, 20, 25, 30))
    ax.set_yticks((0, 5, 10, 15, 20, 25, 30))
    return im


def mu_cycle(v, fs=250.0, half=40):
    """Mean of the strongest cycles of the rhythm, locked to the troughs of its 8 to 13.5 Hz band; the same without its harmonics."""
    from scipy import signal

    b, a = signal.butter(3, S.MU, "band", fs=fs)
    y = signal.filtfilt(b, a, v)
    env = np.abs(signal.hilbert(y))
    at = signal.find_peaks(-y)[0]
    at = at[(at >= half) & (at < len(v) - half)]
    at = at[env[at] > np.percentile(env, 75)]
    m = np.mean([v[p - half:p + half + 1] for p in at], axis=0)
    t = np.arange(-half, half + 1) / fs
    f = freq_of(y, fs)
    basis = np.stack([np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t), np.ones_like(t)], axis=1)
    mid = np.abs(t) <= 0.5 / f
    return t * 1000, m, basis @ np.linalg.lstsq(basis[mid], m[mid], rcond=None)[0], len(at)


def freq_of(y, fs):
    P = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    return float(np.sum(np.arange(len(P)) * P) / np.sum(P) * fs / len(y))


def fig58_coupling():
    rows = read("rec_coupling")
    people = sorted({r["session"] for r in rows})
    W, H = 200, 236
    D = Diagram(W, H, "What only the bispectrum sees: the mu rhythm of the motor cortex is locked in phase to its double",
                subtitle="BCI Competition IV, data set 2a, all six runs of a session (about 2200 frames of 512 samples, hop 256), common average reference; squared "
                         "bicoherence of the words that the 12-bit engine multiplies.")
    rec = R.read_excerpt("eeg3")
    v = (rec.codes[:, 0] - rec.codes[:, 0].mean()) * rec.lsb[0]
    card(D, 1.5, 186.0, 142.0, 40.0, "(a)", "The rhythm", "A09T, electrode C3: four seconds of the excerpt eeg3 with a strong rhythm", plot=False)
    ax = D.inset(11.0, 192.5, 129.0, 23.0, fs=6.6)
    s0 = 8640
    ax.plot(np.arange(1000) / 250.0, v[s0:s0 + 1000], color=BLUE, lw=1.2)
    ax.set_xlim(0, 4)
    labels(ax, "time (s)", UV, fs=6.4)
    t, m, sine, n = mu_cycle(v)
    card(D, 145.5, 186.0, 53.0, 40.0, "(b)", "Its mean cycle is no sine", f"{n} strong cycles; dashed: a sine", plot=False)
    ax = D.inset(155.0, 192.5, 40.0, 23.0, fs=6.6)
    ax.plot(t, sine, "--", color=INK2, lw=1.0)
    ax.plot(t, m, color=BLUE, lw=1.6)
    ax.set_xlim(-100, 100)
    labels(ax, "ms from the trough", UV, fs=6.4)
    card(D, 1.5, 106.0, 97.5, 78.0, "(c)", "Squared bicoherence of A09T at C3", "12-bit engine with gain; the rhythm near 11.5 Hz is tied to its double near 23 Hz, and both to the triple",
         plot=False)
    ax = D.inset(12.0, 113.0, 59.5, 59.5, grid=False, fs=6.6)
    Z = coupling_plane("bicoherence_wl12")
    im = plane_map(ax, Z, 0.5)
    k = np.unravel_index(Z.argmax(), Z.shape)
    ax.annotate(f"{Z.max():.2f} at ({k[0] * 250 / 512:.1f}, {k[1] * 250 / 512:.1f}) Hz", (k[0] * 250 / 512 + 0.7, k[1] * 250 / 512 + 0.7), (14.0, 16.5), fontsize=7.0,
                color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    cbar(D, im, 74.0, 113.0, 59.5, "squared bicoherence", ticks=(0, 0.1, 0.2, 0.3, 0.4, 0.5))
    card(D, 101.0, 106.0, 97.5, 78.0, "(d)", "12-bit engine against double precision", f"{len(rows)} electrodes of nine people, at the frequency of the largest value",
         plot=False)
    ax = D.inset(112.0, 113.0, 83.0, 59.5, fs=6.6)
    a, b = col(rows, "bicoherence_double"), col(rows, "bicoherence_wl12")
    nul = col(rows, "largest_of_200_surrogates")
    ax.plot([1e-3, 1], [1e-3, 1], color=MUTED, lw=0.9)
    ax.axvspan(1e-3, nul.max(), color=GRID, lw=0, alpha=0.8)
    for i, p in enumerate(people):
        s = np.array([r["session"] == p for r in rows])
        ax.plot(a[s], b[s], "o", ms=4.0, mfc=list(PAL.values())[i % 8] if i < 8 else INK, mec="#ffffff", mew=0.4, label=p)
    ticks, names = (1e-3, 1e-2, 1e-1, 1), ("0.001", "0.01", "0.1", "1")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1e-3, 1)
    ax.set_ylim(1e-3, 1)
    ax.set_xticks(ticks)
    ax.set_xticklabels(names)
    ax.set_yticks(ticks)
    ax.set_yticklabels(names)
    ax.text(1.12e-3, 0.62, "largest value without\ncoupling (surrogates)", fontsize=5.8, color=INK2, va="center")
    labels(ax, "squared bicoherence, double precision", "12-bit engine", fs=6.4)
    legend(ax, loc="lower right", fs=6.0, ncols=2)
    card(D, 1.5, 2.0, 197.0, 102.0, "(e)", "Over the head, all nine people", "squared bicoherence at (f, f) of the 12-bit engine, f between 8.3 and 13.2 Hz; every map has its own "
         "scale from 0 to the value written beside it; circle: the electrode with that value", plot=False)
    for i, p in enumerate(people):
        q = {r["electrode"]: r for r in rows if r["session"] == p}
        w = np.array([float(q[e]["bicoherence_wl12"]) for e in R.EEG_2A])
        e = R.EEG_2A[int(w.argmax())]
        x, y = 4.0 + (i % 5) * 38.8, 51.5 - (i // 5) * 46.5
        ax = D.inset(x + 1.0, y - 1.5, 36.0, 38.0, grid=False)
        scalp(ax, w, 0, w.max(), cmap_blue(), marks=(e,), ms=2.0)
        D.text(x + 1.5, y + 37.2, p, fs=7.6, color=INK, bold=True, ha="left")
        D.text(x + 36.5, y + 37.2, f"{w.max():.2f}" if w.max() >= 0.1 else f"{w.max():.3f}", fs=7.6, color=BLUE, bold=True, ha="right")
        D.text(x + 1.5, y + 1.0, f"{e}\n{float(q[e]['frequency_hz']):.1f} Hz", fs=6.2, ha="left")
    x, y = 4.0 + 4 * 38.8, 5.0
    ratio = [max(float(r["bicoherence_wl12"]) for r in rows if r["session"] == p) / max(float(r["largest_of_200_surrogates"]) for r in rows if r["session"] == p) for p in people]
    D.text(x + 1.5, y + 33.0, "Against chance", fs=7.4, color=INK, bold=True, ha="left")
    D.text(x + 1.5, y + 29.5, "Surrogates take the double frequency\nfrom another frame, 200 times per\nelectrode: that keeps the power and\nbreaks the phase.  The largest value of\neach person exceeds "
           f"all of them by a\nfactor of {min(ratio):.1f} to {max(ratio):.0f}.", fs=6.4, ha="left", va="top")
    D.save(FIGS / "fig58_mu_coupling")


# ---------------------------------------------------------------------------------------------------------------
# fig59: sleep
# ---------------------------------------------------------------------------------------------------------------
def fig59_sleep():
    spec = read("rec_sleep_spectrogram")
    keys = [k for k in spec[0] if k != "epoch"]
    Z = np.array([[float(r[k]) for k in keys] for r in spec])
    rows = [r for r in read("rec_sleep_bands") if r["derivation"] == "C4-A1"]
    every = read("rec_sleep_bands")
    h = col(rows, "hour")
    W, H = 200, 184
    D = Diagram(W, H, "One night of sleep through the 12-bit estimator: five cycles of slow waves in 751 records",
                subtitle="CAP Sleep Database, n16 (a healthy sleeper), derivation C4-A1 at 100 Hz, 8.5 hours; one record of 4096 samples (41 s) per column.")
    card(D, 1.5, 104.0, 197.0, 70.0, "(a)", "Spectrogram from the integers of the hardware model", "power per 0.1 Hz bin, dB re 1 \u00b5V\u00b2; deep sleep has strong slow waves below 4 Hz and "
         "spindles near 13 Hz; between the cycles, as in REM sleep, both are gone", plot=False)
    ax = D.inset(11.0, 111.0, 176.0, 50.0, grid=False, fs=6.8)
    im = ax.imshow(Z[:, :52].T, origin="lower", aspect="auto", extent=(0, h[-1] + h[0], 0, 52 * 4 * 100 / 1024), cmap=cmap_night(), vmin=3, vmax=38, interpolation="nearest")
    labels(ax, "hours", "frequency (Hz)", fs=6.6)
    cbar(D, im, 189.5, 111.0, 50.0, "dB")
    card(D, 1.5, 38.0, 197.0, 64.0, "(b)", "Slow waves and spindles", "black: double precision; coloured: 12-bit hardware model", plot=False)
    ax = D.inset(11.0, 45.0, 184.0, 45.0, fs=6.8)
    for b, c, lab in (("delta", BLUE, "delta, 0.5 to 4 Hz"), ("sigma", ORANGE, "sigma, 11 to 16 Hz")):
        ax.plot(h, col(rows, f"{b}_db_double"), color=INK, lw=1.8, alpha=0.75)
        ax.plot(h, col(rows, f"{b}_db_wl12"), color=c, lw=0.9, label=lab)
    ax.set_xlim(0, h[-1] + h[0])
    ax.set_ylim(27, 55)
    labels(ax, "hours", "band power (dB)", fs=6.6)
    legend(ax, loc="upper right", fs=6.6, ncols=2)
    card(D, 1.5, 2.0, 197.0, 34.0, "(c)", "What twelve bits change", f"hardware model minus double precision, {len(every)} records of five derivations: 5th to 95th percentile and median", plot=False)
    ax = D.inset(31.0, 8.5, 164.0, 16.0, fs=6.8)
    for i, b in enumerate(S.SLEEP_BANDS):
        d = col(every, f"{b}_db_wl12") - col(every, f"{b}_db_double")
        q = np.percentile(d, (5, 25, 50, 75, 95))
        ax.plot(q[[0, 4]], [4 - i] * 2, color=VIOLET, lw=1.2)
        ax.plot(q[[1, 3]], [4 - i] * 2, color=VIOLET, lw=4.5, solid_capstyle="butt", alpha=0.6)
        ax.plot(q[2], 4 - i, "o", ms=4.2, color=INK, zorder=5)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(range(5))
    ax.set_yticklabels([f"{b}, {S.SLEEP_BANDS[b][0]:g} to {S.SLEEP_BANDS[b][1]:g} Hz" for b in list(S.SLEEP_BANDS)[::-1]])
    ax.set_ylim(-0.6, 4.6)
    ax.set_xlim(-1, 4)
    labels(ax, "difference (dB)", None, fs=6.6)
    D.save(FIGS / "fig59_sleep")


# ---------------------------------------------------------------------------------------------------------------
# fig60: a tiring muscle
# ---------------------------------------------------------------------------------------------------------------
def fig60_fatigue():
    rec = R.read_excerpt("emg_fatigue")
    rows = read("rec_fatigue")
    fit = {r["arithmetic"]: r for r in read("rec_fatigue_fit")}
    x = rec.codes[:, 0] * rec.lsb[0]
    t = np.arange(len(x)) / 1000.0
    W, H = 190, 172
    D = Diagram(W, H, f"A muscle that tires: over {len(rows)} contractions the spectrum of the biceps moves to lower frequencies",
                subtitle="Surface EMG at 1 kHz from a 12-bit converter (biosignalsnotebooks); its words enter the 12-bit estimator as they are, shifted by "
                         "at most one bit.  2560 samples from the middle of each contraction.")
    card(D, 1.5, 112.0, 187.0, 50.0, "(a)", "The recording", "band under the signal: the contractions found from its moving RMS", plot=False)
    ax = D.inset(11.0, 119.0, 174.0, 32.0, fs=6.6)
    ax.plot(t, x, color=AQUA, lw=0.25)
    for r in rows:
        ax.axvspan(int(r["first_sample"]) / 1000, int(r["last_sample"]) / 1000, ymin=0, ymax=0.045, color=INK2, lw=0)
    ax.set_xlim(0, t[-1])
    ax.set_ylim(-1.75, 1.6)
    labels(ax, "time (s)", "EMG (mV)", fs=6.4)
    card(D, 1.5, 2.0, 92.0, 108.0, "(b)", "Spectrum of the first three and the last three contractions", "black: double precision; coloured: 12-bit hardware model", plot=False)
    ax = D.inset(11.5, 9.5, 79.0, 84.0, fs=6.6)
    n = 5 * 512
    codes = rec.codes[:, 0]
    recs = np.array([codes[(a + b - n) // 2:][:n] for a, b in ((int(r["first_sample"]), int(r["last_sample"])) for r in rows)])
    y, k = R.to_full_scale(recs)
    assert set(k) <= {-12, -11, -10}  # at most one bit away from the words of the converter over its full scale
    P = {"double": E.psd_exact_many(y) / 4.0 ** k[:, None]}
    q, f = E.psd_fixed_many(y, WL12)
    P["wl12"] = q * f / 4.0 ** k[:, None]
    fr = S.freqs(1000.0)[:410]
    for sel, c, lab in ((slice(0, 3), BLUE, "first three"), (slice(-3, None), RED, "last three")):
        p = {a: P[a][sel].mean(axis=0) for a in P}
        w = np.ones(9) / 9
        tot = S.band_power(p["double"], 1000.0, *S.EMG_BAND_HZ)
        ax.plot(fr, 100 * np.convolve(p["double"], w, "same")[:410] / tot, color=INK, lw=2.0, alpha=0.8)
        ax.plot(fr, 100 * np.convolve(p["wl12"], w, "same")[:410] / tot, color=c, lw=1.1, label=lab)
        m = S.median_frequency(P["wl12"][sel], 1000.0).mean()
        ax.axvline(m, color=c, lw=1.0, ls="--")
        ax.annotate(f"median {m:.0f} Hz", (m, 2.12), (m + (8 if c == BLUE else -8), 2.12), fontsize=6.6, color=INK, va="center",
                    ha="left" if c == BLUE else "right", arrowprops=dict(arrowstyle="-", color=c, lw=1.0))
    ax.set_xlim(0, 250)
    ax.set_ylim(0, 2.25)
    labels(ax, "frequency (Hz)", "share of the power per bin (%), nine-bin mean", fs=6.4)
    legend(ax, loc="upper right", fs=6.4)
    card(D, 95.5, 2.0, 93.0, 108.0, "(c)", "Median frequency, contraction by contraction", "lines: least squares; the 10-bit model sits too high because rounding noise "
         "fills its upper bins", plot=False)
    ax = D.inset(105.5, 9.5, 80.0, 84.0, fs=6.6)
    tm = col(rows, "time_s")
    for a, c, mk, lab in (("wl10", YELLOW, "v", "10 bits"), ("double", INK, "o", "double"), ("wl12", AQUA, "o", "12 bits")):
        v = col(rows, f"median_hz_{a}")
        s = float(fit[a]["hz_per_minute"])
        ax.plot(tm, v, mk, ms=5.4 if a == "double" else 3.8, mfc="#ffffff" if a == "double" else c, mec=c, mew=1.1, zorder=3 + (a == "wl12"),
                label=f"{lab}: {s:+.1f} Hz per minute".replace("-", "\u2212"))
        ax.plot([0, 122], [float(fit[a]["median_hz_at_start"]) + s / 60 * q for q in (0, 122)], color=c, lw=1.2, ls="-" if a != "wl10" else ":")
    ax.set_xlim(0, 122)
    ax.set_ylim(50, 101)
    labels(ax, "time (s)", "median frequency, 20 to 450 Hz (Hz)", fs=6.4)
    legend(ax, loc="upper right", fs=6.4)
    D.save(FIGS / "fig60_muscle_fatigue")


# ---------------------------------------------------------------------------------------------------------------
# fig61: gestures
# ---------------------------------------------------------------------------------------------------------------
def fig61_gestures():
    acc = read("rec_gestures")
    A = defaultdict(dict)
    for r in acc:
        A[r["arithmetic"]][int(r["participant"])] = float(r["accuracy"])
    people = sorted(A["double"])
    tested = sum(int(r["windows_test"]) for r in acc if r["arithmetic"] == "double")
    power = [r for r in read("rec_gestures_power") if r["participant"] == "1"]
    conf = [r for r in read("rec_gestures_confusion") if r["arithmetic"] == "wl12"]
    C = np.array([[int(r[f"as_{g.replace(' ', '_')}"]) for g in R.GESTURES] for r in conf])
    W, H = 200, 206
    D = Diagram(W, H, "Eleven gestures of the hand from ten channels of EMG: what the 12-bit spectra leave of the information",
                subtitle=f"3DC data set, {len(people)} people; one 1024-sample segment (1 s) per decision, five band powers per channel, linear discriminant analysis; four "
                         "repetitions to learn, the next four to test.")
    card(D, 1.5, 118.0, 197.0, 78.0, "(a)", "Muscles around the forearm", "power of the ten electrodes of the armband against the arm at rest, participant 1, 12-bit hardware model; "
         "rings every 10 dB", plot=False)
    V = np.array([[float(r[f"db_channel_{c}"]) for c in range(1, 11)] for r in power])
    V = V - V[0]
    ang = np.linspace(0, 2 * np.pi, 10, endpoint=False) + np.pi / 2
    for i, g in enumerate(R.GESTURES[1:]):
        ax = D.inset(4.5 + (i % 5) * 38.6, 153.0 - (i // 5) * 33.0, 36.5, 30.0, grid=False)
        for r_ in (10, 20, 30):
            ax.add_patch(Circle((0, 0), 6 + r_, fc="none", ec=GRID, lw=0.8))
        ax.add_patch(Circle((0, 0), 6, fc="#e7e6e1", ec=MUTED, lw=0.8))
        for c in range(10):
            v = max(V[i + 1, c], 0.6)
            w = 0.27
            ring = [(6 * np.cos(ang[c] - w), 6 * np.sin(ang[c] - w))] + [((6 + v) * np.cos(q), (6 + v) * np.sin(q)) for q in np.linspace(ang[c] - w, ang[c] + w, 9)] \
                + [(6 * np.cos(ang[c] + w), 6 * np.sin(ang[c] + w))]
            ax.add_patch(Polygon(ring, fc=AQUA, ec="#ffffff", lw=0.5, alpha=0.9))
            if i == 0:
                ax.text(41 * np.cos(ang[c]), 41 * np.sin(ang[c]), str(c + 1), fontsize=5.4, color=INK2, ha="center", va="center")
        ax.set_xlim(-52, 52)
        ax.set_ylim(-44, 44)
        ax.set_aspect("equal")
        ax.axis("off")
        D.text(22.7 + (i % 5) * 38.6, 184.4 - (i // 5) * 33.0, g, fs=7.0, color=INK, bold=True)
    card(D, 1.5, 2.0, 104.0, 114.0, "(b)", "What is taken for what", f"12-bit model, {C.sum()} decisions, % of each row", plot=False)
    ax = D.inset(25.0, 21.0, 77.0, 79.0, grid=False, fs=6.6)
    confusion(ax, C, R.GESTURES, fs=6.6)
    ax.set_xticklabels(R.GESTURES, rotation=40, ha="right")
    labels(ax, "recognised as", None, fs=6.4)
    card(D, 107.5, 57.0, 91.0, 59.0, "(c)", "Person by person", "decisions recognised, all eleven gestures", plot=False)
    ax = D.inset(117.0, 63.5, 78.5, 39.0, fs=6.4)
    a, b = (100 * np.array([A[k][p] for p in people]) for k in ("double", "wl12"))
    o = np.argsort(-a)
    ax.vlines(range(len(o)), np.minimum(a, b)[o], np.maximum(a, b)[o], color=AQUA, lw=2.2, alpha=0.5)
    ax.plot(range(len(o)), a[o], "o", ms=5.0, mfc="#ffffff", mec=INK, mew=1.1, label="double")
    ax.plot(range(len(o)), b[o], "o", ms=4.0, color=AQUA, label="12 bits")
    ax.set_xticks(range(len(o)))
    ax.set_xticklabels([str(people[i]) for i in o], fontsize=5.4)
    ax.set_ylim(80, 101)
    labels(ax, "participant", "recognised (%)", fs=6.2)
    legend(ax, loc="lower left", fs=6.0)
    card(D, 107.5, 2.0, 91.0, 53.0, "(d)", "Word length", "mean and standard error over the participants; dashed: chance", plot=False)
    ax = D.inset(117.0, 8.5, 78.5, 34.0, fs=6.4)
    wl = (8, 10, 12, 14, 16)
    Z = 100 * np.array([[A[f"wl{w}"][p] for p in people] for w in wl])
    ax.axhline(a.mean(), color=INK, lw=1.4, label=f"double: {a.mean():.1f} %")
    ax.errorbar(wl, Z.mean(axis=1), Z.std(axis=1, ddof=1) / np.sqrt(len(people)), color=AQUA, marker="o", ms=5, lw=1.4, capsize=2.5, label="hardware model")
    ax.axhline(100 / 11, color=RED, lw=1.0, ls="--")
    for w, z in zip(wl, Z.mean(axis=1)):
        ax.text(w, z - 9.5, f"{z:.1f}", fontsize=6.2, ha="center", color=INK)
    ax.set_xticks(wl)
    ax.set_ylim(0, 105)
    labels(ax, "word length (bits)", "recognised (%)", fs=6.2)
    legend(ax, loc="center right", fs=6.0)
    assert C.sum() == tested
    D.save(FIGS / "fig61_gestures")


# ---------------------------------------------------------------------------------------------------------------
# fig62: the heartbeat
# ---------------------------------------------------------------------------------------------------------------
def ecg_bispectra(chunks=40, start=0):
    rec = R.read_wfdb(R.DATA / "100")
    x, _ = R.to_full_scale(S.decimate4(rec.codes[:, 0])[start:start + 512 * chunks])
    ref = B.bispectrum_direct(x, L=512, hop=256, nfft=512, max_bin=128)
    out = {}
    for gain in (0, B.spectral_gain(x, B.BispecConfig(wl=12))):
        re, im, s, sh = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=128, gain=gain))
        out[gain] = B.bispectrum_hw_to_float(re, im, 12, s, sh, gain)
    return ref, out


def comb_map(ax, Z, peak):
    e = 127.5 * 90 / 512
    im = ax.imshow(np.clip(20 * np.log10(np.abs(Z) / peak + 1e-9), -50, 0).T, origin="lower", extent=(-0.09, e, -0.09, e), cmap=cmap_blue(), vmin=-50, vmax=0,
                   interpolation="nearest")
    labels(ax, "f1 (Hz)", "f2 (Hz)", fs=6.4)
    return im


def fig62_heart():
    rec = R.read_wfdb(R.DATA / "100")
    beats = R.read_wfdb_beats(R.DATA / "100.atr")
    rows, summ = read("rec_heart_rate"), {r["arithmetic"]: r for r in read("rec_heart_rate_summary")}
    W, H = 200, 192
    D = Diagram(W, H, "The heartbeat: a comb of lines in the spectrum, a grid of peaks in the bispectrum",
                subtitle="MIT-BIH Arrhythmia Database, record 100, lead MLII, 30 minutes; 11-bit converter words at 360 Hz, every four added (90 Hz).")
    card(D, 1.5, 142.0, 197.0, 40.0, "(a)", "Ten seconds of the ECG", "diamonds: the heartbeats that cardiologists annotated", plot=False)
    ax = D.inset(11.0, 148.5, 184.0, 22.5, fs=6.6)
    n = 3600
    ax.plot(np.arange(n) / 360.0, rec.codes[:n, 0] * rec.lsb[0], color=MAGENTA, lw=0.9)
    b = beats[beats < n]
    ax.plot(b / 360.0, np.full(len(b), 1.18), "D", ms=3.6, color=INK)
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.75, 1.32)
    labels(ax, "time (s)", "mV", fs=6.4)
    card(D, 1.5, 83.0, 97.5, 57.0, "(b)", "Its spectrum, 12-bit hardware model", "one record of 2048 samples (22.8 s); ticks on top: multiples of the heart rate", plot=False)
    ax = D.inset(11.0, 89.5, 85.0, 38.0, fs=6.6)
    x = R.records(S.decimate4(rec.codes[:, 0]), 4)[0]
    f, ref, hw = both_spectra(x, 90.0)
    keep = (f > 0.4) & (f < 20)
    top = db(ref[keep]).max()
    ax.plot(f[keep], db(ref[keep]) - top, color=INK, lw=1.8, alpha=0.8, label="double")
    ax.plot(f[keep], db(hw[keep]) - top, color=MAGENTA, lw=1.0, label="12 bits")
    hr = float(rows[0]["bpm_wl12"])
    for h_ in range(1, 17):
        if h_ * hr / 60 < 20:
            ax.plot([h_ * hr / 60] * 2, [4.5, 7.5], color=INK2, lw=0.9)
    ax.set_xlim(0, 20)
    ax.set_ylim(-30, 8)
    labels(ax, "frequency (Hz)", "dB re the largest line", fs=6.4)
    legend(ax, loc="lower left", fs=6.2, ncols=2)
    card(D, 101.0, 83.0, 97.5, 57.0, "(c)", "Heart rate for 30 minutes", f"mean error {float(summ['wl12']['mean_error_bpm']):.1f} beats per minute, largest "
         f"{float(summ['wl12']['largest_error_bpm']):.1f}; with 10 bits only {summ['wl10']['within_5_bpm']} of {summ['wl10']['records']} records work", plot=False)
    ax = D.inset(110.5, 89.5, 85.0, 38.0, fs=6.6)
    t = col(rows, "time_s") / 60
    v10 = col(rows, "bpm_wl10")
    ax.plot(t, col(rows, "bpm_annotated"), color=INK, lw=1.8, alpha=0.8, label="annotated beats")
    ax.plot(t, col(rows, "bpm_wl12"), "o", ms=3.6, color=MAGENTA, label="spectrum, 12 bits")
    ok = (v10 > 60) & (v10 < 95)
    ax.plot(t[ok], v10[ok], "v", ms=3.2, mfc="none", mec=YELLOW, mew=1.0, label="10 bits (others off the plot)")
    ax.set_xlim(0, 30)
    ax.set_ylim(62, 95)
    labels(ax, "minutes", "beats per minute", fs=6.4)
    legend(ax, loc="upper right", fs=6.0, ncols=3)
    ref, hw = ecg_bispectra()
    pk = np.abs(ref).max()
    names = [("double precision", ref)] + [(f"12-bit engine, gain {g}", v) for g, v in hw.items()]
    card(D, 1.5, 2.0, 197.0, 79.0, "(d)", "Bispectrum of 3.8 minutes: every pair of harmonics is locked", "|B(f1, f2)|, dB re the peak; without the gain the 12-bit engine rounds "
         "all products of this signal to zero", plot=False)
    for i, (name, Z) in enumerate(names):
        ax = D.inset(11.0 + i * 60.0, 9.0, 54.0, 54.0, grid=False, fs=6.6)
        im = comb_map(ax, Z, pk)
        q = "" if i == 0 else f": SQNR {max(snr_complex_db(ref, Z), 0):.0f} dB"
        ax.set_title(name + q, fontsize=7.0, color=INK, loc="left", pad=3)
        if i:
            ax.set_ylabel("")
    cbar(D, im, 188.5, 9.0, 54.0, "dB", ticks=(-50, -25, 0))
    D.save(FIGS / "fig62_heartbeat")


# ---------------------------------------------------------------------------------------------------------------
# fig63: the Verilog on recordings
# ---------------------------------------------------------------------------------------------------------------
def engine_maps():
    x, _ = R.to_full_scale(R.read_excerpt("eeg3").codes[:, 0])
    ref = B.bispectrum_direct(x, L=512, hop=256, nfft=512, max_bin=32)
    g = B.spectral_gain(x, B.BispecConfig(wl=12, max_bin=32))
    out = [("double precision", ref)]
    for gain in (0, g):
        re, im, s, sh = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=32, gain=gain))
        out.append((f"Verilog, GAIN = {gain}", B.bispectrum_hw_to_float(re, im, 12, s, sh, gain)))
    return out


def fig63_rtl():
    rtl = read("rec_rtl")
    eng = read("rec_bispectrum_sqnr")
    W, H = 200, 226
    D = Diagram(W, H, "The Verilog on recorded signals: bit for bit as the model, and one parameter that real signals need",
                subtitle=f"{len(rtl)} simulations of the two top levels with the excerpts of data/recordings; {sum(int(r['words_checked']) for r in rtl)} output words compared, none differs.")
    # (a) flow
    card(D, 1.5, 158.0, 197.0, 58.0, "(a)", "From the recording to the answer", "blue: the memory-based FFT that both paths share; green: arithmetic; grey: outside the chip", plot=False)
    y = 176.0
    src = D.box(4.5, y - 7, 27, 28, "Recording\nEEG, EOG, EMG, ECG\n11, 12 or 16 bits\n90 to 1000 Hz", kind="io", fs=6.8)
    pre = D.box(38.5, y - 7, 25, 28, "Input\nless the mean\nshift to the top bit\nround to WL", kind="compute", fs=6.8)
    fft = D.box(70.5, y - 7, 25, 28, "fft512_mem\n512-point radix-8\nmemory based\n201 to 209 cycles", kind="memory", fs=6.8)
    psd = D.box(104.0, y + 9.5, 34, 15, "psd_engine\nmerge, window, |X|\u00b2, average", kind="compute", fs=6.8)
    bsp = D.box(104.0, y - 14, 34, 18, "bispectrum_engine\nwindow, 2^GAIN,\nF1 F2 F3*, average", kind="compute", fs=6.8)
    a1 = D.box(147.0, y + 9.5, 48.5, 15, "1024 power words\nalpha, mu, sleep bands, median frequency,\nheart rate, gestures", kind="io", fs=6.2)
    a2 = D.box(147.0, y - 14, 48.5, 18, "32 \u00d7 32 bispectrum words\ncoupling of the mu rhythm,\nharmonics of the heartbeat", kind="io", fs=6.2)
    D.arrow([src.r, pre.l])
    D.arrow([pre.r, fft.l])
    D.arrow([fft.at(1, 0.78), (100.0, fft.at(1, 0.78)[1]), (100.0, psd.l[1]), psd.l])
    D.arrow([fft.at(1, 0.22), (100.0, fft.at(1, 0.22)[1]), (100.0, bsp.l[1]), bsp.l])
    D.arrow([psd.r, a1.l])
    D.arrow([bsp.r, a2.l])
    # (b) maps of eeg3
    card(D, 1.5, 88.0, 197.0, 68.0, "(b)", "Bispectrum of 78 s of EEG from the motor cortex (eeg3), 75 frames, 12-bit words", "|B(f1, f2)|, dB re the peak; "
         "the ring marks the coupling of the mu rhythm at 11.7 Hz", plot=False)
    maps = engine_maps()
    ref = maps[0][1]
    pk = np.abs(ref).max()
    e = 31.5 * 250 / 512
    for i, (name, Z) in enumerate(maps):
        ax = D.inset(12.0 + i * 60.5, 95.0, 46.0, 46.0, grid=False, fs=6.6)
        im = ax.imshow(np.clip(20 * np.log10(np.abs(Z) / pk + 1e-9), -40, 0).T, origin="lower", extent=(-0.24, e, -0.24, e), cmap=cmap_blue(), vmin=-40, vmax=0,
                       interpolation="nearest")
        ax.plot(11.72, 11.72, "o", ms=11, mfc="none", mec=ORANGE, mew=1.4)
        ax.set_title(name + ("" if i == 0 else f": SQNR {snr_complex_db(ref, Z):.0f} dB"), fontsize=7.0, color=INK, loc="left", pad=3)
        labels(ax, "f1 (Hz)", "f2 (Hz)" if i == 0 else None, fs=6.4)
    cbar(D, im, 187.0, 95.0, 46.0, "dB", ticks=(-40, -20, 0))
    # (c) gain
    card(D, 1.5, 2.0, 112.0, 84.0, "(c)", "Accuracy of the bispectrum with and without the gain", "32 \u00d7 32 bins, 8 chunks of each signal; open: GAIN = 0, filled: the largest that does not saturate "
         "(written above)", plot=False)
    ax = D.inset(11.5, 9.5, 99.0, 60.0, fs=6.6)
    for j, wl in enumerate(("10", "12", "16")):
        for i, (name, kind) in enumerate(SIGNALS):
            q = {r["choice"]: r for r in eng if r["signal"] == name and r["wl"] == wl}
            x = i + (j - 1) * 0.26
            hi = q["largest"]
            lo = q.get("none", hi)
            c = KIND_COL[kind]
            ax.plot([x, x], [max(float(lo["sqnr_db"]), 0), float(hi["sqnr_db"])], color=c, lw=1.5, alpha=0.45)
            ax.plot(x, max(float(lo["sqnr_db"]), 0), "o", ms=3.6, mfc="#ffffff", mec=c, mew=1.0)
            ax.plot(x, float(hi["sqnr_db"]), "o", ms=4.2, color=c)
            if wl == "12":
                ax.text(x, float(hi["sqnr_db"]) + 1.6, hi["gain"], fontsize=6.0, color=INK, ha="center")
            ax.text(x, -4.6, wl, fontsize=4.8, color=INK2, ha="center")
    ax.set_xticks(range(10))
    ax.set_xticklabels([f"{k}-{sum(1 for _, q in SIGNALS[: i + 1] if q == k)}" for i, (_, k) in enumerate(SIGNALS)])
    ax.set_xlim(-0.6, 9.6)
    ax.set_ylim(-6, 60)
    labels(ax, "10, 12 and 16 bits for every signal", "SQNR of the bispectrum (dB)", fs=6.4)
    # (d) clock needed
    card(D, 115.5, 2.0, 83.0, 84.0, "(d)", "Clock that keeps up with the recording", "all channels through one PSD top level, from the simulated cycles per segment (derived)", plot=False)
    ax = D.inset(149.0, 9.5, 46.0, 60.0, fs=6.6)
    cyc = {r["signal"]: int(r["cycles_per_segment"]) for r in rtl if r["top"] == "bt_psd_top" and r["wl"] == "12"}
    need = [("EEG, 22 channels, 250 Hz", 22, 250, max(cyc[s] for s in ("eeg1", "eeg2", "eeg3")), BLUE), ("EMG, 10 channels, 1 kHz", 10, 1000, max(cyc[s] for s in ("emg1", "emg2", "emg3")), AQUA),
            ("ECG, 2 leads, 360 Hz", 2, 360, cyc["ecg1"], MAGENTA), ("Sleep, 5 channels, 100 Hz", 5, 100, max(cyc[s] for s in ("eeg1", "eeg2", "eeg3")), VIOLET)]
    for i, (name, ch, fs, c, colour) in enumerate(need):
        mhz = ch * (c + 209) * fs / 512 / 1e6
        ax.barh(3 - i, mhz, height=0.55, color=colour)
        ax.text(mhz + 0.015, 3 - i, f"{mhz * 1000:.0f} kHz", fontsize=6.6, color=INK, va="center")
    ax.set_yticks(range(4))
    ax.set_yticklabels([n for n, *_ in need][::-1])
    ax.set_xlim(0, 1.0)
    ax.set_ylim(-0.6, 3.6)
    labels(ax, "clock (MHz)", None, fs=6.4)
    D.save(FIGS / "fig63_rtl_recordings")


SHEETS = {"fig54": fig54_recordings, "fig55": fig55_accuracy, "fig56": fig56_eyes, "fig57": fig57_imagery, "fig58": fig58_coupling,
          "fig59": fig59_sleep, "fig60": fig60_fatigue, "fig61": fig61_gestures, "fig62": fig62_heart, "fig63": fig63_rtl}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="comma-separated: " + ",".join(SHEETS))
    a = ap.parse_args(argv)
    for name in a.only.split(",") if a.only else SHEETS:
        SHEETS[name]()
        print(f"wrote {name}")


if __name__ == "__main__":
    main()
