"""Public recordings: the readers, the way into the estimator, the analysis on signals with a known answer, the gain of the
bispectrum engine, and the tables, sheets and pages made from the results (docs/RECORDINGS.md)."""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from btpsd import bispectrum as B
from btpsd import estimator as E
from btpsd import recordings as R
from btpsd import recstudy as S
from btpsd.metrics import snr_complex_db

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import make_recording_tables as T  # noqa: E402
import run_recordings as X  # noqa: E402

GUIDE = (ROOT / "docs" / "RECORDINGS.md").read_text(encoding="utf-8")


def rows(name):
    with open(ROOT / "results" / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------------------------------------------
# files and readers
# ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", [*R.excerpts(), "100"])
def test_a_record_matches_its_header_and_its_description(name):
    rec = R.read_wfdb(R.DATA / name)  # checks the first word and the sum of every signal
    if name == "100":
        assert rec.codes.shape == (650000, 2) and rec.labels == ("MLII", "V5") and rec.fs == 360 and rec.unit == "mV"
        return
    d = R.excerpts()[name]
    assert rec.codes.shape == (d["samples"], 1) and rec.fs == d["fs_hz"] and rec.unit == d["unit"] and rec.labels == (d["channel"],)
    half = 1 << (d["converter_bits"] - 1)
    assert -half <= rec.codes.min() and rec.codes.max() < half
    head = (R.DATA / f"{name}.hea").read_text(encoding="utf-8")
    source = R.SOURCES[d["source"]]
    assert f"licence: {source.licence}" in head and source.title in head and d["file"] in head
    assert d["file"] in source.files


def test_a_changed_sample_is_noticed(tmp_path):
    for ext in (".hea", ".dat"):
        (tmp_path / f"eeg1{ext}").write_bytes((R.DATA / f"eeg1{ext}").read_bytes())
    R.read_wfdb(tmp_path / "eeg1")
    b = bytearray((tmp_path / "eeg1.dat").read_bytes())
    b[4000] ^= 1
    (tmp_path / "eeg1.dat").write_bytes(b)
    with pytest.raises(ValueError, match="header"):
        R.read_wfdb(tmp_path / "eeg1")


def test_the_heartbeats_of_record_100():
    b = R.read_wfdb_beats(R.DATA / "100.atr")
    assert len(b) == 2273 and list(b[:5]) == [77, 370, 662, 946, 1231] and b[-1] == 649991 and np.all(np.diff(b) > 100)
    x = R.read_wfdb(R.DATA / "100").codes[:, 0]
    near = np.array([x[max(k - 20, 0):k + 21].max() for k in b])  # every beat stands on an R wave
    assert np.mean(near > np.percentile(x, 98)) > 0.99


def test_format_212_and_the_annotation_codes(tmp_path):
    x = np.array([[0, -1], [2047, -2048], [5, 1000], [-7, 3]])
    raw = bytearray()
    for a, b in x & 0xFFF:
        raw += bytes([a & 0xFF, (a >> 8) | ((b >> 8) << 4), b & 0xFF])
    (tmp_path / "t.dat").write_bytes(raw)
    s = [int(v) for v in ((x.sum(axis=0) + 32768) % 65536 - 32768)]
    (tmp_path / "t.hea").write_text(f"# note\nt 2 100 4\nt.dat 212 200(1)/uV 12 0 0 {s[0]} 0 one\n\nt.dat 212 100 12 5 -1 {s[1]} 0 two leads\n", encoding="utf-8")
    r = R.read_wfdb(tmp_path / "t")
    assert np.array_equal(r.codes, x - [1, 5]) and r.labels == ("one", "two leads") and list(r.lsb) == [1 / 200, 1 / 100]
    words = [(1 << 10) | 77, (59 << 10), 1, 5, (28 << 10) | 3, (5 << 10) | 100, (63 << 10) | 3, 0x4141, 0x41, (1 << 10) | 1, 0]
    (tmp_path / "t.atr").write_bytes(np.array(words, dtype="<u2").tobytes())
    assert list(R.read_wfdb_beats(tmp_path / "t.atr")) == [77, 77 + 65541 + 3 + 100, 77 + 65541 + 3 + 101]  # a skip, a note, a sign that is no beat


def test_write_wfdb_comes_back(tmp_path):
    x = np.array([-32768, 32767, 0, 5, -5])
    R.write_wfdb(tmp_path / "w", 250, x, 20.48, "uV", 16, "Cz", ["a note"])
    r = R.read_wfdb(tmp_path / "w")
    assert np.array_equal(r.codes[:, 0], x) and r.unit == "uV" and r.lsb[0] == 1 / 20.48 and r.labels == ("Cz",)
    with pytest.raises(ValueError):
        R.write_wfdb(tmp_path / "v", 250, [40000], 1, "uV", 16, "Cz")


def _edf(labels, fs, phys, dig, samples) -> bytes:
    ns, n = len(labels), samples.shape[0] // fs
    h = "0".ljust(8) + "x".ljust(80) * 2 + "01.01.0100.00.00" + str(256 * (ns + 1)).ljust(8) + " " * 44 + str(n).ljust(8) + "1".ljust(8) + str(ns).ljust(4)
    for width, vals in ((16, labels), (80, [""] * ns), (8, ["uV"] * ns), (8, [-phys] * ns), (8, [phys] * ns), (8, [-dig] * ns), (8, [dig] * ns), (80, [""] * ns),
                        (8, [fs] * ns), (32, [""] * ns)):
        h += "".join(str(v).ljust(width) for v in vals)
    return h.encode("ascii") + samples.reshape(n, fs, ns).transpose(0, 2, 1).astype("<i2").tobytes()


def test_read_edf(tmp_path):
    x = np.random.default_rng(0).integers(-3000, 3000, (300, 2))
    (tmp_path / "t.edf").write_bytes(_edf(("C4-A1", "Fp2-F4"), 100, 500, 20000, x))
    r = R.read_edf(tmp_path / "t.edf")
    assert np.array_equal(r.codes, x) and r.labels == ("C4-A1", "Fp2-F4") and r.fs == 100 and np.allclose(r.lsb, 0.025)
    assert np.array_equal(r.channel("Fp2-F4"), x[:, 1])


def test_read_bci2a_returns_the_converter_words(tmp_path):
    rng = np.random.default_rng(1)
    w = rng.integers(-2048, 2048, (900, 25)).astype(float)
    s = w * np.array([200 / 4096] * 22 + [2000 / 4096] * 3)
    s[300:400] = [-1600.0] * 22 + [-16000.0] * 3  # how missing samples are stored
    np.savez(tmp_path / "s.npz", s=s, etyp=np.array([[32766], [768], [769]]), epos=np.array([[1], [401], [901]]), edur=np.array([[0], [1875], [313]]))
    r = R.read_bci2a(tmp_path / "s.npz")
    ok = np.r_[0:300, 400:900]
    assert np.array_equal(r.codes[ok], w[ok]) and np.all(r.codes[300:400] == -32768)
    assert r.events == [(0, 32766, 0), (400, 768, 1875), (900, 769, 313)] and len(r.labels) == 25 and r.fs == 250
    np.savez(tmp_path / "t.npz", s=s + 0.01, etyp=np.zeros((1, 1)), epos=np.zeros((1, 1)), edur=np.zeros((1, 1)))
    with pytest.raises(ValueError, match="grid"):
        R.read_bci2a(tmp_path / "t.npz")


def test_the_source_list():
    assert set(R.SOURCES) == {"bci2a", "cap", "mitdb", "bsnb", "emg3dc"}
    for s in R.SOURCES.values():
        for address in (s.base, *s.also):  # a fixed version, by its commit or by the version of the database
            assert re.fullmatch(r"https://raw\.githubusercontent\.com/[\w-]+/[\w-]+/[0-9a-f]{40}/.*|https://physionet\.org/files/\w+/1\.0\.0/", address), address
        assert s.files and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in s.files.values())
    assert len(R.SOURCES["bci2a"].files) == 18 and len(R.SOURCES["emg3dc"].files) == 22
    for f in ("100.hea", "100.dat", "100.atr"):  # these are part of the repository, unchanged
        assert R.sha256(R.DATA / f) == R.SOURCES["mitdb"].files[f]
    same = [k for k, v in R.SOURCES["emg3dc"].files.items() if list(R.SOURCES["emg3dc"].files.values()).count(v) > 1]
    assert same == ["Participant19", "Participant21"] and X.SAME_AS_19 == 21


