"""Figure sheets 46-53: Figs. 3 and 17 and Tables 1, 2 and 6 of the paper, explained.

* fig46: Fig. 3, the whole estimator redrawn on one page, block by block
* fig47: Fig. 3 at work: which blocks and paths each of the six steps from samples to spectrum uses
* fig48: Tables 1 and 2: the two register sequences as 8 x 8 arrays, clock by clock
* fig49: Tables 1 and 2 as printed, drawn as a timeline of all 128 registers
* fig50: Fig. 17, the shift-and-add network of the central rotational unit, with the multiple each tree forms
* fig51: one rotation of Table 6 worked through: coefficient pair, shifts and adds, radius
* fig52: Table 6 as geometry: the 128 coefficient pairs in the plane
* fig53: Table 6 as hardware: what each rotation costs on its own and what Fig. 17 shares

Basis: the paper (its text, Fig. 3, Fig. 17 through ``data/paper_fig17_*.csv``, Tables 1, 2 and 6 through ``data/``).  Numbers
worked out here from those (sums, multiples, the example rotation) are named as such on the sheets.  The sheets are 100
units wide, so that their lettering is readable at the width of the README.
Run with ``python python/scripts/make_paper_figures.py`` (``--only fig46,fig50`` for some sheets).
"""
from __future__ import annotations

import argparse
import math
from collections import Counter

from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

from _common import FIGS
from btpsd import crunet as X
from btpsd import paperdata
from btpsd import regseq as Q
from btpsd.viz import GRID, INK, INK2, KIND, MUTED, PAL, SURF, Diagram, tint

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (PAL[k] for k in ("blue", "orange", "aqua", "yellow", "magenta", "green", "violet", "red"))
W = 100.0
MONO = "DejaVu Sans Mono"


# ---------------------------------------------------------------------------------------------------------------
# drawing parts
# ---------------------------------------------------------------------------------------------------------------
def heading(D, title, *lines, fs=12.5):
    """Sheet title and one or two lines of subtitle, sized for the README."""
    D.ax.text(2.0, D.h - 2.0, title, fontsize=fs, fontweight="bold", color=INK, va="top", ha="left")
    for i, s in enumerate(lines):
        D.ax.text(2.0, D.h - 6.3 - 2.55 * i, s, fontsize=8.0, color=INK2, va="top", ha="left")


def trap(D, x, y, w, h, wide="right", kind="control", lw=0.9, active=True, z=2.2):
    """Multiplexer (``wide="left"``) or demultiplexer (``wide="right"``); ``x, y`` is the lower left corner."""
    c = 0.20 * h
    pts = {"right": [(x, y + c), (x + w, y), (x + w, y + h), (x, y + h - c)],
           "left": [(x, y), (x + w, y + c), (x + w, y + h - c), (x, y + h)]}[wide]
    col = PAL[KIND[kind]] if active else "#c9c8c4"
    D.ax.add_patch(Polygon(pts, closed=True, fc=tint(col, 0.70) if active else "#f1f0ee", ec=col, lw=lw, zorder=z, joinstyle="round"))


def badge(D, x, y, n, r=1.45, fs=7.4, col=INK):
    D.ax.add_patch(Circle((x, y), r, fc=col, ec=SURF, lw=0.9, zorder=8))
    D.ax.text(x, y - 0.05, str(n), color="#ffffff", fontsize=fs, ha="center", va="center", fontweight="bold", zorder=9)


