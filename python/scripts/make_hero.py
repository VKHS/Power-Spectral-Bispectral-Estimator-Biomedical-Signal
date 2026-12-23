"""The animated picture at the top of the README: docs/figures/hero_light.svg and hero_dark.svg.

    python python/scripts/make_hero.py [--card FILE.svg]     # --card: the still picture for links to the repository, 1280 x 640

Four signals run over chart paper; below them stand their power spectrum in 12-bit words and in double precision, and their
bispectrum, computed by the model of the hardware (btpsd.estimator, btpsd.bispectrum) from the samples before the pen. The
colour of the plane is the squared bicoherence above the level that noise in the same frames exceeds in one of 100 cases.
The motion is plain CSS and stops for readers who prefer less of it."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from btpsd import bispectrum as B  # noqa: E402
from btpsd import estimator as E  # noqa: E402
from btpsd import recordings as R  # noqa: E402

OUT = ROOT / "docs" / "figures"
FONT = ROOT / "web" / "fonts" / "chart-lettering.ttf"
MM, W, H, STRIP = 6, 1200, 690, 226  # pixels per millimetre of paper, size of the picture, height of the paper
SCENE, STEPS = 6.0, 3  # seconds per signal, spectra per signal
PEN = W - 96
LIGHT = {"paper": "#ffffff", "mm": "#fae0dd", "cm": "#efb8b2", "ink": "#1c2b4a", "quiet": "#56647e", "rule": "#c9d1de", "pen": "#0a5fb4", "mark": "#8e2a93", "deep": "#0b2a5c"}
DARK = {"paper": "#131c2e", "mm": "#2b2536", "cm": "#573642", "ink": "#e6ebf5", "quiet": "#a3aec3", "rule": "#38445c", "pen": "#6db6f7", "mark": "#ea96e6", "deep": "#d3e9ff"}


# ---------------------------------------------------------------------------------------------------------------
# signals: (samples in display units, samples per second)
# ---------------------------------------------------------------------------------------------------------------
def heart():
    x = R.read_wfdb(R.DATA / "100").codes[:, 0].astype(float) / 200  # mV
    x = x[: 150 * 360].reshape(-1, 2).mean(axis=1)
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


# title, signal, start of the scene in s, averaged samples, chunks, mm/s, mm per unit, height of the zero line, axis in Hz, sentence
SCENES = [
    ("Electrocardiogram: 25 mm/s, 20 mm/mV", heart, 62.0, 2, 8, 25, 20, 0.78, 22, "Every multiple of the heart rate keeps step with the others: a lattice."),
    ("Electroencephalogram, motor cortex: 30 mm/s", motor_cortex, 69.0, 1, 32, 30, 1 / 4, 0.52, 40, "The mu rhythm keeps step with its double: one rhythm, not two."),
    ("Three waves in step: 30 mm/s", lambda: three_waves(True), 78.0, 1, 16, 30, 5, 0.52, 24, "The third wave follows the other two: one point and its mirror image."),
    ("The same three waves out of step: 30 mm/s", lambda: three_waves(False), 78.0, 1, 16, 30, 5, 0.52, 24, "The same power spectrum. Only the bispectrum tells the difference."),
]


def spectra(x, size: int = 64):
    """12-bit power spectrum, reference, squared bicoherence of the 12-bit words and its noise level (p = 0.01)."""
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
    level = np.minimum(0.999, -np.log(0.01) * (np.abs(a * c) ** 2).sum(axis=0) / d / 0.947)
    t = np.clip((b2 - level) / (1 - level), 0, 1)
    t[:2] = t[:, :2] = 0
    return psd, E.psd_exact_welch(x), t


# ---------------------------------------------------------------------------------------------------------------
# drawing
# ---------------------------------------------------------------------------------------------------------------
class Letters:
    """Text as outlines of the lettering, so that the picture looks the same everywhere; every glyph is stored once."""

    def __init__(self):
        self.font = TTFont(FONT)
        self.glyphs, self.cmap, self.em = self.font.getGlyphSet(), self.font.getBestCmap(), self.font["head"].unitsPerEm
        self.used: dict[str, str] = {}

    def width(self, text: str, size: float) -> float:
        return sum(self.glyphs[self.cmap[ord(c)]].width for c in text) * size / self.em

    def __call__(self, text: str, x: float, y: float, size: float = 17, color: str = "ink", align: float = 0.0) -> str:
        """``align``: 0 starts at x, 0.5 is centred on it, 1 ends there."""
        out, at, s = [], 0, size / self.em
        for c in text:
            name = self.cmap[ord(c)]
            if c != " ":
                if name not in self.used:
                    pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.0f}")
                    self.glyphs[name].draw(pen)
                    self.used[name] = f'<path id="g{len(self.used)}" d="{pen.getCommands()}"/>'
                out.append(f'<use href="#{self.used[name].split(chr(34))[1]}" x="{at:.0f}"/>')
            at += self.glyphs[name].width
        return f'<g class="{color}" transform="translate({x - align * at * s:.1f} {y:.1f}) scale({s:.5f} {-s:.5f})">{"".join(out)}</g>'


def line(points, cls: str) -> str:
    """Polyline in steps relative to the last point, tenths of a pixel."""
    q = np.round(np.asarray(points) * 10).astype(int)
    d = np.diff(q, axis=0)
    return f'<path class="{cls}" d="M{q[0, 0] / 10:g} {q[0, 1] / 10:g}l' + " ".join(f"{a / 10:g} {b / 10:g}" for a, b in d) + '"/>'


def mix(a: str, b: str, u: float) -> str:
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * u):02x}" for x, y in zip(p, q))


LEVELS = 9


def plane(t, x0, y0, side) -> str:
    """The plane as one path of runs per colour."""
    n, cell = t.shape[0], side / t.shape[0]
    k = np.where(t > 0, np.ceil(t**0.8 * LEVELS), 0).astype(int)
    out = []
    for lv in range(1, LEVELS + 1):
        d = []
        for j in range(n):
            i = 0
            while i < n:
                if k[i, j] == lv:
                    e = i
                    while e < n and k[e, j] == lv:
                        e += 1
                    d.append(f"M{x0 + i * cell:.1f} {y0 + side - (j + 1) * cell:.1f}h{(e - i) * cell:.1f}v{cell:.1f}h{-(e - i) * cell:.1f}z")
                    i = e
                i += 1
        if d:
            out.append(f'<path class="c{lv}" d="{"".join(d)}"/>')
    return "".join(out)


def ticks(top: float, count: int):
    raw = top / count
    p = 10.0 ** np.floor(np.log10(raw))
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw * 0.999)
    return [round(i * step, 6) for i in range(int(top / step + 1e-9) + 1)]


PLOT = (64, 388, 690, 592)  # left, top, right, bottom of the power spectrum
PLANE = (822, 352, 300)  # left, top, side


def scene(k: int, letter: Letters, still: bool = False) -> str:
    title, signal, start, merge, chunks, speed, gain, zero, fmax, sentence = SCENES[k]
    start += 0.45 * still  # the still picture stops between two beats
    x, rate = signal()
    px, base = speed * MM / rate, round(STRIP * zero)  # pixels per sample
    first, last = int(start * rate - PEN / px) - 2, int((start + (0 if still else SCENE)) * rate) + 2
    i = np.arange(max(first, 0), min(last, len(x)))
    trace = line(np.stack([PEN + (i - start * rate) * px, base - x[i] * gain * MM], axis=1), "trace")
    seconds = [letter(f"{int(s) // 60}:{int(s) % 60:02d}", PEN + (s - start) * speed * MM, STRIP - 9, 15, "quiet", 0.5)
               for s in range(int(start - PEN / speed / MM) + 1, int(start + (0 if still else SCENE)) + 1)]
    grid = f'<rect x="{-30 * 8}" width="{W + 60 * 16}" height="{STRIP}" fill="url(#paper{k})"/>'
    run = f'<g{"" if still else f" class={chr(34)}run r{k}{chr(34)}"}>{grid}'
    parts = [f'<pattern id="paper{k}" width="30" height="30" patternUnits="userSpaceOnUse" x="{PEN % 30}" y="{base % 30}"><path class="mm" d="{"".join(f"M{v} 0v30M0 {v}h30" for v in range(6, 30, 6))}"/>'
             f'<path class="cm" d="M0 0v30M0 0h30"/></pattern>',
             run + "".join(seconds) + "</g>",
             f'<g clip-path="url(#drawn)"><g{"" if still else f" class={chr(34)}run r{k}{chr(34)}"}>{trace}</g></g>',
             f'<g{"" if still else f" class={chr(34)}arm a{k}{chr(34)}"}><path class="needle" d="M{W + 6} {base}L{PEN} {base - x[int(start * rate)] * gain * MM:.1f}"/></g>' if still else arm(k, x, rate, start, gain, base),
             f'<rect class="back" x="12" y="9" width="{letter.width(title, 21) + 16:.0f}" height="29"/>' + letter(title, 20, 30, 21)]
    L, T, Rt, D = PLOT
    rs = rate / merge
    bins = np.arange(1, int(np.ceil(fmax / rs * 1024)) + 1)
    lows, shots = [], []
    for s in range(1 if still else STEPS):
        end = int((start + s * SCENE / STEPS) * rate)
        seg = x[end - chunks * 512 * merge:end].reshape(-1, merge).mean(axis=1)
        shots.append(spectra(seg))
        ref = shots[-1][1]
        lows.append(np.percentile(10 * np.log10(ref[bins[2:]] / ref[3:512].max()), 2))
    low = 10 * np.floor(min(lows) / 10 - 0.2)
    for s, (psd, ref, t) in enumerate(shots):
        top = ref[3:512].max()
        lines = [line(np.stack([L + bins * rs / 1024 / fmax * (Rt - L), T + np.clip(10 * np.log10(np.maximum(p[bins], 1e-30) / top), low, 3) / low * (D - T)], axis=1), cls)
                 for p, cls in ((psd, "words"), (ref, "exact"))]
        parts.append(f'<g{"" if still else f" class={chr(34)}shot s{s}{chr(34)}"}>{"".join(lines)}{plane(t, *PLANE)}</g>')
    ax = [f'<path class="rule" d="{"".join(f"M{L} {T + d / low * (D - T):.1f}H{Rt}" for d in np.arange(0, low - 1, -10))}"/>', f'<path class="axis" d="M{L} {D}H{Rt}"/>']
    for d in np.arange(0, low - 1, -20):
        ax.append(letter("0 dB" if d == 0 else f"−{-d:.0f}", L - 9, T + d / low * (D - T) + 5.5, 16, align=1))
    tk = ticks(fmax, 5)
    for f in tk:
        ax.append(f'<path class="axis" d="M{L + f / fmax * (Rt - L):.1f} {D}v6"/>')
        ax.append(letter(f"{f:g} Hz" if f == tk[-1] else f"{f:g}", min(L + f / fmax * (Rt - L), Rt - 24 if f == tk[-1] else Rt), D + 25, 16, align=0.5))
    X, Y, side = PLANE
    top2 = 64 * rs / 512
    tk = ticks(top2, 4)
    ax.append(f'<rect class="axis" x="{X}" y="{Y}" width="{side}" height="{side}"/>')
    for f in tk:
        v = f / top2 * side
        ax.append(f'<path class="axis" d="M{X + v:.1f} {Y + side}v6M{X} {Y + side - v:.1f}h-6"/>')
        ax.append(letter(f"{f:g} Hz" if f == tk[-1] else f"{f:g}", min(X + v, X + side - 16), Y + side + 25, 16, align=0.5))
        if f:
            ax.append(letter(f"{f:g}", X - 11, max(Y + side - v, Y + 6) + 5.5, 16, align=1))
    assert L + letter.width(sentence, 21) < X - 36, sentence
    parts += ax + [letter(sentence, L, H - 22, 21)]
    return "".join(parts)


def arm(k, x, rate, start, gain, base) -> str:
    """The needle: a bar from the pivot at the right to the pen; it turns and stretches with the sample under the pen."""
    n = 90  # key frames per scene
    t = np.linspace(0, SCENE, n + 1)
    y = -np.interp(start + t, np.arange(len(x)) / rate, x) * gain * MM  # relative to the zero line
    keys = "".join(f"{100 * i / n / len(SCENES) + 100 * k / len(SCENES):.3f}%{{transform:skewY({np.degrees(np.arctan2(-v, W + 6 - PEN)):.2f}deg)}}" for i, v in enumerate(y))
    dots = "".join(f"{100 * i / n / len(SCENES) + 100 * k / len(SCENES):.3f}%{{transform:translateY({v:.1f}px)}}" for i, v in enumerate(y))
    CSS.append(f"@keyframes a{k}{{{keys}}}@keyframes d{k}{{{dots}}}.a{k}{{animation-name:a{k}}}.d{k}{{animation-name:d{k}}}")
    return (f'<g class="arm a{k}" style="transform-origin:{W + 6}px {base}px"><path class="needle" d="M{W + 6} {base}H{PEN}"/></g>'
            f'<g class="arm d{k}"><circle class="dot" cx="{PEN}" cy="{base}" r="4.5"/></g>')


CSS: list[str] = []


def style(c: dict, still: bool) -> str:
    total = SCENE * len(SCENES)
    ramp = "".join(f".c{i}{{fill:{mix(c['paper'], c['pen'], i / LEVELS / 0.55) if i / LEVELS < 0.55 else mix(c['pen'], c['deep'], (i / LEVELS - 0.55) / 0.45)}}}" for i in range(1, LEVELS + 1))
    css = (f"path,rect{{stroke-linejoin:round;stroke-linecap:round}}.ink{{fill:{c['ink']}}}.quiet{{fill:{c['quiet']}}}.pen{{fill:{c['pen']}}}"
           f".mm,.cm,.trace,.needle,.words,.exact,.rule,.axis,.wire{{fill:none}}.mm{{stroke:{c['mm']}}}.cm{{stroke:{c['cm']};stroke-width:1.3}}"
           f".trace{{stroke:{c['ink']};stroke-width:1.8}}.needle{{stroke:{c['ink']};stroke-width:3}}.dot{{fill:{c['ink']}}}.back{{fill:{c['paper']};fill-opacity:.86}}"
           f".words{{stroke:{c['pen']};stroke-width:2.6}}.exact{{stroke:{c['ink']};stroke-width:1}}.rule{{stroke:{c['rule']}}}.axis{{stroke:{c['ink']};stroke-width:1.3}}"
           f".wire{{stroke:{c['ink']};stroke-width:1.8}}.box{{fill:{c['paper']};stroke:{c['ink']};stroke-width:1.8}}" + ramp)
    if still:
        return css
    n = len(SCENES)
    css += f".scene{{animation:{total:g}s step-end infinite}}.run,.arm{{animation:{total:g}s linear infinite}}.shot{{animation:{SCENE:g}s step-end infinite}}"
    for k, (_t, _s, _a, _m, _c, speed, *_r) in enumerate(SCENES):
        a, b = 100 * k / n, 100 * (k + 1) / n
        keys = f"0%{{visibility:{'visible' if k == 0 else 'hidden'}}}" + (f"{a:g}%{{visibility:visible}}" if k else "") + (f"{b:g}%,100%{{visibility:hidden}}" if k < n - 1 else "100%{visibility:visible}")
        css += f"@keyframes v{k}{{{keys}}}.v{k}{{animation-name:v{k}}}"
        way = speed * MM * SCENE
        css += f"@keyframes r{k}{{0%,{a:g}%{{transform:none}}{b:g}%,100%{{transform:translateX({-way:g}px)}}}}.r{k}{{animation-name:r{k}}}"
    for s in range(STEPS):
        a, b = 100 * s / STEPS, 100 * (s + 1) / STEPS
        css += f"@keyframes s{s}{{0%{{visibility:{'inherit' if s == 0 else 'hidden'}}}" + (f"{a:.3f}%{{visibility:inherit}}" if s else "") + (f"{b:.3f}%{{visibility:hidden}}" if s < STEPS - 1 else "") + f"}}.s{s}{{animation-name:s{s}}}"
    # without motion the first scene stands still
    css += ".v1,.v2,.v3,.s1,.s2{visibility:hidden}@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return css


def frame(letter: Letters) -> str:
    """What stands still: headings, key, and the one FFT between the paper and the two spectra."""
    L, T, Rt, _ = PLOT
    X, Y, side = PLANE
    mid = 756
    key = letter("double precision", Rt, 372, 16, align=1)
    a = Rt - letter.width("double precision", 16) - 10
    b = a - 40 - letter.width("12-bit words", 16) - 10
    return (f'<path class="cm" d="M0 .6H{W}M0 {STRIP}H{W}"/>'
            f'<path class="wire" d="M{mid} {STRIP}v24M{mid - 190} 272H250v46M{mid + 190} 272h{X + side / 2 - mid - 190:g}v46M243 308l7 11 7-11M{X + side / 2 - 7:g} 308l7 11 7-11"/>'
            f'<rect class="box" x="{mid - 190}" y="250" width="380" height="44" rx="3"/>' + letter("one 512-point FFT, 12-bit words", mid, 279, 20, align=0.5)
            + letter("Power spectrum", L, 344, 25) + letter("Bispectrum", X, 344, 25)
            + key + f'<path class="exact" d="M{a - 26:.1f} 366h24"/>' + letter("12-bit words", a - 40, 372, 16, align=1) + f'<path class="words" d="M{b - 26:.1f} 366h24"/>')


LABEL = ("Four signals run over chart paper: an electrocardiogram, an electroencephalogram, three waves in step and the same waves out of step. "
         "Below each stands its power spectrum in 12-bit words and in double precision, and its bispectrum.")


def picture(colors: dict) -> str:
    CSS.clear()
    letter = Letters()
    scenes = "".join(f'<g class="scene v{k}">{scene(k, letter)}</g>' for k in range(len(SCENES)))
    still = frame(letter)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{LABEL}"><style>{style(colors, False)}{"".join(CSS)}</style>'
            f'<defs>{"".join(letter.used.values())}<clipPath id="drawn"><rect x="-10" y="0" width="{PEN + 10}" height="{STRIP}"/></clipPath><clipPath id="strip"><rect width="{W}" height="{H}" rx="6"/></clipPath></defs>'
            f'<g clip-path="url(#strip)"><rect width="{W}" height="{H}" fill="{colors["paper"]}"/>{scenes}{still}</g></svg>\n')


def card() -> str:
    """The still picture for links: the heart, with the name of the project; 1280 x 640."""
    letter = Letters()
    body = scene(0, letter, still=True) + frame(letter)
    head = letter("Power spectrum and bispectrum of EEG, EOG, EMG and ECG", 640, 52, 41, align=0.5) + letter("in Python, in Verilog and in the browser, bit for bit the same", 640, 92, 26, "quiet", 0.5)
    s = 0.76
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640"><style>{style(LIGHT, True)}</style><defs>{"".join(letter.used.values())}'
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
