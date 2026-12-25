"""What a visitor meets first: the picture at the top, the notebook, the contributor pages, the forms on GitHub."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "scripts"))
import make_hero as H  # noqa: E402

from btpsd.compare import compare_text  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
NOTEBOOK = json.loads((ROOT / "notebooks" / "quickstart.ipynb").read_text(encoding="utf-8"))


def test_the_picture_shows_what_the_model_gives():
    """The drawn spectra are those of the 12-bit model, and the stored pictures are the ones that the script draws."""
    psd, ref, t = H.spectra(H.three_waves(True)[0][:8192])
    assert np.argmax(ref[3:512]) + 3 in (48, 80) and np.unravel_index(t.argmax(), t.shape) in ((40, 24), (24, 40)) and t.max() > 0.9
    assert 10 * np.log10(np.sum(ref[:512] ** 2) / np.sum((ref - psd)[:512] ** 2)) > 20
    assert H.spectra(H.three_waves(False)[0][:8192])[2].max() < 0.35
    for name, colors in (("hero_light", H.LIGHT), ("hero_dark", H.DARK)):
        old, new = (ROOT / "docs" / "figures" / f"{name}.svg").read_text(encoding="utf-8"), H.picture(colors)
        a, b = (re.sub(r"-?\d+(\.\d+)?", "#", v) for v in (old, new))
        assert a == b, "run python python/scripts/make_hero.py"  # the same drawing; the last digits may differ
        x, y = (np.array(re.findall(r"-?\d+(?:\.\d+)?", v), dtype=float) for v in (old, new))
        assert np.max(np.abs(x - y)) <= 0.11
        assert len(new) < 700_000 and "prefers-reduced-motion" in new and 'role="img"' in new and "<text" not in new
        assert not re.search(r"(href|src)=\"(?!#)|url\((?!#)|<script", new)  # nothing from elsewhere, no program


def test_the_top_of_the_readme():
    head = README.split("\n## ")[0]
    for part in ("hero_dark.svg", "hero_light.svg", "](docs/demo/)", "](notebooks/quickstart.ipynb)", "](CONTRIBUTING.md)", "<!-- artifact-tags -->"):
        assert part in head, part
    colab = "https://colab.research.google.com/github/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/blob/main/notebooks/quickstart.ipynb"
    assert README.count(colab) == 2
    for block in re.findall(r"```(?:bash|python|verilog)?\n(.*?)```", README.split("## The paper behind it")[0], re.S):
        assert max(map(len, block.splitlines())) <= 104, "wider than the column on GitHub"


def test_the_instance_of_the_readme_has_the_ports_of_the_top_level():
    text = re.search(r"```verilog\n(.*?)```", README, re.S).group(1)
    module = (ROOT / "rtl" / "bt_psd_top.v").read_text(encoding="utf-8")
    ports = set(re.findall(r"(?m)^\s*(?:input|output)\s.*?(\w+),?$", module[module.index("module bt_psd_top"):module.index(");")]))
    assert set(re.findall(r"\.(\w+)\(\w", text)) - {"WL"} == ports


@pytest.mark.parametrize("page", ["CONTRIBUTING.md", "README.md", "docs/README.md", "docs/demo/README.md", "web/README.md"])
def test_named_files_exist(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    if page == "README.md":
        text = text.split("## The paper behind it")[0]
    names = re.findall(r"`((?:python|rtl|web|docs|data|sim|fpga|notebooks|\.github)/[\w./-]*)`", text)
    assert names or page.startswith(("docs", "web"))
    for n in names:
        assert (ROOT / n).exists(), n
    for link in re.findall(r"\]\((?!https?:|#)([^)#]+)\)", text):
        assert ((ROOT / page).parent / link).exists(), link


def test_numbers_of_the_starter_projects():
    from make_hw_figures import cycles  # the states of the engine, from results/hw_cycles.csv

    c = cycles()["bsp_wl12_hann_r1"]
    frames, triple = c["segments"], sum(c["engine"][s] for s in ("T_A", "T_B", "T_C", "T_D"))
    assert triple == 4 * 1024 * frames
    now, half = 5219, 5219 - 4 * (1024 - 528)
    assert f"{half:,} instead of {now:,} cycles per frame".replace(",", " ") in CONTRIBUTING and (now - half) / now > 1 / 3
    assert "the same words from 528 points" in CONTRIBUTING and 528 == 32 * 33 // 2
    lines = len((ROOT / "web" / "estimator.js").read_text(encoding="utf-8").splitlines())
    assert 350 <= lines <= 450 and "JavaScript in 400 lines" in CONTRIBUTING and "has 400 lines" in README
    assert "54.6 instead of 40.9 MHz" in CONTRIBUTING and "from 40.9 to 54.6 MHz" in README


def test_forms_and_checks_for_contributors():
    forms = ROOT / ".github" / "ISSUE_TEMPLATE"
    assert {p.name for p in forms.iterdir()} == {"bug.yml", "question.yml", "result.yml", "config.yml"}
    for p in forms.glob("*.yml"):
        text = p.read_text(encoding="utf-8")
        assert p.name == "config.yml" or re.match(r"name: .+\ndescription: .+\n", text), p.name
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    for target in re.findall(r"`make ([\w-]+)`", CONTRIBUTING) + re.findall(r"(?m)^make ([\w-]+)", CONTRIBUTING):
        assert re.search(rf"(?m)^{target}:", makefile), target
    assert "The maintainer can" in (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")


def _code_cells():
    return ["".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]


def test_the_notebook_runs_and_says_what_is_stored(monkeypatch, capsys):
    """Its cells run from top to bottom, with old versions of the libraries too, and print the stored text."""
    pytest.importorskip("matplotlib", minversion="3.6")
    import matplotlib

    matplotlib.use("Agg")
    monkeypatch.chdir(ROOT / "notebooks")
    space: dict = {}
    stored = [c for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]
    for cell, code in zip(stored, _code_cells()):
        exec("\n".join(ln for ln in code.splitlines() if not ln.startswith(("%", "!"))), space)
        said = capsys.readouterr().out
        want = "".join("".join(o["text"]) for o in cell["outputs"] if o["output_type"] == "stream")
        rounded, first = compare_text(want, said)
        assert not first, first
    space["plt"].close("all")


def test_the_notebook_is_stored_with_its_pictures_and_without_traces():
    raw = json.dumps(NOTEBOOK)
    pictures = [o for c in NOTEBOOK["cells"] for o in c.get("outputs", []) if "image/png" in o.get("data", {})]
    assert len(pictures) == 4 and len(raw) < 600_000
    assert not any(o["output_type"] == "error" for c in NOTEBOOK["cells"] for o in c.get("outputs", []))
    assert not re.search(r"/home/|/root/|/tmp/|/usr/|site-packages", "".join("".join(o.get("text", "")) for c in NOTEBOOK["cells"] for o in c.get("outputs", [])))
    assert "https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal" in _code_cells()[0]


def test_the_number_of_tests_in_the_texts(request):
    import count_tests as T

    n = len(request.session.items)
    if any("test_" in str(a) or str(a).startswith(("-k", "-m")) for a in request.config.invocation_params.args):
        pytest.skip("only some of the tests run")
    stated = [re.search(p, README).group(1) for p, _ in T.README] + [re.search(T.ARCHITECTURE, (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")).group(1)]
    assert set(stated) == {str(n)}, "run python/scripts/count_tests.py"


def test_the_archive_description_agrees_with_the_citation():
    """Zenodo reads .zenodo.json and then ignores CITATION.cff."""
    z = json.loads((ROOT / ".zenodo.json").read_text(encoding="utf-8"))
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    author, = z["creators"]  # the sole author
    assert f'title: "{z["title"]}"' in cff and z["upload_type"] == "software" and z["license"] == "mit"
    family, given = author["name"].split(", ")
    assert f'family-names: "{family}"' in cff and f'given-names: "{given}"' in cff and f"https://orcid.org/{author['orcid']}" in cff
    assert z["related_identifiers"][0]["identifier"] == re.search(r'url: "(https://doi\.org/[^"]+)"', cff).group(1)
    assert set(re.findall(r"(?m)^  - ([\w -]+)$", cff)) <= set(z["keywords"])
    assert "docs/paper_figures" in z["description"] and "data/recordings" in z["description"]  # what the MIT licence does not cover


def test_versions_agree():
    import btpsd

    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert f"version: {btpsd.__version__}\n" in cff
    assert 'version = { attr = "btpsd.__version__" }' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_the_files_of_a_release(tmp_path):
    import zipfile

    import btpsd
    import make_release as M

    for run in ("a", "b"):
        assert M.main([str(tmp_path / run), "--no-package"]) == 0
    a, b = ((tmp_path / run / "SHA256SUMS.txt").read_text(encoding="utf-8") for run in ("a", "b"))
    assert a == b and a.count("\n") == 1 + len(M.PARTS)  # the same files give the same archives
    names = {}
    for part in M.PARTS:
        with zipfile.ZipFile(tmp_path / "a" / f"btpsd-{btpsd.__version__}-{part}.zip") as z:
            names[part] = {n.split("/", 1)[1] for n in z.namelist()}
        assert "LICENSE" in names[part]
    here = {p.relative_to(ROOT).as_posix() for d in ("rtl", "tb") for p in (ROOT / d).iterdir()}
    assert here <= names["verilog"] and len([n for n in names["verilog"] if n.startswith("sim/vectors/")]) > 17
    assert {p.relative_to(ROOT).as_posix() for p in (ROOT / "results").glob("*.csv")} <= names["results"]
    everything = set().union(*names.values())
    assert not any(n.startswith(("data/recordings", "docs/paper_figures", "legacy")) for n in everything)  # other authors' licences
    flow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "types: [published]" in flow and "make_release.py dist" in flow and flow.count("\n  release:") == 1 and "push:" not in flow
