"""Write the tables about the public recordings and the README's large plots of fig54 to fig63.

    python python/scripts/make_recording_tables.py           # rewrite the marked blocks
    python python/scripts/make_recording_tables.py --check   # exit 1 if a marked block differs from what it is made from

A table sits between ``<!-- rec-table: NAME -->`` and ``<!-- /rec-table -->`` in README.md, docs/RECORDINGS.md or
data/recordings/README.md; the plots between ``<!-- rec-panels -->`` and ``<!-- /rec-panels -->``.  Every number comes from
``results/rec_*.csv``, ``data/recordings/*.json`` or, marked as such, from the paper's tables in ``data``.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import html
import io
import json
import re
import tempfile

import numpy as np

from _common import DATA, RESULTS, ROOT

from btpsd import cli
from btpsd import recordings as R
from btpsd.recstudy import SLEEP_BANDS

FILES = [ROOT / "README.md", ROOT / "docs" / "RECORDINGS.md", DATA / "recordings" / "README.md"]
MARK = re.compile(r"(<!-- rec-table: (\w+) -->\n)((?:(?!<!-- /?rec-table).)*?)(<!-- /rec-table -->)", re.S)
PANELS = re.compile(r"(<!-- rec-panels -->\n)((?:(?!<!-- /?rec-panels).)*?)(<!-- /rec-panels -->)", re.S)
KINDS = ("EEG", "EOG", "EMG", "ECG", "sleep EEG")
MINUS = "\u2212"


def _read(name: str) -> list[dict]:
    with open(RESULTS / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _n(v) -> str:
    return f"{int(round(float(v))):,}".replace(",", " ")


def _f(v, d=1) -> str:
    v = float(v)
    s = f"{v:.{d}f}"
    return (MINUS + s[1:]) if s.startswith("-") and float(s) != 0 else s.lstrip("-") if float(s) == 0 else s


def _pct(v, d=1) -> str:
    return f"{100 * float(v):.{d}f} %"


def _table(head, rows, align=None) -> str:
    align = align or ["---"] + ["---:"] * (len(head) - 1)
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(align) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]) + "\n"


def by(rows, *keys) -> dict:
    return {tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]: r for r in rows}


# ---------------------------------------------------------------------------------------------------------------
def t_sources() -> str:
    what = {"bci2a": ("EEG (22 electrodes) and EOG (3) of nine people while they imagine movements, 250 Hz, 12 bits", "accuracy, imagined movements, mu rhythm"),
            "cap": ("sleep EEG, 5 derivations, one healthy person, 8.6 hours, 100 Hz, 16 bits", "accuracy, night of sleep"),
            "mitdb": ("ECG, 2 leads, 30 minutes, 360 Hz, 11 bits, with every heartbeat annotated", "accuracy, heart rate"),
            "bsnb": ("EEG with the eyes closed and open; EMG of a biceps that tires, and of bursts; 1 kHz, 12 and 16 bits", "alpha rhythm, muscle fatigue"),
            "emg3dc": ("EMG of eleven hand gestures, 10 channels around the forearm, 22 people, 1 kHz", "accuracy, gestures")}
    rows = []
    for k, s in R.SOURCES.items():
        ref = f"[doi:{s.doi}](https://doi.org/{s.doi})" if s.doi else "[repository](https://github.com/biosignalsnotebooks/biosignalsnotebooks)"
        rows.append([f"{s.title}, {ref}", *what[k], s.licence])
    return _table(["Source", "Recording", "Used for", "Licence"], rows, ["---"] * 4)


def t_excerpts() -> str:
    rows = []
    for name, d in R.excerpts().items():
        rows.append([f"`{name}`", d["what"], f"`{d['file']}`, {d['channel']}", _n(d["first_sample"]), _n(d["samples"]), d["fs_hz"], d["converter_bits"],
                     R.SOURCES[d["source"]].licence])
    rows.append(["`100`", "ECG, leads MLII and V5, complete, with its annotations", "`100.dat`, `100.hea`, `100.atr`", "0", _n(650000), 360, 11, R.SOURCES["mitdb"].licence])
    return _table(["Record", "Signal", "Cut from", "first sample", "samples", "Hz", "bits", "Licence"], rows, ["---", "---", "---", "---:", "---:", "---:", "---:", "---"])


def t_sqnr() -> str:
    s = by(_read("rec_sqnr"), "kind", "case")
    with open(DATA / "paper_table8_sqnr_wl10.csv", encoding="utf-8") as f:
        paper = [r for r in csv.DictReader(f) if r["method"] == "Proposed hardware" and r["window"] == "Hann"]
    rows = []
    for k in KINDS:
        p = [float(r["sqnr_db"]) for r in paper if r["signal"].split("-")[0] == k]
        rows.append([k, _n(s[k, "hann_wl12"]["records"]), *(_f(s[k, f"hann_wl{w}"]["median"]) for w in (8, 10, 12, 14, 16)), _f(s[k, "hann_merge"]["median"]),
                     f"{_f(s[k, 'hann_wl12']['p05'])} to {_f(s[k, 'hann_wl12']['p95'])}", f"{_f(np.mean(p))}" if p else ""])
    return _table(["Signal", "records", "8 bits", "10 bits", "12 bits", "14 bits", "16 bits", "merge alone, double", "12 bits, 5th to 95th percentile",
                   "*paper, Table 8, WL = 10*"], rows)


def t_eyes() -> str:
    rows = [["double precision" if r["arithmetic"] == "double" else f"hardware model, {r['arithmetic'][2:]} bits", f"{_f(r['closed_minus_open_db'])} dB", f"{float(r['auc']):.3f}",
             f"{_f(r['largest_difference_db'])} dB"] for r in _read("rec_eyes_summary")]
    return _table(["Arithmetic", "alpha, closed minus open", "AUC of single records", "largest difference to double"], rows)


def t_imagery() -> str:
    d = by(_read("rec_imagery"), "session", "arithmetic")
    people = sorted({k[0] for k in d})
    cols = ("double", "wl8", "wl10", "wl12", "wl16")
    rows = [[p, d[p, "double"]["trials"], *(_pct(d[p, a]["accuracy"]) for a in cols), f"{float(d[p, 'wl12']['kappa']):.2f}", _pct(d[p, "wl12"]["same_decision_as_double"], 0)] for p in people]
    m = {a: np.mean([float(d[p, a]["accuracy"]) for p in people]) for a in cols}
    rows.append(["**mean**", _n(sum(int(d[p, "double"]["trials"]) for p in people)), *(f"**{_pct(m[a])}**" for a in cols),
                 f"**{np.mean([float(d[p, 'wl12']['kappa']) for p in people]):.2f}**", f"**{_pct(np.mean([float(d[p, 'wl12']['same_decision_as_double']) for p in people]), 0)}**"])
    return _table(["Session", "trials", "double", "8 bits", "10 bits", "12 bits", "16 bits", "kappa, 12 bits", "same decision, 12 bits and double"], rows)


def strongest(rows) -> dict:
    out = {}
    for r in rows:
        if r["session"] not in out or float(r["bicoherence_double"]) > float(out[r["session"]]["bicoherence_double"]):
            out[r["session"]] = r
    return out


def t_coupling() -> str:
    rows = _read("rec_coupling")
    out = []
    for p, r in strongest(rows).items():
        mine = [q for q in rows if q["session"] == p]
        null = max(float(q["largest_of_200_surrogates"]) for q in mine)
        n = sum(float(q["bicoherence_wl12"]) > null for q in mine)
        out.append([p, _n(r["frames"]), r["electrode"], _f(r["frequency_hz"]), f"{float(r['bicoherence_double']):.3f}", f"{float(r['bicoherence_wl12']):.3f}", r["gain"], f"{null:.4f}", f"{n} of 22"])
    return _table(["Session", "frames", "electrode", "Hz", "double", "12-bit engine", "gain", "largest surrogate of the person", "electrodes above it"], out)


def t_sleep() -> str:
    rows = _read("rec_sleep_bands")
    out = []
    for b, (lo, hi) in SLEEP_BANDS.items():
        d = np.array([float(r[f"{b}_db_wl12"]) - float(r[f"{b}_db_double"]) for r in rows])
        c = np.corrcoef([float(r[f"{b}_db_wl12"]) for r in rows], [float(r[f"{b}_db_double"]) for r in rows])[0, 1]
        out.append([f"{b}, {lo:g} to {hi:g} Hz", *(f"{_f(q, 2)} dB" for q in np.percentile(d, (5, 50, 95))), f"{c:.4f}"])
    return _table(["Band", "5th percentile", "median", "95th percentile", "correlation over the night"], out)


def t_fatigue() -> str:
    rows = [["double precision" if r["arithmetic"] == "double" else f"hardware model, {r['arithmetic'][2:]} bits", f"{_f(r['median_hz_at_start'])} Hz", f"{_f(r['hz_per_minute'])} Hz",
             f"{_f(r['correlation'], 2)}", f"{_f(r['mean_difference_hz'], 2)} Hz"] for r in _read("rec_fatigue_fit")]
    return _table(["Arithmetic", "median frequency at the start (fit)", "change per minute", "correlation with time", "mean difference to double"], rows)


def t_gestures() -> str:
    d = _read("rec_gestures")
    rows = []
    for a in dict.fromkeys(r["arithmetic"] for r in d):
        q = [r for r in d if r["arithmetic"] == a]
        acc = np.array([float(r["accuracy"]) for r in q])
        rows.append(["double precision" if a == "double" else f"hardware model, {a[2:]} bits", _pct(sum(int(r["correct"]) for r in q) / sum(int(r["windows_test"]) for r in q)),
                     f"{_pct(acc.min())} to {_pct(acc.max())}", _pct(np.mean([float(r["same_decision_as_double"]) for r in q]))])
    return _table(["Arithmetic", "decisions correct", "over the people", "same decision as double"], rows)


def t_heart() -> str:
    rows = [["double precision" if r["arithmetic"] == "double" else f"hardware model, {r['arithmetic'][2:]} bits", _f(r["mean_error_bpm"]), _f(r["largest_error_bpm"]), f"{r['within_5_bpm']} of {r['records']}"]
            for r in _read("rec_heart_rate_summary")]
    return _table(["Arithmetic", "mean error, beats per minute", "largest error", "records within 5 beats per minute"], rows)


def t_engine() -> str:
    d = by(_read("rec_bispectrum_sqnr"), "signal", "wl", "choice")
    sig = list(dict.fromkeys(k[0] for k in d))
    rows = []
    for s in sig:
        row = [s.upper()[:3] + "-" + s[3:]]
        for wl in ("10", "12", "14", "16"):
            hi = d[s, wl, "largest"]
            lo = d.get((s, wl, "none"), hi)
            row += [f"{_f(lo['sqnr_db'])} / {_f(hi['sqnr_db'])}"]
        rows.append(row + [d[s, "12", "largest"]["gain"]])
    return _table(["Signal", "10 bits, without / with gain", "12 bits", "14 bits", "16 bits", "gain at 12 bits"], rows)


def t_rtl() -> str:
    d = _read("rec_rtl")
    rows = []
    for top in ("bt_psd_top", "bt_bispectrum_top"):
        for wl in ("12", "16"):
            for g in (False, True):
                q = [r for r in d if r["top"] == top and r["wl"] == wl and (r["gain"] != "0") == g]
                if q:
                    c = [int(r["cycles_per_segment"]) for r in q]
                    rows.append([f"`{top}`", wl, "with" if g else ("" if top == "bt_psd_top" else "without"), len(q), _n(sum(int(r["words_checked"]) for r in q)),
                                 "none" if all(r["result"] == "PASS" for r in q) else "**some**", _n(min(c)) if min(c) == max(c) else f"{_n(min(c))} to {_n(max(c))}"])
    return _table(["Top level", "bits", "gain", "recorded signals", "output words compared", "different", "engine cycles per segment"], rows, ["---"] + ["---:"] * 6)


def t_resting() -> str:
    rows = [[r["session"], _f(r["alpha_db_code_276"]), r["blinks_code_276"], _f(r["alpha_db_code_277"]), r["blinks_code_277"]] for r in _read("rec_resting_blocks")]
    return _table(["Session", "code 276: alpha (dB)", "blinks in 78 s", "code 277: alpha (dB)", "blinks in 78 s"], rows)


def t_summary() -> str:
    s = by(_read("rec_sqnr"), "kind", "case")
    eyes = by(_read("rec_eyes_summary"), "arithmetic")
    im = _read("rec_imagery")
    acc = {a: np.mean([float(r["accuracy"]) for r in im if r["arithmetic"] == a]) for a in ("double", "wl10", "wl12")}
    best = strongest(_read("rec_coupling"))
    sleep = _read("rec_sleep_bands")
    corr = {b: np.corrcoef([float(r[f"{b}_db_wl12"]) for r in sleep], [float(r[f"{b}_db_double"]) for r in sleep])[0, 1] for b in ("delta", "sigma")}
    fat = by(_read("rec_fatigue_fit"), "arithmetic")
    ges = _read("rec_gestures")
    pooled = {a: sum(int(r["correct"]) for r in ges if r["arithmetic"] == a) / sum(int(r["windows_test"]) for r in ges if r["arithmetic"] == a) for a in ("double", "wl10", "wl12")}
    heart = by(_read("rec_heart_rate_summary"), "arithmetic")
    total = sum(int(r["records"]) for (k, c), r in s.items() if c == "hann_wl12")
    med = {w: [float(s[k, f"hann_wl{w}"]["median"]) for k in KINDS] for w in (10, 12)}
    merge = [float(s[k, "hann_merge"]["median"]) for k in KINDS]
    rows = [
        [f"Accuracy of the spectrum, {_n(total)} records", "EEG, EOG, EMG, ECG, sleep", f"{_f(min(merge))} to {_f(max(merge))} dB (six-tap merge in double precision)",
         f"{_f(min(med[12]))} to {_f(max(med[12]))} dB", f"{_f(min(med[10]))} to {_f(max(med[10]))} dB", "`fig55`"],
        ["Eyes closed or open, from 4.1 s of alpha rhythm", "biosignalsnotebooks", f"AUC {float(eyes['double']['auc']):.3f}", f"AUC {float(eyes['wl12']['auc']):.3f}", f"AUC {float(eyes['wl10']['auc']):.3f}", "`fig56`"],
        ["Which of four movements a person imagines", "BCI Competition IV 2a, nine people", _pct(acc["double"]) + " (chance 25 %)", _pct(acc["wl12"]), _pct(acc["wl10"]), "`fig57`"],
        ["Mu rhythm locked to its double (squared bicoherence of the strongest electrode)", "BCI Competition IV 2a, nine people",
         f"{min(float(r['bicoherence_double']) for r in best.values()):.3f} to {max(float(r['bicoherence_double']) for r in best.values()):.3f}, chance below 0.01",
         f"{min(float(r['bicoherence_wl12']) for r in best.values()):.3f} to {max(float(r['bicoherence_wl12']) for r in best.values()):.3f}", "", "`fig58`"],
        ["Slow waves and spindles through a night", "CAP Sleep Database", "reference", f"correlation {corr['delta']:.4f} and {corr['sigma']:.4f}", "", "`fig59`"],
        ["Median frequency of a muscle that tires", "biosignalsnotebooks", f"{_f(fat['double']['hz_per_minute'])} Hz per minute", f"{_f(fat['wl12']['hz_per_minute'])} Hz per minute", f"{_f(fat['wl10']['hz_per_minute'])} Hz per minute, 7.5 Hz too high", "`fig60`"],
        ["Which of eleven gestures a hand makes", "3DC data set, 21 people", _pct(pooled["double"]) + " (chance 9 %)", _pct(pooled["wl12"]), _pct(pooled["wl10"]), "`fig61`"],
        ["Heart rate from the spectrum, error against the annotated beats", "MIT-BIH Arrhythmia Database", f"{_f(heart['double']['mean_error_bpm'])} beats per minute", f"{_f(heart['wl12']['mean_error_bpm'])} beats per minute",
         f"fails in {int(heart['wl10']['records']) - int(heart['wl10']['within_5_bpm'])} of {heart['wl10']['records']} records", "`fig62`"],
    ]
    assert abs(float(fat["wl10"]["mean_difference_hz"]) - 7.5) < 0.05
    return _table(["Experiment", "Recordings", "Double precision", "12-bit hardware model", "10-bit hardware model", "Sheet"], rows, ["---", "---", "---:", "---:", "---:", "---"])


def t_command() -> str:
    """What the command ``btpsd`` says about the excerpt eeg3 (python/btpsd/cli.py)."""
    said = io.StringIO()
    with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(said):
        assert cli.main([str(R.DATA / "eeg3.hea"), "--lowest", "3", "--no-picture", "--out", out]) == 0
    lines = [ln for ln in said.getvalue().splitlines() if not ln.startswith("wrote")]
    return "```\n$ btpsd data/recordings/eeg3.hea --lowest 3\n" + "\n".join(lines) + "\n```\n"


def tables() -> dict[str, str]:
    return {n[2:]: f() for n, f in globals().items() if n.startswith("t_") and callable(f)}


def panels_block() -> str:
    """The large single plots of fig54 to fig63, from docs/figures/panels/manifest.json, one per row."""
    out = []
    for q in json.loads((ROOT / "docs" / "figures" / "panels" / "manifest.json").read_text(encoding="utf-8")):
        m = re.search(r"/fig(\d+)_", q["file"])
        if not m or not 54 <= int(m.group(1)) <= 63 or "paper_figures" in q["file"]:
            continue
        alt = html.escape(q["caption"].replace("`", ""))
        out.append(f"<img src=\"{q['file']}\" width=\"{q['width']}\" alt=\"{alt}\">\\\n{q['caption']}\n")
    return "\n".join(out)


def apply(text: str, tabs: dict[str, str], panels: str | None = None) -> str:
    text = MARK.sub(lambda m: m.group(1) + tabs[m.group(2)] + m.group(4), text)
    if panels is not None:
        text = PANELS.sub(lambda m: m.group(1) + "\n" + panels + "\n" + m.group(3), text)
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    tabs, stale = tables(), []
    for f in FILES:
        old = f.read_text(encoding="utf-8")
        new = apply(old, tabs, panels_block())
        if new != old:
            stale.append(f.relative_to(ROOT).as_posix())
            if not a.check:
                f.write_text(new, encoding="utf-8")
    print(("stale: " if a.check else "rewrote: ") + (", ".join(stale) or "nothing"))
    return 1 if a.check and stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