def pill(D, x, y, s, fs=7.2, fc=INK, tc="#ffffff", w=None, h=2.5, ha="center"):
    """Dark label such as ``Table 1``; ``x`` is its centre (or left end)."""
    w = w or 0.93 * len(s) * fs / 7.2 + 2.0
    x0 = x - w / 2 if ha == "center" else x
    D.ax.add_patch(FancyBboxPatch((x0, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=1.1", fc=fc, ec="none", zorder=7))
    D.ax.text(x0 + w / 2, y - 0.05, s, fontsize=fs, color=tc, ha="center", va="center", fontweight="bold", zorder=8)


def cells(D, x, y, n, cw, ch, fc="#ffffff", ec=MUTED, lw=0.6, texts=None, fs=6.0, tc=INK, z=2.5):
    """A row of ``n`` cells; ``fc`` may be a list."""
    for i in range(n):
        D.ax.add_patch(Rectangle((x + i * cw, y), cw, ch, fc=fc[i] if isinstance(fc, (list, tuple)) else fc, ec=ec, lw=lw, zorder=z))
        if texts and texts[i]:
            D.ax.text(x + (i + 0.5) * cw, y + ch / 2 - 0.05, texts[i], fontsize=fs, color=tc, ha="center", va="center", zorder=z + 1)


def line(D, pts, col=INK2, lw=1.1, z=2.4, ls="-"):
    D.ax.plot(*zip(*pts), color=col, lw=lw, ls=ls, zorder=z, solid_capstyle="butt", solid_joinstyle="miter")


def arrow(D, pts, col=INK2, lw=1.1, z=2.4, ls="-", both=False, size=7.0):
    """Polyline with a head at the end (``both``: at both ends)."""
    line(D, pts, col, lw, z, ls)
    kw = dict(arrowprops=dict(arrowstyle="-|>,head_length=0.42,head_width=0.22", color=col, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=size),
              zorder=z + 0.1)
    D.ax.annotate("", xy=pts[-1], xytext=pts[-2], **kw)
    if both:
        D.ax.annotate("", xy=pts[0], xytext=pts[1], **kw)


def swatches(D, x, y, items, fs=6.9, gap=1.8, per=0.62):
    """Colour key on one line: ``(kind, label)`` pairs."""
    for kind, lab in items:
        col = PAL[KIND[kind]]
        D.ax.add_patch(Rectangle((x, y - 0.85), 1.9, 1.7, fc=tint(col, 0.72), ec=col, lw=0.8, zorder=3))
        D.text(x + 2.6, y, lab, fs=fs, ha="left")
        x += 2.6 + per * len(lab) * fs / 6.9 + gap


def brace(D, x0, x1, y, down=1.1, col=INK2, lw=0.9):
    """Bracket under (``down > 0``) or over a row of cells."""
    line(D, [(x0, y), (x0, y - down), (x1, y - down), (x1, y)], col, lw)


# ---------------------------------------------------------------------------------------------------------------
# fig46: Fig. 3 of the paper, redrawn
# ---------------------------------------------------------------------------------------------------------------
BLOCKS_OF_FIG3 = [
    ("Barrel shifter", "hands every input sample to its bank"),
    ("Banks M_1 ... M_8", "dual port: one word out and one word in per clock"),
    ("Registers R0 ... R63", "first sequence: collects the words of eight butterflies"),
    ("Radix-8 butterfly unit", "the only butterfly of the FFT, used in every pass"),
    ("Registers R64 ... R127", "second sequence: puts the results back in bank order"),
    ("Last row of DEMUXs", "next pass (to the banks) or finished spectrum (to M_9)"),
    ("Memory M_9", "keeps the previous chunk, because segments overlap by half"),
    ("Radix-2 butterfly bank", "even bins: the sum of the two chunk spectra"),
    ("Common multiplier unit", "shift-and-add products for both filters, one after the other"),
    ("Fractional-delay filter", "odd bins: six taps, half a sample of delay"),
    ("Window filter", "1, 3 or 5 taps on the spectrum (Table 4 of the paper)"),
    ("Square unit", "adds odd numbers until the sum is the square"),
    ("Save/Add unit", "adds up the segments; the scaling makes a division unnecessary"),
]


def _register(D, x, y, s="REG", w=5.6):
    D.ax.add_patch(Rectangle((x, y - 1.3), w, 2.6, fc="#ffffff", ec=INK2, lw=0.9, zorder=3))
    D.text(x + w / 2, y, s, fs=6.6, color=INK)


def _accumulator(D, xa, ya, gap=3.4):
    """Adder with a register in its loop; returns nothing, the adder sits at ``(xa, ya)``."""
    D.adder(xa, ya, "+", r=1.25)
    _register(D, xa + gap, ya)
    arrow(D, [(xa + 1.25, ya), (xa + gap, ya)], size=5.5)
    line(D, [(xa + gap + 5.6, ya), (xa + gap + 6.6, ya), (xa + gap + 6.6, ya - 2.7), (xa, ya - 2.7)])
    arrow(D, [(xa, ya - 2.7), (xa, ya - 1.25)], size=5.5)


def fig46_estimator():
    H = 196.0
    D = Diagram(W, H)
    heading(D, "Fig. 3 of the paper, block by block",
            "One radix-8 butterfly, eight memory banks and two register sequences compute the 512-point FFT; the same",
            "shift-and-add unit then multiplies for both filters. The numbers lead to the list at the bottom.")
    # ---- control unit
    y0, hu = 158.5, 25.5
    D.ax.add_patch(FancyBboxPatch((21.5, y0), 76.5, hu, boxstyle="round,pad=0,rounding_size=1.2", fc=tint(VIOLET, 0.95), ec=VIOLET, lw=1.0, zorder=0.8))
    D.text(23.8, y0 + hu - 2.6, "Central control unit", fs=8.6, bold=True, color=INK, ha="left")
    bs = D.box(24.0, y0 + 4.0, 17.5, 14.5, "Barrel shifter\nchooses the bank\nM_1 ... M_8", "control", fs=7.9)
    cw, cx, cy = 3.05, 49.0, y0 + 13.6
    shade = [tint(VIOLET, 0.55)] * 7 + [tint(VIOLET, 0.80)] * 8
    D.text(cx, cy + 8.2, "15-bit main counter", fs=7.9, bold=True, color=INK, ha="left")
    D.text(cx + 3.5 * cw, cy + 4.5, "pass counter, 7 bits", fs=7.0)
    D.text(cx + 11 * cw, cy + 4.5, "butterfly counter, 8 bits", fs=7.0)
    cells(D, cx, cy, 15, cw, 3.1, shade, VIOLET, 0.7, [str(14 - i) for i in range(15)], 6.8)
    for i0, i1, yy, txt, side in ((0, 3, cy - 2.6, "3 MSB: which bank", "right"), (7, 15, cy - 5.7, "8 LSB: MUXs and DEMUXs", "left"),
                                  (11, 15, cy - 8.8, "4 LSB: how far the barrel shifter turns", "left")):
        D.ax.add_patch(Rectangle((cx + i0 * cw + 0.15, yy), (i1 - i0) * cw - 0.3, 1.5, fc=VIOLET, ec="none", zorder=2.5))
        for i in (i0, i1):
            line(D, [(cx + i * cw + (0.15 if i == i0 else -0.15), cy), (cx + i * cw + (0.15 if i == i0 else -0.15), yy + 1.5)], tint(VIOLET, 0.45), 0.6, ls=(0, (2, 2)))
        x = cx + i1 * cw + 1.0 if side == "right" else cx + i0 * cw - 1.0
        D.text(x, yy + 0.7, txt, fs=7.0, ha="left" if side == "right" else "right")
    D.text(cx + 15 * cw, cy - 11.0, "Controller_1: 8 AND and 8 OR gates make the select signals", fs=7.0, ha="right")
    arrow(D, [(2.0, bs.c[1]), (bs.x, bs.c[1])], INK2, 1.4)
    D.text(2.0, bs.c[1] + 1.9, "Input samples", fs=8.0, bold=True, color=INK, ha="left")
    badge(D, bs.x, bs.y + bs.h, 1)

    # ---- the array: eight channels
    top, pitch, rh = 148.0, 6.1, 4.3
    row = lambda k: top - 3.0 - k * pitch  # noqa: E731  centre of channel k
    bot = row(7) - rh / 2
    ytop = row(0) + rh / 2
    xm, wm, wt, wr = 7.0, 8.0, 2.5, 15.6
    xd1, xr1 = 17.6, 21.6
    xm1 = xr1 + wr + 1.6
    xb, wb = 45.6, 11.4
    xd2 = 60.8
    xr2 = xd2 + wt + 1.5
    xm2 = xr2 + wr + 1.6
    xd3 = xm2 + wt + 2.2
    x9, w9 = 93.0, 5.4
    fcs = [tint(BLUE, 0.90 - 0.075 * i) for i in range(8)]
    for k in range(8):
        y = row(k)
        D.box(xm, y - rh / 2, wm, rh, f"M_{k + 1}", "memory", fs=7.9, header=False)
        arrow(D, [(xm + wm, y), (xd1, y)])
        arrow(D, [(xm1 + wt, y), (xb, y)])
        arrow(D, [(xb + wb, y), (xd2, y)])
        line(D, [(xm2 + wt, y), (xd3, y)])
        for xd, xr, xq, r0 in ((xd1, xr1, xm1, 0), (xd2, xr2, xm2, 64)):
            trap(D, xd, y - rh / 2, wt, rh, "right")
            cells(D, xr, y - rh / 2, 8, wr / 8, rh, fcs, "#ffffff", 0.7)
            D.ax.add_patch(Rectangle((xr, y - rh / 2), wr, rh, fc="none", ec=BLUE, lw=0.9, zorder=2.8))
            D.text(xr + wr / 2, y, f"R{r0 + 8 * k} ... R{r0 + 8 * k + 7}", fs=7.2, color=INK)
            trap(D, xq, y - rh / 2, wt, rh, "left")
            for xa, xe in ((xd + wt, xr), (xr + wr, xq)):
                for j in (-1.4, -0.7, 0, 0.7, 1.4):
                    line(D, [(xa, y + j), (xe, y + j)], MUTED, 0.5)
        trap(D, xd3, y - rh / 2, wt - 0.4, rh, "right")
        arrow(D, [(xd3 + wt - 0.4, y - 0.95), (x9, y - 0.95)])
    D.box(x9, bot, w9, ytop - bot, "M_9", "memory", fs=9.0, header=False)
    r8 = D.box(xb, bot, wb, ytop - bot, "", "compute", fs=8.0, header=False)
    D.text(r8.c[0], r8.c[1] + 5.0, "Radix-8\nbutterfly\nunit", fs=8.8, bold=True, color=INK)
    D.text(r8.c[0], r8.c[1] - 4.6, "eight words\nin and out\nper clock", fs=7.0)
    yh = top + 1.6
    for x, s in ((xd1 + wt / 2, "1:8"), (xm1 + wt / 2, "8:1"), (xd2 + wt / 2, "1:8"), (xm2 + wt / 2, "8:1")):
        D.text(x, yh - 0.7, s, fs=6.8, color=VIOLET, bold=True)
    D.text(xd3 + wt / 2 - 0.2, bot - 1.3, "1:2", fs=6.8, color=VIOLET, bold=True)
    D.ax.add_patch(Rectangle((91.2, ytop + 2.3), 7.2, 2.7, fc=tint(VIOLET, 0.78), ec=VIOLET, lw=0.8, zorder=2.5))
    D.text(94.8, ytop + 3.6, "Controller_2", fs=6.3, color=INK)
    arrow(D, [(91.2, ytop + 3.6), (xd3 + 1.3, ytop + 3.6), (xd3 + 1.3, ytop - 0.25)], VIOLET, 0.9, size=5.5)
    pill(D, xr1 + wr / 2, yh, "Table 1")
    pill(D, xr2 + wr / 2, yh, "Table 2")
    # feedback bus over the top, back into the banks; barrel shifter from above
    xf, yb = xd3 + wt + 1.1, top + 5.0
    for k in range(8):
        line(D, [(xd3 + wt - 0.4, row(k) + 0.95), (xf, row(k) + 0.95)], BLUE, 1.0)
        arrow(D, [(3.4, row(k) - 0.95), (xm, row(k) - 0.95)], BLUE, 1.0)
        arrow(D, [(5.0, row(k) + 0.95), (xm, row(k) + 0.95)], VIOLET, 1.0)
    line(D, [(xf, row(7) + 0.95), (xf, yb), (3.4, yb), (3.4, row(7) - 0.95)], BLUE, 1.6)
    line(D, [(bs.x + 4.0, bs.y), (bs.x + 4.0, y0 - 2.2), (5.0, y0 - 2.2), (5.0, row(7) + 0.95)], VIOLET, 1.3)
    D.text(60.0, yb + 1.5, "interim samples back to M_1 ... M_8 for the next pass", fs=7.4, color="#1d5fb4", bold=True)
    for x, n in ((xm, 2), (xr1, 3), (r8.x, 4), (xr2, 5), (xd3 - 0.9, 6), (x9, 7)):
        badge(D, x, ytop + (0.9 if n == 6 else 0.0), n)

    # ---- the lower part of the rotational unit
    yl = bot - 22.6
    D.ax.add_patch(Rectangle((xb - 2.0, yl - 1.4), wb + 4.0, ytop - yl + 3.0, fc="none", ec=AQUA, lw=1.1, ls=(0, (4, 2)), zorder=1.5))
    r2 = D.box(xb, yl + 11.6, wb, 8.2, "", "compute", header=False)
    cm = D.box(xb, yl, wb, 8.2, "", "compute", header=False)
    D.text(*r2.c, "Radix-2\nbutterfly bank", fs=7.6, bold=True, color=INK)
    D.text(*cm.c, "Common\nmultiplier unit", fs=7.6, bold=True, color=INK)
    badge(D, r2.x, r2.y + r2.h, 8)
    badge(D, cm.x, cm.y + cm.h, 9)
    pill(D, xb - 11.3, yl + 16.6, "Fig. 17, Table 6", w=16.5)
    D.text(xb - 3.4, yl + 13.6, "The three green units are one\ncentral rotational unit (CRU):\nonly shifts and additions", fs=7.4, ha="right", va="top")
    y2 = r2.c[1]
    arrow(D, [(x9 + 1.3, bot), (x9 + 1.3, y2 + 1.7), (r2.x + r2.w, y2 + 1.7)])
    arrow(D, [(r2.x + r2.w, y2 - 1.5), (x9 + 2.9, y2 - 1.5), (x9 + 2.9, bot)])
    D.text(76.0, y2 + 3.3, "x1(n), x2(n): the two chunk spectra", fs=7.2)
    D.text(76.0, y2 - 3.1, "even bins X(2n) = x1(n) + x2(n)", fs=7.2)

    # ---- filters, squarer, accumulator
    yc, hc = 39.0, 23.0
    boxes = [(67.3, 30.7), (33.6, 31.6), (17.7, 13.8), (2.0, 13.6)]
    for (x, w), name, ctrl, n in zip(boxes, ("Fractional-delay filter", "Window filter", "Square unit", "Save/Add unit"),
                                     ("Controller_3", "Controller_4", "Controller_5", "Controller_6"), (10, 11, 12, 13)):
        col = PAL[KIND["compute" if n < 13 else "accum"]]
        D.ax.add_patch(FancyBboxPatch((x, yc), w, hc, boxstyle="round,pad=0,rounding_size=1.0", fc=tint(col, 0.94), ec=col, lw=1.0, zorder=1.8))
        D.text(x + 2.4, yc + hc - 2.1, name, fs=7.9, bold=True, color=INK, ha="left")
        badge(D, x, yc + hc, n)
        D.ax.add_patch(Rectangle((x + 1.4, yc + 1.2), w - 2.8, 2.7, fc=tint(VIOLET, 0.78), ec=VIOLET, lw=0.8, zorder=2.5))
        D.text(x + w / 2, yc + 2.5, ctrl, fs=7.0, color=INK)
    ORANGE_D, BLUE_D, GREEN_D = "#c9501f", "#1d5fb4", "#12855c"
    ycm = yc + hc
    for (x, w), taps, bank, reg in ((boxes[0], [".125", "−.21", ".637", ".637", "−.21", ".125"], "Coefficient_Bank 1", "Shift Register 1"),
                                    (boxes[1], ["w−2", "w−1", "w0", "w1", "w2"], "Coefficient_Bank 2", "Shift Register 2")):
        n = len(taps)
        yt, xp = yc + 13.4, x + 16.6  # row of the banks; product, coefficient and sample wires at xp, xp + 1, xp + 2
        D.text(x + 1.2, yt + 3.9, bank, fs=6.7, ha="left")
        cells(D, x + 1.2, yt, n, 14.4 / n, 2.7, tint(ORANGE, 0.80), ORANGE, 0.7, taps, 5.9 if n == 6 else 6.5)
        xs = xp + 3.2
        D.text(xs, yt + 3.9, reg, fs=6.7, ha="left")
        cells(D, xs, yt, n, 7.4 / n, 2.7, tint(BLUE, 0.80), BLUE, 0.7)
        xe = xs + 7.4
        trap(D, xe + 0.7, yt - 0.1, 1.3, 2.9, "left", lw=0.8)  # chooses a new or a circulating sample
        line(D, [(xe, yt + 1.35), (xe + 0.7, yt + 1.35)], BLUE_D, 0.9)
        line(D, [(xp + 2.0, ycm), (xp + 2.0, yt + 1.35), (xs, yt + 1.35)], BLUE_D, 1.0)
        arrow(D, [(xp + 2.0, yt + 1.35), (xp + 2.0, yt - 1.5), (xe + 2.9, yt - 1.5), (xe + 2.9, yt + 0.7), (xe + 2.0, yt + 0.7)], BLUE_D, 0.9, size=5.0)
        line(D, [(x + 15.6, yt + 1.35), (xp + 1.0, yt + 1.35), (xp + 1.0, ycm)], ORANGE_D, 1.0)
        ya = yc + 8.0
        arrow(D, [(xp, ycm), (xp, ya + 1.25)], GREEN_D, 1.0, size=5.5)
        _accumulator(D, xp, ya, gap=3.0)
    x, w = boxes[0]
    arrow(D, [(x9 + 4.5, bot), (x9 + 4.5, yc + 13.4 + 2.05), (x + 16.6 + 3.2 + 7.4 + 2.0, yc + 13.4 + 2.05)], INK2, 1.1, size=5.5)
    x2 = boxes[1][0] + 16.6
    for i, (col, name) in enumerate(((GREEN_D, "product"), (ORANGE_D, "coefficient"), (BLUE_D, "sample"))):
        yb_ = ycm + 7.4 - 2.5 * i
        xl, xr = x2 + i, boxes[0][0] + 16.6 + i
        if i == 0:
            arrow(D, [(xl, cm.y), (xl, ycm - 0.01)], col, 1.0, size=0.1)
        else:
            arrow(D, [(xl, ycm), (xl, cm.y)], col, 1.0, size=5.5)
        line(D, [(xl, yb_), (xr, yb_), (xr, ycm)], col, 1.0)
        D.ax.add_patch(Circle((xl, yb_), 0.42, fc=col, ec="none", zorder=4))
        D.text(68.5, yb_ + 1.05, name, fs=6.8, color=col, bold=True)
    for (x, w), l1, l2 in ((boxes[2], "n² = 1 + 3 + ...", "+ (2n − 1)"), (boxes[3], "sum over the", "K segments")):
        D.text(x + w / 2, yc + 16.6, l1, fs=7.0, color=INK)
        D.text(x + w / 2, yc + 14.2, l2, fs=7.0, color=INK)
        _accumulator(D, x + 2.6, yc + 9.6, gap=2.6)
    ym, yt = yc + 8.0, yc + 13.4 + 2.05
    arrow(D, [(boxes[0][0] + 16.6 - 1.25, ym), (66.25, ym), (66.25, yt), (boxes[1][0] + 16.6 + 3.2 + 7.4 + 2.0, yt)], lw=1.3, size=6.0)
    arrow(D, [(boxes[1][0] + 16.6 - 1.25, ym), (boxes[2][0] + boxes[2][1], ym)], lw=1.5)
    arrow(D, [(boxes[2][0], ym), (boxes[3][0] + boxes[3][1], ym)], lw=1.5)
    arrow(D, [(8.8, yc), (8.8, yc - 3.8)], lw=1.5)
    D.text(10.4, yc - 2.3, "Output: power spectrum", fs=8.0, bold=True, color=INK, ha="left")

    # ---- the list
    for n, (name, what) in enumerate(BLOCKS_OF_FIG3, start=1):
        col, r = divmod(n - 1, 7)
        x, y = 3.4 + 49.0 * col, 31.0 - 4.55 * r
        badge(D, x, y, n)
        D.text(x + 2.6, y + 1.0, name, fs=7.6, bold=True, color=INK, ha="left")
        D.text(x + 2.6, y - 1.15, what, fs=7.0, ha="left")
    swatches(D, 50.6, 31.0 - 4.55 * 6, (("memory", "memory"), ("compute", "arithmetic"), ("control", "control, routing"), ("rom", "coefficients"), ("accum", "sum")),
             gap=1.9, per=0.55)
    D.save(FIGS / "fig46_estimator_explained")


# ---------------------------------------------------------------------------------------------------------------
# fig47: the same diagram at work, step by step
# ---------------------------------------------------------------------------------------------------------------
MINI = {  # name: (x, y, w, h, kind, label)
    "BS": (0.0, 24.0, 7.5, 4.0, "control", "barrel\nshifter"), "M": (0.0, 12.0, 7.5, 8.4, "memory", "M_1\n...\nM_8"),
    "RF1": (10.3, 12.0, 6.6, 8.4, "memory", "R0\n...\nR63"), "R8": (19.7, 12.0, 8.2, 8.4, "compute", "radix-8\nbutterfly"),
    "R2": (19.7, 8.0, 8.2, 3.1, "compute", "radix-2"), "MUL": (19.7, 4.0, 8.2, 3.1, "compute", "multiplier"),
    "RF2": (30.7, 12.0, 6.6, 8.4, "memory", "R64\n...\nR127"), "DM": (39.2, 12.0, 1.7, 8.4, "control", ""),
    "M9": (43.0, 12.0, 4.6, 8.4, "memory", "M_9"), "FD": (33.0, -4.0, 8.6, 4.4, "compute", "delay\nfilter"),
    "WIN": (20.4, -4.0, 8.6, 4.4, "compute", "window\nfilter"), "SQ": (10.0, -4.0, 7.2, 4.4, "compute", "square"),
    "SA": (0.0, -4.0, 7.2, 4.4, "accum", "save/\nadd"),
}
PATHS = {  # name: (points, arrow heads at both ends)
    "in": ([(16.0, 26.0), (7.5, 26.0)], False), "BS-M": ([(3.75, 24.0), (3.75, 20.4)], False),
    "M-RF1": ([(7.5, 16.2), (10.3, 16.2)], False), "RF1-R8": ([(16.9, 16.2), (19.7, 16.2)], False),
    "R8-RF2": ([(27.9, 16.2), (30.7, 16.2)], False), "RF2-DM": ([(37.3, 16.2), (39.2, 16.2)], False),
    "loop": ([(40.9, 18.6), (41.9, 18.6), (41.9, 22.2), (-1.8, 22.2), (-1.8, 16.2), (0.0, 16.2)], False),
    "DM-M9": ([(40.9, 14.2), (43.0, 14.2)], False),
    "M9-R2": ([(44.0, 12.0), (44.0, 10.4), (27.9, 10.4)], False), "R2-M9": ([(27.9, 8.8), (45.3, 8.8), (45.3, 12.0)], False),
    "M9-FD": ([(46.6, 12.0), (46.6, -1.8), (41.6, -1.8)], True), "FD-MUL": ([(37.3, 0.4), (37.3, 5.6), (27.9, 5.6)], True),
    "FD-WIN": ([(33.0, -1.8), (29.0, -1.8)], False), "WIN-MUL": ([(24.7, 0.4), (24.7, 4.0)], True),
    "WIN-SQ": ([(20.4, -1.8), (17.2, -1.8)], False), "SQ-SA": ([(10.0, -1.8), (7.2, -1.8)], False), "out": ([(0.0, -1.8), (-2.6, -1.8)], False),
}
STEPS = [
    ("Load a chunk", ("BS", "M"), ("in", "BS-M"),
     "The barrel shifter spreads the 512 samples of a new\nchunk over the eight banks."),
    ("Run three passes", ("M", "RF1", "R8", "RF2", "DM"), ("M-RF1", "RF1-R8", "R8-RF2", "RF2-DM", "loop"),
     "512 = 8 x 8 x 8: every word passes the butterfly three\ntimes and returns to its bank after each pass."),
    ("Keep the spectrum", ("M", "RF1", "R8", "RF2", "DM", "M9"), ("M-RF1", "RF1-R8", "R8-RF2", "RF2-DM", "DM-M9"),
     "The last pass goes to M_9, where the spectrum of the\nprevious chunk is waiting."),
    ("Even bins", ("M9", "R2"), ("M9-R2", "R2-M9"),
     "The radix-2 bank adds the two chunk spectra:\nX(2n) = x1(n) + x2(n)."),
    ("Odd bins", ("M9", "FD", "MUL"), ("M9-FD", "FD-MUL"),
     "Six taps delay both spectra by half a sample, back to M_9:\nX(2n+1) = x1(n+½) − x2(n+½)."),
    ("Window, square, add", ("FD", "WIN", "MUL", "SQ", "SA"), ("FD-WIN", "WIN-MUL", "WIN-SQ", "SQ-SA", "out"),
     "1, 3 or 5 taps apply the window; the squares join the\nrunning sum of the segments."),
]


def _mini(D, x0, y0, on, paths):
    """The estimator in small; blocks and paths that a step does not use are pale."""
    sx, sy = 0.895, 0.95
    v = lambda pts: [(x0 + sx * x, y0 + sy * y) for x, y in pts]  # noqa: E731
    for k, (pts, both) in PATHS.items():
        if k not in paths:
            arrow(D, v(pts), "#d9d8d4", 0.9, z=1.6, both=both, size=5.0)
    for k in paths:
        arrow(D, v(PATHS[k][0]), ORANGE, 2.3, z=3.4, both=PATHS[k][1], size=8.5)
    for k, (x, y, w, h, kind, lab) in MINI.items():
        act = k in on
        col = PAL[KIND[kind]]
        x, y, w, h = x0 + sx * x, y0 + sy * y, sx * w, sy * h
        if k == "DM":
            trap(D, x, y, w, h, "right", active=act)
            continue
        D.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.6", fc=tint(col, 0.70) if act else "#f4f3f1",
                                      ec=col if act else "#d0cfcb", lw=1.3 if act else 0.8, zorder=3))
        D.ax.text(x + w / 2, y + h / 2, lab, fontsize=6.7, color=INK if act else "#a3a29d", ha="center", va="center",
                  fontweight="bold" if act else "normal", linespacing=1.1, zorder=4)


def fig47_steps():
    ph = 47.0  # height of a step
    H = 3 * ph + 29.0
    D = Diagram(W, H)
    heading(D, "Fig. 3 at work: six steps from samples to spectrum",
            "The same diagram six times. Colour marks the blocks a step uses, orange the path of its data.")
    for n, (name, on, paths, txt) in enumerate(STEPS):
        r, c = divmod(n, 2)
        x, y = 1.5 + 49.0 * c, H - 9.0 - ph * (r + 1)
        D.card(x, y, 48.0, ph - 1.5)
        badge(D, x + 3.2, y + ph - 4.6, n + 1, r=1.6, fs=8.0)
        D.text(x + 6.0, y + ph - 4.6, name, fs=9.0, bold=True, color=INK, ha="left")
        _mini(D, x + 2.9, y + 12.6, on, paths)
        D.text(x + 2.9, y + 4.6, txt, fs=7.4, ha="left")
        if n == 0:
            D.text(x + 17.8, y + 12.6 + 0.95 * 26.0, "input samples", fs=7.0, ha="left", bold=True, color=INK)
    # who uses the rotational unit
    y = 2.0
    D.card(1.5, y, 97.0, 16.4)
    D.text(3.6, y + 13.5, "Who uses the rotational unit (radix-8, radix-2, multiplier)", fs=8.4, bold=True, color=INK, ha="left")
    x0, w = 3.6, 92.8
    for f0, f1, col, lab in ((0.0, 0.4, AQUA, "40 %  FFT butterflies and twiddles (steps 2, 3)"), (0.4, 0.8, AQUA, "40 %  delay and window filters (steps 5, 6)"),
                             (0.8, 1.0, None, "20 %  free")):
        D.ax.add_patch(Rectangle((x0 + f0 * w, y + 5.6), (f1 - f0) * w - 0.3, 4.6, fc=tint(col, 0.55 if f0 == 0 else 0.80) if col else "#efeeeb",
                                 ec=col or "#c9c8c4", lw=0.9, zorder=2))
        D.text(x0 + (f0 + f1) / 2 * w, y + 7.9, lab, fs=7.2, color=INK)
    D.text(3.6, y + 2.8, "Shares of time as the paper states them (Section 2): busy for 80 %, half with the FFT, half with the two filters.", fs=7.0, ha="left")
    D.save(FIGS / "fig47_estimator_steps")


# ---------------------------------------------------------------------------------------------------------------
# fig48: Tables 1 and 2 as two 8 x 8 arrays
# ---------------------------------------------------------------------------------------------------------------
def _text_on(col):
    """Ink that reads on a fill."""
    r, g, b = (int(col[i:i + 2], 16) for i in (1, 3, 5))
    return "#ffffff" if 0.299 * r + 0.587 * g + 0.114 * b < 140 else INK


RAMP = ["#e6f0fc", "#cde2fb", "#aed0f7", "#8dbcf2", "#6da7ec", "#4a90e2", "#2a78d6", "#1d5fb4"]  # clock 0 (light) to 7 (dark)


def _array(D, x, y, cw, ch, value, shade, fs=6.6):
    """8 x 8 array of registers: row k (top to bottom) is channel k + 1, column i register i of the channel."""
    for k in range(8):
        for i in range(8):
            c = shade(k, i)
            D.ax.add_patch(Rectangle((x + i * cw, y - (k + 1) * ch), cw, ch, fc=c, ec="#ffffff", lw=0.8, zorder=2.5))
            D.ax.text(x + (i + 0.5) * cw, y - (k + 0.5) * ch - 0.05, value(k, i), fontsize=fs, color=_text_on(c), ha="center", va="center", zorder=3)
    D.ax.add_patch(Rectangle((x, y - 8 * ch), 8 * cw, 8 * ch, fc="none", ec=BLUE, lw=1.0, zorder=3.2))


def fig48_registers():
    H = 168.0
    D = Diagram(W, H)
    heading(D, "Tables 1 and 2: how two register sequences feed one butterfly",
            "Each sequence is an 8 x 8 array of registers. The first is filled by columns and read by rows, the second",
            "the other way round, so banks and butterfly both move eight words per clock and never wait.")
    # ---- (a) the arrays
    h = 59.5
    y0 = H - 12.0 - h
    D.card(1.5, y0, 97.0, h)
    D.panel(3.6, y0 + h - 3.4, "(a)", "Which clock fills which register (numbers: word addresses 64k + 8i)", fs=9.0)
    cw, ch, ya = 3.95, 4.3, y0 + h - 17.0
    x1, x2 = 11.4, 57.6
    adr = lambda k, i: str(Q.first_group(k, i))  # noqa: E731
    _array(D, x1, ya, cw, ch, adr, lambda k, i: RAMP[Q.first_clock(1, k, i)])
    _array(D, x2, ya, cw, ch, adr, lambda k, i: RAMP[Q.first_clock(2, k, i) - 8])
    for j in range(8):
        yk = ya - (j + 0.5) * ch
        D.text(x1 - 3.2, yk, f"M_{j + 1}", fs=7.0, ha="right", color=INK)
        arrow(D, [(x1 - 2.8, yk), (x1 - 0.1, yk)], size=5.0, lw=0.9)
        D.text(x2 + 8 * cw + 0.9, yk, f"clock {Q.first_clock(2, j, 0)}", fs=6.9, ha="left")
        D.text(x1 + (j + 0.5) * cw, ya + 1.3, str(Q.first_clock(1, 0, j)), fs=7.0)
        D.text(x2 + (j + 0.5) * cw, ya + 1.3, str(Q.second_clock(2, 0, j)), fs=7.0)
    D.text(x1 + 4 * cw, ya + 3.9, "column i is filled at clock", fs=7.0)
    D.text(x2 + 4 * cw, ya + 3.9, "column i goes back to the banks at clock", fs=7.0)
    D.text(x1 + 4 * cw, ya + 7.2, "R0 ... R63 (Table 1)", fs=8.2, bold=True, color=INK)
    D.text(x2 + 4 * cw, ya + 7.2, "R64 ... R127 (Table 2)", fs=8.2, bold=True, color=INK)
    ex_i, ex_k = 3, 2  # the marked column and row
    for x in (x1, x2):
        D.ax.add_patch(Rectangle((x + ex_i * cw, ya - 8 * ch), cw, 8 * ch, fc="none", ec=ORANGE, lw=2.0, zorder=4))
        D.ax.add_patch(Rectangle((x, ya - (ex_k + 1) * ch), 8 * cw, ch, fc="none", ec=ORANGE, lw=2.0, zorder=4))
    bx = D.box(47.2, ya - 8 * ch, 6.6, 8 * ch, "", "compute", header=False)
    D.ax.text(*bx.c, "radix-8 butterfly", fontsize=8.2, fontweight="bold", color=INK, rotation=90, ha="center", va="center", zorder=4)
    yk = ya - (ex_k + 0.5) * ch
    arrow(D, [(x1 + 8 * cw + 0.2, yk), (bx.x, yk)], ORANGE, 2.0)
    arrow(D, [(bx.x + bx.w, yk), (x2 - 0.2, yk)], ORANGE, 2.0)
    yt = ya - 8 * ch - 1.5
    kw = dict(fs=7.2, color="#b8461a", bold=True, va="top")
    D.text(x1 + (ex_i + 0.5) * cw, yt, f"clock {ex_i}: one word from each bank", **kw)
    D.text(x2 + (ex_i + 0.5) * cw, yt, f"clock {Q.second_clock(2, 0, ex_i)}: one word to each bank", **kw)
    D.text(50.5, yt - 3.0, f"clock {Q.first_clock(2, ex_k, 0)}: the eight words of row {ex_k + 1} are one butterfly; its results fill the same row of the second array", **kw)

    # ---- (b) every clock of the two tables
    h1 = 58.5
    y1 = y0 - 1.6 - h1
    D.card(1.5, y1, 97.0, h1)
    D.panel(3.6, y1 + h1 - 3.4, "(b)", "Both tables clock by clock (rows: channels; columns: the registers of a channel)", fs=9.0)
    tab = {1: Q.printed(1), 2: Q.printed(2)}
    s_, gap, x0 = 0.81, 7.62, 6.4
    tone = {0: "#f1f0ed", 1: tint(BLUE, 0.55), 2: tint(ORANGE, 0.55)}
    dark = {1: BLUE, 2: ORANGE}
    for r, clocks in enumerate((range(0, 12), range(12, 23))):
        y = y1 + h1 - 10.4 - 21.4 * r
        for seq in (1, 2):
            D.ax.text(4.1, y - 4 * s_ - 8.8 * (seq - 1), f"Table {seq}", fontsize=6.8, color=INK, fontweight="bold", rotation=90, ha="center",
                      va="center", zorder=5)
        for n, c in enumerate(clocks):
            x = x0 + gap * n
            D.text(x + 4 * s_, y + 1.5, f"clock {c}" if n == 0 else str(c), fs=7.4, color=INK, bold=True)
            for seq in (1, 2):
                if c not in Q.CLOCKS[seq]:
                    continue
                g = Q.group_map(tab[seq], c)
                old = Q.group_map(tab[seq], c - 1) if c - 1 in Q.CLOCKS[seq] else 0 * g
                for k in range(8):
                    for i in range(8):
                        v = int(g[k, i])
                        D.ax.add_patch(Rectangle((x + i * s_, y - 8.8 * (seq - 1) - (k + 1) * s_), s_, s_,
                                                 fc=dark[v] if v and old[k, i] != v else tone[v], ec="#ffffff", lw=0.35, zorder=2.5))
    y = y1 + 3.6
    x = 6.6
    for fc, lab, w in ((tone[0], "empty", 10.5), (BLUE, "", 2.5), (tone[1], "first group", 16.0), (ORANGE, "", 2.5), (tone[2], "second group", 18.5)):
        D.ax.add_patch(Rectangle((x, y - 1.0), 2.0, 2.0, fc=fc, ec="none", zorder=3))
        if lab:
            D.text(x + 2.8, y, lab, fs=7.2, ha="left")
        x += w
    D.text(97.0, y, "dark: written at this clock; blank: not in the printed table", fs=7.0, ha="right")

    # ---- (c) the pipeline that follows
    h2 = y1 - 1.6 - 2.0
    y2 = 2.0
    D.card(1.5, y2, 97.0, h2)
    D.panel(3.6, y2 + h2 - 3.4, "(c)", "What follows: a new group of 64 words every eight clocks, and the butterfly is never idle", fs=9.0)
    xa, u, rh = 15.0, 2.0, 3.5
    yg = y2 + h2 - 9.6
    for g in range(4):
        y = yg - g * (rh + 0.5)
        D.text(xa - 1.2, y, f"group {g + 1}", fs=7.2, ha="right", color=INK)
        for j, (col, lab) in enumerate(((BLUE, "fills R0 ... R63"), (AQUA, "8 butterflies"), (VIOLET, "back to M_1 ... M_8"))):
            c0 = 8 * (g + j)
            if c0 < 40:
                D.ax.add_patch(Rectangle((xa + u * c0, y - rh / 2), 8 * u - 0.25, rh, fc=tint(col, 0.70), ec=col, lw=0.9, zorder=2.5))
                D.text(xa + u * (c0 + 4), y, lab, fs=6.8, color=INK)
    y = yg - 4 * (rh + 0.5) - 0.2
    line(D, [(xa, y + 1.9), (xa + 40 * u, y + 1.9)], INK2, 0.9)
    for c in range(0, 41, 8):
        line(D, [(xa + u * c, y + 1.9), (xa + u * c, y + 1.3)], INK2, 0.9)
        D.text(xa + u * c, y, str(c), fs=7.0)
    D.text(xa - 1.2, y, "clock", fs=7.0, ha="right")
    D.text(xa, y - 2.3, "One butterfly per clock: a pass of 512 words is eight groups, 64 clocks. The tables do not show where the\n"
                        "rows of a group wait while the next group already fills the same registers.", fs=7.2, ha="left", va="top")
    D.save(FIGS / "fig48_register_arrays")


# ---------------------------------------------------------------------------------------------------------------
# fig49: Tables 1 and 2 as printed, drawn as a timeline
# ---------------------------------------------------------------------------------------------------------------
def fig49_timeline():
    rh, cg, u = 2.28, 0.9, 2.3  # row height, gap between channels, width of a clock
    H = 64 * rh + 7 * cg + 27.0
    D = Diagram(W, H)
    heading(D, "Tables 1 and 2 as printed: which register holds which address, and when",
            "A bar is one address staying in one register; its number is the address as printed. Per clock, Table 1 fills",
            "one register of every channel, Table 2 all eight registers of one channel.")
    ytop = H - 18.6
    xs = {1: 9.6, 2: 55.8}
    ncl = {1: 16, 2: 15}
    c0 = {1: 0, 2: 8}
    base, light = {1: "#a9caf5", 2: "#f7b79e"}, "#f6f5f2"
    yrow = lambda r: ytop - r * rh - (r // 8) * cg  # noqa: E731  top of row r
    for k in range(8):
        y1, y0 = yrow(8 * k), yrow(8 * k + 7) - rh
        D.ax.add_patch(Rectangle((1.5, y0 - 0.15), 97.0, y1 - y0 + 0.3, fc=light if k % 2 == 0 else "#ffffff", ec="none", zorder=0.6))
        D.text(3.6, (y0 + y1) / 2, f"M_{k + 1}", fs=8.2, bold=True, color=INK)
    for seq in (1, 2):
        x0 = xs[seq]
        D.text(x0 + ncl[seq] * u / 2, ytop + 5.4, f"Table {seq}: R{64 * (seq - 1)} ... R{64 * seq - 1}", fs=8.4, bold=True, color=INK)
        for n in range(ncl[seq]):
            D.text(x0 + (n + 0.5) * u, ytop + 1.4, str(c0[seq] + n), fs=6.8)
        D.text(x0 - 0.9, ytop + 1.4, "clock", fs=6.8, ha="right")
        off = {d["register"]: d for d in Q.deviations(seq)}
        for r, v in enumerate(Q.runs(seq)):
            y = yrow(r) - rh
            ym = y + rh / 2 - 0.05
            D.text(x0 - 0.8, ym, f"R{v['register']}", fs=6.6, ha="right", color=INK)
            xa = x0 + (v["first_clock"] - c0[seq]) * u
            xb = x0 + ((v["second_clock"] if v["second"] is not None else c0[seq] + ncl[seq]) - c0[seq]) * u
            xe = x0 + ncl[seq] * u
            for g, (l, rgt, val) in enumerate(((xa, xb, v["first"]), (xb, xe, v["second"])), start=1):
                if val is None:
                    continue
                D.ax.add_patch(Rectangle((l + 0.06, y + 0.14), rgt - l - 0.12, rh - 0.28, fc=base[g], ec="none", zorder=2))
                wide = rgt - l > (2.2 if val < 1000 else 3.0)
                D.text(l + 0.45 if wide and rgt - l > 3 else (l + rgt) / 2 if wide else rgt + 0.4, ym, str(val), fs=6.5 if rgt - l > 2.4 or not wide else 5.9,
                       color=INK, ha="left" if (wide and rgt - l > 3) or not wide else "center")
            d = off.get(v["register"])
            if d:
                xo = xe + (0.8 if seq == 1 else 3.9)
                if d["first_off"]:
                    D.text(xo, ym, f"{d['first_off']:+d}".replace("-", "−"), fs=6.4, ha="left", color="#1d5fb4", bold=True)
                if d["second_off"]:
                    D.text(xo + (2.1 if d["first_off"] else 0.0), ym, f"{d['second_off']:+d}".replace("-", "−"), fs=6.4 if abs(d["second_off"]) < 100 else 5.6,
                           ha="left", color="#b8461a", bold=True)
    y = 3.4
    for x, fc, lab in ((3.0, base[1], "first group: 64k + 8i"), (24.5, base[2], "second group: 4a + 1 (first column: a + 1)")):
        D.ax.add_patch(Rectangle((x, y - 1.0), 2.4, 2.0, fc=fc, ec="none", zorder=3))
        D.text(x + 3.2, y, lab, fs=7.2, ha="left")
    D.text(97.5, y, "small signed numbers: printed address minus this rule", fs=7.2, ha="right")
    D.save(FIGS / "fig49_register_timeline")


# ---------------------------------------------------------------------------------------------------------------
# fig50: Fig. 17 of the paper, the shift-and-add network
# ---------------------------------------------------------------------------------------------------------------
def table6_values():
    """The coefficients of Table 6: the sets of all ``a`` and of all ``b``."""
    t = paperdata.table6_printed()
    return {r["a"] for r in t}, {r["b"] for r in t}


def _root(D, x, y, c, known, r=1.22, several=False):
    """Last adder of a tree, with the multiple it puts out; ``several``: its shifted copies come through different switches."""
    if several:
        D.ax.add_patch(Circle((x, y), r + 0.36, fc="none", ec=INK, lw=1.0, ls=(0, (2.0, 1.3)), zorder=5))
    D.ax.add_patch(Circle((x, y), r, fc=tint(ORANGE, 0.45) if known else "#ffffff", ec=ORANGE if known else INK2, lw=1.1, zorder=5))
    D.ax.text(x, y - 0.05, str(c), fontsize=6.7 if c < 100 else 5.9, fontweight="bold", color=INK, ha="center", va="center", zorder=6)


def _shift_box(D, x, y, lab, w=3.1, h=1.95, fs=6.6, white=False):
    col = BLUE
    D.ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc="#ffffff" if white else tint(col, 0.82), ec=INK2 if white else col, lw=0.8, zorder=4))
    D.ax.text(x, y - 0.05, lab, fontsize=fs, color=INK, ha="center", va="center", zorder=5)


