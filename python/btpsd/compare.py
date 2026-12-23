"""When is a generated file the same as the stored one?  The rules behind ``make reproduce`` and ``make compare``.

:func:`outcome` sorts a pair of files into one of these kinds:

``identical``
    The same bytes.
``same content``
    Other bytes, but nothing that counts: a picture with exactly the same pixels in another compression (it depends on Pillow and on the
    zlib library of the system), a log or a table that differs only in its run times, a record of a run that differs only in its date and versions.
``rounding``
    The same text, in which numbers with a decimal point or an exponent differ by one unit in their last printed digit at most.  The last
    bit of a floating-point result depends on the processor, and a value on the edge between two roundings is then printed differently.
``redrawn``
    Only if ``frozen`` is false: a picture that another version of matplotlib or Pillow has drawn.  Its pixels are not compared, only
    its size, up to 4 %.  Also the list of the README's plots, if it differs only in their widths and heights.
``different``
    Everything else.  Integers, text, Verilog and test vectors have no tolerance at all.
"""
from __future__ import annotations

import base64
import csv
import fnmatch
import hashlib
import io
import json
import re

__all__ = ["outcome", "compare_text", "close", "pixels", "drawing", "without_run_times", "sha256", "GOOD"]

GOOD = ("identical", "same content", "rounding", "redrawn")
TOLERANT = (".csv", ".json", ".md")  # the others (Verilog, test vectors, sources) are integers and text
PICTURES = (".png", ".jpg", ".svg")
NUMBER = re.compile(r"[-+]?\d+\.\d+(?:[eE][-+]?\d+)?|[-+]?\d+[eE][-+]?\d+")
HASH = re.compile(r"\b[0-9a-f]{64}\b")
WIDTH = re.compile(r'(<img [^>]*?width=")\d+(")')  # of a plot in a document: it follows the size of the picture
#: a list of pictures with their sizes in pixels, which follow the pictures as well
SIZES = {"docs/figures/panels/manifest.json": re.compile(r'("(?:width|height)": )\d+')}

#: what a run writes about itself: it can never come out the same, and nothing is computed from it
RUN_COLUMNS = {"results/hw_*.csv": ("yosys_seconds", "seconds", "synth_seconds", "sim_seconds")}
RUN_LINES = {"results/hw/*.log.txt": re.compile(r"(?m)^(Info: .*(?:\btime:?|\bof which [a-z ]+:) )[\d.]+s$", re.I)}
RUN_KEYS = {"results/*provenance.json": ("date", "host", "python", "numpy", "scipy", "runtime_s")}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unit(number: str) -> float:
    """The value of one unit in the last printed digit."""
    mantissa, _, exponent = number.lower().partition("e")
    return 10.0 ** (int(exponent or 0) - len(mantissa.partition(".")[2]))


def close(a: str, b: str) -> bool:
    """Two printed numbers that can come from the same value up to its last bits."""
    x, y = float(a), float(b)
    return a == b or abs(x - y) <= max(1.0001 * min(unit(a), unit(b)), 1e-12 * max(abs(x), abs(y)))


def compare_text(old: str, new: str, hashes: dict[str, str] | None = None) -> tuple[int, str]:
    """(numbers that differ within the rounding, first real difference or "").

    A SHA-256 in the text may differ if ``hashes`` leads from the old one to the new one: the file it belongs to has other bytes, and
    is judged on its own."""
    hashes = hashes or {}
    old, new = (WIDTH.sub(r"\1\2", s) for s in (old, new))
    token = re.compile(f"({HASH.pattern}|{NUMBER.pattern})")
    a, b = token.split(old), token.split(new)
    rounded = 0
    line = 1
    for i, (s, t) in enumerate(zip(a, b)):
        if s != t:
            if i % 2 and HASH.fullmatch(s):
                same = hashes.get(s) == t
            else:
                same = bool(i % 2) and not HASH.fullmatch(t) and close(s, t)
                rounded += same
            if not same:
                before = 0 if i % 2 else next((k for k, (u, v) in enumerate(zip(s, t)) if u != v), min(len(s), len(t)))
                return rounded, f"line {line + s[:before].count(chr(10))}: {s[before:before + 60]!r} is now {t[before:before + 60]!r}"
        line += s.count("\n")
    return (rounded, "") if len(a) == len(b) else (rounded, f"line {line}: the text ends differently")