def test_fetching_checks_the_content(tmp_path, monkeypatch, capsys):
    import fetch_recordings as F

    monkeypatch.setenv("PSBE_RECORDINGS", str(tmp_path))
    s = R.SOURCES["mitdb"]
    files = {f: (R.DATA / f).read_bytes() for f in ("100.hea", "100.dat", "100.atr")}
    listed = "".join(f"{h} {f}\n" for f, h in s.files.items()).encode() + b"0" * 64 + b" 101.dat\n"
    web = {**{s.base + f: b for f, b in files.items()}, s.official: listed}
    asked = []

    def get(url):
        asked.append(url)
        if url not in web:
            raise RuntimeError(f"no answer from {url}")
        return web[url]

    monkeypatch.setattr(F, "get", get)
    assert F.main(["mitdb"]) == 0 and len(asked) == 4 and (tmp_path / "mitdb" / "100.dat").read_bytes() == files["100.dat"]
    assert "100.hea, 100.dat, 100.atr have the checksums that their owner publishes" in capsys.readouterr().out
    assert F.main(["mitdb"]) == 0 and len(asked) == 5  # present and intact: only the published list is read again
    # the first address has another file: the second one is asked
    (tmp_path / "mitdb" / "100.atr").write_bytes(b"x")
    web[s.base + "100.atr"], web[s.also[0] + "100.atr"] = b"y", files["100.atr"]
    assert F.main(["mitdb"]) == 0 and (tmp_path / "mitdb" / "100.atr").read_bytes() == files["100.atr"]
    # nobody has it: an error, and what does not match is not written
    (tmp_path / "mitdb" / "100.atr").write_bytes(b"x")
    del web[s.also[0] + "100.atr"]
    with pytest.raises(RuntimeError, match="(?s)SHA-256 differs.*no answer"):
        F.main(["mitdb"])
    assert (tmp_path / "mitdb" / "100.atr").read_bytes() == b"x"
    # the owner publishes another checksum: an error; no list at all: a remark
    web[s.base + "100.atr"], web[s.official] = files["100.atr"], listed.replace(s.files["100.dat"].encode(), b"1" * 64)
    with pytest.raises(RuntimeError, match="100.dat differ from"):
        F.main(["mitdb"])
    del web[s.official]
    capsys.readouterr()
    assert F.main(["mitdb"]) == 0 and "could not be read" in capsys.readouterr().out
    assert set(F.SMALL) <= set(R.SOURCES) and all(set(v) <= set(R.SOURCES[k].files) for k, v in F.SMALL.items())
    assert len(F.members(R.SOURCES["emg3dc"], "Participant3")) == 88


