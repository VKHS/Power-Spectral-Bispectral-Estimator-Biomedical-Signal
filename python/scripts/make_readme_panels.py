"""Single-plot images of the signal figures for the README, large enough to read.

GitHub shows a README at most about 880 pixels wide.  A figure sheet puts several plots side by side and labels them in
4 to 6 pt type, so there each plot comes out a few hundred pixels wide with type of 5 to 8 pixels.  This script makes one
image per signal plot, sized for the README column:

* Sheets fig01, fig13, fig22, fig29, fig31, the hardware sheets fig32 to fig37, the higher-order-spectra sheets fig38
  to fig45 and the recordings fig54 to fig63: the scripts that draw them run again with ``btpsd.viz.SAVE_HOOK`` set.  The hook receives each finished sheet instead of writing it, shows one plot at a
  time on a canvas of README size, scales its type to 10.5 pt tick labels (the other text in proportion) and its lines
  to match, and writes it at 200 dpi.  Data, curves, limits, colours and labels are those of the sheet; the maps of fig13
  and fig39 to fig42 and the activity plots of fig36 get their colour bar, and a 3-D plot its third axis at the same type
  size.  A plot whose labels are placed for the size of its axes
  (the treemaps, timelines and critical-path ladder of the hardware sheets) carries its drawing function as
  ``ax._redraw``: the hook places the axes at README size first and lets that function draw it again there.  Plots that
  belong together (a record above its spectrum, the maps of nine heads) are laid out on one image, see ``GROUPS``.
* Paper Figs. 18-20 and 24-32 (the recorded EEG-1, EOG-1 and EMG-1 signals, their PSDs and bispectra): each image is
  cut into its plots, the bispectra at the white gaps between them.  In Figs. 18-20 the PSD's axis label touches the
  signal plot and the signal plot's last tick label runs under it, so the cut follows the signal plot's right frame
  and the stray piece of the other plot on each side is painted white; nothing else is changed.

Writes docs/figures/panels/*.png, docs/paper_figures/panels/*.jpg and docs/figures/panels/manifest.json (file, source,
caption, display width in pixels), from which README.md shows them.  Run with ``python python/scripts/make_readme_panels.py``.
"""
from __future__ import annotations

import io
import json
import runpy
import sys
from pathlib import Path

import numpy as np
from matplotlib.ticker import ScalarFormatter
from PIL import Image

from _common import FIGS, ROOT

from btpsd import viz

PANELS = FIGS / "panels"
PAPER = ROOT / "docs" / "paper_figures"
PAPER_PANELS = PAPER / "panels"
DPI = 200
TICK_PT = 10.5
WIDE = (7.6, 3.4)  # plot box of a curve, inches (100 px per inch on the page)
TALL = (6.4, 4.2)  # plot box of a narrow curve of the sheet
MAP = (5.0, 5.0)  # plot box of a 2-D map

