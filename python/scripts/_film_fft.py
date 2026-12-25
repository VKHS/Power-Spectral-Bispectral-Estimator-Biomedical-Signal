"""The film on the memory-based FFT: one second of signal goes through the processor, on the clock of the Verilog."""
from __future__ import annotations

import numpy as np

from btpsd.cordic import default_rom, rotate_fixed
from btpsd.fixedpoint import saturate
from _motion import MM, Film, chapters, counter, line
from btpsd.r8fft import _addsub_half, dft8_fixed, to_fixed
from btpsd.rtlmodel import LAT, Fft512Rtl, stall_cycles
from btpsd.schedule import bank_of, output_index, pass_addresses, pass_twiddle_q, row_of

W, H = 1200, 860
FOOT = H - 46
WL = 12
WAVES = ((6, 1.0, 0.4), (10, 0.8, 2.2), (16, 0.6, 3.1))  # Hz, amplitude, phase
SLOW = 19  # the butterfly of the first pass that is shown in slow motion
# seconds of the film
LOAD, FULL, GO, FAST, STILL, LATER, END = 0.6, 7.8, 9.0, 0.05, 0.85, 0.056, 41.0


def when(cycle: float) -> float:
    """The moment of a clock cycle; cycle 0 issues the first butterfly."""
    a, b = SLOW, SLOW + LAT
    return GO + FAST * min(cycle, a) + STILL * min(max(cycle - a, 0), b - a) + LATER * max(cycle - b, 0)


# ---------------------------------------------------------------------------------------------------------------
# what is shown
# ---------------------------------------------------------------------------------------------------------------
def signal():
    n = np.arange(512)
    x = sum(a * np.cos(2 * np.pi * f * n / 512 + p) for f, a, p in WAVES)
    return x


def passes():
    """Contents of the memory of the 12-bit model by address, after the load and after every pass: ``(4, 512)`` complex."""
    x = signal()
    re, im = to_fixed(0.95 * x / np.abs(x).max(), WL)
    rom = default_rom(0.01)
    out = [re + 1j * im]
    for p in range(3):
        adr = pass_addresses(p)
        yr, yi = rotate_fixed(*dft8_fixed(re[adr], im[adr], rom, WL), pass_twiddle_q(p), rom, WL)
        re, im = re.copy(), im.copy()
        re[adr], im[adr] = yr, yi
        out.append(re + 1j * im)
    # the model of the Verilog, clock cycle by clock cycle, ends with the same words
    rtl = Fft512Rtl(wl=WL)
    rtl.load(out[0].real.astype(int), out[0].imag.astype(int))
    rtl.run()
    a = np.arange(512)
    assert np.array_equal(rtl.mem[bank_of(a), row_of(a)], np.stack([re, im], axis=1))
    return np.array(out), rtl


def inside(words):
    """One butterfly in the order in which it is drawn: the eight lines at its input, after the first stage, after the turns
    between the stages, after the second and after the third stage."""
    rom = default_rom(0.01)
    r, i = words.real.astype(np.int64), words.imag.astype(np.int64)
    out = [(r, i)]
    sr, si, dr, di = _addsub_half(r[:4], i[:4], r[4:], i[4:], "round", WL)
    out.append((np.r_[sr, dr], np.r_[si, di]))
    dr, di = rotate_fixed(dr, di, np.array([0, 128, 256, 384]), rom, WL)
    out.append((np.r_[sr, dr], np.r_[si, di]))
    second, third = [], []
    for gr, gi in ((sr, si), (dr, di)):
        ar, ai, br, bi = _addsub_half(gr[:2], gi[:2], gr[2:], gi[2:], "round", WL)
        br, bi = np.array([br[0], saturate(bi[1], WL)]), np.array([bi[0], saturate(-br[1], WL)])  # one quarter turn
        second.append((np.r_[ar, br], np.r_[ai, bi]))
        lines = []
        for ur, ui in ((ar, ai), (br, bi)):
            pr, pi, mr, mi = _addsub_half(ur[:1], ui[:1], ur[1:], ui[1:], "round", WL)
            lines += [(pr[0], pi[0]), (mr[0], mi[0])]
        third += lines
    out.append((np.r_[second[0][0], second[1][0]], np.r_[second[0][1], second[1][1]]))
    out.append((np.array([a for a, _ in third]), np.array([b for _, b in third])))
    yr, yi = dft8_fixed(r[None], i[None], rom, WL)
    assert np.array_equal(out[-1][0], yr[0][list(ORDER)]) and np.array_equal(out[-1][1], yi[0][list(ORDER)])
    return [np.hypot(a, b) for a, b in out]