# ---------------------------------------------------------------------------------------------------------------
# into the estimator
# ---------------------------------------------------------------------------------------------------------------
def test_to_full_scale_is_a_subtraction_and_a_shift():
    c = np.array([[5, 7, 9, 3], [2047, -2048, 0, 1], [0, 0, 0, 0], [1, -1, 1, -1]])
    x, k = R.to_full_scale(c)
    assert np.array_equal(x, (c - c.mean(axis=1, keepdims=True)) * np.exp2(k)[:, None])
    peak = np.abs(x).max(axis=1)
    assert np.all((peak[[0, 1, 3]] >= 0.5) & (peak[[0, 1, 3]] < 1)) and peak[2] == 0 and k.dtype.kind == "i"


def test_records_and_decimate4():
    x = np.arange(5000)
    assert R.records(x, 2).shape == (4, 1024) and R.records(x, 2, start=10)[1, 0] == 1034
    assert R.records(np.zeros((5000, 3)), 4).shape == (2, 2048, 3)
    assert list(S.decimate4(np.arange(10))) == [6, 22]


@pytest.mark.parametrize("window, wl, rounding", [("hann", 12, "round"), ("blackman", 10, "trunc"), ("rect", 16, "round"), ("hamming", 8, "round")])
def test_many_records_give_what_single_ones_give(window, wl, rounding):
    x = np.random.default_rng(3).uniform(-1, 1, (70, 512 * 4 + 100))  # more records than one pass takes
    cfg = E.HwConfig(wl=wl, window=window, rounding=rounding)
    P, f = E.psd_fixed_many(x, cfg)
    for i in (0, 1, 62, 63, 64, 69):
        r = E.psd_fixed(x[i], cfg)
        assert np.array_equal(P[i], r.P_int) and np.allclose(P[i] * f, r.to_float(), rtol=1e-14)
    assert np.allclose(E.psd_exact_many(x[:3], window), [E.psd_exact_welch(v, window) for v in x[:3]], rtol=1e-12)
    for fn in (E.psd_fixed_many, E.psd_exact_many):
        with pytest.raises(ValueError):
            fn(x[:, :900])