# sheet -> (script that draws it, [(axes index on the sheet, file stem, box, caption)])
SHEETS = {
    "fig01": ("make_diagrams_a", [
        (2, "fig01_b_psd", (7.0, 4.0), "`fig01` (b): PSD of a synthetic record, the floating-point Welch average and the model at WL = 12"),
        (3, "fig01_c_bispectrum", MAP, "`fig01` (c): |B(f1, f2)| in dB of the same kind of record, model at WL = 14"),
    ]),
    "fig22": ("make_signal_figures", [
        (1, "fig22_a_record", WIDE, "`fig22` (a) EEG-like: the record"),
        (2, "fig22_a_psd", WIDE, "`fig22` (a) EEG-like: PSD of the model at WL = 10 against the floating-point Welch average"),
        (3, "fig22_b_record", WIDE, "`fig22` (b) AR(2) narrow-band: the record"),
        (4, "fig22_b_psd", WIDE, "`fig22` (b) AR(2) narrow-band: PSD"),
        (5, "fig22_c_record", WIDE, "`fig22` (c) white noise: the record"),
        (6, "fig22_c_psd", WIDE, "`fig22` (c) white noise: PSD"),
    ]),
    "fig13": ("make_plots", [
        (1 + 4 * r + c, f"fig13_{sig}_{view}", MAP, f"`fig13` {name}: {head}")
        for r, (sig, name) in enumerate([("eeg", "EEG-like with a phase-locked harmonic"), ("qpc", "quadratic phase coupling"),
                                         ("pink", "pink noise, no coupling")])
        for c, (view, head) in enumerate([("overview", "overview, Hann window"), ("rect", "zoom, rectangular window"),
                                          ("hann", "zoom, Hann window"), ("hamming", "zoom, Hamming window")])
    ]),
    "fig29": ("make_spectral_figures", [
        (1, "fig29_a_tone_zoom", WIDE, "`fig29` (a) a tone between two bins: bins 276 to 326"),
        (2, "fig29_a_tone_band", WIDE, "`fig29` (a) a tone between two bins: the whole one-sided band"),
        (3, "fig29_b_leakage", (7.0, 4.4), "`fig29` (b) leakage floor against tone position (solid: hardware, dashed: exact)"),
        (4, "fig29_c_equal", TALL, "`fig29` (c) resolving two tones of equal amplitude: valley depth between the peaks"),
        (5, "fig29_c_20db", TALL, "`fig29` (c) resolving two tones, the second 20 dB lower: valley depth between the peaks"),
        (6, "fig29_d_averaging", (7.0, 4.4), "`fig29` (d) averaging: spread of the PSD estimate of white noise, Hann window"),
    ]),
    "fig31": ("make_mc_figures", [
        (2, "fig31_d_record", WIDE, "`fig31` (d) the self-test record of the in-fabric generator (first 160 samples)"),
        (3, "fig31_e_spectrum", WIDE, "`fig31` (e) its spectrum: exact Welch average, floating-point six-tap merge and the model's words"),
    ]),
    "fig32": ("make_hw_figures", [
        (1, "fig32_a_psd_logic_map", (7.3, 4.7), "`fig32` (a): where the LUTs of the PSD top level go, block by block (Yosys, 7-series cells, WL = 12; "
                                                    "tile area = LUTs, hatched: LUT-RAM and shift registers)"),
        (4, "fig32_d_dsp_or_luts", (5.0, 4.2), "`fig32` (d): LUTs per block with the multipliers on DSP48E1 slices and with -nodsp"),
    ]),
    "fig33": ("make_hw_figures", [
        (1, "fig33_a_psd_luts_wl", (6.0, 4.2), "`fig33` (a): LUTs of the PSD top level against word length, by block (×: multiplier squarer)"),
        (4, "fig33_d_fft_crossbar", (7.3, 4.6), "`fig33` (d): the FFT core alone at WL = 8 to 16; the crossbar block is a sawtooth, "
                                                  "the same crossbar written as multiplexers (triangles) is not"),
    ]),
    "fig34": ("make_hw_figures", [
        (1, "fig34_a_fmax", (4.9, 4.4), "`fig34` (a): maximum clock frequency of each routed block on an ECP5 (nextpnr; triangles: the multiplexer crossbar)"),
        (2, "fig34_b_critical_path", (7.3, 4.6), "`fig34` (b): the critical path of the FFT core at WL = 12, step by step"),
        (4, "fig34_d_ecp5_share", (5.2, 4.4), "`fig34` (d): share of the LFE5U-85F that the blocks use; the PSD top level needs 130 % of the 18 × 18 multipliers"),
        (5, "fig34_e_throughput", (5.2, 4.4), "`fig34` (e): input samples per second at the routed clock (derived: measured cycles × routed Fmax)"),
    ]),
    "fig35": ("make_hw_figures", [
        (1, "fig35_a_psd_timeline", (7.3, 2.5), "`fig35` (a): the states of one PSD run (WL = 12): the engine takes 97 % of the clock cycles"),
        (5, "fig35_e_engine_schedule", (5.2, 4.6), "`fig35` (e): clock cycles per bin and segment of the PSD engine, by stage"),
        (6, "fig35_f_cycles_per_sample", (5.2, 4.8), "`fig35` (f): clock cycles per input sample with the pipeline full (derived from the measured states)"),
    ]),
    "fig36": ("make_hw_figures", [
        (1, "fig36_a_psd_activity", (5.3, 3.6), "`fig36` (a): toggles per clock cycle of each block over one PSD run, under its state lanes"),
        (5, "fig36_c_activity_by_state", (5.0, 6.0), "`fig36` (c): toggles per clock cycle of each block in each state of the PSD run"),
    ]),
    "fig37": ("make_hw_figures", [
        (2, "fig37_b_paper_power", (6.0, 4.4), "`fig37` (b): power against throughput as printed in Table 9 of the paper (paper-reported, hollow marks)"),
    ]),
    "fig38": ("make_hos_figures", [
        (3, "fig38_d_iid_levels", (6.0, 4.4), "`fig38` (d): flat levels of i.i.d. noise: the bispectrum sees only the skewed exponential law, the "
                                                "trispectrum every non-Gaussian one (bars: measured, black ticks: skewness and excess kurtosis)"),
    ]),
    "fig39": ("make_hos_figures", [
        (1, "fig39_a_bispectrum_sectors", MAP, "`fig39` (a): bicoherence of qpc_coupled over the whole (f1, f2) plane: one coupling, twelve images, "
                                                "one in each sector; blue: the inner and outer triangles"),
        (3, "fig39_b_trispectrum_images", (6.2, 5.2), "`fig39` (b): tricoherence above 0.5 on the whole 64³ grid: exactly the 48 images of one "
                                                       "cubic coupling; the ring marks the one inside the inner domain"),
        (4, "fig39_c_inner_domain", (6.2, 5.2), "`fig39` (c): the inner principal domain of the trispectrum, a tetrahedron of volume 1/72; grey: "
                                                 "the Gaussian face f3 = -f2"),
        (5, "fig39_d_points_vs_n", (6.6, 4.6), "`fig39` (d): independent points per segment against the FFT size: N/2 + 1, about N²/12 and about N³/48"),
    ]),
    "fig40": ("make_hos_figures", [
        (2, "fig40_b_bicoherence_qpc", MAP, "`fig40` (b1): bicoherence of qpc_coupled: the quadratic coupling at (104, 32) and its mirror"),
        (6, "fig40_c_tricoherence_cpc", MAP, "`fig40` (c1): tricoherence of cpc_coupled on the slice k3 = 20: the cubic coupling at (56, 40) and its "
                                              "mirror; the bispectrum of the same record shows nothing"),
        (10, "fig40_d_slices", (6.8, 5.3), "`fig40` (d): four slices of the tricoherence cube of cpc_coupled; only the slice k3 = 20 lights up"),
        (11, "fig40_e_detection", (7.0, 4.6), "`fig40` (e): coherence at the coupling point against the number of segments: coupled stays at 1, "
                                               "uncoupled falls as 1/K"),
    ]),
    "fig41": ("make_hos_figures", [
        (7, "fig41_c_resolution", (6.6, 4.6), "`fig41` (c): error against the closed form for the same 40 960 samples: finer frequency resolution "
                                               "costs the trispectrum far more than the bispectrum"),
    ]),
    "fig42": ("make_hos_figures", [
        (1, "fig42_eeg_cubic_overview", MAP, "`fig42`: |T| of eeg_cubic on the slice k3 = 20, fixed-point model at WL = 14 (Hann window): the "
                                              "third harmonic's lock at (20, 20)"),
    ]),
    "fig43": ("make_hos_figures", [
        (3, "fig43_c_trispectrum_wl", (6.4, 4.6), "`fig43` (c): bit-accurate trispectrum against floating point: narrow partial products (dotted, "
                                                   "the bispectrum engine's rounding) against wide ones"),
    ]),
    "fig44": ("make_hos_figures", [
        (3, "fig44_d_channels", (6.4, 4.6), "`fig44` (d): EEG channels at 256 Hz that one engine serves, against the band (trispectrum engine: "
                                             "projected)"),
    ]),
    "fig45": ("make_hos_figures", [
        (15, "fig45_b_reference_vs_theory", (6.0, 5.0), "`fig45` (b): reference values of data/synthetic against the closed forms: 64-point "
                                                         "segments settle on the diagonal, 512-point ones scatter"),
    ]),
    "fig54": ("make_recording_figures", [
        ((5, 6), "fig54_eeg3", None, "`fig54` EEG-3 (BCI Competition IV, data set 2a, electrode C3): the record and its PSD, 12-bit hardware model against double precision"),
        ((9, 10), "fig54_eog2", None, "`fig54` EOG-2 (BCI Competition IV, data set 2a): eye movements and their PSD"),
        ((13, 14), "fig54_emg1", None, "`fig54` EMG-1 (biosignalsnotebooks): a contraction of the biceps and its PSD"),
        ((19, 20), "fig54_ecg1", None, "`fig54` ECG-1 (MIT-BIH Arrhythmia Database, record 100): the first 14 heartbeats and their PSD"),
    ]),
    "fig55": ("make_recording_figures", [
        (1, "fig55_a_accuracy", (6.6, 6.6), "`fig55` (a): SQNR of the power spectrum on 5907 recorded signals; coloured: 12-bit words, white: 10-bit words, hollow "
                                             "diamonds: the paper's Table 8 (its own excerpts, WL = 10)"),
    ]),
    "fig56": ("make_recording_figures", [
        (1, "fig56_a_spectrogram", (6.9, 3.4), "`fig56` (a): four minutes of EEG as the 12-bit hardware sees them: the alpha rhythm near 11 Hz comes when the eyes close"),
        (3, "fig56_b_alpha", (7.4, 4.0), "`fig56` (b): alpha power, record by record, 12-bit hardware model against double precision"),
    ]),
    "fig57": ("make_recording_figures", [
        ((2, 4, 6, 8), "fig57_a_maps", None, "`fig57` (a): 8 to 12 Hz power while nine people imagine a movement, against the other three movements, 12-bit hardware model: "
                                             "the side opposite to the hand goes down"),
        (10, "fig57_b_people", (6.3, 4.6), "`fig57` (b): imagined movements recognised, person by person (four classes, dashed: chance)"),
    ]),
    "fig58": ("make_recording_figures", [
        (3, "fig58_c_bicoherence", (5.4, 5.4), "`fig58` (c): squared bicoherence of one session at electrode C3, 12-bit engine: the mu rhythm near 11.5 Hz is locked to its double and its triple"),
        (tuple(range(6, 15)), "fig58_e_heads", None, "`fig58` (e): where the mu rhythm is locked to its double, all nine people; every map from 0 to its largest value"),
    ]),
    "fig59": ("make_recording_figures", [
        (1, "fig59_a_night", (6.9, 3.8), "`fig59` (a): one night of sleep, 8.5 hours, spectrogram from the integers of the 12-bit hardware model"),
        (3, "fig59_b_bands", (7.4, 4.0), "`fig59` (b): slow waves (delta) and spindles (sigma) through the night, 12-bit hardware model against double precision"),
    ]),
    "fig60": ("make_recording_figures", [
        (1, "fig60_a_recording", WIDE, "`fig60` (a): EMG of a biceps over 30 contractions until it tires"),
        (3, "fig60_c_median", (7.0, 4.8), "`fig60` (c): the median frequency of the EMG falls as the muscle tires"),
    ]),
    "fig61": ("make_recording_figures", [
        (11, "fig61_b_confusion", (6.4, 6.0), "`fig61` (b): eleven gestures of the hand recognised from the 12-bit spectra of ten EMG channels, 21 people, % of each row"),
        (13, "fig61_d_wordlength", (6.8, 4.2), "`fig61` (d): gestures recognised against the word length"),
    ]),
    "fig62": ("make_recording_figures", [
        (2, "fig62_b_spectrum", (7.4, 3.8), "`fig62` (b): 23 seconds of ECG: the heartbeat is a comb of lines; ticks on top: multiples of the heart rate"),
        (3, "fig62_c_heart_rate", (7.4, 3.8), "`fig62` (c): heart rate read from the 12-bit spectrum against the annotated heartbeats, 30 minutes"),
        (6, "fig62_d_bispectrum", (5.4, 5.4), "`fig62` (d): bispectrum of 3.8 minutes of ECG, 12-bit engine: every pair of harmonics is locked"),
    ]),
    "fig63": ("make_recording_figures", [
        ((2, 3), "fig63_b_gain", None, "`fig63` (b): the bispectrum of 78 s of EEG from the 12-bit Verilog, without and with the gain; the ring marks the coupling of the mu rhythm"),
        (5, "fig63_c_sqnr", (7.4, 4.6), "`fig63` (c): SQNR of the bispectrum of the ten signals at 10, 12 and 16 bits; open: without the gain, filled: with it"),
    ]),
}
#: plots that go together on one image: columns, box of one plot (inches), gaps between them, titles (None: the plots' own)
HEADS = tuple(f"A0{i}T" for i in range(1, 10))
GROUPS = {
    **{f"fig54_{s}": dict(cols=1, cell=(7.4, 2.7), gap=(0.0, 0.75), titles=None) for s in ("eeg3", "eog2", "emg1", "ecg1")},
    "fig57_a_maps": dict(cols=2, cell=(3.6, 3.5), gap=(0.15, 0.45), titles=("left hand", "right hand", "feet", "tongue")),
    "fig58_e_heads": dict(cols=3, cell=(2.65, 2.6), gap=(0.1, 0.45), titles=HEADS),
    "fig63_b_gain": dict(cols=2, cell=(3.15, 3.15), gap=(0.75, 0.0), titles=None),
}
#: axes index of the colour bar that the maps of the sheet share, and its label
COLOURBAR = {"fig13": (13, "dB relative to the peak"), "fig36": (2, "toggles per cycle")}
#: plots that carry a colour bar of their own (axes index on the sheet, label)
PANEL_CBAR = {"fig39_a_bispectrum_sectors": (2, "bicoherence"), "fig40_b_bicoherence_qpc": (3, "bicoherence"),
              "fig40_c_tricoherence_cpc": (7, "tricoherence"), "fig42_eeg_cubic_overview": (17, "dB relative to the peak"),
              "fig56_a_spectrogram": (2, "dB"), "fig57_a_maps": (9, "dB against the other three"), "fig58_c_bicoherence": (4, "squared bicoherence"),
              "fig59_a_night": (2, "dB"), "fig62_d_bispectrum": (7, "dB relative to the peak"), "fig63_b_gain": (4, "dB relative to the peak")}
