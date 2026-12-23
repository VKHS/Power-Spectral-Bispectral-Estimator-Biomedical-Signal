"""The large artifact tags at the top of the README: their numbers, their links, their drawings."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import make_tags as T  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_block_in_the_readme_states_what_the_files_hold():
    tags = T.tags(T.facts())
    assert T.BLOCK.search(README).group(0) == "<!-- artifact-tags -->\n" + T.block(tags) + "<!-- /artifact-tags -->", "run python/scripts/make_tags.py"
    assert README.index("<!-- artifact-tags -->") < README.index("**Status.**")  # at the top
    assert len(tags) == 10 and len({t.name for t in tags}) == 10


def test_every_tag_has_a_drawing_and_leads_somewhere(tmp_path):
    heads = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.*)$", README, re.M)}
    for t in T.tags(T.facts()):
        svg = ROOT / "docs" / "figures" / "tags" / f"tag_{t.name}.svg"
        assert svg.stat().st_size > 2000
        assert t.link[1:] in heads if t.link.startswith("#") else (ROOT / t.link).exists(), t.link
        assert T.draw(t, tmp_path).stat().st_size > 2000  # raises if a line of text is too wide