# ---------------------------------------------------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------------------------------------------------
def pixels(data: bytes):
    """``(width, height), bytes``: the size and the pixels (RGBA) of a PNG or a JPEG."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        return im.size, im.convert("RGBA").tobytes()


EMBEDDED = re.compile(rb'data:image/png;base64,([A-Za-z0-9+/=\s]+)(")(?: id="([^"]+)")?')


def drawing(svg: bytes) -> bytes:
    """The SVG with every picture inside it replaced by the SHA-256 of its pixels, and named after it."""
    def replace(m):
        size, px = pixels(base64.b64decode(m.group(1)))
        key = sha256(repr(size).encode() + px).encode()
        return b"data:pixels," + key + m.group(2) + (b' id="image' + key[:10] + b'"' if m.group(3) else b"")

    return EMBEDDED.sub(replace, svg)


def _svg_size(svg: bytes) -> tuple[float, float]:
    m = re.search(rb'viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)', svg)
    return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)


def same_picture(path: str, old: bytes, new: bytes) -> bool:
    if old == new:
        return True
    try:
        return drawing(old) == drawing(new) if path.endswith(".svg") else pixels(old) == pixels(new)
    except Exception:  # noqa: BLE001  (one of them is no picture)
        return False


def _same_size(path: str, old: bytes, new: bytes) -> bool:
    a, b = (_svg_size(d) if path.endswith(".svg") else pixels(d)[0] for d in (old, new))
    return min(*a, *b) > 0 and all(abs(p / q - 1) <= 0.04 for p, q in zip(a, b))


# ---------------------------------------------------------------------------------------------------------------
# what a run writes about itself
# ---------------------------------------------------------------------------------------------------------------
def without_run_times(path: str, text: str) -> str:
    """The text without its run times, dates and versions (:data:`RUN_COLUMNS`, :data:`RUN_LINES`, :data:`RUN_KEYS`)."""
    for pattern, columns in RUN_COLUMNS.items():
        if fnmatch.fnmatch(path, pattern):
            rows = list(csv.reader(io.StringIO(text)))
            skip = {i for i, h in enumerate(rows[0]) if h in columns} if rows else set()
            if skip:
                out = io.StringIO()
                csv.writer(out, lineterminator="\n").writerows([["" if i in skip and r else v for i, v in enumerate(row)] for r, row in enumerate(rows)])
                text = out.getvalue()
    for pattern, times in RUN_LINES.items():
        if fnmatch.fnmatch(path, pattern):
            text = times.sub(r"\1(run time)", text)
    for pattern, keys in RUN_KEYS.items():
        if fnmatch.fnmatch(path, pattern):
            def strip(v):
                if isinstance(v, dict):
                    return {k: strip(w) for k, w in v.items() if k not in keys}
                return [strip(w) for w in v] if isinstance(v, list) else v

            try:
                text = json.dumps(strip(json.loads(text)), indent=1, ensure_ascii=False)
            except ValueError:
                pass  # not JSON: compared as it is
    return text


def outcome(path: str, old: bytes, new: bytes, hashes: dict[str, str] | None = None, frozen: bool = True) -> tuple[str, str]:
    """``(kind, detail)`` for the stored and the new content of ``path``, a path relative to the repository with ``/``."""
    if old == new:
        return "identical", ""
    if path.endswith(PICTURES):
        if same_picture(path, old, new):
            return "same content", "the same pixels in another compression"
        try:
            if not frozen and _same_size(path, old, new):
                return "redrawn", "drawn by another version of matplotlib; not compared"
        except Exception as e:  # noqa: BLE001
            return "different", f"not a picture: {e}"
        return "different", "other pixels"
    try:
        a, b = old.decode("utf-8"), new.decode("utf-8")
    except UnicodeDecodeError:
        return "different", f"binary, {len(old)} and {len(new)} bytes"
    a, b = without_run_times(path, a), without_run_times(path, b)
    if a == b:
        return "same content", "only run times, dates or versions differ"
    if path in SIZES and not frozen and SIZES[path].sub(r"\1", a) == SIZES[path].sub(r"\1", b):
        return "redrawn", "the sizes of pictures that another version of matplotlib has drawn"
    if not path.endswith(TOLERANT):
        k = next((i for i, (u, v) in enumerate(zip(a, b)) if u != v), min(len(a), len(b)))
        return "different", f"line {a[:k].count(chr(10)) + 1}: {a[k:k + 60]!r} is now {b[k:k + 60]!r}"
    rounded, first = compare_text(a, b, hashes)
    if first:
        return "different", first
    if rounded:
        return "rounding", f"{rounded} number{'s' if rounded > 1 else ''} differ{'' if rounded > 1 else 's'} by one unit in the last digit"
    return "same content", "only the checksums of files that are judged on their own, or the width of a plot"