REDRAW_K = TICK_PT / 6.2  # type scale of a redrawn plot: the sheets' tick labels are 6.2 pt


def _own_y_axis(ax) -> None:
    """fig29 (c), right plot: on the sheet it leaves its y tick labels and label to its left neighbour."""
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.set_ylabel("valley depth (dB)", fontsize=ax.xaxis.label.get_fontsize())


def _atlas_x_label(ax) -> None:
    """fig42, overview of the first row: on the sheet only the last row carries the x label."""
    ax.set_xlabel("k1 (bin)", fontsize=ax.yaxis.label.get_fontsize(), labelpad=1.0)


def _f2_label(ax) -> None:
    """fig62 and fig63, second and third bispectrum: on the sheet only the first one carries the y label."""
    ax.set_ylabel("f2 (Hz)", fontsize=ax.xaxis.label.get_fontsize(), labelpad=1.0)


FIXES = {"fig29_c_20db": _own_y_axis, "fig42_eeg_cubic_overview": _atlas_x_label, "fig62_d_bispectrum": _f2_label, "fig63_b_gain": _f2_label}  # changes a plot needs once it stands alone

# paper figure -> (number of plots, [(file stem, caption)])
SIGNALS = {"eeg1": "EEG-1", "eog1": "EOG-1", "emg1": "EMG-1"}
WINDOWS = {"rectangular": "rectangular window", "hann": "Hann window", "hamming": "Hamming window"}