# ---------------------------------------------------------------------------------------------------------------
# analysis on signals with a known answer
# ---------------------------------------------------------------------------------------------------------------
def test_band_power_covers_every_bin_once():
    P = np.arange(1024.0)
    f = S.freqs(250.0)
    assert S.band_power(P, 250.0, 8, 13) == P[(f >= 8) & (f < 13)].sum()
    edges = (0.0, 0.5, 4.0, 8.0, 11.0, 16.0, 30.0, 125.0)
    assert sum(S.band_power(P, 250.0, a, b) for a, b in zip(edges, edges[1:])) == P[:512].sum()


def test_median_frequency_of_a_flat_and_of_a_narrow_spectrum():
    f = S.freqs(1000.0)
    flat = ((f >= 20) & (f < 450)).astype(float)
    assert abs(S.median_frequency(flat, 1000.0)[0] - 235) < 1.0
    line = np.zeros(1024)
    line[82] = 1.0
    assert abs(S.median_frequency(line, 1000.0)[0] - f[82]) < 0.5
    two = np.stack([line, flat])
    assert np.allclose(S.median_frequency(two, 1000.0), [S.median_frequency(line, 1000.0)[0], S.median_frequency(flat, 1000.0)[0]])


@pytest.mark.parametrize("bpm", [48.0, 72.0, 95.0, 140.0])
def test_heart_rate_of_a_pulse_train(bpm):
    t = np.arange(2048) / 90.0
    phase = (t * bpm / 60) % 1.0
    x = np.exp(-0.5 * ((phase - 0.5) * 60 / bpm / 0.012) ** 2)
    P = E.psd_exact_many((x - x.mean())[None])
    assert abs(S.heart_rate(P, 90.0)[0] - bpm) < 1.0


def test_contractions_are_found():
    rng = np.random.default_rng(5)
    x = rng.standard_normal(20000)
    for a in (3000, 9000, 15000):
        x[a:a + 2500] *= 30
    spans = S.contractions(x, 1000.0)
    assert len(spans) == 3 and all(abs(a - t) < 200 and abs(b - t - 2500) < 200 for (a, b), t in zip(spans, (3000, 9000, 15000)))


def test_lda_kappa_and_auc():
    rng = np.random.default_rng(6)
    y = np.repeat([0, 1, 2], 60)
    m = np.eye(3)[:, [0, 1, 2]] * 4
    x = m[y] @ np.eye(3, 40) + rng.standard_normal((180, 40))
    z = S.lda(x[::2], y[::2], x[1::2])
    assert np.mean(z == y[1::2]) > 0.95
    C = np.array([[20, 5], [10, 15]])
    assert abs(S.kappa(C) - 0.4) < 1e-12 and S.kappa(np.diag([3, 4, 5])) == 1.0
    assert S.auc([3, 4, 5], [1, 2, 3]) == pytest.approx(8.5 / 9) and S.auc([1], [1]) == 0.5
    V = S.shrinkage_covariance(rng.standard_normal((30, 50)))
    assert np.linalg.eigvalsh(V).min() > 0  # invertible although there are fewer rows than columns