ORDER = (0, 4, 2, 6, 1, 5, 3, 7)  # output of the butterfly that leaves on each line


# ---------------------------------------------------------------------------------------------------------------
# the film
# ---------------------------------------------------------------------------------------------------------------
X0, X1, BASE, GAIN = 64, 1136, 104, 24  # the record on the paper
PAPER = 176
LEFT, TOP, WIDE, GAP, ROW = 64, 248, 62, 10, 8  # the memories
XIN, XSLOT, S1, TURN, S2, S3, SPIN, OUT = 698, 762, 822, 852, 926, 984, 1044, 1096  # the way through the butterfly


def corner(a) -> tuple[float, float]:
    """Upper left corner of the word at address ``a``."""
    return LEFT + int(bank_of(a)) * (WIDE + GAP), TOP + int(row_of(a)) * ROW


def lane(m: float) -> float:
    return 280 + 55 * m


def level(v: float) -> int:
    return 0 if v < 0.04 else int(np.ceil(min(v, 1.0) ** 0.7 * 9))


def words(addresses, values, wipe: bool = False) -> str:
    """The words at some addresses, one path per colour; ``wipe`` first clears the places, so that nothing of the old words shines
    through at the edges."""
    paths: dict[int, str] = {}
    old = "".join("M{} {:g}h{}v{}h-{}z".format(corner(a)[0] - 1, corner(a)[1] - 0.5, WIDE + 2, ROW, WIDE + 2) for a in addresses) if wipe else ""
    for a, v in zip(addresses, values):
        x, y = corner(a)
        k = level(v)
        paths[k] = paths.get(k, "") + f"M{x} {y}h{WIDE}v{ROW - 1}h-{WIDE}z"
    return (f'<path class="wipe" d="{old}"/>' if wipe else "") + "".join(f'<path class="c{k}" d="{d}"/>' for k, d in sorted(paths.items()))


def frames(addresses, cls: str) -> str:
    return f'<path class="{cls}" d="' + "".join("M{} {}h{}v{}h-{}z".format(corner(a)[0] - 1, corner(a)[1] - 1, WIDE + 2, ROW + 1, WIDE + 2) for a in addresses) + '"/>'


def say(film: Film, text: str, t0: float, t1: float, size: float = 27) -> str:
    assert film.letter.width(text, size) < W - 128, (text, film.letter.width(text, size))
    return film.during(film.letter(text, 64, FOOT, size), t0, t1, 0.4)