def paper_specs() -> dict:
    specs = {}
    for n, sig in zip((18, 19, 20), SIGNALS):
        specs[n] = [(f"paperfig{n}_a_signal", f"Paper Fig. {n}: the recorded {SIGNALS[sig]} signal"),
                    (f"paperfig{n}_b_psd", f"Paper Fig. {n}: PSD of {SIGNALS[sig]}: 64-bit floating-point periodogram, the proposed "
                                           "Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator")]
    n = 24
    for sig in SIGNALS:
        for win in WINDOWS:
            what = f"Paper Fig. {n}: {SIGNALS[sig]}, {WINDOWS[win]}"
            specs[n] = [(f"paperfig{n}_a_cumulant", f"{what}: third-order cumulant"),
                        (f"paperfig{n}_b_magnitude", f"{what}: bispectrum magnitude"),
                        (f"paperfig{n}_c_phase", f"{what}: bispectrum phase")]
            n += 1
    return specs


# ---------------------------------------------------------------------------------------------------------------
# sheets
# ---------------------------------------------------------------------------------------------------------------
def _tick_pt(ax) -> float:
    for axis in (ax.xaxis, ax.yaxis):
        ticks = axis.get_major_ticks()
        if ticks:
            return ticks[0].label1.get_fontsize()
    return 6.0


