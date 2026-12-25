"""The animated picture at the top of the README: docs/figures/hero_light.svg and hero_dark.svg.

    python python/scripts/make_hero.py [--card FILE.svg]     # --card: the still picture for links to the repository, 1280 x 640

Seven scenes run over chart paper.  Below the paper stand the power spectrum in 12-bit words and in double precision, and the
bispectrum, computed by the model of the hardware (btpsd.estimator, btpsd.bispectrum) from the samples before the pen; the last
three scenes add the trispectrum as a turning pile of plates.  The colour of a plane is the squared coherence above the level
that noise in the same frames exceeds in one of 100 cases (one of 10 000 with the four waves).  The motion is plain CSS
(_motion.py) and stops for readers who prefer less of it."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, NamedTuple

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
import _film_trispectrum as T4  # noqa: E402
from _films import trispectrum_map  # noqa: E402

from btpsd import bispectrum as B  # noqa: E402
from btpsd import estimator as E  # noqa: E402
from btpsd import recordings as R  # noqa: E402
from _motion import DARK, LIGHT, MM, Film, Letters, Space, cells, line, ramp, ticks  # noqa: E402

OUT = ROOT / "docs" / "figures"
W, H, STRIP = 1200, 690, 226  # size of the picture, height of the paper
SCENE, STEPS = 6.0, 3  # seconds per scene, spectra per scene
PEN = W - 96


# ---------------------------------------------------------------------------------------------------------------
# signals: (samples in display units, samples per second)
# ---------------------------------------------------------------------------------------------------------------
def heart(seconds: int = 150):
    x = R.read_wfdb(R.DATA / "100").codes[:, 0].astype(float) / 200  # mV
    x = x[: seconds * 360].reshape(-1, 2).mean(axis=1)
    return x - np.median(x), 180.0


def motor_cortex():
    rec = R.read_excerpt("eeg3")
    x = rec.codes[:, 0] * rec.lsb[0]  # uV
    return x - np.median(x), 250.0


def three_waves(locked: bool, seconds: int = 150, rate: float = 128.0):
    """6, 10 and 16 Hz with wandering phases; the phase of the third is the sum of the others, or its own."""
    rng = np.random.default_rng(5)
    n = int(seconds * rate)
    p = np.cumsum(rng.standard_normal((3, n)) * np.array([[1.0], [1.0], [2**0.5]]) * 0.075, axis=1)
    t = 2 * np.pi * np.arange(n) / rate
    third = p[0] + p[1] + 0.8 if locked else p[2]
    return np.cos(6 * t + p[0]) + np.cos(10 * t + p[1]) + 0.9 * np.cos(16 * t + third) + 0.2 * rng.standard_normal(n), rate


class Scene(NamedTuple):
    title: str
    signal: Callable
    start: float  # second of the record under the pen when the scene begins
    merge: int  # samples that are averaged before the transform
    chunks: int  # of 512 averaged samples in every spectrum
    speed: float  # mm/s
    gain: float  # mm per unit
    zero: float  # height of the zero line, as a share of the paper
    fmax: float  # Hz, end of the power spectrum
    sentence: str
    size: int = 64  # bins on a side of the bispectrum
    odds: float = 100
    space: str = ""  # the trispectrum as well: "waves" or "heart"


SCENES = [
    Scene("Electrocardiogram: 25 mm/s, 20 mm/mV", heart, 62.0, 2, 8, 25, 20, 0.78, 22, "Every multiple of the heart rate keeps step with the others: a lattice."),
    Scene("Electroencephalogram, motor cortex: 30 mm/s", motor_cortex, 69.0, 1, 32, 30, 1 / 4, 0.52, 40, "The mu rhythm keeps step with its double: one rhythm, not two."),
    Scene("Three waves in step: 30 mm/s", lambda: three_waves(True), 78.0, 1, 16, 30, 5, 0.52, 24, "The third wave follows the other two: one point and its mirror image."),
    Scene("The same three waves out of step: 30 mm/s", lambda: three_waves(False), 78.0, 1, 16, 30, 5, 0.52, 24, "The same power spectrum. Only the bispectrum tells the difference."),
    Scene("Four waves in step: 30 mm/s", lambda: four_waves(True), 72.0, 1, 64, 30, 5.5, 0.52, 26, "Four waves keep step. The bispectrum is empty, but six places light up in space.", 24, 1e4, "waves"),
    Scene("The same four waves out of step: 30 mm/s", lambda: four_waves(False), 72.0, 1, 64, 30, 5.5, 0.52, 26, "The same power spectrum again. Only the trispectrum tells the difference.", 24, 1e4, "waves"),
    Scene("Electrocardiogram: 25 mm/s, 20 mm/mV", lambda: heart(190), 172.5, 2, 8, 25, 20, 0.78, 22, "The heartbeat once more: its lattice goes on into the third dimension.", 64, 100, "heart"),
]


def four_waves(locked: bool):
    return T4.four_waves(locked)[0], float(T4.RATE)


def spectra(x, size: int = 64, odds: float = 100):
    """12-bit power spectrum, reference, squared bicoherence of the 12-bit words above the level that noise exceeds in one of ``odds`` cases."""
    x, _ = R.to_full_scale(x)
    psd = E.psd_fixed(x, E.HwConfig(wl=12)).to_float()
    cfg = B.BispecConfig(wl=12)
    re, im = B._windowed_spectra(x, B.BispecConfig(wl=12, gain=B.spectral_gain(x, cfg)))
    F = re.astype(float) + 1j * im
    f1, f2 = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    a, c = F[:, f1] * F[:, f2], np.conj(F[:, f1 + f2])
    d = (np.abs(a) ** 2).sum(axis=0) * (np.abs(c) ** 2).sum(axis=0)
    d = np.where(d > 0, d, 1.0)
    b2 = np.abs((a * c).sum(axis=0)) ** 2 / d
    level = np.minimum(0.999, np.log(odds) * (np.abs(a * c) ** 2).sum(axis=0) / d / 0.947)
    t = np.clip((b2 - level) / (1 - level), 0, 1)
    t[:2] = t[:, :2] = 0
    return psd, E.psd_exact_welch(x), t


# ---------------------------------------------------------------------------------------------------------------
# drawing
# ---------------------------------------------------------------------------------------------------------------
PLOT, PLANE = (64, 388, 690, 592), (822, 352, 300)  # power spectrum: left, top, right, bottom; bispectrum: left, top, side
PLOT3, PLANE3, PILE = (64, 388, 396, 592), (482, 376, 216), (962, 558)  # the same with the trispectrum beside them, and its middle


def paper(film: Film | None, letter: Letters, k: int, t0: float) -> str:
    """The chart recorder from ``t0`` on; without a film it stands still, between two beats."""
    s = SCENES[k]
    still = film is None
    start = s.start + 0.45 * still
    x, rate = s.signal()
    px, base = s.speed * MM / rate, round(STRIP * s.zero)  # pixels per sample
    way = 0 if still else s.speed * MM * SCENE
    i = np.arange(max(int(start * rate - PEN / px) - 2, 0), min(int((start + (0 if still else SCENE)) * rate) + 4, len(x)), 1 if rate < 400 else 2)
    trace = line(np.stack([PEN + (i - start * rate) * px, base - x[i] * s.gain * MM], axis=1), "trace")
    seconds = "".join(letter(f"{int(v) // 60}:{int(v) % 60:02d}", PEN + (v - start) * s.speed * MM, STRIP - 9, 15, "quiet", 0.5)
                      for v in range(int(start - PEN / s.speed / MM) + 1, int(start + (0 if still else SCENE)) + 1))
    grid = f'<rect x="-240" width="{W + 960}" height="{STRIP}" fill="url(#paper{k})"/>'
    parts = [f'<pattern id="paper{k}" width="30" height="30" patternUnits="userSpaceOnUse" x="{PEN % 30}" y="{base % 30}"><path class="mm" d="{"".join(f"M{v} 0v30M0 {v}h30" for v in range(6, 30, 6))}"/>'
             f'<path class="cm" d="M0 0v30M0 0h30"/></pattern>']
    if still:
        parts += [grid, seconds, f'<g clip-path="url(#drawn)">{trace}</g>', f'<path class="needle" d="M{W + 6} {base}L{PEN} {base - x[int(start * rate)] * s.gain * MM:.1f}"/>']
    else:
        run = [(t0, (0, 0), "linear"), (t0 + SCENE, (-way, 0))]
        t = np.linspace(0, SCENE, (90 if rate < 400 else 180) + 1)
        y = -np.interp(start + t, np.arange(len(x)) / rate, x) * s.gain * MM  # height of the pen above the zero line
        turn = [(t0 + a, np.degrees(np.arctan2(-v, W + 6 - PEN)), "linear") for a, v in zip(t, y)]
        parts += [film.g(grid + seconds, shift=run), f'<g clip-path="url(#drawn)">{film.g(trace, shift=run)}</g>',
                  f'<g transform="translate({W + 6} {base})">{film.g(f"""<path class="needle" d="M0 0H{PEN - W - 6}"/>""", skew=turn)}</g>',
                  film.g(f'<circle class="dot" cx="{PEN}" cy="{base}" r="4.5"/>', shift=[(t0 + a, (0, v), "linear") for a, v in zip(t, y)])]
    parts.append(f'<rect class="back" x="12" y="9" width="{letter.width(s.title, 21) + 16:.0f}" height="29"/>' + letter(s.title, 20, 30, 21))
    return "".join(parts)


def plots(film: Film | None, letter: Letters, k: int, t0: float) -> str:
    """Power spectrum and bispectrum of the samples before the pen, drawn again every two seconds."""
    s = SCENES[k]
    still = film is None
    start = s.start + 0.45 * still
    x, rate = s.signal()
    (L, T, Rt, D), (X, Y, side) = (PLOT3, PLANE3) if s.space else (PLOT, PLANE)
    rs, fmax = rate / s.merge, s.fmax
    bins = np.arange(1, int(np.ceil(fmax / rs * 1024)) + 1)
    lows, shots, parts = [], [], []
    for n in range(1 if still else STEPS):
        end = int((start + n * SCENE / STEPS) * rate)
        seg = x[end - s.chunks * 512 * s.merge:end].reshape(-1, s.merge).mean(axis=1)
        shots.append(spectra(seg, s.size, s.odds))
        ref = shots[-1][1]
        lows.append(np.percentile(10 * np.log10(ref[bins[2:]] / ref[3:512].max()), 2))
    low = 10 * np.floor(min(lows) / 10 - 0.2)
    for n, (psd, ref, t) in enumerate(shots):
        top = ref[3:512].max()
        lines = [line(np.stack([L + bins * rs / 1024 / fmax * (Rt - L), T + np.clip(10 * np.log10(np.maximum(p[bins], 1e-30) / top), low, 3) / low * (D - T)], axis=1), cls)
                 for p, cls in ((psd, "words"), (ref, "exact"))]
        drawing = "".join(lines) + cells(t, X, Y, side)
        a, b = t0 + n * SCENE / STEPS, t0 + (n + 1) * SCENE / STEPS
        parts.append(drawing if still else film.g(drawing, show=([(0, 0)] if a > 0 else []) + [(a, 1)] + ([(b, 0)] if n < STEPS - 1 else [])))
    ax = [f'<path class="rule" d="{"".join(f"M{L} {T + d / low * (D - T):.1f}H{Rt}" for d in np.arange(0, low - 1, -10))}"/>', f'<path class="axis" d="M{L} {D}H{Rt}"/>']
    for d in np.arange(0, low - 1, -20):
        ax.append(letter("0 dB" if d == 0 else f"−{-d:.0f}", L - 9, T + d / low * (D - T) + 5.5, 16, align=1))
    tk = ticks(fmax, 5)
    for f in tk:
        ax.append(f'<path class="axis" d="M{L + f / fmax * (Rt - L):.1f} {D}v6"/>')
        ax.append(letter(f"{f:g} Hz" if f == tk[-1] else f"{f:g}", min(L + f / fmax * (Rt - L), Rt - 24 if f == tk[-1] else Rt), D + 25, 16, align=0.5))
    top2 = s.size * rs / 512
    tk = ticks(top2, 4)
    ax.append(f'<rect class="axis" x="{X}" y="{Y}" width="{side}" height="{side}"/>')
    for f in tk:
        v = f / top2 * side
        ax.append(f'<path class="axis" d="M{X + v:.1f} {Y + side}v6M{X} {Y + side - v:.1f}h-6"/>')
        ax.append(letter(f"{f:g} Hz" if f == tk[-1] else f"{f:g}", min(X + v, X + side - 16), Y + side + 25, 16, align=0.5))
        if f:
            ax.append(letter(f"{f:g}", X - 11, max(Y + side - v, Y + 6) + 5.5, 16, align=1))
    assert L + letter.width(s.sentence, 21) < (W - 64 if s.space else X - 36), s.sentence
    return "".join(parts + ax + [letter(s.sentence, L, H - 22, 21)])


def pile(film: Film, k: int, t0: float) -> str:
    """The trispectrum of the scene as a turning pile of plates; a frame goes once from the lowest to the highest."""
    letter, s = film.letter, SCENES[k]
    side = 204
    space = Space(film, *PILE, [(t0, 24, "linear"), (t0 + SCENE, 64)], 0.42, 1.0)
    if s.space == "waves":
        maps, _ = trispectrum_map(s.signal()[0], T4.SPAN, range(T4.SPAN))
        maps, step = np.where(maps > 0.1, maps, 0), 160 / 16
        names = [(n, f"{n}" + (" Hz" if n == 16 else "")) for n in range(0, 17, 4)]
    else:
        *_x, floors, maps = T4.heartbeat()
        step = 160 / (len(floors) - 1)
        names = [(n, f"{m}×") for n, (m, _bin) in enumerate(floors)]
    out, pace = [], 3.6 / len(maps)
    for n, m in enumerate(maps):
        a = t0 + 0.5 + n * pace
        inner = f'<rect class="{"thin" if len(maps) > 9 else "glass"}" x="{-side / 2:g}" y="{-side / 2:g}" width="{side}" height="{side}"/>'
        if m.max() > 0:
            inner += film.g(cells(m, -side / 2, -side / 2, side), fade=[(0, 0), (a, 0), (a + 0.2, 1)])
        inner += film.g(f'<rect class="ring" x="{-side / 2:g}" y="{-side / 2:g}" width="{side}" height="{side}"/>', fade=[(0, 0), (a, 0), (a + 0.08, 1), (a + pace, 1), (a + pace + 0.12, 0)])
        out.append(space.plate(inner, n * step))
    out += [space.upright(letter(text, -10, 5.5, 16, align=1), -side / 2, -side / 2, n * step) for n, text in names]
    out += [space.upright(letter("f1", -8, 27, 16, "quiet", 1), 0, -side / 2, 0), space.upright(letter("f2", 20, 22, 16, "quiet"), side / 2, 0, 0)]
    return "".join(out)


def style(c: dict) -> str:
    return (f"path,rect{{stroke-linejoin:round;stroke-linecap:round}}.ink{{fill:{c['ink']}}}.quiet{{fill:{c['quiet']}}}.pen{{fill:{c['pen']}}}"
            f".mm,.cm,.trace,.needle,.words,.exact,.rule,.axis,.wire,.ring{{fill:none}}.mm{{stroke:{c['mm']}}}.cm{{stroke:{c['cm']};stroke-width:1.3}}"
            f".trace{{stroke:{c['ink']};stroke-width:1.8}}.needle{{stroke:{c['ink']};stroke-width:3}}.dot{{fill:{c['ink']}}}.back{{fill:{c['paper']};fill-opacity:.86}}"
            f".words{{stroke:{c['pen']};stroke-width:2.6}}.exact{{stroke:{c['ink']};stroke-width:1}}.rule{{stroke:{c['rule']}}}.axis{{stroke:{c['ink']};stroke-width:1.3}}"
            f".wire{{stroke:{c['ink']};stroke-width:1.8}}.box{{fill:{c['paper']};stroke:{c['ink']};stroke-width:1.8}}.ring{{stroke:{c['mark']};stroke-width:2.2}}"
            f".glass{{fill:{c['glass']};fill-opacity:.05;stroke:{c['glass']};stroke-width:1;stroke-opacity:.5}}.thin{{fill:{c['pen']};fill-opacity:.0125;stroke:{c['glass']};stroke-width:1;stroke-opacity:.4}}")


def frame(letter: Letters, three: bool = False) -> str:
    """Headings, key, and the one FFT between the paper and the two or three spectra."""
    (L, T, Rt, _), (X, Y, side) = (PLOT3, PLANE3) if three else (PLOT, PLANE)
    mid = 756
    a = Rt - letter.width("double precision", 16) - 10
    b = a - 40 - letter.width("12-bit words", 16) - 10
    key = letter("double precision", Rt, 372, 16, align=1) + f'<path class="exact" d="M{a - 26:.1f} 366h24"/>' + letter("12-bit words", a - 40, 372, 16, align=1) + f'<path class="words" d="M{b - 26:.1f} 366h24"/>'
    if three:
        arrows = f"M{mid - 190} 272H232v46M{X + side / 2:g} 294v24M{mid + 190} 272H{PILE[0] + 40}v30M225 308l7 11 7-11M{X + side / 2 - 7:g} 308l7 11 7-11M{PILE[0] + 33} 292l7 11 7-11"
        names = letter("Power spectrum", L, 344, 25) + letter("Bispectrum", X, 344, 25) + letter("Trispectrum", 772, 344, 25)
    else:
        arrows = f"M{mid - 190} 272H250v46M{mid + 190} 272h{X + side / 2 - mid - 190:g}v46M243 308l7 11 7-11M{X + side / 2 - 7:g} 308l7 11 7-11"
        names = letter("Power spectrum", L, 344, 25) + letter("Bispectrum", X, 344, 25)
    return (f'<path class="cm" d="M0 .6H{W}M0 {STRIP}H{W}"/><path class="wire" d="M{mid} {STRIP}v24{arrows}"/>'
            f'<rect class="box" x="{mid - 190}" y="250" width="380" height="44" rx="3"/>' + letter("one 512-point FFT, 12-bit words", mid, 279, 20, align=0.5) + names + key)


LABEL = ("Signals run over chart paper: an electrocardiogram, an electroencephalogram, three waves in step and out of step, four waves in step and out of step, and "
         "the electrocardiogram again. Below stand the power spectrum in 12-bit words and in double precision, the bispectrum, and for the last three the trispectrum in space.")


def picture(colors: dict) -> str:
    n = len(SCENES)
    film = Film(W, H, SCENE * n, poster=0.0)
    letter = film.letter
    film.defs.append(f'<clipPath id="drawn"><rect x="-10" y="0" width="{PEN + 10}" height="{STRIP}"/></clipPath>')
    body = ""
    for k, s in enumerate(SCENES):
        t0 = k * SCENE
        inner = paper(film, letter, k, t0) + plots(film, letter, k, t0) + (pile(film, k, t0) if s.space else "")
        body += film.g(inner, show=([(0, 0)] if k else []) + [(t0, 1)] + ([(t0 + SCENE, 0)] if k < n - 1 else []))
    first = SCENE * next(k for k, s in enumerate(SCENES) if s.space)
    body += film.g(frame(letter), show=[(0, 1), (first, 0)]) + film.g(frame(letter, True), show=[(0, 0), (first, 1)])
    return film.svg(body, colors, style(colors), LABEL)


def card() -> str:
    """The still picture for links: the heart, with the name of the project; 1280 x 640."""
    letter = Letters()
    body = paper(None, letter, 0, 0) + plots(None, letter, 0, 0) + frame(letter)
    head = letter("Power spectrum and bispectrum of EEG, EOG, EMG and ECG", 640, 52, 41, align=0.5) + letter("in Python, in Verilog and in the browser, bit for bit the same", 640, 92, 26, "quiet", 0.5)
    s = 0.76
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640"><style>{style(LIGHT)}{ramp(LIGHT)}</style><defs>{"".join(letter.used.values())}'
            f'<clipPath id="drawn"><rect x="-10" y="0" width="{PEN + 10}" height="{STRIP}"/></clipPath><clipPath id="strip"><rect width="{W}" height="{H}"/></clipPath></defs>'
            f'<rect width="1280" height="640" fill="{LIGHT["paper"]}"/>{head}<g transform="translate({(1280 - W * s) / 2:.1f} 114) scale({s})" clip-path="url(#strip)">{body}</g></svg>\n')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--card", type=Path, help="write the still picture there instead")
    a = ap.parse_args(argv)
    if a.card:
        a.card.write_text(card(), encoding="utf-8")
        return 0
    for name, colors in (("hero_light", LIGHT), ("hero_dark", DARK)):
        text = picture(colors)
        with open(OUT / f"{name}.svg", "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"docs/figures/{name}.svg: {len(text) / 1000:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