def loading(film: Film, size) -> str:
    """The paper, the pen, the beam from the pen to the row that is being filled, and the words as they come."""
    letter = film.letter
    x = signal()
    px = X0 + np.arange(513) * (X1 - X0) / 512
    py = BASE - np.append(x, x[0]) * GAIN
    film.defs.append(f'<pattern id="paper" width="30" height="30" patternUnits="userSpaceOnUse" x="{X0 % 30}" y="{BASE % 30}">'
                     f'<path class="mm" d="{"".join(f"M{v} 0v30M0 {v}h30" for v in range(MM, 30, MM))}"/><path class="cm" d="M0 0v30M0 0h30"/></pattern>'
                     f'<pattern id="memory" width="{WIDE + GAP}" height="{ROW}" patternUnits="userSpaceOnUse" x="{LEFT}" y="{TOP}"><rect class="c0" width="{WIDE}" height="{ROW - 1}"/></pattern>')
    out = [f'<rect width="{W}" height="{PAPER}" fill="url(#paper)"/><path class="cm" d="M0 {PAPER}H{W}"/>',
           "".join(letter(f"{n}", X0 + n * (X1 - X0) / 512, PAPER - 9, 17, "quiet", 0.5) for n in range(0, 513, 64)),
           f'<rect x="{LEFT}" y="{TOP}" width="{8 * (WIDE + GAP)}" height="{64 * ROW}" fill="url(#memory)"/>']
    pace = (FULL - LOAD) / 64
    first = []
    for r in range(64):
        a = np.arange(8 * r, 8 * r + 8)
        shown = [(0, 0), (LOAD + (r + 1) * pace, 1)]
        out.append(film.g(words(a, size[0][a], wipe=True), show=shown))
        cx, cy = corner(8 * r)
        first.append(film.g(f'<circle class="mark" cx="{cx + 7}" cy="{cy + 3.5}" r="3"/>', show=shown))
    out.append(film.g("".join(first), fade=[(0, 1), (GO + 4.0, 1), (GO + 4.6, 0)]))
    for n in range(0, 512, 4):  # the trace follows the pen in short pieces
        out.append(film.g(line(np.stack([px[n:n + 5], py[n:n + 5]], axis=1), "trace"), show=[(0, 0), (LOAD + (n + 3) / 512 * (FULL - LOAD), 1)]))
    keys, pen = [], []
    for n in range(0, 513, 4):
        t = LOAD + n / 512 * (FULL - LOAD)
        p = np.array([px[n], py[n]])
        y = TOP + min(n / 8, 63.5) * ROW
        a, b = (np.array([LEFT, y]) - p) / 256, (np.array([LEFT + 8 * WIDE + 7 * GAP, y]) - p) / 256
        keys.append((t, (*a, *b, *p), "linear"))
        pen.append((t, tuple(p), "linear"))
    beam = film.g('<path class="part" d="M0 0H256L0 256z"/>', fade=[(0, 0), (LOAD, 1), (FULL, 1), (FULL + 0.4, 0)], matrix=keys)
    pen = film.g('<circle class="mark" r="6.5"/>', fade=[(0, 0), (LOAD - 0.3, 0), (LOAD, 1), (FULL, 1), (FULL + 0.4, 0)], shift=pen)
    title = "One second of the signal: 512 samples"
    out += [beam, f'<rect class="back" x="12" y="9" width="{letter.width(title, 23) + 18:.0f}" height="31"/>' + letter(title, 21, 32, 23), pen]
    out.append(letter("Eight memories of 64 words", LEFT, 212, 24) + "".join(letter(f"{j}", LEFT + j * (WIDE + GAP) + WIDE / 2, TOP - 10, 18, "quiet", 0.5) for j in range(8)))
    return "".join(out)


def computing(film: Film, size, issue) -> str:
    """Every butterfly: the eight words it reads are framed in the cycle of its issue, and its results stand there LAT - 1 cycles later."""
    out, rings = [], []
    for cycle, p, b in issue:
        a = pass_addresses(p)[b]
        out.append(film.g(words(a, size[p + 1][a], wipe=True), show=[(0, 0), (when(cycle + LAT - 1 + 0.9), 1)]))
        slow = SLOW < cycle < SLOW + LAT
        if cycle != SLOW:
            rings.append(film.g(frames(a, "next" if slow else "ring"), show=[(0, 0), (when(cycle), 1), (when(cycle + 1), 0)]))
    return "".join(out + rings)