def test_coupling_and_its_level():
    rng = np.random.default_rng(7)
    fs, n = 250.0, 512 * 60
    t = np.arange(n) / fs
    noise = rng.standard_normal(n)
    drift = 2 * np.pi * 11.0 * t + np.cumsum(rng.standard_normal(n)) * 0.08  # an 11 Hz rhythm whose phase wanders
    other = 2 * np.pi * 22.0 * t + np.cumsum(rng.standard_normal(n)) * 0.16
    f = np.arange(17, 28)
    level = S.bicoherence_level(119, len(f))
    out = []
    for second in (2 * drift + 1.0, other):  # its double, locked; an independent rhythm at the same place
        x, _ = R.to_full_scale(np.cos(drift) + 0.4 * np.cos(second) + 0.5 * noise)
        F = S.frame_spectra(x)
        b = S.bicoherence_from(*S.coupling_sums(F, f, f))
        cfg = B.BispecConfig(wl=12)
        h = S.bicoherence_from(*S.coupling_sums_fixed(x, B.BispecConfig(wl=12, gain=B.spectral_gain(x, cfg)), f, f))
        assert np.max(np.abs(b - h)) < 0.03
        out.append(b.max())
    assert out[0] > 0.5 > 4 * level and out[1] < 4 * level


def test_the_noise_level_of_the_bicoherence():
    """Noise without coupling exceeds the level about as often as it says, one point and several."""
    rng = np.random.default_rng(8)
    x = rng.standard_normal((400, 512 * 20))
    f = np.array([20, 40, 60])
    b = np.array([S.bicoherence_from(*S.coupling_sums(S.frame_spectra(v), f, f)) for v in x])
    assert 0.02 < np.mean(b[:, 0] > S.bicoherence_level(39)) < 0.09
    assert 0.02 < np.mean(b.max(axis=1) > S.bicoherence_level(39, 3)) < 0.09


def test_blinks_and_scalp_map():
    fs = 250.0
    x = np.random.default_rng(9).standard_normal(5000) * 5
    for c in (1000, 2200, 4000):
        x += 250 * np.exp(-0.5 * ((np.arange(5000) - c) / 18.0) ** 2)
    assert S.blinks(x, fs) == 3
    xy = np.array([R.HEAD_2A[e] for e in R.EEG_2A])
    assert len(set(map(tuple, xy))) == 22 and np.allclose(R.HEAD_2A["C3"], (-R.HEAD_2A["C4"][0], 0)) and R.HEAD_2A["Fz"][1] > 0 > R.HEAD_2A["POz"][1]
    v = 1 + 2 * xy[:, 0] - xy[:, 1]  # a plane comes back exactly, and the map passes through its points
    Z = S.scalp_map(xy, v, 21)
    g = np.linspace(-1, 1, 21)
    X2, Y2 = np.meshgrid(g, g)
    ok = ~np.isnan(Z)
    assert np.allclose(Z[ok], (1 + 2 * X2 - Y2)[ok], atol=1e-9) and ok.sum() == np.sum(X2**2 + Y2**2 <= 1)
    w = np.random.default_rng(10).standard_normal(22)
    Z = S.scalp_map(xy, w, 11)  # the grid of 0.2 holds every electrode
    assert np.allclose([Z[int(round((y + 1) / 0.2)), int(round((x_ + 1) / 0.2))] for x_, y in xy], w, atol=1e-9)


# ---------------------------------------------------------------------------------------------------------------
# the gain of the bispectrum engine
# ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("window", ["hann", "rect", "blackman"])
def test_the_gain_scales_the_words_and_never_saturates_them(window):
    x, _ = R.to_full_scale(R.read_excerpt("eeg3").codes[:4096, 0])
    base = B.BispecConfig(wl=12, max_bin=32, window=window)
    g = B.spectral_gain(x, base)
    assert g >= 2
    a = np.concatenate(B._windowed_spectra(x, base))
    b = np.concatenate(B._windowed_spectra(x, B.BispecConfig(wl=12, max_bin=32, window=window, gain=g)))
    assert np.abs(b).max() < 2047 and np.max(np.abs(b / 2.0**g - a)) <= 0.5 + 1e-12  # the same spectrum with g more bits
    assert np.abs(b).max() * 2 > 2047 or g == base.win_frac - 1  # one more would leave the range
    ref = B.bispectrum_direct(x, L=512, hop=256, nfft=512, max_bin=32, window=window)
    q = []
    for gain in (0, g):
        re, im, s, sh = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=32, window=window, gain=gain))
        q.append(snr_complex_db(ref, B.bispectrum_hw_to_float(re, im, 12, s, sh, gain)))
    assert q[1] > q[0] + 10