def _scale(ax, k: float) -> None:
    """Type times k, lines and marks times sqrt(k), legend redrawn at the new size."""
    m = k ** 0.5
    for t in [ax.title, ax._left_title, ax._right_title, ax.xaxis.label, ax.yaxis.label, ax.xaxis.get_offset_text(),
              ax.yaxis.get_offset_text(), *ax.texts]:
        t.set_fontsize(t.get_fontsize() * k)
    tick = ax.yaxis.get_major_ticks()[0] if ax.yaxis.get_major_ticks() else None
    ax.tick_params(axis="both", which="both", labelsize=_tick_pt(ax) * k)
    if tick is not None:
        ax.tick_params(axis="both", which="major", length=tick.tick1line.get_markersize() * m,
                       width=tick.tick1line.get_markeredgewidth() * m, pad=tick.get_pad() * m)
    for ln in ax.lines:
        ln.set_linewidth(ln.get_linewidth() * m)
        ln.set_markersize(ln.get_markersize() * m)
        ln.set_markeredgewidth(ln.get_markeredgewidth() * m)
    for p in ax.patches:
        p.set_linewidth(p.get_linewidth() * m)
    for c in ax.collections:
        c.set_linewidths(np.atleast_1d(c.get_linewidths()) * m)
    for s in ax.spines.values():
        s.set_linewidth(s.get_linewidth() * m)
    leg = ax.get_legend()
    if leg is not None:
        handles = list(leg.legend_handles if hasattr(leg, "legend_handles") else leg.legendHandles)  # matplotlib < 3.7
        for h in handles:
            if hasattr(h, "set_linewidth"):
                h.set_linewidth(h.get_linewidth() * m)
            if hasattr(h, "set_markersize"):
                h.set_markersize(h.get_markersize() * m)
        labels = [t.get_text() for t in leg.get_texts()]
        ax.legend(handles, labels, loc=leg._loc, fontsize=leg._fontsize * k, frameon=leg.get_frame_on(), ncols=leg._ncols,
                  handlelength=leg.handlelength, handletextpad=leg.handletextpad, borderpad=leg.borderpad,
                  labelspacing=leg.labelspacing, columnspacing=leg.columnspacing, markerscale=leg.markerscale)


