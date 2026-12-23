"""Experiments on public recordings -> ``results/rec_*.csv`` (``docs/RECORDINGS.md`` explains them).

    python python/scripts/fetch_recordings.py              # the complete files, about 1 GB, once
    python python/scripts/run_recordings.py                # all experiments (about ten minutes on two cores)
    python python/scripts/run_recordings.py --only eyes,fatigue,heart,engine       # these need no download
    python python/scripts/run_recordings.py --small --check                        # what CI does: the subset of
                                                           # fetch_recordings.py --small, compared with the stored rows

* ``sqnr``      accuracy of the PSD on every kind of signal, record by record: word lengths, windows, input shift
* ``eyes``      alpha rhythm with the eyes closed and open (4 minutes)
* ``imagery``   imagined movements of hands, feet and tongue: band powers over the head, recognition (nine people)
* ``coupling``  the mu rhythm and its double: bicoherence over the head (nine people)
* ``sleep``     one night: spectrogram and band powers
* ``fatigue``   a biceps that tires: median frequency of 30 contractions
* ``gestures``  eleven gestures of the hand from ten channels of EMG (21 people)
* ``heart``     heart rate from the spectrum of the ECG against the annotated heartbeats (30 minutes)
* ``engine``    accuracy of the bispectrum on the excerpts, with and without the gain of the engine
* ``resting``   the two resting blocks of data set 2a: alpha rhythm and blinks

``double`` in the tables is the Welch reference in double precision, ``wl12`` the bit-accurate model of the hardware with
12-bit words.  ``results/rec_provenance.json`` records versions, parameters and the SHA-256 of all inputs and outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import scipy

from _common import RESULTS

from btpsd import bispectrum as B
from btpsd import estimator as E
from btpsd import recordings as R
from btpsd import recstudy as S
from btpsd.metrics import snr_complex_db

OUT = RESULTS
CHUNK = 512
WLS = (8, 10, 12, 14, 16)
WINDOWS = ("rect", "hamming", "hann", "blackman")
IMAGERY = ("left hand", "right hand", "feet", "tongue")
#: folders of the 3DC data set that repeat another one: 21 equals 19, and 13 files of the test part are the same in 13 and 14
SAME_AS_19 = 21
SHARED_13_14 = {("test", 0, g) for g in range(11)} | {("test", 1, 0), ("test", 1, 1)}


def rnd(v: float, n: int = 5):
    return float(f"{v:.{n}g}")


def file_2a(p: int, session: str = "T"):
    return R.read_bci2a(R.download_dir() / "bci2a" / f"A0{p}{session}.npz")


def runs_2a(rec) -> list[tuple[int, int]]:
    """First and last sample (exclusive) of the six runs of the task, without the 100 missing samples in front of each."""
    start = [s for s, c, _ in rec.events if c == 32766][-6:]
    return [(a + 100, b) for a, b in zip(start, start[1:] + [len(rec.codes)])]


def spectra(codes, cfg: E.HwConfig | None):
    """PSD of records of converter words, in words squared: double precision (``cfg`` None) or the hardware model."""
    x, k = R.to_full_scale(codes)
    if cfg is None:
        return E.psd_exact_many(x) / 4.0 ** k[:, None]
    P, factor = E.psd_fixed_many(x, cfg)
    return P * factor / 4.0 ** k[:, None]


# ---------------------------------------------------------------------------------------------------------------
# accuracy
# ---------------------------------------------------------------------------------------------------------------
def _sqnr_rows(kind: str, items: list[tuple], codes: np.ndarray, native_bits: int | None):
    """SQNR of each record for the word lengths (Hann), the windows (WL 10 and 12) and the merge alone."""
    x, _ = R.to_full_scale(codes)
    cols = []

    def sq(ref, hw):
        return 10 * np.log10(np.sum(ref**2, axis=1) / np.sum((ref - hw) ** 2, axis=1))

    for w in WINDOWS:
        ref = E.psd_exact_many(x, w)
        for wl in WLS if w == "hann" else (10, 12):
            P, f = E.psd_fixed_many(x, E.HwConfig(wl=wl, window=w))
            cols.append((f"{w}_wl{wl}", sq(ref, P * f)))
        if w == "hann":
            merge = np.array([E.psd_float_fd(row, w) for row in x])
            cols.append(("hann_merge", sq(ref, merge)))
            if native_bits:
                y = (codes - codes.mean(axis=1, keepdims=True)) / 2.0 ** (native_bits - 1)
                P, f = E.psd_fixed_many(y, E.HwConfig(wl=12, window=w))
                cols.append(("hann_wl12_unshifted", sq(E.psd_exact_many(y, w), P * f)))
    cols = dict(cols)
    return [[kind, *it, *(rnd(cols[c][i], 4) if c in cols else "" for c in SQNR_COLS)] for i, it in enumerate(items)]


SQNR_COLS = [f"{w}_wl{wl}" for w in WINDOWS for wl in (WLS if w == "hann" else (10, 12))] + ["hann_merge", "hann_wl12_unshifted"]


def _sqnr_job(job):
    kind, who = job
    n = 8 * CHUNK
    items, recs = [], []
    if kind in ("EEG", "EOG"):
        rec = file_2a(who)
        if kind == "EEG":
            for r, (a, b) in enumerate(runs_2a(rec), 1):
                for j, s in enumerate((a, (a + b - n) // 2)):  # the start and the middle of each run
                    for c in range(22):
                        items.append((f"A0{who}T", R.EEG_2A[c], s))
                        recs.append(rec.codes[s:s + n, c])
        else:
            s0, _, length = next(e for e in rec.events if e[1] == 1072)
            for s in range(s0 + 250, s0 + length - n - 100, n):
                for c in range(22, 25):
                    items.append((f"A0{who}T", R.EOG_2A[c - 22], s))
                    recs.append(rec.codes[s:s + n, c])
        bits = 12
    elif kind == "EMG":
        for g in range(11):
            x = gesture_file(who, "train", 0, g)
            for c in range(10) if len(x) >= n else ():
                items.append((f"P{who} {R.GESTURES[g]}", f"channel {c + 1}", 0))
                recs.append(x[:n, c])
        bits = None
    elif kind == "ECG":
        rec = R.read_wfdb(R.DATA / "100")
        for s in range(0, len(rec.codes) - n + 1, n):
            for c in range(2):
                items.append(("100", rec.labels[c], s))
                recs.append(rec.codes[s:s + n, c])
        bits = 11
    else:  # sleep
        rec = R.read_edf(R.download_dir() / "cap" / "n16.edf")
        for s in range(0, len(rec.codes) - n + 1, 5 * n):
            for c in range(5):
                items.append(("n16", rec.labels[c], s))
                recs.append(rec.codes[s:s + n, c])
        bits = None
    recs = np.array(recs)
    assert recs.min() > -32768
    keep = recs.std(axis=1) > 0
    return _sqnr_rows(kind, [it for it, k in zip(items, keep) if k], recs[keep], bits)


def exp_sqnr(small: bool, pool):
    people = [9] if small else range(1, 10)
    hands = [1] if small else [p for p in range(1, 23) if p != SAME_AS_19]
    jobs = [("EEG", p) for p in people] + [("EOG", p) for p in people] + [("EMG", p) for p in hands] + [("ECG", 0), ("sleep EEG", 0)]
    rows = [r for part in pool.map(_sqnr_job, jobs) for r in part]
    head = ["kind", "recording", "channel", "first_sample", *SQNR_COLS]
    tables = [("rec_sqnr_records.csv", head, rows, 4)]
    if not small:
        summary = []
        for kind in dict.fromkeys(r[0] for r in rows):
            for j, c in enumerate(SQNR_COLS):
                v = np.array([r[4 + j] for r in rows if r[0] == kind and r[4 + j] != ""], dtype=float)
                if len(v):
                    summary.append([kind, c, len(v), *(rnd(q, 4) for q in np.percentile(v, (5, 25, 50, 75, 95)))])
        tables.append(("rec_sqnr.csv", ["kind", "case", "records", "p05", "p25", "median", "p75", "p95"], summary, 2))
    return tables


# ---------------------------------------------------------------------------------------------------------------
# eyes, muscle, heart: recordings that are part of the repository
# ---------------------------------------------------------------------------------------------------------------
def eye_states(rec, total: int) -> list[tuple[int, int, str]]:
    """Spans ``(first, last, state)`` of the 250 Hz signal in which the eyes stay closed or open."""
    ev = [(s // 4, name) for s, name in rec.events] + [(total, "")]
    return [(a, b, name) for (a, name), (b, _) in zip(ev, ev[1:])]


def exp_eyes(small: bool, pool):
    rec = R.read_excerpt("eeg_eyes")
    x = S.decimate4(rec.codes[:, 0])
    spans = eye_states(rec, len(x))
    n, hop = 2 * CHUNK, CHUNK // 2
    starts = np.arange(0, len(x) - n + 1, hop)
    codes = np.array([x[s:s + n] for s in starts])
    P = {"double": spectra(codes, None), **{f"wl{wl}": spectra(codes, E.HwConfig(wl=wl)) for wl in (10, 12, 16)}}
    a = {k: 10 * np.log10(S.band_power(v, 250.0, *S.ALPHA)) for k, v in P.items()}
    rows, state = [], []
    for i, s in enumerate(starts):
        inside = [name for b, e, name in spans if b <= s and s + n <= e]
        state.append(inside[0] if inside else "change")
        rows.append([rnd((s + n / 2) / 250.0, 6), state[-1], *(rnd(a[k][i], 6) for k in a)])
    state = np.array(state)
    f = S.freqs(250.0)[:164]
    psd = []
    for st in ("closed", "open"):
        m = {k: v[state == st].mean(axis=0) for k, v in P.items()}
        psd += [[st, rnd(f[k], 6), *(rnd(10 * np.log10(max(m[c][k], 1e-9)), 5) for c in P)] for k in range(1, 164)]
    scores = [[k, int(np.sum(state == "closed")), int(np.sum(state == "open")),
               rnd(a[k][state == "closed"].mean() - a[k][state == "open"].mean(), 4),
               rnd(S.auc(a[k][state == "closed"], a[k][state == "open"]), 5),
               rnd(np.abs(a[k] - a["double"]).max(), 3)] for k in a]
    return [("rec_eyes.csv", ["time_s", "eyes", *(f"alpha_db_{k}" for k in a)], rows, 1),
            ("rec_eyes_psd.csv", ["eyes", "frequency_hz", *(f"psd_db_{k}" for k in P)], psd, 2),
            ("rec_eyes_summary.csv", ["arithmetic", "records_closed", "records_open", "closed_minus_open_db", "auc",
                                      "largest_difference_db"], scores, 1)]


def exp_fatigue(small: bool, pool):
    rec = R.read_excerpt("emg_fatigue")
    x = rec.codes[:, 0]
    n = 5 * CHUNK
    spans = S.contractions(x, rec.fs)
    starts = [(a + b - n) // 2 for a, b in spans]
    codes = np.array([x[s:s + n] for s in starts])
    f = {"double": S.median_frequency(spectra(codes, None), rec.fs),
         **{f"wl{wl}": S.median_frequency(spectra(codes, E.HwConfig(wl=wl)), rec.fs) for wl in (8, 10, 12, 16)}}
    rms = codes.std(axis=1) * rec.lsb[0] * 1000
    t = np.array([(a + b) / 2 / rec.fs for a, b in spans])
    rows = [[i + 1, a, b, rnd(t[i], 6), rnd(rms[i], 4), *(rnd(f[k][i], 5) for k in f)] for i, (a, b) in enumerate(spans)]
    fit = []
    for k, v in f.items():
        slope, level = np.polyfit(t, v, 1)
        fit.append([k, len(t), rnd(level, 4), rnd(slope * 60, 4), rnd(np.corrcoef(t, v)[0, 1], 4), rnd(np.abs(v - f["double"]).max(), 3),
                    rnd(np.abs(v - f["double"]).mean(), 3)])
    return [("rec_fatigue.csv", ["contraction", "first_sample", "last_sample", "time_s", "rms_uv", *(f"median_hz_{k}" for k in f)], rows, 1),
            ("rec_fatigue_fit.csv", ["arithmetic", "contractions", "median_hz_at_start", "hz_per_minute", "correlation",
                                     "largest_difference_hz", "mean_difference_hz"], fit, 1)]


def exp_heart(small: bool, pool):
    rec = R.read_wfdb(R.DATA / "100")
    beats = R.read_wfdb_beats(R.DATA / "100.atr") / rec.fs
    fs = rec.fs / 4
    x = R.records(S.decimate4(rec.codes[:, 0]), 4)
    span = x.shape[1] / fs
    truth = []
    for i in range(len(x)):
        b = beats[(beats >= i * span) & (beats < (i + 1) * span)]
        truth.append(60.0 * (len(b) - 1) / (b[-1] - b[0]))
    truth = np.array(truth)
    f = {"double": S.heart_rate(spectra(x, None), fs), **{f"wl{wl}": S.heart_rate(spectra(x, E.HwConfig(wl=wl)), fs) for wl in (10, 12, 16)}}
    rows = [[rnd((i + 0.5) * span, 6), rnd(truth[i], 5), *(rnd(f[k][i], 5) for k in f)] for i in range(len(x))]
    fit = [[k, len(x), rnd(np.abs(v - truth).mean(), 3), rnd(np.median(np.abs(v - truth)), 3), rnd(np.abs(v - truth).max(), 3),
            int(np.sum(np.abs(v - truth) <= 5))] for k, v in f.items()]
    return [("rec_heart_rate.csv", ["time_s", "bpm_annotated", *(f"bpm_{k}" for k in f)], rows, 1),
            ("rec_heart_rate_summary.csv", ["arithmetic", "records", "mean_error_bpm", "median_error_bpm", "largest_error_bpm",
                                            "within_5_bpm"], fit, 1)]


#: excerpt -> samples used for the bispectrum (the slow signals are decimated first)
ENGINE_SIGNALS = {"eeg1": 1, "eeg2": 1, "eeg3": 1, "eog1": 1, "eog2": 1, "eog3": 1, "emg1": 1, "emg2": 1, "emg3": 1, "ecg1": 1}


def exp_engine(small: bool, pool):
    rows = []
    for name in ENGINE_SIGNALS:
        x, _ = R.to_full_scale(R.read_excerpt(name).codes[:8 * CHUNK, 0])
        ref = B.bispectrum_direct(x, L=512, hop=256, nfft=512, max_bin=32)
        for wl in WLS[1:]:
            best = B.spectral_gain(x, B.BispecConfig(wl=wl, max_bin=32))
            for gain in dict.fromkeys((0, best)):
                re, im, s, sh = B.bispectrum_fixed(x, B.BispecConfig(wl=wl, max_bin=32, gain=gain))
                hw = B.bispectrum_hw_to_float(re, im, wl, s, sh, gain)
                point = 20 * np.log10(abs(ref[10, 8]) / max(abs(ref[10, 8] - hw[10, 8]), 1e-300))
                rows.append([name, wl, gain, "largest" if gain == best else "none", s, rnd(snr_complex_db(ref, hw), 4), rnd(point, 4)])
    return [("rec_bispectrum_sqnr.csv", ["signal", "wl", "gain", "choice", "frames", "sqnr_db", "sqnr_db_at_10_8"], rows, 3)]


# ---------------------------------------------------------------------------------------------------------------
# data set 2a: imagined movements, coupling, resting blocks
# ---------------------------------------------------------------------------------------------------------------
def trials_2a(rec) -> tuple[list[tuple[int, int, int]], int]:
    """``(cue sample, class 0..3, run 0..5)`` of the trials that the authors did not mark, and the number of marked ones."""
    marked = [s for s, c, _ in rec.events if c == 1023]
    runs = runs_2a(rec)
    out, dropped = [], 0
    for s, c, _ in rec.events:
        if 769 <= c <= 772:
            if any(s - 520 <= m <= s for m in marked):  # the trial begins 500 samples before its cue
                dropped += 1
            else:
                out.append((s, c - 769, next(i for i, (a, b) in enumerate(runs) if a <= s < b)))
    return out, dropped


def _imagery_job(p: int):
    rec = file_2a(p)
    tr, dropped = trials_2a(rec)
    y, run = np.array([t[1] for t in tr]), np.array([t[2] for t in tr])
    x = np.array([rec.codes[s:s + 2 * CHUNK, :22].T for s, _, _ in tr]).astype(float)
    assert x.min() > -32768
    x -= x.mean(axis=1, keepdims=True)  # common average reference
    flat = x.reshape(-1, 2 * CHUNK)
    acc, power, conf, pred = [], [], [], {}
    for name, cfg in (("double", None), *((f"wl{wl}", E.HwConfig(wl=wl)) for wl in WLS)):
        P = spectra(flat, cfg)
        F = np.concatenate([np.log(S.band_power(P, 250.0, lo, hi) + 1e-6).reshape(len(tr), 22) for lo, hi in S.IMAGERY_BANDS], axis=1)
        z = np.empty_like(y)
        for r in range(6):
            z[run == r] = S.lda(F[run != r], y[run != r], F[run == r])
        pred[name] = z
        C = np.zeros((4, 4), int)
        np.add.at(C, (y, z), 1)
        acc.append([f"A0{p}T", name, len(y), dropped, int(np.trace(C)), rnd(np.trace(C) / len(y), 4), rnd(S.kappa(C), 4),
                    rnd(np.mean(z == pred["double"]), 4)])
        if name in ("double", "wl12"):
            conf.append((name, C))
            for band, (lo, hi) in (("mu", (8.0, 12.0)), ("beta", (16.0, 24.0))):
                L = 10 * np.log10(S.band_power(P, 250.0, lo, hi) + 1e-6).reshape(len(tr), 22)
                for c in range(22):
                    power.append([f"A0{p}T", name, band, R.EEG_2A[c], *(rnd(L[y == k, c].mean(), 5) for k in range(4)),
                                  *(rnd(L[y == k, c].std(ddof=1) / np.sqrt(np.sum(y == k)), 3) for k in range(4))])
    return acc, power, conf


def exp_imagery(small: bool, pool):
    out = list(pool.map(_imagery_job, [9] if small else range(1, 10)))
    tables = [("rec_imagery.csv", ["session", "arithmetic", "trials", "trials_left_out", "correct", "accuracy", "kappa",
                                   "same_decision_as_double"], [r for a, _, _ in out for r in a], 2),
              ("rec_imagery_power.csv", ["session", "arithmetic", "band", "electrode", *(f"db_{c.replace(' ', '_')}" for c in IMAGERY),
                                         *(f"se_{c.replace(' ', '_')}" for c in IMAGERY)], [r for _, a, _ in out for r in a], 4)]
    if not small:
        rows = []
        for name in ("double", "wl12"):
            C = sum(c for _, _, conf in out for n, c in conf if n == name)
            rows += [[name, IMAGERY[i], *map(int, C[i])] for i in range(4)]
        tables.append(("rec_imagery_confusion.csv", ["arithmetic", "imagined", *(f"as_{c.replace(' ', '_')}" for c in IMAGERY)], rows, 2))
    return tables


COUPLING_BINS = np.arange(int(np.ceil(S.MU[0] * 512 / 250)), int(S.MU[1] * 512 / 250) + 1)  # 8.3 to 13.2 Hz
SHIFTS = 200  # surrogates: the double frequency is taken from another frame


def _coupling_job(p: int):
    rec = file_2a(p)
    n = COUPLING_BINS
    plane = p == 9
    f = np.arange(64)
    F1, F2 = np.meshgrid(f, f, indexing="ij")
    cfg = {}
    sums = {}
    frames = 0
    spectra_c = [[] for _ in range(22)]
    for a, b in runs_2a(rec):
        c = rec.codes[a:b, :22].astype(float)
        c = c[: (len(c) // 256) * 256]
        ok = np.abs(rec.codes[a:a + len(c), :22]).max(axis=1) < 2047  # frames that reach the end of the converter's range are left out
        good = np.array([ok[i:i + 512].all() for i in range(0, len(c) - 511, 256)])
        x = c - c.mean(axis=1, keepdims=True)
        frames += int(good.sum())
        for ch in range(22):
            v, _ = R.to_full_scale(x[:, ch])
            if ch not in cfg:  # the gain is chosen on the first run and kept
                cfg[ch] = B.BispecConfig(wl=12, gain=B.spectral_gain(v, B.BispecConfig(wl=12)))
            F = S.frame_spectra(v)[good][:, :128]
            re, im = B._windowed_spectra(v, cfg[ch])
            H = (re[good][:, :128] + 1j * im[good][:, :128]) * 512 / 2.0 ** (11 + cfg[ch].gain)
            spectra_c[ch].append(F[:, np.concatenate([n, 2 * n])])
            for name, G in (("double", F), ("wl12", H)):
                part = S.coupling_sums(G, n, n)
                sums[name, ch] = [u + w for u, w in zip(sums.get((name, ch), (0, 0, 0)), part)]
                if plane and R.EEG_2A[ch] == "C3":
                    part = S.coupling_sums(G, F1, F2)
                    sums[name, "plane"] = [u + w for u, w in zip(sums.get((name, "plane"), (0, 0, 0)), part)]
    rng = np.random.default_rng(p)
    lags = rng.choice(np.arange(20, frames - 20), SHIFTS, replace=False)
    rows, tab = [], []
    level = S.bicoherence_level(frames, len(n))
    for ch in range(22):
        b = {name: S.bicoherence_from(*sums[name, ch]) for name in ("double", "wl12")}
        k = int(b["double"].argmax())
        F = np.concatenate(spectra_c[ch])
        A, D = F[:, : len(n)] ** 2, F[:, len(n):]
        d = (np.abs(A) ** 2).sum(axis=0) * (np.abs(D) ** 2).sum(axis=0)
        null = max(float((np.abs(np.sum(A * np.conj(np.roll(D, lag, axis=0)), axis=0)) ** 2 / d).max()) for lag in lags)
        rows.append([f"A0{p}T", R.EEG_2A[ch], frames, rnd(n[k] * 250 / 512, 5), rnd(b["double"][k], 4), rnd(b["wl12"][k], 4), cfg[ch].gain,
                     rnd(np.degrees(np.angle(sums["double", ch][0][k])), 4), rnd(null, 3), rnd(level, 3)])
    if plane:
        M = {}
        for name in ("double", "wl12"):
            num, d12, d3 = sums[name, "plane"]
            M[name] = (np.abs(num) / frames / 512, S.bicoherence_from(num, d12, d3))
        tab = [[int(i), int(j), *(rnd(M[name][q][i, j], 5) for name in M for q in (0, 1))] for i in f for j in f if j <= i]
    return rows, tab


def exp_coupling(small: bool, pool):
    out = list(pool.map(_coupling_job, [9] if small else range(1, 10)))
    return [("rec_coupling.csv", ["session", "electrode", "frames", "frequency_hz", "bicoherence_double", "bicoherence_wl12", "gain",
                                  "phase_deg", "largest_of_200_surrogates", "level_5_percent"], [r for a, _ in out for r in a], 2),
            ("rec_coupling_plane.csv", ["bin1", "bin2", "magnitude_double", "bicoherence_double", "magnitude_wl12", "bicoherence_wl12"],
             [r for _, a in out for r in a], 2)]


def _resting_job(job):
    p, session = job
    rec = file_2a(p, session)
    first = {c: s for s, c, _ in rec.events if c in (276, 277)}
    if len(first) < 2:
        return []
    n = 38 * CHUNK
    out = [f"A0{p}{session}"]
    for c in (276, 277):
        a = first[c] + 250
        seg = rec.codes[a:a + n]
        assert seg.min() > -32768
        lsb = rec.lsb
        P = spectra(seg[:, :22].T, E.HwConfig(wl=12)) * lsb[0] ** 2
        e = seg[:, 22:] * lsb[22:]
        out += [rnd(10 * np.log10(np.median(S.band_power(P, 250.0, *S.ALPHA))), 4), S.blinks(e[:, 1] - 0.5 * (e[:, 0] + e[:, 2]), 250.0)]
    return [out]


def exp_resting(small: bool, pool):
    jobs = [(9, "T")] if small else [(p, s) for p in range(1, 10) for s in "TE"]
    return [("rec_resting_blocks.csv", ["session", "alpha_db_code_276", "blinks_code_276", "alpha_db_code_277", "blinks_code_277"],
             [r for part in pool.map(_resting_job, jobs) for r in part], 1)]


# ---------------------------------------------------------------------------------------------------------------
# sleep
# ---------------------------------------------------------------------------------------------------------------
SLEEP_STEP = 4  # bins per line of the stored spectrogram: 0.39 Hz


def exp_sleep(small: bool, pool):
    rec = R.read_edf(R.download_dir() / "cap" / "n16.edf")
    x = R.records(rec.codes, 8)
    n, _, nch = x.shape
    flat = x.transpose(0, 2, 1).reshape(-1, 8 * CHUNK)
    P = {"double": spectra(flat, None), "wl12": spectra(flat, E.HwConfig(wl=12))}
    P = {k: v.reshape(n, nch, 1024) * rec.lsb[0] ** 2 for k, v in P.items()}
    rows = []
    for i in range(n):
        for c in range(nch):
            rows.append([i + 1, rnd((i + 0.5) * 8 * CHUNK / rec.fs / 3600, 6), rec.labels[c],
                         *(rnd(10 * np.log10(S.band_power(P[k][i, c], rec.fs, *S.SLEEP_BANDS[b]) + 1e-6), 5) for k in P for b in S.SLEEP_BANDS)])
    c = rec.labels.index("C4-A1")
    H = P["wl12"][:, c, :256].reshape(n, 64, SLEEP_STEP).mean(axis=2)
    spec = [[i + 1, *(rnd(10 * np.log10(v + 1e-3), 3) for v in H[i])] for i in range(n)]
    return [("rec_sleep_bands.csv", ["epoch", "hour", "derivation", *(f"{b}_db_{k}" for k in P for b in S.SLEEP_BANDS)], rows, 3),
            ("rec_sleep_spectrogram.csv", ["epoch", *(f"{rnd((SLEEP_STEP * j + 1.5) * rec.fs / 1024, 4)}_hz" for j in range(64))], spec, 1)]


# ---------------------------------------------------------------------------------------------------------------
# gestures
# ---------------------------------------------------------------------------------------------------------------
def gesture_file(p: int, part: str, rep: int, g: int) -> np.ndarray:
    return R.read_3dc(R.download_dir() / "emg3dc" / f"Participant{p}" / part / "EMG" / f"3dc_EMG_gesture_{rep}_{g}.txt")


def _gesture_job(p: int):
    x, y, part = [], [], []
    left_out = 0
    for k in ("train", "test"):
        for rep in range(4):
            for g in range(11):
                if p in (13, 14) and (k, rep, g) in SHARED_13_14:
                    left_out += 1
                    continue
                for w in R.records(gesture_file(p, k, rep, g), 2):
                    x.append(w.T)
                    y.append(g)
                    part.append(k)
    y, part = np.array(y), np.array(part)
    flat = np.array(x).reshape(-1, 2 * CHUNK)
    acc, conf, power, ref = [], [], [], None
    tr = part == "train"
    for name, cfg in (("double", None), *((f"wl{wl}", E.HwConfig(wl=wl)) for wl in WLS)):
        P = spectra(flat, cfg)
        F = np.concatenate([np.log(S.band_power(P, 1000.0, lo, hi) + 1.0).reshape(len(y), 10) for lo, hi in S.GESTURE_BANDS], axis=1)
        z = S.lda(F[tr], y[tr], F[~tr])
        ref = z if ref is None else ref
        acc.append([p, name, int(tr.sum()), int((~tr).sum()), left_out, int(np.sum(z == y[~tr])), rnd(np.mean(z == y[~tr]), 4), rnd(np.mean(z == ref), 4)])
        C = np.zeros((11, 11), int)
        np.add.at(C, (y[~tr], z), 1)
        conf.append((name, C))
        if name == "wl12":
            L = np.log10(S.band_power(P, 1000.0, *S.EMG_BAND_HZ) + 1.0).reshape(len(y), 10) * 10
            power = [[p, R.GESTURES[g], *(rnd(L[y == g, c].mean(), 4) for c in range(10))] for g in range(11)]
    return acc, conf, power


def exp_gestures(small: bool, pool):
    out = list(pool.map(_gesture_job, [1] if small else [p for p in range(1, 23) if p != SAME_AS_19]))
    tables = [("rec_gestures.csv", ["participant", "arithmetic", "windows_train", "windows_test", "files_left_out", "correct", "accuracy",
                                    "same_decision_as_double"], [r for a, _, _ in out for r in a], 2),
              ("rec_gestures_power.csv", ["participant", "gesture", *(f"db_channel_{c}" for c in range(1, 11))],
               [r for _, _, a in out for r in a], 2)]
    if not small:
        rows = []
        for name in ("double", "wl12"):
            C = sum(c for _, conf, _ in out for n, c in conf if n == name)
            rows += [[name, R.GESTURES[i], *map(int, C[i])] for i in range(11)]
        tables.append(("rec_gestures_confusion.csv", ["arithmetic", "gesture", *(f"as_{g.replace(' ', '_')}" for g in R.GESTURES)], rows, 2))
    return tables


# ---------------------------------------------------------------------------------------------------------------
EXPERIMENTS = {"sqnr": exp_sqnr, "eyes": exp_eyes, "imagery": exp_imagery, "coupling": exp_coupling, "sleep": exp_sleep,
               "fatigue": exp_fatigue, "gestures": exp_gestures, "heart": exp_heart, "engine": exp_engine, "resting": exp_resting}


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"  wrote results/{name} ({len(rows)} rows)", flush=True)


def differences(name: str, header: list[str], rows: list[list], keys: int) -> list[str]:
    """Rows that differ from the stored table: numbers by more than 0.2 % and 0.02, a count by more than one, or a row that is missing."""
    with open(RESULTS / name, encoding="utf-8", newline="") as f:
        stored = list(csv.reader(f))
    if stored[0] != header:
        return [f"{name}: the columns differ"]
    table = {tuple(r[:keys]): r for r in stored[1:]}
    out = []
    for r in rows:
        r = [str(v) for v in r]
        old = table.get(tuple(r[:keys]))
        if old is None:
            out.append(f"{name}: no stored row {r[:keys]}")
            continue
        for h, a, b in list(zip(header, r, old))[keys:]:
            try:
                u, v = float(a), float(b)
                if abs(u - v) > max(0.02, 2e-3 * abs(v)) and not ("." not in a + b and abs(u - v) <= 1):
                    out.append(f"{name}: {r[:keys]} {h}: {a}, stored {b}")
            except ValueError:
                if a != b:
                    out.append(f"{name}: {r[:keys]} {h}: {a}, stored {b}")
    return out


def provenance() -> None:
    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    prov = {"script": "python/scripts/run_recordings.py", "date": time.strftime("%Y-%m-%d"), "python": platform.python_version(),
            "numpy": np.__version__, "scipy": scipy.__version__,
            "note": "public recordings; double: Welch reference in double precision, wlN: bit-accurate model of the hardware with N-bit words",
            "sources": {k: {"files": s.files, "base": s.base, "licence": s.licence} for k, s in R.SOURCES.items()},
            "files": {p.name: sha(p) for p in sorted(OUT.glob("rec_*.csv"))}}
    (OUT / "rec_provenance.json").write_text(json.dumps(prov, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"  wrote results/rec_provenance.json ({len(prov['files'])} files)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated: " + ",".join(EXPERIMENTS))
    ap.add_argument("--small", action="store_true", help="session A09T, participant 1 and the complete single recordings")
    ap.add_argument("--check", action="store_true", help="compare with the stored tables instead of writing them")
    a = ap.parse_args(argv)
    names = a.only.split(",") if a.only else list(EXPERIMENTS)
    if set(names) - set(EXPERIMENTS):
        ap.error("unknown experiment")
    if a.small and not a.check:
        ap.error("--small computes some rows only: use it with --check")
    bad = []
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        for n in names:
            t0 = time.time()
            for name, header, rows, keys in EXPERIMENTS[n](a.small, pool):
                if a.check:
                    d = differences(name, header, rows, keys)
                    print(f"  {name}: {len(rows)} rows computed again, {len(d)} differ" + "".join(f"\n    {t}" for t in d[:10]), flush=True)
                    bad += d
                else:
                    write(name, header, rows)
            print(f"{n}: {time.time() - t0:.1f} s", flush=True)
    if not a.check:
        provenance()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
