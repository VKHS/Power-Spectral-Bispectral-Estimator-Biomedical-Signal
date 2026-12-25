"""The four films of docs/FILMS.md: docs/films/*.svg, each for light and for dark pages.

    python python/scripts/make_films.py [fft] [bispectrum] [trispectrum] [cube]      # without a name: all of them

A film is one SVG picture that moves by itself: plain CSS, no program, nothing from elsewhere, the lettering as outlines.  So
it plays wherever a picture can stand, also in a README.  Every number, colour and position comes from the models in
python/btpsd when the film is drawn; the modules _film_*.py say how, _motion.py is the engine."""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "python" / "scripts")]
from _motion import DARK, LIGHT, style  # noqa: E402

OUT = ROOT / "docs" / "films"
FILMS = ("fft", "bispectrum", "trispectrum", "cube")
COLORS = (("light", LIGHT), ("dark", DARK))


def pictures(name: str) -> dict[str, str]:
    """File name -> text, for one film."""
    module = importlib.import_module(f"_film_{name}")
    film, body = module.film()
    return {f"{name}_{mode}.svg": film.svg(body, colors, style(colors), module.LABEL) for mode, colors in COLORS}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", metavar="NAME", help=", ".join(FILMS))
    a = ap.parse_args(argv)
    if set(a.names) - set(FILMS):
        ap.error("the films are " + ", ".join(FILMS))
    OUT.mkdir(parents=True, exist_ok=True)
    for name in a.names or FILMS:
        for file, text in pictures(name).items():
            with open(OUT / file, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            print(f"docs/films/{file}: {len(text) / 1000:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