def _write(out: Path, data: bytes) -> tuple[int, int]:
    """Write a plot (a stored one with the same pixels stays) and return its size."""
    viz.write_picture(out, data)
    with Image.open(io.BytesIO(data)) as im:
        return im.size


def _draw_single(d, ax, box, out: Path, cbar=None, prepare=None) -> tuple[int, int]:
    """Show only ``ax`` (and ``cbar``) on the sheet's figure at README size and write it; returns the PNG size.
    ``prepare`` runs once the axes has its README size, before the figure is written (a redraw)."""
    fig = d.fig
    for a in fig.axes:
        a.set_visible(False)
    left, bottom, top, right = 1.0, 0.75, 0.45, 0.3
    w, h = box
    extra = 0.0 if cbar is None else 1.1
    fw, fh = left + w + right + extra, bottom + h + top
    fig.set_size_inches(fw, fh)
    ax.set_position([left / fw, bottom / fh, w / fw, h / fh])
    ax.set_visible(True)
    if cbar is not None:
        cbar.set_position([(left + w + 0.22) / fw, bottom / fh, 0.24 / fw, h / fh])
        cbar.set_visible(True)
    if prepare is not None:
        prepare()
    seen = fig.get_default_bbox_extra_artists()
    if hasattr(ax, "zaxis"):  # matplotlib < 3.8 leaves the names of the 3-D axes out of the tight box and cuts them off
        seen = [*seen, ax.xaxis.label, ax.yaxis.label, ax.zaxis.label]
    data = viz.render(fig, "png", dpi=DPI, facecolor="#ffffff", bbox_inches="tight", pad_inches=0.1, bbox_extra_artists=seen)
    ax.set_visible(False)
    if cbar is not None:
        cbar.set_visible(False)
    return _write(out, data)