def fig50_network():
    d = X.load()
    nl = X.netlist(d)
    roots = X.trees(nl)
    several = {i for i, w in X.operands(nl).items() if len(w) > 1}
    A, B = table6_values()
    known = A | B
    sy, heights = 0.355, {}
    span = {}
    for s_ in (1, 2, 3, 4):
        ys = [v for b in d.blocks if b.section == s_ for v in (b.box[1], b.box[3])]
        ys += [q[1] for w in d.section(s_).wires for q in w]
        span[s_] = (min(ys), max(ys))
        heights[s_] = sy * (span[s_][1] - span[s_][0]) + 9.6
    hk = 27.4
    H = 12.0 + hk + sum(heights.values()) + 4 * 1.6 + 2.0
    D = Diagram(W, H)
    heading(D, "Fig. 17 of the paper: the rotational unit is a network of shifts and adds",
            "Redrawn after the paper's figure, wire by wire. A numbered circle ends a tree of shifted copies; the number is the sum of",
            "their weights. 2x + 16x + 32x = 50x takes three shifts and two adders, no multiplier.")
    # ---- key
    yk = H - 12.0 - hk
    D.card(1.5, yk, 97.0, hk)
    D.text(3.6, yk + hk - 3.2, "How to read it", fs=8.6, bold=True, color=INK, ha="left")
    r1, r2, r3, r4 = yk + hk - 7.8, yk + hk - 12.4, yk + hk - 17.2, yk + hk - 21.4
    trap(D, 4.0, r1 - 1.5, 1.7, 3.0, "left")
    D.text(7.0, r1, "MUX: one of two operands", fs=7.2, ha="left")
    trap(D, 4.0, r2 - 1.5, 1.7, 3.0, "right")
    D.text(7.0, r2, "DEMUX: one of two targets", fs=7.2, ha="left")
    _shift_box(D, 31.0, r1, "<<4")
    D.text(33.4, r1, "shift by 4 bits: × 16", fs=7.2, ha="left")
    _shift_box(D, 31.0, r2, "REG")
    D.text(33.4, r2, "register: the term × 1", fs=7.2, ha="left")
    D.adder(54.0, r1, "+", r=1.0)
    D.text(56.0, r1, "adder inside a tree", fs=7.2, ha="left")
    _root(D, 54.0, r2, 50, True)
    D.text(56.0, r2, "last adder of a tree: 50x", fs=7.2, ha="left")
    D.ax.add_patch(Circle((77.6, r1), 1.0, fc=tint(AQUA, 0.70), ec=AQUA, lw=1.1, zorder=4))
    D.ax.text(77.6, r1 - 0.05, "±", fontsize=7.2, fontweight="bold", color=INK, ha="center", va="center", zorder=5)
    D.text(79.6, r1, "output: ax ± by", fs=7.2, ha="left")
    D.ax.add_patch(Circle((77.6, r2), 0.75, fc="none", ec=MAGENTA, lw=1.6, zorder=5))
    D.text(79.6, r2, "pin left open in the print", fs=7.2, ha="left")
    _root(D, 5.2, r3, 10, True, several=True)
    D.text(8.0, r3, "dashed ring: the copies come through different switches, and the number holds when all of them carry the same x", fs=7.2, ha="left")
    distinct = sorted(set(roots.values()))
    n_known = sum(c in known for c in distinct)
    D.text(4.0, r4, f"The figure has {len(roots)} trees. In {len(roots) - len(several)} of them all copies come from one operand, {len(several)} have a dashed ring. Together they",
           fs=7.4, ha="left", color=INK)
    D.text(4.0, r4 - 2.7, f"form {len(distinct)} different multiples; the {n_known} filled orange are coefficients a or b of Table 6.", fs=7.4, ha="left", color=INK)

    knots = ((-4.0, 5.2), (0.0, 6.6), (165.0, 79.6), (207.2, 93.4), (212.0, 95.0))

    def xx(v):
        if v < 0.8 or v > 206.4:  # up to the edge of the commutators
            return 5.8 if v < 0.8 else 94.0
        for (a0, u0), (a1, u1) in zip(knots, knots[1:]):
            if v <= a1:
                return u0 + (v - a0) * (u1 - u0) / (a1 - a0)
        return knots[-1][1]

    y1 = yk
    open_pins = {i: what for i, what in nl.open_pins}
    for s_ in (1, 2, 3, 4):
        sec = d.section(s_)
        h = heights[s_]
        y0 = y1 - 1.6 - h
        y1 = y0
        D.card(1.5, y0, 97.0, h)
        inv = X.inventory(d)[s_]
        cs = sorted({c for i, c in roots.items() if d.blocks[i].section == s_})
        D.text(3.4, y0 + h - 3.2, f"Section {s_}", fs=9.0, bold=True, color=INK, ha="left")
        D.text(12.6, y0 + h - 3.25, "multiples " + ", ".join(map(str, cs)), fs=7.2, ha="left")
        D.text(97.0, y0 + h - 3.25, f"{inv['mux'] + inv['demux']} MUX/DEMUX, {inv['shift']} shifts, {inv['add'] + inv['out_add']} adders", fs=7.0, ha="right")
        top = y0 + h - 7.0
        yy = lambda v: top - sy * (v - span[s_][0])  # noqa: E731,B023
        for x, lab in ((2.7, "input commutator"), (94.0, "output commutator")):
            D.ax.add_patch(Rectangle((x, y0 + 1.6), 3.1, h - 7.6, fc=tint(YELLOW, 0.62), ec=YELLOW, lw=0.9, zorder=2))
            D.ax.text(x + 1.55, y0 + 1.6 + (h - 7.6) / 2, lab, fontsize=7.2, fontweight="bold", color=INK, rotation=90, ha="center", va="center", zorder=3)
        for w in sec.wires:
            pts = [(xx(a), yy(b)) for a, b in w]
            pts = [pts[0]] + [q for p_, q in zip(pts, pts[1:]) if math.dist(p_, q) > 1e-3]
            for j in range(1, len(pts)):  # the print is off the horizontal or vertical by a fraction of a point in places
                (ax_, ay), (bx_, by) = pts[j - 1], pts[j]
                if abs(ay - by) < 0.25 and abs(ax_ - bx_) > 0.5:
                    pts[j] = (bx_, ay)
                elif abs(ax_ - bx_) < 0.25 and abs(ay - by) > 0.5:
                    pts[j] = (ax_, by)
            line(D, pts, INK2, 0.85, z=2.3)
        for a, b in sec.dots:
            D.ax.add_patch(Circle((xx(a), yy(b)), 0.27, fc=INK2, ec="none", zorder=3.5))
        for b in sec.blocks:
            cx, cy = b.centre
            x, y = xx(cx), yy(cy)
            if b.kind == "shift":
                _shift_box(D, x, y, f"<<{b.shift}")
            elif b.kind == "reg":
                _shift_box(D, x, y, "REG", fs=6.0)
            elif b.kind == "add":
                if b.id in roots:
                    _root(D, x, y, roots[b.id], roots[b.id] in known, several=b.id in several)
                else:
                    D.ax.add_patch(Circle((x, y), 0.85, fc="#ffffff", ec=INK2, lw=0.9, zorder=4))
                    D.ax.text(x, y - 0.05, "+", fontsize=6.6, fontweight="bold", color=INK, ha="center", va="center", zorder=5)
            elif b.kind == "out_add":
                D.ax.add_patch(Circle((x, y), 1.0, fc=tint(AQUA, 0.70), ec=AQUA, lw=1.1, zorder=4))
                D.ax.text(x, y - 0.05, "±", fontsize=7.2, fontweight="bold", color=INK, ha="center", va="center", zorder=5)
            elif b.kind == "out_reg":
                x0_, x1_ = xx(b.box[0]), xx(b.box[2])
                D.ax.add_patch(Rectangle((x0_, y - 1.0), x1_ - x0_, 2.0, fc="#ffffff", ec=INK2, lw=0.8, zorder=4))
                D.ax.text((x0_ + x1_) / 2, y - 0.05, "Re" if cx < 190 else "Im", fontsize=6.4, color=INK, ha="center", va="center", zorder=5)
            else:  # trapezoids
                x0_, x1_, y0_, y1_ = xx(b.box[0]), xx(b.box[2]), yy(b.box[3]), yy(b.box[1])
                c = 0.22
                if b.wide in ("left", "right"):
                    dy = c * (y1_ - y0_)
                    q = [(x0_, y0_), (x1_, y0_ + dy), (x1_, y1_ - dy), (x0_, y1_)] if b.wide == "left" else [(x0_, y0_ + dy), (x1_, y0_), (x1_, y1_), (x0_, y1_ - dy)]
                else:
                    dx = c * (x1_ - x0_)
                    q = [(x0_ + dx, y0_), (x1_ - dx, y0_), (x1_, y1_), (x0_, y1_)] if b.wide == "top" else [(x0_, y0_), (x1_, y0_), (x1_ - dx, y1_), (x0_ + dx, y1_)]
                D.ax.add_patch(Polygon(q, closed=True, fc=tint(VIOLET, 0.70), ec=VIOLET, lw=0.9, zorder=4))
            if b.id in open_pins:
                px, py = {"add": (x + 1.5, y), "out_add": (x - 1.25, y), "mux": (xx(b.box[0]) - 0.35, y - 0.55)}[b.kind]
                D.ax.add_patch(Circle((px, py), 0.62, fc="none", ec=MAGENTA, lw=1.6, zorder=6))
    D.save(FIGS / "fig50_cru_network")


