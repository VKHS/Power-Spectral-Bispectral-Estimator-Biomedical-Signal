"""The Markdown files as GitHub shows them: tables that keep their columns, links and images that lead somewhere."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
#: the folders of the repository without legacy/; a virtual environment may lie next to them
FOLDERS = sorted(d for d in ROOT.iterdir() if d.is_dir() and d.name != "legacy" and d.name[0] != "." and not (d / "pyvenv.cfg").exists())
PAGES = [ROOT / "README.md"] + [p for d in FOLDERS for p in sorted(d.rglob("*.md")) if "work" not in p.relative_to(ROOT).parts]
RULE = re.compile(r"^\|[\s:|-]*-[\s:|-]*\|\s*$")


def _lines(path: Path) -> list[tuple[int, str]]:
    """The lines outside code blocks, with their numbers."""
    out, code = [], False
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), start=1):
        if line.startswith("```"):
            code = not code
        elif not code:
            out.append((n, line))
    return out


def _cells(row: str) -> int:
    """GitHub splits a row at every pipe that has no backslash, also inside backticks."""
    return len(re.split(r"(?<!\\)\|", row.strip())) - 2


def _slug(heading: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_every_table_row_has_the_columns_of_its_header(page):
    width, before = None, ""
    for n, line in _lines(page):
        if not line.startswith("|"):
            width = None
        elif RULE.match(line):
            width = _cells(line)
            assert _cells(before) == width, f"{page.name}:{n - 1}"
        elif width is not None:
            assert _cells(line) == width, f"{page.name}:{n}: {line[:80]}"
        before = line
    # a row that a blank line cuts off from its table is shown as plain text
    text = [line for _, line in _lines(page)]
    for a, b, c in zip(text, text[1:], text[2:] + [""]):
        assert a or not b.startswith("|") or RULE.match(c), f"{page.name}: {b[:80]}"


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_relative_links_and_anchors_resolve(page):
    def anchors(path):
        seen, out = {}, set()
        for _, line in _lines(path):
            m = re.match(r"^#{1,6}\s+(.*?)\s*#*$", line)
            if m:
                s = _slug(m.group(1))
                out.add(s if s not in seen else f"{s}-{seen[s]}")
                seen[s] = seen.get(s, 0) + 1
        return out

    text = "\n".join(line for _, line in _lines(page))
    text = re.sub(r"`[^`\n]*`", "", text)
    for target in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|href)="([^"]+)"', text):
        if re.match(r"^[a-z]+:", target):
            continue
        name, _, anchor = target.partition("#")
        path = (page.parent / name).resolve() if name else page
        assert path.exists(), f"{page.name}: {target}"
        if anchor and path.suffix == ".md":
            assert anchor in anchors(path), f"{page.name}: {target}"