def _draw_group(d, axes, spec: dict, out: Path, cbar=None) -> tuple[int, int]:
    """Several plots of the sheet on one image, on a grid of ``spec["cols"]`` columns; returns the PNG size."""
    fig = d.fig
    for a in fig.axes:
        a.set_visible(False)
    cols, (w, h), (gx, gy) = spec["cols"], spec["cell"], spec["gap"]
    rows = -(-len(axes) // cols)
    left, bottom, top = 1.0, 0.75, 0.45
    fw = left + cols * w + (cols - 1) * gx + (1.3 if cbar is not None else 0.3)
    fh = bottom + rows * h + (rows - 1) * gy + top
    fig.set_size_inches(fw, fh)
    names = []
    for i, ax in enumerate(axes):
        x, y = left + (i % cols) * (w + gx), bottom + (rows - 1 - i // cols) * (h + gy)
        ax.set_position([x / fw, y / fh, w / fw, h / fh])
        ax.set_visible(True)
        if spec["titles"]:
            names.append(fig.text((x + w / 2) / fw, (y + h + 0.04) / fh, spec["titles"][i], fontsize=TICK_PT * 1.15, fontweight="bold", color=viz.INK,
                                  ha="center", va="bottom"))
    if cbar is not None:
        total = rows * h + (rows - 1) * gy
        cbar.set_position([(left + cols * w + (cols - 1) * gx + 0.25) / fw, (bottom + 0.12 * total) / fh, 0.24 / fw, 0.76 * total / fh])
        cbar.set_visible(True)
    data = viz.render(fig, "png", dpi=DPI, facecolor="#ffffff", bbox_inches="tight", pad_inches=0.1)
    for t in names:
        t.remove()
    for a in (*axes, *(() if cbar is None else (cbar,))):
        a.set_visible(False)
    return _write(out, data)


def _uses_cbar(name: str) -> bool:
    """The colour bar goes with the maps of fig13 and the activity plots of fig36, not with the other plots of a sheet."""
    return name.startswith("fig13_") or name.startswith("fig36_")


def sheet_hook(manifest: list):
    def hook(d, stem: Path) -> None:
        pre = stem.name.split("_")[0]
        if pre not in SHEETS:
            return
        axes = d.fig.axes
        cbar = None
        if pre in COLOURBAR:
            cbar = axes[COLOURBAR[pre][0]]
            _scale(cbar, TICK_PT / _tick_pt(cbar))
            cbar.set_ylabel(COLOURBAR[pre][1], fontsize=TICK_PT, labelpad=6)
        for idx, name, box, caption in SHEETS[pre][1]:
            group = isinstance(idx, tuple)
            for ax in [axes[i] for i in (idx if group else (idx,))]:
                if name in FIXES:
                    FIXES[name](ax)
                redraw = getattr(ax, "_redraw", None)
                if redraw is None:
                    k = TICK_PT / _tick_pt(ax)
                    _scale(ax, k)
                    if ax.name == "3d":
                        ax.tick_params(axis="z", labelsize=TICK_PT)
                        ax.zaxis.label.set_fontsize(ax.zaxis.label.get_fontsize() * k)
                        for lab in (ax.xaxis.label, ax.yaxis.label, ax.zaxis.label):
                            lab.set_fontsize(TICK_PT * 1.05)
                        ax.xaxis.labelpad = ax.yaxis.labelpad = ax.zaxis.labelpad = 2
            out = PANELS / f"{name}.png"
            own = None
            if name in PANEL_CBAR:
                own = axes[PANEL_CBAR[name][0]]
                if not getattr(own, "_scaled", False):
                    _scale(own, TICK_PT / _tick_pt(own))
                    own._scaled = True
                own.set_ylabel(PANEL_CBAR[name][1], fontsize=TICK_PT, labelpad=6)
            if group:
                w, h = _draw_group(d, [axes[i] for i in idx], GROUPS[name], out, own)
            else:
                prepare = (lambda ax=ax, redraw=redraw: redraw(ax, REDRAW_K)) if redraw else None
                w, h = _draw_single(d, ax, box, out, own if own is not None else (cbar if pre in COLOURBAR and _uses_cbar(name) else None), prepare)
            manifest.append(dict(file=out.relative_to(ROOT).as_posix(), source=f"docs/figures/{stem.name}.png", caption=caption,
                                 width=int(round(w * 100 / DPI)), height=int(round(h * 100 / DPI))))
            print(f"wrote {out.relative_to(ROOT)}")
    return hook


def make_sheet_panels(manifest: list) -> None:
    PANELS.mkdir(parents=True, exist_ok=True)
    viz.SAVE_HOOK = sheet_hook(manifest)
    argv = sys.argv
    try:
        for script in dict.fromkeys(s for s, _ in SHEETS.values()):
            sys.argv = [script]
            runpy.run_path(str(Path(__file__).with_name(f"{script}.py")), run_name="__main__")
    finally:
        viz.SAVE_HOOK = None
        sys.argv = argv


# ---------------------------------------------------------------------------------------------------------------
# paper figures
# ---------------------------------------------------------------------------------------------------------------
def _white_runs(white: np.ndarray) -> list[tuple[int, int]]:
    runs, start = [], None
    for i, v in enumerate(white):
        if v and start is None:
            start = i
        if not v and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(white)))
    return runs