# ---------------------------------------------------------------------------------------------------------------
# fig51: one rotation, worked through
# ---------------------------------------------------------------------------------------------------------------
EXAMPLE = {"row": 45, "x": 300, "y": 200, "a_terms": ((4, 1), (3, 1), (0, 1)), "b_terms": ((3, 1), (0, -1))}  # 25 = 16 + 8 + 1, 7 = 8 - 1


def example_rotation():
    """The row of Table 6 and every intermediate value of the worked example (sheet fig51)."""
    r = paperdata.table6_printed()[EXAMPLE["row"] - 1]
    a, b, x, y = r["a"], r["b"], EXAMPLE["x"], EXAMPLE["y"]
    assert (a, b) == tuple(sum(sg_ << sh for sh, sg_ in EXAMPLE[t]) for t in ("a_terms", "b_terms"))
    th = r["k_label"] * math.pi / 512
    re, im = a * x - b * y, a * y + b * x
    return {"row": r, "a": a, "b": b, "x": x, "y": y, "angle": th, "pair_angle": math.atan2(b, a), "length": math.hypot(a, b), "radius": r["r_radius"],
            "re": re, "im": im, "re_scaled": re / r["r_radius"], "im_scaled": im / r["r_radius"],
            "re_exact": x * math.cos(th) - y * math.sin(th), "im_exact": x * math.sin(th) + y * math.cos(th)}


