"""The estimator in JavaScript (web/estimator.js) and the demo page built from it (docs/demo/index.html).

The JavaScript has to give the words of the Python model, which are the words of the Verilog; Node.js runs it here."""
import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from btpsd import bispectrum as B
from btpsd import estimator as E
from btpsd import recordings as R
from btpsd import recstudy as S
from btpsd.cordic import default_rom
from btpsd.metrics import sqnr_db

ROOT = Path(__file__).resolve().parents[2]
ESTIMATOR = ROOT / "web" / "estimator.js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node.js is not installed")


def js(code: str, **data):
    """Run ``code`` with the estimator as ``E`` and the arguments as ``D``; what it returns, as Python values."""
    prog = (f"const E = require({json.dumps(str(ESTIMATOR))});"
            "const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "for (const k in D) if (Array.isArray(D[k])) D[k] = Float64Array.from(D[k]);"
            f"const out = (() => {{ {code} }})();"
            "console.log(JSON.stringify(out, (k, v) => (ArrayBuffer.isView(v) ? Array.from(v) : v)));")
    data = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in data.items()}
    done = subprocess.run(["node", "-e", prog], input=json.dumps(data), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def _signals():
    rng = np.random.default_rng(11)
    out = {n: R.to_full_scale(R.read_excerpt(n).codes[:4096, 0])[0] for n in ("eeg3", "eog1", "emg1", "ecg1")}
    out["noise"] = rng.uniform(-1, 1, 4096)
    out["clipped"] = np.where(np.arange(4096) // 37 % 2, 1 - 2.0**-15, -1.0)  # full scale: the clamp of the butterfly fires
    return out


def test_constants_are_those_of_the_model():
    text = ESTIMATOR.read_text(encoding="utf-8")
    rom = default_rom()

    def table(name):
        return [int(v) for v in re.search(rf"\b{name}: \[([^\]]*)\]", text).group(1).split(",") if v.strip()]

    assert table("a") == rom.a.tolist() and table("b") == rom.b.tolist() and table("inv") == rom.inv.tolist()
    cfg = E.HwConfig()
    assert table("taps") == cfg.fd_int().tolist() and f"start: {cfg.fd_start}, frac: {cfg.fd_frac}" in text
    assert f"INV_FRAC = {rom.inv_frac};" in text and f"WIN_FRAC = {cfg.win_frac};" in text
    for w in ("rect", "hann", "hamming", "blackman"):
        taps = E.HwConfig(window=w).win_int()
        assert table(w)[:5] == [taps.get(d, 0) for d in range(-2, 3)]


@needs_node
@pytest.mark.parametrize("name", ["eeg3", "eog1", "emg1", "ecg1", "noise", "clipped"])
@pytest.mark.parametrize("wl, window", [(8, "hann"), (10, "rect"), (12, "hann"), (12, "blackman"), (16, "hamming")])
def test_same_words_as_the_model(name, wl, window):
    x = _signals()[name]
    gain = B.spectral_gain(x, B.BispecConfig(wl=wl, window=window))
    got = js("""const c = { wl: D.wl, window: D.window }, F = E.frames(D.x, { ...c, gain: D.gain });
                const b = E.bispectrum(F, 32), p = E.psdFixed(D.x, c);
                return { P: p.P, scale: p.scale, gain: E.spectralGain(D.x, c), re: b.re, im: b.im, shift: b.shift, S: b.S };""",
             x=x, wl=wl, window=window, gain=gain)
    psd = E.psd_fixed(x, E.HwConfig(wl=wl, window=window))
    assert got["P"] == psd.P_int.tolist() and got["scale"] == pytest.approx(E.hw_power_scale(wl, psd.S, psd.avg_shift), rel=1e-15)
    re_, im_, s, sh = B.bispectrum_fixed(x, B.BispecConfig(wl=wl, window=window, max_bin=32, gain=gain))
    assert got["gain"] == gain and (got["S"], got["shift"]) == (s, sh)
    assert np.array_equal(np.reshape(got["re"], (32, 32)), re_) and np.array_equal(np.reshape(got["im"], (32, 32)), im_)


@needs_node
def test_same_scaling_bicoherence_and_references():
    codes = R.read_excerpt("eeg3").codes[:8192, 0].astype(float)
    x, k = R.to_full_scale(codes)
    got = js("""const s = E.toFullScale(D.codes), F = E.frames(s.x, { wl: 12, gain: 4 }), G = E.framesDouble(s.x);
                const p = E.psdFixed(s.x, { wl: 12 }), ref = E.psdDouble(s.x);
                return { x: s.x, k: s.k, b: E.bicoherence(F, 32), d: E.bicoherence(G, 32), ref, sqnr: E.sqnr(ref, p.P, p.scale), level: E.noiseLevel(G.S, 5),
                         one: E.products(G, 24, 23), noise: E.coupling(G, 32).noise };""", codes=codes)
    assert got["k"] == k and got["x"] == x.tolist()
    f1, f2 = np.meshgrid(np.arange(32), np.arange(32), indexing="ij")
    F = S.frame_spectra(x)
    ref = E.psd_exact_welch(x)
    assert np.allclose(np.reshape(got["b"], (32, 32)), S.bicoherence_from(*S.coupling_sums_fixed(x, B.BispecConfig(wl=12, gain=4), f1, f2)), atol=1e-9)
    assert np.allclose(np.reshape(got["d"], (32, 32)), S.bicoherence_from(*S.coupling_sums(F, f1, f2)), atol=1e-9)
    assert np.allclose(got["ref"], ref, rtol=1e-9, atol=1e-15 * ref.max()) and got["level"] == pytest.approx(S.bicoherence_level(len(F), 5), rel=1e-12)
    psd = E.psd_fixed(x, E.HwConfig(wl=12))
    assert got["sqnr"] == pytest.approx(sqnr_db(ref[:512], psd.to_float()[:512]), abs=1e-6)
    _, d12, d3 = S.coupling_sums(F, f1, f2)
    each = np.abs(F[:, f1] * F[:, f2] * np.conj(F[:, f1 + f2])) ** 2
    assert np.allclose(np.reshape(got["noise"], (32, 32)), each.sum(axis=0) / (d12 * d3) / 0.947, rtol=1e-9)
    t = F[:, 24] * F[:, 23] * np.conj(F[:, 47])
    assert np.allclose(np.reshape(got["one"], (-1, 2)), np.stack([t.real, t.imag], axis=1), rtol=1e-9)


@needs_node
def test_noise_level_holds_when_a_few_frames_dominate():
    """Noise in bursts: the plain level 1 / S is exceeded far too often, the level of coupling() as often as it says."""
    rng = np.random.default_rng(12)
    x = rng.standard_normal((60, 512 * 16)) * np.exp(1.2 * np.repeat(rng.standard_normal((60, 32)), 256, axis=1))
    got = js("""const n = 512 * 16, out = [0, 0, 0];
                for (let r = 0; r < D.rows; r++) {
                  const G = E.framesDouble(D.x.subarray(r * n, (r + 1) * n)), c = E.coupling(G, 128);
                  for (let i = 20; i < 120; i += 9) for (let j = 16; j < i; j += 9) {
                    const o = i * 128 + j; out[2]++;
                    if (c.b2[o] > -Math.log(0.05) * c.noise[o]) out[0]++;
                    if (c.b2[o] > E.noiseLevel(G.S)) out[1]++;
                  }
                } return out;""", x=x.ravel(), rows=60)
    assert got[2] > 3000 and got[0] / got[2] < 0.06 and got[1] / got[2] > 0.12, got


# ---------------------------------------------------------------------------------------------------------------
# files of a visitor
# ---------------------------------------------------------------------------------------------------------------
def read_file(reader: str, content: bytes):
    prog = (f"const R = require({json.dumps(str(ROOT / 'web' / 'files.js'))});"
            "const b = Buffer.from(require('fs').readFileSync(0, 'utf8'), 'base64');"
            f"const g = R.{reader}(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));"
            "console.log(JSON.stringify({ rate: g.rate, channels: g.channels.map((c) => ({ ...c, data: Array.from(c.read()) })) }));")
    done = subprocess.run(["node", "-e", prog], input=base64.b64encode(content).decode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


TEXT_FILES = [
    ("time,EEG Fpz,EEG Oz\n0.000,1.5,-2\n0.004,2.5,-3\n0.008,3.5,-4\n", 250, ["EEG Fpz", "EEG Oz"], [1.5, 2.5, 3.5]),
    ("t (ms)\tECG\n0\t1\n2\t-1\n4\t1\n", 500, ["ECG"], [1, -1, 1]),
    ("Zeit;Kanal 1\n0,00;1,5\n0,01;2,5\n0,02;3,5\n", 100, ["Kanal 1"], [1.5, 2.5, 3.5]),  # decimal commas
    ("'Elapsed time','MLII'\n'hh:mm:ss.mmm','mV'\n'0:00.000',-0.145\n'0:00.003',-0.150\n", 0, ["MLII"], [-0.145, -0.150]),  # PhysioNet
    ("# comment\n1 5\n2 6\n3 7\n", 0, ["Column 2"], [5, 6, 7]),  # sample numbers
    ("3\n4\n\n5.5e0\n", 0, ["Column 1"], [3, 4, 5.5]),
]


@needs_node
@pytest.mark.parametrize("text, rate, names, first", TEXT_FILES)
def test_text_files(text, rate, names, first):
    got = read_file("readText", text.encode("utf-8"))
    assert got["rate"] == rate and [c["name"] for c in got["channels"]] == names and got["channels"][0]["data"] == first


@needs_node
@pytest.mark.parametrize("dtype", ["uint8", "int16", "int32", "float32"])
def test_wav_files(tmp_path, dtype):
    from scipy.io import wavfile

    x = np.random.default_rng(13).integers(-100, 100, (500, 2))
    y = (x + 128).astype(dtype) if dtype == "uint8" else x.astype(dtype)
    wavfile.write(tmp_path / "x.wav", 1000, y)
    got = read_file("readWav", (tmp_path / "x.wav").read_bytes())
    assert got["rate"] == 1000 and np.array_equal(np.array([c["data"] for c in got["channels"]]).T, x)


@needs_node
def test_edf_files():
    from test_recordings import _edf

    x = np.random.default_rng(14).integers(-3000, 3000, (300, 2))
    got = read_file("readEdf", _edf(("C4-A1", "Fp2-F4"), 100, 500, 20000, x))
    assert got["rate"] == 100 and [c["name"] for c in got["channels"]] == ["C4-A1", "Fp2-F4"] and got["channels"][0]["unit"] == "uV"
    assert np.allclose(np.array([c["data"] for c in got["channels"]]).T, x * 0.025, atol=1e-9)


# ---------------------------------------------------------------------------------------------------------------
# the page
# ---------------------------------------------------------------------------------------------------------------
def test_the_page_is_current_and_needs_no_network():
    sys.path.insert(0, str(ROOT / "python" / "scripts"))
    import make_demo as M

    page = M.PAGE.read_text(encoding="utf-8")
    assert page == M.build(), "run python python/scripts/make_demo.py"
    assert not re.search(r"/\*[A-Z]+\*/", page) and not re.search(r"<link|<img|<iframe|\bsrc=|url\((?!data:)", page)
    assert not re.search(r"\bfetch\(|XMLHttpRequest|localStorage|import\(", page)
    for name, source in M.SOURCE.items():  # every recording is credited with its licence
        assert R.SOURCES[source].licence in M.credits(), name
    words = np.frombuffer(base64.b64decode(M.signal("mu")["codes"]), dtype="<i2")
    assert np.array_equal(words, R.read_excerpt("eeg3").codes[:, 0])  # CC BY-ND: unchanged