def test_the_gain_is_off_by_default_and_checked():
    x, _ = R.to_full_scale(R.read_excerpt("eog1").codes[:, 0])
    a, b = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=16)), B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=16, gain=0))
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    for g in (-1, 10):
        with pytest.raises(ValueError):
            B.bispectrum_fixed(x, B.BispecConfig(wl=12, gain=g))
    engine, top = ((ROOT / "rtl" / f).read_text(encoding="utf-8") for f in ("bispectrum_engine.v", "bt_bispectrum_top.v"))
    assert re.search(r"parameter GAIN\s*= 0,", engine) and re.search(r"parameter GAIN\s*= 0,", top) and ".GAIN(GAIN)" in top


# ---------------------------------------------------------------------------------------------------------------
# results
# ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["eyes", "fatigue", "heart", "engine"])
def test_experiments_on_the_excerpts_give_the_stored_tables(name):
    for table in X.EXPERIMENTS[name](False, None):
        assert X.differences(*table) == []


def test_differences_are_noticed():
    head, stored = ["k", "a", "n"], rows("rec_eyes_summary")
    assert X.differences("rec_eyes_summary.csv", head, [], 1)
    name, head, table, keys = X.exp_eyes(False, None)[2]
    assert X.differences(name, head, table, keys) == [] and len(stored) == len(table)
    changed = [list(r) for r in table]
    changed[1][3] = float(changed[1][3]) + 0.1
    assert len(X.differences(name, head, changed, keys)) == 1
    changed[1][0] = "wl11"
    assert "no stored row" in X.differences(name, head, changed, keys)[0]


def test_provenance_names_every_table():
    prov = json.loads((ROOT / "results" / "rec_provenance.json").read_text(encoding="utf-8"))
    files = {p.name: R.sha256(p) for p in (ROOT / "results").glob("rec_*.csv")}
    assert prov["files"] == files and len(files) == 22
    assert {k: v["files"] for k, v in prov["sources"].items()} == {k: s.files for k, s in R.SOURCES.items()}
    listed = (ROOT / "results" / "README.md").read_text(encoding="utf-8")
    assert all(f"`{f}`" in listed for f in files)


def test_every_simulation_on_a_recording_passed():
    import run_recordings_rtl as V

    got = rows("rec_rtl")
    assert len(got) == len(V.runs()) == 26 and all(r["result"] == "PASS" and r["words_checked"] == "1024" for r in got)
    want = {("bt_psd_top" if r.kind == "psd" else "bt_bispectrum_top", r.signal, str(r.wl), r.gain == "largest", str(r.chunks)) for r in V.runs()}
    assert {(r["top"], r["signal"], r["wl"], r["gain"] != "0", r["chunks"]) for r in got} == want
    for r in got:  # the clock cycles of the bispectrum engine do not depend on the gain
        assert r["top"] == "bt_psd_top" or r["cycles_per_segment"] == "5219"


def test_what_the_results_show():
    """The statements of the guide's summary, as inequalities on the tables."""
    s = {(r["kind"], r["case"]): float(r["median"]) for r in rows("rec_sqnr")}
    for k in T.KINDS:
        assert s[k, "hann_merge"] - s[k, "hann_wl12"] < 1.2 and abs(s[k, "hann_merge"] - s[k, "hann_wl16"]) < 0.1
        assert s[k, "hann_wl12"] - s[k, "hann_wl10"] > 3
    im = rows("rec_imagery")
    acc = {a: np.mean([float(r["accuracy"]) for r in im if r["arithmetic"] == a]) for a in ("double", "wl8", "wl12")}
    assert acc["double"] - acc["wl12"] < 0.02 and acc["wl12"] > 0.55 and acc["wl8"] < 0.5
    for r in T.strongest(rows("rec_coupling")).values():
        null = max(float(q["largest_of_200_surrogates"]) for q in rows("rec_coupling") if q["session"] == r["session"])
        assert float(r["bicoherence_wl12"]) > 2.5 * null and float(r["bicoherence_double"]) > 2.5 * null
    heart = {r["arithmetic"]: r for r in rows("rec_heart_rate_summary")}
    assert heart["wl12"]["within_5_bpm"] == heart["double"]["within_5_bpm"] == "79" and int(heart["wl10"]["within_5_bpm"]) < 40


