"""The drawing module on other installations: old matplotlib versions, and one matplotlib from apt next to one from pip."""
from __future__ import annotations

import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")
from btpsd import viz  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _svg(ids, paths):
    defs = "".join(f'  <clipPath id="{i}">\n   <rect x="{p}" y="0" width="9" height="9"/>\n  </clipPath>\n' for i, p in zip(ids, paths))
    uses = "".join(f'  <path clip-path="url(#{i})" d="M 0 {n}"/>\n' for n, i in enumerate(ids))
    return f"<svg>\n{uses} <defs>\n{defs} </defs>\n</svg>\n"


def test_clip_paths_are_named_after_their_content():
    a = viz.stable_clip_ids(_svg(["p1", "p2", "p3"], [0, 5, 7]))
    b = viz.stable_clip_ids(_svg(["pc4", "p77", "p0a"], [0, 5, 7]))
    assert a == b  # the names in memory do not matter
    assert a != viz.stable_clip_ids(_svg(["p1", "p2", "p3"], [0, 5, 8]))  # the content does
    ids = re.findall(r'<clipPath id="([^"]+)"', a)
    assert len(set(ids)) == 3 and re.findall(r"url\(#([^)]+)\)", a) == ids  # every reference follows its definition
    # two names for one content: one definition is left, both references lead to it
    c = viz.stable_clip_ids(_svg(["p1", "p2"], [5, 5]))
    assert len(re.findall("<clipPath", c)) == 1 and len(set(re.findall(r"url\(#([^)]+)\)", c))) == 1
    # a second pass changes nothing
    assert viz.stable_clip_ids(a) == a


def test_a_sheet_is_the_same_file_every_time(tmp_path):
    out = []
    for n in range(3):
        d = viz.Diagram(40, 20)
        ax = d.fig.add_axes([0.1, 0.1, 0.5, 0.5])
        ax.plot([0, 3], [1, 2], clip_on=True)
        ax.imshow([[1, 2], [3, 4]], extent=(0, 3, 0, 2))
        d.box(25, 5, 10, 6, "box", "memory")
        d.save(tmp_path / f"s{n}")
        out.append(((tmp_path / f"s{n}.svg").read_bytes(), (tmp_path / f"s{n}.png").read_bytes()))
        _ = [bytearray(64) for _ in range(1000 * n)]  # other addresses in memory for the next round
    assert out[0] == out[1] == out[2]


@pytest.mark.parametrize("pyplot_first", [False, True])
def test_the_3d_axes_come_from_the_matplotlib_in_use(tmp_path, pyplot_first):
    """Ubuntu with python3-matplotlib and a second matplotlib from pip: the older ``mpl_toolkits`` lies in front."""
    old = tmp_path / "mpl_toolkits" / "mplot3d"
    old.mkdir(parents=True)
    (old / "__init__.py").write_text("raise ImportError('this belongs to another matplotlib')\n", encoding="utf-8")
    code = textwrap.dedent(f"""
        import sys, types, warnings
        warnings.simplefilter("ignore")
        m = types.ModuleType("mpl_toolkits"); m.__path__ = [{str(tmp_path / 'mpl_toolkits')!r}]; sys.modules["mpl_toolkits"] = m
        if {pyplot_first}:
            try:
                import matplotlib.pyplot
            except ImportError:
                sys.exit("pyplot itself stops")
        from btpsd import viz
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        ax = viz.plt.figure().add_subplot(projection="3d")
        ax.plot([0, 1], [0, 1], [0, 1])
        viz.plt.gcf().canvas.draw()
        print(ax.name, viz.projections.get_projection_names().count("3d"))
    """)
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT / "python")
    if "pyplot itself stops" in r.stderr:
        import matplotlib

        assert pyplot_first and tuple(map(int, matplotlib.__version__.split(".")[:2])) < (3, 9)
        pytest.skip("this old matplotlib stops at the import of pyplot, before the drawing module is reached")
    assert r.returncode == 0 and r.stdout.split() == ["3d", "1"], r.stderr[-2000:]


def test_the_font_is_found_even_if_it_was_installed_after_matplotlib_listed_the_fonts(monkeypatch):
    fm = viz.font_manager
    assert viz.plt.rcParams["font.family"][-1] == "DejaVu Sans"
    monkeypatch.setattr(fm.fontManager, "ttflist", [f for f in fm.fontManager.ttflist if f.name != "Inter"])
    monkeypatch.setattr(fm, "findSystemFonts", lambda: ["/fonts/Other-Regular.ttf"])
    assert viz._fonts() == ["DejaVu Sans"]
    added = []
    monkeypatch.setattr(fm.fontManager, "addfont", added.append)
    monkeypatch.setattr(fm, "findSystemFonts", lambda: ["/fonts/Inter-Regular.otf", "/fonts/InterDisplay-Bold.otf", "/fonts/Inter-Bold.otf"])
    assert viz._fonts() == ["Inter", "DejaVu Sans"] and added == ["/fonts/Inter-Regular.otf", "/fonts/Inter-Bold.otf"]