def network(film: Film) -> str:
    """The way of the words: crossbar, three stages, turns; and the way back."""
    letter = film.letter
    out = []
    s = (SLOW // 8 + SLOW % 8) % 8
    cross = "".join(f"M{XIN} {lane((m + s) % 8)}L{XSLOT} {lane(m)}" for m in range(8))
    straight = "".join(f"M{XSLOT} {lane(m)}H{OUT}" for m in range(8))
    stages = []
    for x0, x1, d in ((XSLOT, S1, 4), (TURN + 18, S2, 2), (S2, S3, 1)):
        stages.append("".join(f"M{x0} {lane(m)}L{x1} {lane(m ^ d)}" for m in range(8)))
    out.append(f'<path class="edge" d="{cross}{straight}{"".join(stages)}"/>')
    lit = [(cross, SLOW + 0.55, SLOW + 1), (stages[0], SLOW + 1, SLOW + 2), (stages[1], SLOW + 6, SLOW + 6.5), (stages[2], SLOW + 6.5, SLOW + 7)]
    for d, a, b in lit:
        out.append(film.g(f'<path class="hand" d="{d}"/>', fade=[(0, 0), (when(a), 0), (when(a) + 0.15, 1), (when(b), 1), (when(b) + 0.3, 0)]))
    out.append(f'<path class="wire" d="M{OUT} {lane(0)}h22V{lane(7) + 42}H{LEFT + 8 * (WIDE + GAP) + 6}m9 -5l-9 5l9 5"/>')
    out.append(f'<path class="wire" d="M{OUT} {lane(0)}V{lane(7)}M{OUT} {lane(0)}h22" stroke-opacity=".5"/>')
    for x, text in (((XIN + XSLOT) / 2, "crossbar"), ((S1 + S3) / 2, "butterfly"), (SPIN, "turns")):
        out.append(letter(text, x, TOP - 10, 18, "quiet", 0.5))
    out.append(letter("back to the same places", (XIN + OUT) / 2, lane(7) + 34, 18, "quiet", 0.5))
    return "".join(out)


def dials(film: Film, issue) -> str:
    """The rotators: three between the stages (always the same angles) and seven at the outputs (the twiddle factors)."""
    out = []
    face = '<circle class="box" r="15"/><path class="rule" d="M0 0H15"/>'
    for i in (1, 2, 3):
        keys = [(0, 0), (when(SLOW + 2), 0), (when(SLOW + 6), 45 * i), (when(SLOW + LAT) + 0.5, 45 * i)]
        out.append(f'<g transform="translate({TURN} {lane(4 + i)})">{face}{film.g(f"<path class={chr(34)}hand{chr(34)} d={chr(34)}M0 0H13{chr(34)}/>", turn=keys)}</g>')
    for m, k in enumerate(ORDER):
        if k == 0:
            continue
        angle = pass_twiddle_q(0)[SLOW, k] * 180 / 512
        keys = [(0, 0), (when(SLOW + 7), 0), (when(SLOW + LAT - 1), angle, "step")]
        for cycle, p, b in issue:
            if cycle > SLOW and p < 2:
                keys.append((when(cycle + LAT - 1), pass_twiddle_q(p)[b, k] * 180 / 512, "step"))
        keys.append((when(issue[-1][0]), 0, "step"))
        out.append(f'<g transform="translate({SPIN} {lane(m)})">{face}{film.g(f"<path class={chr(34)}hand{chr(34)} d={chr(34)}M0 0H13{chr(34)}/>", turn=keys)}</g>')
    return "".join(out)


def journey(film: Film, state) -> str:
    """The eight words of the butterfly SLOW on their way, one clock cycle after the other."""
    a = pass_addresses(0)[SLOW]
    before = np.abs(state[0]).max()
    after = np.abs(state[1]).max()
    lines = inside(state[0][a])
    out = [film.g(frames(a, "ring"), fade=[(0, 0), (when(SLOW) - 0.1, 0), (when(SLOW), 1), (when(SLOW + LAT - 1 + 0.9), 1), (when(SLOW + LAT) + 0.6, 0)])]
    T = when
    for m in range(8):
        x, y = corner(a[m])
        cx, cy = x + WIDE / 2, y + ROW / 2
        bx, by = corner(a[ORDER[m]])  # the output on line m goes to the word of that number
        way = [(0, (cx, cy)), (T(SLOW + 0.1), (cx, cy)), (T(SLOW + 0.55), (XIN, lane(bank_of(a[m])))), (T(SLOW + 1), (XSLOT, lane(m))),
               (T(SLOW + 2), (S1 - 4, lane(m))), (T(SLOW + 5.5), (S1 - 4, lane(m))), (T(SLOW + 6), (TURN + 18, lane(m)), "linear"),
               (T(SLOW + 7), (S3, lane(m))), (T(SLOW + 7.4), (SPIN - 34, lane(m))), (T(SLOW + 10.5), (SPIN - 34, lane(m))), (T(SLOW + 11), (OUT, lane(m))),
               (T(SLOW + 11.9), (bx + WIDE / 2, by + ROW / 2))]
        # the scale of the colours goes from the one before the pass to the one after it, with the halvings of the three stages
        scale = [before, before + (after - before) / 3, before + (after - before) / 3, before + (after - before) * 2 / 3, after]
        moments = [0, T(SLOW + 1.5), T(SLOW + 4), T(SLOW + 6.45), T(SLOW + 6.95)]
        token = ""
        for i, (v, t) in enumerate(zip(lines, moments)):
            shown = ([(0, 0)] if t > 0 else []) + [(t, 1)] + ([(moments[i + 1], 0)] if i < 4 else [])
            token += film.g(f'<rect class="c{level(v[m] / scale[i])}" x="-15" y="-7" width="30" height="14" rx="3"/>', show=shown)
        token += '<rect class="ring" x="-15" y="-7" width="30" height="14" rx="3"/>'
        out.append(film.g(token, show=[(0, 0), (T(SLOW + 0.1), 1), (T(SLOW + 11.9), 0)], shift=way))
    return "".join(out)


def ruler(film: Film, issue) -> str:
    """The 207 clock cycles: three passes, the pause after the first one and the way of the last butterfly."""
    letter = film.letter
    last = issue[-1][0] + LAT
    x, y, wide = XIN - 8, lane(7) + 72, 300
    px = wide / last
    starts = [c for c, _p, b in issue if b == 0]
    out = ""
    for p, c in enumerate(starts):
        slow = [(when(n), (n / 64, 1), "linear") for n in (SLOW, SLOW + LAT)] if p == 0 else []
        fill = film.g(f'<rect class="mark" width="{64 * px - 3:.1f}" height="9"/>', stretch=[(when(c), (0.0001, 1), "linear"), *slow, (when(c + 64), (1, 1))])
        out += f'<g transform="translate({x + c * px:.1f} {y})"><rect class="bar" width="{64 * px - 3:.1f}" height="9"/>{fill}</g>' + letter(f"pass {p + 1}", x + (c + 32) * px, y + 31, 18, "quiet", 0.5)
    out += letter("clock", x + wide + 20, y + 14, 18, "quiet") + letter("cycle", x + wide + 20, y + 31, 18, "quiet")
    return out + counter(film, [when(c) for c in range(last + 1)], X1, y + 24, 38)


def spectrum(film: Film, state, t0: float) -> str:
    """The six words that are bright, laid out by their frequency."""
    letter = film.letter
    left, right, foot, tall, top = 712, 1126, 676, 330, 20
    a = np.arange(512)
    size = np.abs(state[3])
    k = output_index(a)
    f = np.where(k > 256, k - 512, k)
    best = a[size > 0.3 * size.max()]
    assert sorted(f[best].tolist()) == [-16, -10, -6, 6, 10, 16] and np.sort(size)[-7] < 0.02 * size.max()
    px = (right - left) / (2 * top)
    out = f'<path class="axis" d="M{left} {foot}H{right}"/>' + letter("frequency in Hz", (left + right) / 2, foot + 66, 20, "quiet", 0.5)
    out += letter("mirror image", left + 0.25 * (right - left), 300, 19, "quiet", 0.5)
    fly = ""
    for n, i in enumerate(best):
        x = left + (f[i] + top) * px
        h = size[i] / size.max() * tall
        t = t0 + 0.8 + 0.12 * n
        text = f"{f[i]}".replace("-", "−")
        out += f'<path class="axis" d="M{x:.1f} {foot}v8"/>' + letter(text, x, foot + 34, 21, "ink" if f[i] > 0 else "quiet", 0.5)
        bar = f'<rect class="c{level(size[i] / size.max())}" x="-9" y="{-h:.1f}" width="18" height="{h:.1f}"/>'
        out += f'<g transform="translate({x:.1f} {foot})">' + film.g(bar, stretch=[(0, (1, 0.0001)), (t + 1.1, (1, 0.0001)), (t + 2.0, (1, 1))]) + "</g>"
        cx, cy = corner(i)
        fly += film.g(frames([i], "ring"), fade=[(0, 0), (t0, 0), (t0 + 0.5, 1), (END - 0.5, 1), (END, 0)])
        fly += film.g(f'<rect class="c{level(size[i] / size.max())}" x="-15" y="-7" width="30" height="14" rx="3"/><rect class="ring" x="-15" y="-7" width="30" height="14" rx="3"/>',
                      show=[(0, 0), (t, 1), (t + 1.3, 0)], shift=[(0, (cx + WIDE / 2, cy + ROW / 2)), (t, (cx + WIDE / 2, cy + ROW / 2)), (t + 1.2, (x, foot - 6))])
        ly = cy - 9 if cy > TOP + 30 else cy + ROW + 20  # the uppermost one has its name below
        name = f'<rect class="back" x="{cx + WIDE / 2 - 30}" y="{ly - 18}" width="60" height="23"/>' + letter(text + " Hz", cx + WIDE / 2, ly, 19, "mark", 0.5)
        fly += film.g(name, fade=[(0, 0), (t, 0), (t + 0.5, 1), (END - 0.5, 1), (END, 0)])
    return film.during(out, t0, END) + fly


def film() -> tuple[Film, str]:
    f = Film(W, H, END, poster=when(SLOW + 4))
    letter = f.letter
    state, rtl = passes()
    size = np.abs(state) / np.abs(state).max(axis=1, keepdims=True)
    issue = rtl.issue_schedule(stall_cycles())
    done = when(issue[-1][0] + LAT)
    assert issue[-1][0] + LAT == rtl.done_cycle == 207
    body = f.during(loading(f, size) + computing(f, size, issue), 0, END)
    starts = [when(c) for c, _p, b in issue if b == 0]
    heads = [("The way through the processor", 0.0, GO + 0.9), ("One butterfly in slow motion", GO + 0.9, when(SLOW + LAT)), ("First pass: words 64 apart", when(SLOW + LAT), starts[1]),
             ("Second pass: words 8 apart", starts[1], starts[2]), ("Third pass: words side by side", starts[2], done + 0.3), ("The spectrum", done + 0.3, END)]
    body += "".join(f.during(letter(text, XIN - 8, 212, 24), a, b, 0.25) for text, a, b in heads)
    body += f.during(network(f) + dials(f, issue), 0, done + 0.4) + f.g(ruler(f, issue), fade=[(0, 0), (0.5, 1), (done + 0.2, 1), (done + 0.8, 0)])
    body += journey(f, state) + spectrum(f, state, done + 0.6)
    body += f.g(letter("207", X1, 250, 60, "mark", 1) + letter("clock cycles", X1, 282, 21, "quiet", 1), fade=[(0, 0), (done + 0.6, 0), (done + 1.1, 1), (END - 0.5, 1), (END, 0)])
    marks = [0.0, GO, when(SLOW + 6), when(SLOW + LAT), done]
    text = ["512 samples fill eight memories row by row, and every row begins in another memory.",
            "So the eight words of a butterfly always come from eight different memories at once.",
            "The butterfly sorts by frequency: here three of eight words stay bright, five go dark.",
            "One butterfly starts in every clock cycle, 64 in a pass. Every pass sorts once more.",
            "Six bright words are left. They are the spectrum of the three waves: 6, 10 and 16 Hz."]
    body += "".join(say(f, words_, a, b) for words_, a, b in zip(text, marks, [*marks[1:], END]))
    return f, body + chapters(f, marks, H - 22)


LABEL = ("One second of a signal with waves of 6, 10 and 16 hertz fills eight memories. In slow motion eight words leave eight different memories, pass the crossbar, "
         "the butterfly and the rotators, and return to their places. After three passes and 207 clock cycles only six words are bright: the spectrum.")