def _num(v, nd=0):
    """Thin-spaced thousands and a real minus sign."""
    return f"{v:,.{nd}f}".replace(",", " ").replace("-", "−")


def fig51_rotation():
    e = example_rotation()
    r = e["row"]
    H = 168.0
    D = Diagram(W, H)
    heading(D, f"One row of Table 6 at work: a rotation by {r['label']}",
            f"The integer pair {e['a']} + j{e['b']} points almost in the wanted direction. Multiplying by it takes shifts and adds; it also",
            f"stretches the vector by |{e['a']} + j{e['b']}| = {e['length']:.2f}, which the radius scaling takes back out ({e['radius']} in the table).")
    # ---- (a) the lattice
    h = 48.0
    y0 = H - 12.0 - h
    D.card(1.5, y0, 97.0, h)
    D.panel(3.6, y0 + h - 3.4, "(a)", "Choosing the pair: an integer point inside the ± 0.01 rad cone around the wanted direction", fs=9.0)
    amax, bmax = 31.0, 11.6
    wax = 88.0
    ax = D.inset(7.6, y0 + 6.2, wax, wax * bmax / amax)
    ax.set_xlim(0, amax)
    ax.set_ylim(0, bmax)
    tol = 0.01
    ax.fill([0, 40, 40], [0, 40 * math.tan(e["angle"] - tol), 40 * math.tan(e["angle"] + tol)], color=tint(ORANGE, 0.62), lw=0, zorder=1)
    ax.plot([0, 40], [0, 40 * math.tan(e["angle"])], color=ORANGE, lw=1.4, zorder=2)
    fam = {q["a"] for q in paperdata.table6_printed()}
    for i in range(1, 31):
        for j in range(1, 12):
            inside = abs(math.atan2(j, i) - e["angle"]) <= tol
            ax.plot(i, j, "o", ms=5.0 if inside else 2.6, mfc="#ffffff" if inside else "#c4c3be", mec=ORANGE if inside else "none", mew=1.3, zorder=3)
    ax.plot(e["a"], e["b"], "o", ms=9.5, mfc=ORANGE, mec="#ffffff", mew=1.2, zorder=4)
    ax.annotate(f"{e['a']} + j{e['b']}: {math.degrees(e['pair_angle']):.2f}°\n{abs(e['pair_angle'] - e['angle']):.3f} rad off", (e["a"], e["b"]), (e["a"] - 4.6, e["b"] + 2.1), fontsize=7.8,
                color=INK, fontweight="bold", bbox=dict(fc="#ffffff", ec="none", pad=1.5),
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8, shrinkA=0, shrinkB=5), zorder=5)
    ax.annotate(f"wanted: {r['label']} = {math.degrees(e['angle']):.2f}°", (12.0, 12.0 * math.tan(e["angle"])), (5.0, 6.6), fontsize=7.8, color="#b8461a", fontweight="bold",
                bbox=dict(fc="#ffffff", ec="none", pad=1.5), arrowprops=dict(arrowstyle="-", color="#b8461a", lw=0.8, shrinkA=0, shrinkB=2), zorder=5)
    ax.text(30.6, 0.62, f"hollow: other pairs inside the cone; Table 6 works with only {len(fam)} different values of a",
            fontsize=7.4, color=INK2, ha="right", bbox=dict(fc="#ffffff", ec="none", pad=1.2), zorder=5)
    ax.set_xticks([v for v in sorted(fam) if v <= 25])
    ax.set_yticks(range(0, 12, 2))
    ax.tick_params(labelsize=7.2)
    ax.set_xlabel("a (ticks: values of a in Table 6)", fontsize=7.4, labelpad=2, color=INK2)
    ax.set_ylabel("b", fontsize=7.4, labelpad=2, color=INK2)
    # ---- (b) the datapath with numbers
    h2 = 52.0
    y1 = y0 - 1.6 - h2
    D.card(1.5, y1, 97.0, h2)
    D.panel(3.6, y1 + h2 - 3.4, "(b)", f"The products for x + jy = {e['x']} + j{e['y']}, with shifts and adders only", fs=9.0)

    def branch(yc, name, terms, val, total, sign, lab):
        """Operand, its shifted copies and their sum: ``terms`` are (shift, sign)."""
        n = len(terms)
        D.text(4.2, yc, f"{name} = {val}", fs=7.8, bold=True, color=INK, ha="left")
        xs, xbox, xadd = 14.0, 23.5, 42.5
        line(D, [(12.4, yc), (xs, yc)])
        for m, (sh, sg_) in enumerate(terms):
            y = yc + ((n - 1) / 2 - m) * 3.5
            line(D, [(xs, yc), (xs, y), (xbox - 2.6, y)])
            _shift_box(D, xbox, y, f"<<{sh}" if sh else "REG", w=5.2, h=2.7, fs=7.4)
            line(D, [(xbox + 2.6, y), (xadd - 4.0, y), (xadd - 4.0, yc), (xadd - 1.3, yc)])
            D.text(xbox + 3.4, y + 1.05, f"{'−' if sg_ < 0 else ''}{_num(val << sh)}", fs=7.0, ha="left", color=INK)
        D.ax.add_patch(Circle((xadd, yc), 1.5, fc=tint(ORANGE, 0.45), ec=ORANGE, lw=1.1, zorder=5))
        D.ax.text(xadd, yc - 0.05, str(total // val), fontsize=7.6, fontweight="bold", color=INK, ha="center", va="center", zorder=6)
        D.text(xadd + 2.3, yc + 1.4, f"{lab} = {_num(total)}", fs=7.4, ha="left", color=INK)
        return xadd + 1.5

    a_t, b_t = EXAMPLE["a_terms"], EXAMPLE["b_terms"]
    for part, (yc, n1, v1, n2, v2, sg_, out, sc, exact) in {
        "real part": (y1 + 33.5, "x", e["x"], "y", e["y"], -1, e["re"], e["re_scaled"], e["re_exact"]),
        "imaginary part": (y1 + 12.0, "y", e["y"], "x", e["x"], 1, e["im"], e["im_scaled"], e["im_exact"]),
    }.items():
        ya, yb = yc + 5.0, yc - 5.2
        xo = branch(ya, n1, a_t, v1, e["a"] * v1, 1, f"25{n1}")
        branch(yb, n2, b_t, v2, e["b"] * v2, 1, f"7{n2}")
        xs = 60.0
        line(D, [(xo, ya), (xs, ya)])
        arrow(D, [(xs, ya), (xs, yc + 1.5)], size=6)
        line(D, [(xo, yb), (xs, yb)])
        arrow(D, [(xs, yb), (xs, yc - 1.5)], size=6)
        D.ax.add_patch(Circle((xs, yc), 1.5, fc=tint(AQUA, 0.70), ec=AQUA, lw=1.2, zorder=5))
        D.ax.text(xs, yc - 0.05, "−" if sg_ < 0 else "+", fontsize=9.0, fontweight="bold", color=INK, ha="center", va="center", zorder=6)
        arrow(D, [(xs + 1.5, yc), (74.5, yc)], size=6)
        D.text(68.0, yc + 1.6, _num(out), fs=7.8, bold=True, color=INK)
        D.box(74.5, yc - 3.4, 11.5, 6.8, f"radius\nscaling\n÷ {e['radius']}", "rom", fs=7.2, header=False)
        arrow(D, [(86.0, yc), (89.6, yc)], size=6)
        D.text(90.4, yc, _num(sc, 1), fs=8.6, bold=True, color=INK, ha="left")
        D.text(97.0, yc + 5.4, part, fs=7.4, ha="right", color=INK2)
        D.text(97.0, yc - 4.6, f"exact {_num(exact, 1)}", fs=7.2, ha="right", color=INK2)
    D.text(4.2, y1 + 2.4, "25 = 16 + 8 + 1 takes two shifts and two adders, 7 = 8 − 1 one shift and one adder; the unshifted terms wait in a register.", fs=7.2, ha="left")
    # ---- (c) geometry
    h3 = y1 - 1.6 - 2.0
    D.card(1.5, 2.0, 48.0, h3)
    D.panel(3.6, 2.0 + h3 - 3.4, "(c)", "The same rotation as geometry", fs=9.0)
    ax = D.inset(8.4, 7.6, 38.0, h3 - 15.0)
    lim = 390.0
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim * (h3 - 15.0) / 38.0)
    L = math.hypot(e["x"], e["y"])
    t0 = math.atan2(e["y"], e["x"])
    arc = [t0 + e["angle"] * k / 40 for k in range(-8, 57)]
    ax.plot([L * math.cos(t) for t in arc], [L * math.sin(t) for t in arc], color=MUTED, lw=0.8, ls=(0, (3, 2)))
    for (u, v), col, lab, off, ha in (((e["x"], e["y"]), BLUE, f"input\n{e['x']} + j{e['y']}", (10, -14), "left"),
                                      ((e["re_scaled"], e["im_scaled"]), ORANGE, f"output\n{e['re_scaled']:.1f} + j{e['im_scaled']:.1f}", (-24, 14), "right")):
        ax.annotate("", (u, v), (0, 0), arrowprops=dict(arrowstyle="-|>", color=col, lw=2.0, shrinkA=0, shrinkB=0, mutation_scale=11))
        ax.text(u + off[0] * (1 if ha == "left" else 1), v + off[1], lab, fontsize=7.6, color=INK, ha=ha, va="center", fontweight="bold")
    ts = [t0 + e["angle"] * k / 30 for k in range(31)]
    ax.plot([150 * math.cos(t) for t in ts], [150 * math.sin(t) for t in ts], color=INK, lw=1.2)
    tm = t0 + e["angle"] / 2
    ax.text(162 * math.cos(tm), 162 * math.sin(tm), f"{math.degrees(e['pair_angle']):.1f}°", fontsize=7.8, color=INK, fontweight="bold", ha="left", va="bottom")
    ax.tick_params(labelsize=7.0)
    ax.set_xlabel("real part", fontsize=7.4, labelpad=2, color=INK2)
    ax.set_ylabel("imaginary part", fontsize=7.4, labelpad=2, color=INK2)
    # ---- (d) the row as printed
    D.card(50.5, 2.0, 48.0, h3)
    D.panel(52.6, 2.0 + h3 - 3.4, "(d)", f"The row of Table 6 for {r['label']}", fs=9.0)
    y = 2.0 + h3 - 9.6
    rows = [("Appro. angle", f"{e['a']} + j{e['b']}", "the integer pair"), ("Radius Error", f"{r['err']:.3f}", "as printed"),
            ("Number of MUXs", r["n_mux"], "choice of operands"), ("Number of Adder", r["n_add"], "sums of terms"),
            ("Shifting size", r["shift_size"], "as printed"), ("Shifting Number", r["shift_num"], "shifted terms"),
            ("Memory Buffer Number", r["mem_buf"], "registers, terms × 1"), ("Radius scale: Adders", r["r_n_add"], ""),
            ("Shifting size, Number", f"{r['r_shift_size']}, {r['r_shift_num']}", ""), ("Appr. Radius size", r["r_radius"], f"|{e['a']} + j{e['b']}| = {e['length']:.2f}")]
    for k, (name, val, what) in enumerate(rows):
        yy = y - 3.45 * k
        if k % 2 == 0:
            D.ax.add_patch(Rectangle((52.0, yy - 1.7), 45.0, 3.45, fc="#f6f5f2", ec="none", zorder=1))
        D.text(53.0, yy, name, fs=7.4, ha="left", color=INK)
        D.text(79.5, yy, str(val), fs=7.8, ha="right", color=INK, bold=True)
        D.text(81.0, yy, what, fs=7.0, ha="left")
    n_sh = sum(sh > 0 for t in (a_t, b_t) for sh, _ in t)
    n_reg = sum(sh == 0 for t in (a_t, b_t) for sh, _ in t)
    n_ad = len(a_t) + len(b_t) - 2
    assert (n_ad, n_sh, n_reg) == (r["n_add"], r["shift_num"], r["mem_buf"])
    de = math.hypot(e["re_scaled"] - e["re_exact"], e["im_scaled"] - e["im_exact"])
    D.text(52.6, 6.6, f"The products 25x and 7y of (b) use the same {n_ad} adders, {n_sh} shifts\nand {n_reg} registers. The result is {de:.1f} off the exact rotation, on a\n"
                      f"vector of length {L:.0f}: {100 * de / L:.1f} %.", fs=7.4, ha="left", color=INK)
    D.save(FIGS / "fig51_cru_rotation")


# ---------------------------------------------------------------------------------------------------------------
# fig52: Table 6 as geometry
# ---------------------------------------------------------------------------------------------------------------
def table6_rows():
    """Rows of Table 6 with ``ok``: the printed angle and the direction of the printed pair agree within 0.01 rad."""
    out = []
    for r in paperdata.table6_printed():
        out.append({**r, "ok": abs(r["label_vs_ab_steps"]) * math.pi / 512 <= 0.01})
    return out


def fig52_pairs():
    rows = table6_rows()
    n_off = sum(not r["ok"] for r in rows)
    fam = Counter(r["a"] for r in rows)
    H = 148.0
    D = Diagram(W, H)
    heading(D, "Table 6 as geometry: 128 rotations, eleven values of a",
            "Every rotation of the unit is an integer pair a + jb whose direction is the wanted angle. The pairs line up on a few",
            "vertical lines, because rotations with the same a use the same shifts and adders.")
    h = 78.0
    y0 = H - 12.0 - h
    D.card(1.5, y0, 97.0, h)
    D.panel(3.6, y0 + h - 3.4, "(a)", "All pairs of Table 6 (angles up to 45 degrees; the rest follows by symmetry)", fs=9.0)
    w, amax, bmax = 87.0, 134.0, 100.0
    ax = D.inset(8.2, y0 + 6.4, w, w * bmax / amax)
    ax.grid(False)
    ax.set_xlim(0, amax)
    ax.set_ylim(0, bmax)
    for k in range(1, 9):
        t = k * math.pi / 32
        ax.plot([0, 200 * math.cos(t)], [0, 200 * math.sin(t)], color="#dddcd7", lw=0.8, zorder=1)
        lab = {1: "π/32", 2: "π/16", 3: "3π/32", 4: "π/8", 5: "5π/32", 6: "3π/16", 7: "7π/32", 8: "π/4"}[k]
        x = min(amax - 0.5, (bmax - 2.0) / math.tan(t))
        ax.text(x - (0.2 if k < 7 else 1.4), x * math.tan(t) + (0.6 if k < 7 else 0.4), lab, fontsize=7.2, color=INK2, ha="right", va="bottom", zorder=2,
                bbox=dict(fc="#ffffff", ec="none", pad=0.8))

    def points(axis, ms):
        for r in rows:
            axis.plot(r["a"], r["b"], "o", ms=ms, mfc=ORANGE if r["ok"] else "#ffffff", mec="#ffffff" if r["ok"] else ORANGE, mew=0.6 if r["ok"] else 1.2,
                      zorder=4 if r["ok"] else 5)

    for a_, n in fam.items():
        if a_ >= 50 and a_ != 75:
            top = max(r["b"] for r in rows if r["a"] == a_)
            ax.plot([a_, a_], [0, top], color=tint(ORANGE, 0.55), lw=2.2, zorder=2)
            ax.text(a_ - 1.6, 1.4, f"a = {a_}: {n} rows", fontsize=7.6, color=INK, rotation=90, ha="right", va="bottom", fontweight="bold", zorder=5)
    points(ax, 5.2)
    ax.add_patch(Rectangle((0, 0), 27.5, 26.5, fc="none", ec=INK2, lw=0.9, ls=(0, (3, 2)), zorder=6))
    ax.text(28.5, 24.4, "enlarged in (b)", fontsize=7.4, color=INK2, va="center")
    ax.plot([], [], "o", ms=5.2, mfc=ORANGE, mec="#ffffff", label="pair within 0.01 rad of its printed angle")
    ax.plot([], [], "o", ms=5.2, mfc="#ffffff", mec=ORANGE, mew=1.2, label=f"further off ({n_off} rows)")
    ax.legend(loc="upper left", fontsize=7.4, frameon=False, handletextpad=0.4, borderpad=0.1, labelspacing=0.5)
    ax.tick_params(labelsize=7.2)
    ax.set_xlabel("a (real part)", fontsize=7.6, labelpad=2, color=INK2)
    ax.set_ylabel("b (imaginary part)", fontsize=7.6, labelpad=2, color=INK2)
    # (b) the small pairs
    h2 = y0 - 1.6 - 2.0
    D.card(1.5, 2.0, 48.0, h2)
    D.panel(3.6, 2.0 + h2 - 3.4, "(b)", "The small pairs, enlarged", fs=9.0)
    hp = h2 - 15.2
    ax = D.inset(8.2, 8.0, 38.6, hp)
    ax.grid(False)
    ax.set_xlim(0, 27.5)
    ax.set_ylim(0, 27.5 * hp / 38.6)
    for k in range(1, 9):
        t = k * math.pi / 32
        ax.plot([0, 60 * math.cos(t)], [0, 60 * math.sin(t)], color="#dddcd7", lw=0.8, zorder=1)
    for a_ in (10, 20, 25):
        ax.plot([a_, a_], [0, max(r["b"] for r in rows if r["a"] == a_)], color=tint(ORANGE, 0.55), lw=2.2, zorder=2)
        ax.text(a_ - 0.55, 0.4, f"a = {a_}: {fam[a_]}", fontsize=7.4, color=INK, rotation=90, ha="right", va="bottom", fontweight="bold", zorder=5)
    points(ax, 5.6)
    ax.set_xticks([1, 2, 4, 5, 10, 20, 25])
    ax.tick_params(labelsize=7.2)
    ax.set_xlabel("a", fontsize=7.6, labelpad=2, color=INK2)
    ax.set_ylabel("b", fontsize=7.6, labelpad=2, color=INK2)
    # (c) how the rows spread over the values of a
    D.card(50.5, 2.0, 48.0, h2)
    main_ = (25, 50, 100, 127)
    D.panel(52.6, 2.0 + h2 - 3.4, "(c)", f"Four values of a cover {sum(fam[a_] for a_ in main_)} of 128 rows", fs=9.0)
    order = sorted(fam, reverse=True)
    y = 2.0 + h2 - 11.4
    step = (h2 - 13.6) / len(order)
    D.text(57.6, y + 0.95 * step, "a", fs=7.4, ha="right")
    D.text(59.0, y + 0.95 * step, "rows of the table, range of b", fs=7.2, ha="left")
    for i, a_ in enumerate(order):
        yy = y - i * step
        n = fam[a_]
        D.text(57.6, yy, str(a_), fs=7.6, ha="right", color=INK, bold=True)
        D.ax.add_patch(Rectangle((59.0, yy - 0.36 * step), n * 0.58, 0.72 * step, fc=tint(ORANGE, 0.30) if a_ in main_ else tint(ORANGE, 0.65), ec="none", zorder=2))
        lo, hi = min(r["b"] for r in rows if r["a"] == a_), max(r["b"] for r in rows if r["a"] == a_)
        D.text(59.0 + n * 0.58 + 0.8, yy, f"{n},  b = {lo} ... {hi}" if hi > lo else f"{n},  b = {lo}", fs=7.2, ha="left")
    D.save(FIGS / "fig52_table6_pairs")


# ---------------------------------------------------------------------------------------------------------------
# fig53: Table 6 as hardware
# ---------------------------------------------------------------------------------------------------------------
def table6_totals():
    """Column sums of Table 6 (every rotation on its own) and the block counts of Fig. 17 (one shared network)."""
    rows = paperdata.table6_printed()
    s = {k: sum(r[k] for r in rows) for k in ("n_mux", "n_add", "shift_num", "mem_buf", "r_n_add", "r_shift_num")}
    n = Counter(b.kind for b in X.load().blocks)
    fig17 = {"n_mux": (n["mux"] + n["demux"], n["out_demux"]), "n_add": (n["add"], n["out_add"]), "shift_num": (n["shift"], 0), "mem_buf": (n["reg"], n["out_reg"])}
    return s, fig17


def fig53_cost():
    rows = paperdata.table6_printed()
    total, fig17 = table6_totals()
    H = 146.0
    D = Diagram(W, H)
    heading(D, "Table 6 as hardware: what a rotation costs, and what sharing saves",
            "Table 6 counts every rotation as if it had hardware of its own. Fig. 17 lets all of them use one network.",
            "The bars are the printed numbers; sums and means are worked out here.")
    top = H - 12.0

    def mirrored(y, h, tag, title, up, down, lim, step):
        D.card(1.5, y, 97.0, h)
        D.panel(3.6, y + h - 3.4, tag, title, fs=9.0)
        ax = D.inset(8.2, y + 6.0, 88.0, h - 13.4)
        ax.set_xlim(0.2, 128.8)
        ax.set_ylim(-lim[1], lim[0])
        ax.grid(False)
        for v in range(-(lim[1] // step) * step, lim[0] + 1, step):
            ax.axhline(v, color=GRID, lw=0.7, zorder=0)
        x = [r["row"] for r in rows]
        ax.bar(x, [r[up] for r in rows], width=0.78, color=ORANGE, lw=0, zorder=2)
        ax.bar(x, [-r[down] for r in rows], width=0.78, color=VIOLET, lw=0, zorder=2)
        ax.axhline(0, color=INK2, lw=0.8, zorder=3)
        tk = [t for t in range(-(lim[1] // step) * step, lim[0] + 1, step)]
        ax.set_yticks(tk, [str(abs(t)) for t in tk])
        ax.set_xticks([1, 16, 32, 48, 64, 80, 96, 112, 128], ["π/512", "π/32", "π/16", "3π/32", "π/8", "5π/32", "3π/16", "7π/32", "π/4"])
        ax.tick_params(labelsize=7.2)
        ax.tick_params(axis="x", length=2.5)
        mu, md = sum(r[up] for r in rows) / 128, sum(r[down] for r in rows) / 128
        bb = dict(fc="#ffffff", ec="none", pad=1.2)
        ax.text(1.2, lim[0] - 0.2, f"rotation: {min(r[up] for r in rows)} to {max(r[up] for r in rows)}, mean {mu:.1f}", fontsize=7.8, fontweight="bold", color="#b8461a",
                va="top", bbox=bb, zorder=5)
        ax.text(1.2, -lim[1] + 0.2, f"radius scaling: {min(r[down] for r in rows)} to {max(r[down] for r in rows)}, mean {md:.1f}", fontsize=7.8, fontweight="bold",
                color="#5b3fa3", va="bottom", bbox=bb, zorder=5)
        return ax

    h = 37.0
    mirrored(top - h, h, "(a)", "Adders of each rotation, by angle", "n_add", "r_n_add", (9, 12), 4)
    ax = mirrored(top - 2 * h - 1.6, h, "(b)", "Shifted terms of each rotation, by angle", "shift_num", "r_shift_num", (9, 17), 4)
    ax.plot([0.2, 128.8], [6.5, 6.5], color=INK, lw=0.9, ls=(0, (4, 2)), zorder=4)
    ax.text(128.4, 6.9, "the paper: at most six shifts in a critical path", fontsize=7.4, color=INK, ha="right", va="bottom", zorder=5)
    # (c) mean cost by value of a
    y1 = top - 2 * h - 3.2
    h2 = y1 - 2.0
    D.card(1.5, 2.0, 48.0, h2)
    D.panel(3.6, y1 - 3.4, "(c)", "Mean cost by value of a", fs=9.0)
    fam = sorted({r["a"] for r in rows}, reverse=True)
    cols = (("n_mux", "MUX"), ("n_add", "add"), ("shift_num", "shift"), ("mem_buf", "REG"), ("r_n_add", "add"), ("r_shift_num", "shift"))
    x0, cw = 14.6, 5.45
    ch = (h2 - 14.4) / len(fam)
    yt = y1 - 11.2
    D.text(9.8, yt + 1.5, "a  (rows)", fs=7.0)
    for j, (_, lab) in enumerate(cols):
        D.text(x0 + (j + 0.5) * cw + (0.8 if j > 3 else 0.0), yt + 1.5, lab, fs=7.0, color=INK)
    D.text(x0 + 2 * cw, yt + 4.2, "rotation", fs=7.4, bold=True, color="#b8461a")
    D.text(x0 + 5 * cw + 0.8, yt + 4.2, "radius scaling", fs=7.4, bold=True, color="#5b3fa3")
    for i, a_ in enumerate(fam):
        sel = [r for r in rows if r["a"] == a_]
        yy = yt - (i + 1) * ch
        D.text(7.6, yy + ch / 2, str(a_), fs=7.4, bold=True, color=INK, ha="right")
        D.text(8.6, yy + ch / 2, f"({len(sel)})", fs=6.9, ha="left")
        for j, (k, _) in enumerate(cols):
            m = sum(r[k] for r in sel) / len(sel)
            f = min(m / 11.5, 1.0)
            xx = x0 + j * cw + (0.8 if j > 3 else 0.0)
            D.ax.add_patch(Rectangle((xx, yy), cw, ch, fc=tint(VIOLET if j > 3 else ORANGE, 0.97 - 0.80 * f), ec="#ffffff", lw=1.0, zorder=2))
            D.ax.text(xx + cw / 2, yy + ch / 2 - 0.05, f"{m:.1f}", fontsize=7.2, color=INK, ha="center", va="center", zorder=3)
    # (d) separate against shared
    D.card(50.5, 2.0, 48.0, h2)
    D.panel(52.6, y1 - 3.4, "(d)", "128 separate rotations or one network", fs=9.0)
    sc = 31.0 / max(total[k] for k in fig17)
    y = y1 - 11.2
    for k, lab in (("n_mux", "MUXs and DEMUXs"), ("n_add", "adders"), ("shift_num", "shifts"), ("mem_buf", "registers")):
        inner, out = fig17[k]
        D.text(52.8, y + 2.7, lab, fs=7.6, bold=True, color=INK, ha="left")
        D.ax.add_patch(Rectangle((52.8, y - 0.9), total[k] * sc, 2.3, fc=tint(ORANGE, 0.55), ec="none", zorder=2))
        D.text(52.8 + total[k] * sc + 0.8, y + 0.2, str(total[k]), fs=7.6, ha="left", color=INK)
        D.ax.add_patch(Rectangle((52.8, y - 3.4), inner * sc, 2.3, fc="#3a3935", ec="none", zorder=2))
        if out:
            D.ax.add_patch(Rectangle((52.8 + inner * sc + 0.15, y - 3.4), out * sc - 0.15, 2.3, fc="#a3a29c", ec="none", zorder=2))
        D.text(52.8 + (inner + out) * sc + 0.8, y - 2.3, f"{inner + out}" + (f" = {inner} + {out}" if out else ""), fs=7.6, ha="left", color=INK)
        D.text(96.4, y - 2.3, f"{total[k] / (inner + out):.1f} × fewer", fs=7.8, ha="right", bold=True, color=INK)
        y -= 8.55
    ky = 11.4
    for col, lab in ((tint(ORANGE, 0.55), "sum of the 128 rows of Table 6"), ("#3a3935", "Fig. 17: inside the network"), ("#a3a29c", "Fig. 17: output stage")):
        D.ax.add_patch(Rectangle((52.8, ky - 0.8), 2.2, 1.6, fc=col, ec="none", zorder=2))
        D.text(55.8, ky, lab, fs=7.2, ha="left", color=INK)
        ky -= 2.4
    D.text(52.8, 4.0, "Rotation columns only; in return the angles share the branches in time.", fs=6.9, ha="left")
    D.save(FIGS / "fig53_table6_cost")


SHEETS = {"fig46": fig46_estimator, "fig47": fig47_steps, "fig48": fig48_registers, "fig49": fig49_timeline, "fig50": fig50_network, "fig51": fig51_rotation, "fig52": fig52_pairs, "fig53": fig53_cost}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default="", help="comma-separated sheet ids, e.g. fig46,fig50")
    want = [s for s in ap.parse_args(argv).only.split(",") if s]
    for name, fn in SHEETS.items():
        if not want or name in want:
            fn()
            print("written", name)


if __name__ == "__main__":
    main()