# ---------------------------------------------------------------------------------------------------------------
# pages, tables, sheets
# ---------------------------------------------------------------------------------------------------------------
def test_marked_tables_and_plots_are_current():
    tabs, panels = T.tables(), T.panels_block()
    used = set()
    for f in T.FILES:
        text = f.read_text(encoding="utf-8")
        assert T.apply(text, tabs, panels) == text, f"{f.name}: run python/scripts/make_recording_tables.py"
        used |= {m.group(2) for m in T.MARK.finditer(text)}
    assert used == set(tabs)
    assert panels.count("<img") == 22 and panels in (ROOT / "README.md").read_text(encoding="utf-8")


def test_numbers_in_the_text_of_the_guide():
    s = {(r["kind"], r["case"]): float(r["median"]) for r in rows("rec_sqnr")}
    assert f"the ECG loses {s['ECG', 'hann_wl12'] - s['ECG', 'hann_wl12_unshifted']:.0f} dB" in GUIDE
    assert f"only {s['EEG', 'hann_wl12'] - s['EEG', 'hann_wl12_unshifted']:.1f} dB" in GUIDE
    x = R.read_excerpt("ecg1").codes[:, 0]
    assert f"{(x.max() - x.mean()) / x.std():.1f} standard" in GUIDE
    words = []
    for n in X.ENGINE_SIGNALS:
        v, _ = R.to_full_scale(R.read_excerpt(n).codes[:4096, 0])
        words.append(max(int(np.abs(w).max()) for w in B._windowed_spectra(v, B.BispecConfig(wl=12))))
    assert f"between {min(words)} and {max(words)} for the ten excerpts" in GUIDE
    e = {(r["signal"], r["wl"], r["choice"]): float(r["sqnr_db"]) for r in rows("rec_bispectrum_sqnr")}
    worth = [e[n, "12", "largest"] - max(e[n, "12", "none"], 0) for n in X.ENGINE_SIGNALS]
    assert f"between {min(worth):.0f} dB (EOG" in GUIDE and f"and {max(worth):.0f} dB (ECG)" in GUIDE
    ten = [e[n, "10", "largest"] for n in X.ENGINE_SIGNALS]
    assert f"between {min(ten):.1f} and {max(ten):.1f} dB there, without it between 0 and {max(e[n, '10', 'none'] for n in X.ENGINE_SIGNALS):.1f} dB" in GUIDE
    with open(ROOT / "data" / "paper_table10_bispectrum_sqnr.csv", encoding="utf-8") as f:
        t10 = [float(r["sqnr_db"]) for r in csv.DictReader(f) if r["wl"] == "10"]
    assert f"reports {min(t10):.1f} to {max(t10):.1f} dB at" in GUIDE
    im = [r for r in rows("rec_imagery") if r["arithmetic"] == "double"]
    kept, out = (sum(int(r[k]) for r in im) for k in ("trials", "trials_left_out"))
    assert f"{out} of the {kept + out} trials" in GUIDE
    acc = {a: np.mean([float(r["accuracy"]) for r in rows("rec_imagery") if r["arithmetic"] == a]) for a in ("double", "wl12")}
    assert f"falls by {100 * (acc['double'] - acc['wl12']):.1f} points" in GUIDE
    rest = rows("rec_resting_blocks")
    more = sum(float(r["alpha_db_code_276"]) > float(r["alpha_db_code_277"]) for r in rest)
    assert f"in {more} of {len(rest)} sessions" in GUIDE
    assert f"in {sum(r['blinks_code_277'] != '0' for r in rest)} sessions against {sum(r['blinks_code_276'] != '0' for r in rest)}" in GUIDE.replace("\n  ", " ")
    rtl = [r for r in rows("rec_rtl") if r["top"] == "bt_psd_top" and r["wl"] == "12"]
    c = {k: max(int(r["cycles_per_segment"]) for r in rtl if r["signal"].startswith(k)) for k in ("eeg", "emg")}
    assert f"needs {22 * (c['eeg'] + 209) * 250 / 512 / 1e6:.2f} MHz, the ten EMG channels at 1 kHz {10 * (c['emg'] + 209) * 1000 / 512 / 1e6:.2f} MHz" in GUIDE.replace("\n", " ")
    assert len(rows("rec_fatigue")) == 30 and "30 contractions" in GUIDE
    x, _ = R.to_full_scale(R.read_excerpt("eeg3").codes[:, 0])
    re_, im_, _, _ = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=32))
    assert f"{np.count_nonzero(re_ | im_)} bins survived" in GUIDE.replace("\n", " ")