def cut_points(gray: np.ndarray, n: int) -> list[int]:
    """Columns between the n plots of a strip: the middles of the n - 1 widest white gaps away from the edges."""
    width = gray.shape[1]
    white = (gray > 225).mean(axis=0) > 0.995
    gaps = [r for r in _white_runs(white) if r[0] > 0.15 * width and r[1] < 0.85 * width]
    gaps = sorted(sorted(gaps, key=lambda r: r[1] - r[0], reverse=True)[:n - 1])
    return [(a + b) // 2 for a, b in gaps]


def _ink_runs(ink: np.ndarray) -> list[tuple[int, int]]:
    return _white_runs(ink)


def cut_signal_psd(im: Image.Image, gray: np.ndarray) -> list[Image.Image]:
    """Paper Figs. 18-20: the signal plot and the PSD plot, separated along the signal plot's right frame."""
    height, width = gray.shape
    dark = gray < 170
    xf = max(range(int(0.40 * width), int(0.60 * width)), key=lambda x: dark[:, x].mean())  # right frame of the signal plot
    frame = gray < 215  # frames may be drawn in light grey
    yb = max(range(int(0.6 * height), height), key=lambda y: frame[y, 60:xf - 20].mean())  # its bottom frame
    band = (gray[yb + 2:, :] < 226).any(axis=0)
    tail = next(e for s, e in _ink_runs(band) if e > xf + 3)  # its last tick label runs past the frame up to here
    cut = xf + 3
    a = np.asarray(im).copy()
    left = a[:, :tail + 2].copy()
    left[:yb, cut:] = 255  # the PSD's axis label
    right = a[:, cut:].copy()
    right[yb + 2:, :tail + 2 - cut] = 255  # the tail of the signal plot's last tick label
    return [Image.fromarray(left), Image.fromarray(right)]


def _trim(gray: np.ndarray, margin: int = 12) -> tuple[int, int, int, int]:
    ink = gray <= 225
    rows, cols = np.where(ink.any(axis=1))[0], np.where(ink.any(axis=0))[0]
    return (max(cols[0] - margin, 0), max(rows[0] - margin, 0), min(cols[-1] + 1 + margin, gray.shape[1]),
            min(rows[-1] + 1 + margin, gray.shape[0]))


def make_paper_panels(manifest: list) -> None:
    PAPER_PANELS.mkdir(parents=True, exist_ok=True)
    for n, plots in paper_specs().items():
        src = next(PAPER.glob(f"paperfig{n}_*.jpg"))
        im = Image.open(src).convert("RGB")
        gray = np.asarray(im.convert("L")).astype(int)
        if n in (18, 19, 20):
            pieces = cut_signal_psd(im, gray)
        else:
            edges = [0, *cut_points(gray, len(plots)), gray.shape[1]]
            pieces = [im.crop((x0, 0, x1, gray.shape[0])) for x0, x1 in zip(edges[:-1], edges[1:])]
        for (stem, caption), piece in zip(plots, pieces):
            a, b, c, e = _trim(np.asarray(piece.convert("L")).astype(int))
            out = PAPER_PANELS / f"{stem}.jpg"
            panel = piece.crop((a, b, c, e))
            data = io.BytesIO()
            panel.save(data, "JPEG", quality=95, subsampling=0, optimize=True)
            viz.write_picture(out, data.getvalue())
            wide = panel.size[0] > 1.25 * panel.size[1]
            manifest.append(dict(file=out.relative_to(ROOT).as_posix(), source=src.relative_to(ROOT).as_posix(), caption=caption,
                                 width=min(panel.size[0], 880) if wide else 640, height=None))
            print(f"wrote {out.relative_to(ROOT)}")


def main() -> None:
    manifest: list[dict] = []
    make_sheet_panels(manifest)
    make_paper_panels(manifest)
    (PANELS / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"{len(manifest)} panels, manifest in {(PANELS / 'manifest.json').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
