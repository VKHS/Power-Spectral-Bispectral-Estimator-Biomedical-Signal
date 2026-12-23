"""``btpsd.analyse``, the readers of ``btpsd.files`` and the command ``btpsd``: what somebody uses on a signal of their own."""
import csv
import sys

import numpy as np
import pytest

from btpsd import analyse, bispectrum as B, cli, estimator as E, recordings as R, recstudy as S
from btpsd.files import open_signal
from test_demo import TEXT_FILES
from test_recordings import _edf


def test_density_is_that_of_scipy():
    from scipy import signal

    x = R.read_excerpt("eeg3").codes[:, 0] * 0.1
    for w in ("hann", "blackman"):
        s = analyse(x, 250, window=w)
        f, p = signal.welch(x - x.mean(), 250, signal.get_window(w, 1024), 1024, 512, detrend=False)
        assert np.allclose(s.f, f[:512]) and np.allclose(s.psd_exact[1:], p[1:512], rtol=1e-9)
        assert s.sqnr_db > 20 and np.isclose(s.psd.sum(), s.psd_exact.sum(), rtol=0.05)


@pytest.mark.parametrize("wl", [10, 12, 16])
def test_words_gain_and_bicoherence_are_those_of_the_models(wl):
    x = R.read_excerpt("eeg3").codes[:9000, 0].astype(float)
    y, _ = R.to_full_scale(x)
    s = analyse(x, 250, wl, size=32)
    r = E.psd_fixed(y, E.HwConfig(wl=wl))
    assert np.array_equal(s.words, r.P_int[:512]) and s.segments == r.S == 16
    assert s.gain == B.spectral_gain(y, B.BispecConfig(wl=wl)) and s.frames == 34
    f1, f2 = np.meshgrid(np.arange(32), np.arange(32), indexing="ij")
    sums = S.coupling_sums_fixed(y, B.BispecConfig(wl=wl, gain=s.gain), f1, f2)
    assert np.allclose(s.b2, S.bicoherence_from(*sums), atol=1e-12)


def test_long_records_are_worked_off_in_blocks():
    x = np.random.default_rng(15).standard_normal(512 * 300 + 77)  # more chunks and frames than one block
    y, _ = R.to_full_scale(x)
    s = analyse(x, 1000, size=16)
    assert np.array_equal(s.words, E.psd_fixed(y, E.HwConfig(wl=12)).P_int[:512]) and s.segments == 299
    f1, f2 = np.meshgrid(np.arange(16), np.arange(16), indexing="ij")
    assert np.allclose(s.b2, S.bicoherence_from(*S.coupling_sums_fixed(y, B.BispecConfig(wl=12, gain=s.gain), f1, f2)), atol=1e-12)
    assert 0.02 < np.mean((s.b2 > s.limit())[2:, 2:][np.tril_indices(14)]) < 0.09  # white noise exceeds the 5 % level in 5 % of the pairs


def test_waves_in_step_are_told_from_waves_out_of_step():
    for locked in (True, False):
        s = analyse(cli.demo_signal(locked), 128)
        assert sorted(round(f) for f, _ in s.peaks(3)) == [6, 10, 16]  # the power spectra agree
        p = s.pairs(1)[0]
        assert (p["b2"] > p["limit_plane"]) is locked
        if locked:
            assert (p["f1"], p["f2"], p["sum"]) == (10, 6, 16) and p["b2"] > 0.95
    s = analyse(R.read_excerpt("eeg3").codes[:, 0], 250)
    p = s.pairs(1, lowest=3)[0]  # the mu rhythm and its double
    assert 11 < p["f2"] <= p["f1"] < 12 and p["b2"] > p["limit_plane"] > p["limit_pair"]


def test_wrong_input_is_refused():
    for x in (np.zeros(5000), np.arange(1000.0), np.full(5000, np.nan)):
        with pytest.raises(ValueError):
            analyse(x, 100)
    with pytest.raises(ValueError):
        analyse(np.random.default_rng(0).standard_normal(5000), 100, size=200)


@pytest.mark.parametrize("text, rate, names, first", TEXT_FILES)
def test_text_files_are_read_as_in_the_browser(tmp_path, text, rate, names, first):
    (tmp_path / "x.csv").write_text(text, encoding="utf-8")
    got = open_signal(tmp_path / "x.csv")
    assert [c.name for c in got] == [n.replace("Column", "column") for n in names] and all(c.fs == rate for c in got)
    assert got[0].read().tolist() == first


def test_other_files(tmp_path):
    from scipy.io import wavfile

    x = np.random.default_rng(16).integers(-3000, 3000, (300, 2))
    np.save(tmp_path / "x.npy", x.T)
    wavfile.write(tmp_path / "x.wav", 1000, x.astype(np.int16))
    (tmp_path / "x.edf").write_bytes(_edf(("C4-A1", "Fp2-F4"), 100, 500, 20000, x))
    for name, fs, scale in (("x.npy", 0, 1), ("x.wav", 1000, 1), ("x.edf", 100, 0.025)):
        got = open_signal(tmp_path / name)
        assert got[1].fs == fs and np.allclose([c.read() for c in got], x.T * scale), name
    rec = open_signal(R.DATA / "100.hea")
    assert [c.name for c in rec] == ["MLII", "V5"] and rec[0].unit == "mV" and rec[0].fs == 360
    (tmp_path / "words.txt").write_text("nothing here\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no column of numbers"):
        open_signal(tmp_path / "words.txt")


def test_the_command(tmp_path, capsys):
    assert cli.main([str(R.DATA / "eeg3.hea"), "--lowest", "3", "--out", str(tmp_path)]) == 0
    said = capsys.readouterr().out
    assert "11.23 + 11.72 = 22.95 Hz" in said and "0.55, noise below 0.53: in step" in said and "24.6 dB" in said
    assert (tmp_path / "eeg3.png").stat().st_size > 50000
    with open(tmp_path / "eeg3_spectrum.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rec = R.read_excerpt("eeg3")
    x = rec.codes[:, 0] * rec.lsb[0]
    assert [int(r["word"]) for r in rows] == analyse(x, 250).words.tolist()
    with open(tmp_path / "eeg3_bispectrum.csv", encoding="utf-8") as f:
        assert len(list(csv.reader(f))) == 1 + sum(range(1, 63))


def test_the_command_explains_what_is_wrong(tmp_path, capsys):
    (tmp_path / "x.csv").write_text("\n".join(map(str, np.random.default_rng(1).standard_normal(3000))), encoding="utf-8")
    for args, words in ((["x.csv"], "--fs"), (["x.csv", "--fs", "100", "--channel", "Cz"], "there is no channel 'Cz'"),
                        (["x.csv", "--fs", "100", "--to", "5"], "at least 1024 samples"), (["missing.csv"], "missing.csv")):
        assert cli.main([str(tmp_path / args[0]), *args[1:]]) == 1 and words in capsys.readouterr().err
    assert cli.main([str(tmp_path / "x.csv"), "--list"]) == 0 and "3000 samples" in capsys.readouterr().out
    assert cli.main([str(tmp_path / "x.csv"), "--fs", "100", "--every", "2", "--no-picture", "--out", str(tmp_path / "new")]) == 0
    assert sorted(p.name for p in (tmp_path / "new").iterdir()) == ["x_bispectrum.csv", "x_spectrum.csv"]


def test_a_signal_without_a_picture_library(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "btpsd.picture", None)
    assert cli.main(["--demo", "--out", str(tmp_path)]) == 0 and "matplotlib is not installed" in capsys.readouterr().out