def test_the_example_of_the_guide_runs():
    code = re.search(r"In Python:\n\n```python\n(.*?)```", GUIDE, re.S).group(1).replace('sys.path.insert(0, "python")', "pass")
    env: dict = {}
    exec(code, env)
    k = np.unravel_index(np.abs(env["Bxy"]).argmax(), (32, 32))
    assert env["gain"] == 4 and tuple(round(i * 250 / 512, 1) for i in k) == (11.7, 11.7) and env["psd"].shape == (1024,)


def test_sheets_and_catalogue():
    import make_recording_figures as F

    names = sorted(p.stem for p in (ROOT / "docs" / "figures").glob("fig*.png") if 54 <= int(p.stem[3:5]) <= 63)
    assert len(names) == 10 and [n[:5] for n in names] == list(F.SHEETS)
    catalogue = (ROOT / "docs" / "figures" / "README.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert all(f"`{n}`" in catalogue and f"docs/figures/{n}.png" in readme and f"figures/{n}.png" in GUIDE for n in names)


def test_the_signals_and_the_accuracy_can_be_drawn_again():
    """The drawing functions that the README's plots use run on their own, at both type sizes."""
    import make_recording_figures as F
    from btpsd import viz

    fig, axes = viz.plt.subplots(1, 3)
    F.signal_plot(axes[0], "ecg1", "ECG")
    F.psd_plot(axes[1], "ecg1", "ECG")
    F.accuracy_ridges(axes[2], F.read("rec_sqnr_records"), 1.7)
    marks = [ln for ln in axes[2].lines if ln.get_marker() == "D"]
    assert len(marks) == 9 and all(ln.get_markerfacecolor() == "#ffffff" for ln in marks)  # the paper's values stay hollow
    viz.plt.close(fig)


def test_licences_of_the_excerpts_are_stated():
    page = (R.DATA / "README.md").read_text(encoding="utf-8")
    for n, d in R.excerpts().items():
        assert f"`{n}`" in page and R.SOURCES[d["source"]].licence in page
    assert "Copyright (c) 2018 biosignalsnotebooks" in (R.DATA / "LICENSE.biosignalsnotebooks").read_text(encoding="utf-8")
    assert {d["source"] for d in R.excerpts().values()} == {"bci2a", "bsnb", "mitdb", "cap"}  # nothing from the set without a licence
    text = (ROOT / "README.md").read_text(encoding="utf-8").split("## License")[1]
    assert "data/recordings/" in text and "CC BY-ND 4.0" in text
    assert "data/recordings/download/" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_the_excerpt_of_deep_sleep_has_slow_waves():
    rec = R.read_excerpt("sleep1")
    x, k = R.to_full_scale(R.records(rec.codes[:, 0], 4))
    P, f = E.psd_fixed_many(x, E.HwConfig(wl=12))
    delta, sigma = (10 * np.log10(S.band_power(P, 100.0, *S.SLEEP_BANDS[b])) for b in ("delta", "sigma"))
    assert np.all(delta - sigma > 10)
