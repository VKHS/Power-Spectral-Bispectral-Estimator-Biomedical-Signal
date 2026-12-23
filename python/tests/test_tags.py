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
    assert len(tags) == 12 and len({t.name for t in tags}) == 12


def test_every_tag_has_a_drawing_and_leads_somewhere(tmp_path):
    heads = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.*)$", README, re.M)}
    for t in T.tags(T.facts()):
        svg = ROOT / "docs" / "figures" / "tags" / f"tag_{t.name}.svg"
        assert svg.stat().st_size > 2000
        assert t.link[1:] in heads if t.link.startswith("#") else (ROOT / t.link).exists(), t.link
        assert T.draw(t, tmp_path).stat().st_size > 2000


def test_the_text_fits_with_every_typeface(tmp_path, monkeypatch):
    """Inter is not installed everywhere (it is missing on GitHub's plain machines); the text of a tag then becomes smaller."""
    from btpsd.viz import plt

    widths = []
    close = plt.close
    monkeypatch.setattr(plt, "close", lambda fig: (widths.extend((x.get_window_extent().x1 / fig.dpi, x.get_ha(), x.get_fontsize()) for x in fig.axes[0].texts), close(fig)))
    for family in (plt.rcParams["font.family"], ["DejaVu Sans"]):
        widths.clear()
        with plt.rc_context({"font.family": family}):
            for t in T.tags(T.facts()):
                T.draw(t, tmp_path)
        assert len(widths) == 72 and all(x <= (2.95 if ha == "center" else T.W - 0.15) + 0.01 for x, ha, _ in widths)
        assert min(size for *_, size in widths) > 9
