"""The two register sequences of the paper (Tables 1 and 2) as 8 x 8 arrays.

Sequence 1 (``R0 .. R63``) sits between the eight memory banks and the radix-8 butterfly, sequence 2 (``R64 .. R127``)
between the butterfly and the banks (Fig. 3).  Register ``r`` of a sequence is register ``i = r mod 8`` of channel
``k = r div 8`` (channels counted from 0 here, bank ``M_(k+1)``).  The printed tables follow one rule:

============  =======================================  ==============================================
              first group of 64 words                  second group
============  =======================================  ==============================================
address       ``a = 64 k + 8 i``                       ``4 a + 1`` for ``i > 0``, ``a + 1`` for ``i = 0``
sequence 1    enters at clock ``i`` (a column)         listed from clock 8
sequence 2    enters at clock ``8 + k`` (a row)        enters at clock ``16 + i`` (a column)
============  =======================================  ==============================================

``deviations`` compares the printed entries with it: the clocks agree everywhere, the addresses of some runs of
registers are printed 2 or 4 too low or 8 too high (``docs/PAPER_NOTES.md``).
"""
from __future__ import annotations

import numpy as np

from . import paperdata

__all__ = ["first_group", "second_group", "first_clock", "second_clock", "printed", "group_map", "runs", "deviations"]

CLOCKS = {1: range(0, 16), 2: range(8, 23)}


def first_group(k: int, i: int) -> int:
    """Address of the word of the first group in register ``i`` of channel ``k``."""
    return 64 * k + 8 * i


def second_group(first: int, i: int) -> int:
    """Address of the second group that follows ``first`` in the same register."""
    return first + 1 if i == 0 else 4 * first + 1


def first_clock(seq: int, k: int, i: int) -> int:
    return i if seq == 1 else 8 + k


def second_clock(seq: int, k: int, i: int) -> int:
    return 8 if seq == 1 else 16 + i


def printed(seq: int) -> np.ndarray:
    """Table 1 or 2 as printed: ``[k, i, clock]`` with -1 for a dash; clock 0 is the first clock of the table."""
    t = paperdata.table1() if seq == 1 else paperdata.table2()
    out = np.full((8, 8, len(CLOCKS[seq])), -1, dtype=int)
    for r in range(64):
        row = t[f"R{64 * (seq - 1) + r}"]
        for n, c in enumerate(CLOCKS[seq]):
            if row[c] is not None:
                out[r // 8, r % 8, n] = row[c]
    return out


def runs(seq: int) -> list[dict]:
    """One entry per register: when each group enters and which address is printed for it."""
    t = printed(seq)
    c0 = CLOCKS[seq][0]
    out = []
    for r in range(64):
        k, i = divmod(r, 8)
        v = t[k, i]
        n1 = int(np.argmax(v >= 0))
        later = [n for n in range(n1, len(v)) if v[n] != v[n1]]
        n2 = later[0] if later else None
        assert len(set(v[n1:])) <= 2, (seq, r)
        out.append({"register": 64 * (seq - 1) + r, "k": k, "i": i, "first": int(v[n1]), "first_clock": c0 + n1,
                    "second": int(v[n2]) if n2 is not None else None, "second_clock": c0 + n2 if n2 is not None else None})
    return out


def group_map(table: np.ndarray, clock: int) -> np.ndarray:
    """State of the array at a clock: 0 empty, 1 first group, 2 second group."""
    c0 = 0 if table.shape[2] == 16 else 8
    n = clock - c0
    first = np.array([[next(v for v in table[k, i] if v >= 0) for i in range(8)] for k in range(8)])
    now = table[:, :, n]
    return np.where(now < 0, 0, np.where(now == first, 1, 2))


def deviations(seq: int) -> list[dict]:
    """Registers whose printed clock or address departs from the rule (empty lists if none)."""
    out = []
    for r in runs(seq):
        k, i = r["k"], r["i"]
        d1 = r["first"] - first_group(k, i)
        d2 = 0 if r["second"] is None else r["second"] - second_group(r["first"], i)
        late = r["first_clock"] != first_clock(seq, k, i) or (r["second_clock"] is not None and r["second_clock"] != second_clock(seq, k, i))
        if d1 or d2 or late:
            out.append({**r, "first_off": d1, "second_off": d2, "clock_off": late})
    return out
