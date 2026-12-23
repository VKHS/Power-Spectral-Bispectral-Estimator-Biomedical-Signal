"""Cut the excerpts of ``data/recordings`` out of the complete files (once; needs h5py for the ``bsnb`` files).

    python python/scripts/fetch_recordings.py bci2a cap mitdb bsnb
    python python/scripts/cut_recordings.py            # write the excerpts and excerpts.json
    python python/scripts/cut_recordings.py --check    # compare the stored excerpts with the complete files

An excerpt holds consecutive words of the converter, unchanged except that the middle of the converter's range becomes
zero.  It is stored in the WFDB format of PhysioNet, so the tools of PhysioNet open it as well.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys

import numpy as np

import _common  # noqa: F401  (path to the package)

from btpsd import recordings as R

CHUNK = 512
#: opening and closing of the eyes in the channel that the subject's marker wrote (its two levels are 22018 and 53962)
EYE_MARKER = 32768 + 3000


def bsnb(name: str, channel: str) -> np.ndarray:
    import h5py

    with h5py.File(R.download_dir() / "bsnb" / name, "r") as f:
        return f[next(iter(f))]["raw"][channel][:].ravel().astype(np.int64)


def block(rec: R.Recording, code: int, skip: int) -> int:
    return next(s for s, c, _ in rec.events if c == code) + skip


def cut() -> dict[str, dict]:
    """Name -> description, samples and header fields of every excerpt."""
    s2a = {k: R.read_bci2a(R.download_dir() / "bci2a" / f"{k}.npz") for k in ("A01T", "A05T", "A07T", "A09T")}
    run1 = [s for s, c, _ in s2a["A09T"].events if c == 32766][3]  # after the two resting blocks and the eye movements
    out: dict[str, dict] = {}

    def add(name, source, file, channel, start, codes, fs, gain, unit, bits, what, events=()):
        out[name] = dict(source=source, file=file, channel=channel, first_sample=int(start), samples=len(codes), fs_hz=fs,
                         converter_bits=bits, unit=unit, what=what, events=[list(e) for e in events], _codes=np.asarray(codes),
                         _gain=gain)

    for name, key, ch, start, n, what in (
            ("eeg1", "A01T", "Pz", block(s2a["A01T"], 276, 250), 8, "EEG over the parietal midline, at rest"),
            ("eeg2", "A07T", "POz", block(s2a["A07T"], 276, 250), 8, "EEG over the back of the head, at rest"),
            ("eeg3", "A09T", "C3", run1 + 100, 38, "EEG over the left motor cortex, first run of the task: mu rhythm"),
            ("eog1", "A01T", "EOG-left", block(s2a["A01T"], 1072, 4000), 8, "EOG, eye movements on request"),
            ("eog2", "A05T", "EOG-central", block(s2a["A05T"], 1072, 4000), 8, "EOG, eye movements on request"),
            ("eog3", "A07T", "EOG-right", block(s2a["A07T"], 1072, 4000), 8, "EOG, eye movements on request")):
        c = s2a[key].channel(ch)[start:start + n * CHUNK]
        assert c.min() > -32768 and len(c) == n * CHUNK
        add(name, "bci2a", f"{key}.npz", ch, start, c, 250, 4096 / (2000 if ch.startswith("EOG") else 200), "uV", 12, what)

    fatigue = bsnb("emg_fatigue.h5", "channel_2") - 2048
    add("emg_fatigue", "bsnb", "emg_fatigue.h5", "CH2", 0, fatigue, 1000, 4096 / 3.0, "mV", 12,
        "surface EMG of a biceps that flexes and extends 30 times until it tires (complete recording)")
    bursts = bsnb("emg_bursts.h5", "channel_3") - 32768
    for name, x, start, file, ch, bits, what in (
            ("emg1", fatigue, 4900, "emg_fatigue.h5", "CH2", 12, "surface EMG, second contraction of 30"),
            ("emg2", fatigue, 117450, "emg_fatigue.h5", "CH2", 12, "surface EMG, last contraction of 30, the muscle is tired"),
            ("emg3", bursts, 15900, "emg_bursts.h5", "CH3", 16, "surface EMG, one burst")):
        add(name, "bsnb", file, ch, start, x[start:start + 8 * CHUNK], 1000, 2.0 ** bits / 3.0, "mV", bits, what)
    marker = bsnb("eeg_sample_closed_open_eyes.h5", "channel_5") > EYE_MARKER
    turns = np.flatnonzero(np.diff(marker.astype(int))) + 1
    events = [(0, "closed")] + [(int(t), "open" if marker[t] else "closed") for t in turns]
    add("eeg_eyes", "bsnb", "eeg_sample_closed_open_eyes.h5", "CH1", 0, bsnb("eeg_sample_closed_open_eyes.h5", "channel_1") - 32768,
        1000, 65536 * 0.041990 / 3.0, "uV", 16, "EEG while the eyes are closed and open in turn (complete recording)", events)
    ecg = R.read_wfdb(R.download_dir() / "mitdb" / "100")
    add("ecg1", "mitdb", "100.dat", "MLII", 0, ecg.codes[:8 * CHUNK, 0], 360, 200, "mV", 11, "ECG, lead II, the first 14 heartbeats")
    cap = R.read_edf(R.download_dir() / "cap" / "n16.edf")
    start = int(0.8 * 3600 * cap.fs)
    add("sleep1", "cap", "n16.edf", "C4-A1", start, cap.channel("C4-A1")[start:start + 60 * CHUNK], 100, 1 / cap.lsb[4], "uV", 16,
        "EEG in the first deep sleep of the night")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    table = cut()
    if a.check:
        bad = [n for n, d in table.items() if not np.array_equal(R.read_excerpt(n).codes[:, 0], d["_codes"])]
        same = all((R.DATA / f).read_bytes() == (R.download_dir() / "mitdb" / f).read_bytes() for f in ("100.hea", "100.dat", "100.atr"))
        print(f"{len(table) - len(bad)} of {len(table)} excerpts equal the complete files" + (f"; not: {bad}" if bad else "")
              + ("; record 100 is unchanged" if same else "; record 100 DIFFERS"))
        return 1 if bad or not same else 0
    for name, d in table.items():
        s = R.SOURCES[d["source"]]
        last = d["first_sample"] + d["samples"] - 1
        R.write_wfdb(R.DATA / name, d["fs_hz"], d.pop("_codes"), d.pop("_gain"), d["unit"], d["converter_bits"],
                     f"{d['channel']}",
                     [d["what"], f"samples {d['first_sample']} to {last} of {d['file']}", f"source: {s.title}", f"licence: {s.licence}",
                      f"reference: {s.reference}" + (f", doi:{s.doi}" if s.doi else "")])
    (R.DATA / "excerpts.json").write_text(json.dumps(table, indent=1) + "\n", encoding="utf-8")
    for f in ("100.hea", "100.dat", "100.atr"):
        shutil.copyfile(R.download_dir() / "mitdb" / f, R.DATA / f)
    print(f"wrote {len(table)} excerpts and record 100 to {R.DATA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
