"""Build the demo page docs/demo/index.html: one file that needs no server and no network.

    python python/scripts/make_demo.py            # write it
    python python/scripts/make_demo.py --check    # exit code 1 if the stored page is not what web/ gives

The page is web/page.html with style.css, estimator.js, files.js, app.js, the fonts and four recordings written into it. The
recordings come from data/recordings; two of them are averaged over two or four samples to keep the page small."""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from btpsd import recordings as R  # noqa: E402

WEB, PAGE = ROOT / "web", ROOT / "docs" / "demo" / "index.html"
REPO = "https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal"
FONTS = {"Chart Lettering": "chart-lettering.woff2", "STIX Text": "stix-two-text-latin-400.woff2"}
# name on the page -> (record, seconds or None for all, samples that are averaged into one)
RECORDS = {"heart": ("100", 150, 2), "mu": ("eeg3", None, 1), "eyes": ("eeg_eyes", None, 4), "sleep": ("sleep1", None, 1)}
SOURCE = {"heart": "mitdb", "mu": "bci2a", "eyes": "bsnb", "sleep": "cap"}
CREDIT = {
    "mitdb": ("Heart", "record 100 of the MIT-BIH Arrhythmia Database", "https://physionet.org/content/mitdb/1.0.0/",
              "Moody and Mark, IEEE Eng. Med. Biol. Mag. 20 (2001) 45; every two samples averaged"),
    "bci2a": ("Motor cortex", "BCI Competition IV, data set 2a", "https://bnci-horizon-2020.eu/database/data-sets",
              "Brunner, Leeb, Müller-Putz, Schlögl and Pfurtscheller, Graz University of Technology; unchanged samples of electrode C3, session A09T"),
    "bsnb": ("Eyes closed and open", "biosignalsnotebooks", "https://github.com/pluxbiosignals/biosignalsnotebooks",
             "PLUX wireless biosignals; every four samples averaged"),
    "cap": ("Deep sleep", "record n16 of the CAP Sleep Database", "https://physionet.org/content/capslpdb/1.0.0/",
            "Terzano et al., Sleep Med. 2 (2001) 537; unchanged samples of C4-A1"),
}


def signal(name: str) -> dict:
    record, seconds, merge = RECORDS[name]
    rec = R.read_wfdb(R.DATA / record)
    codes = rec.codes[:, 0] if seconds is None else rec.codes[: int(seconds * rec.fs), 0]
    n = len(codes) // merge
    total = codes[: n * merge].reshape(n, merge).sum(axis=1)
    if merge == 2:  # the sum fits into 16 bits and is exact
        out, lsb = total, rec.lsb[0] / 2
    else:
        out, lsb = np.floor(total / merge + 0.5).astype(int), rec.lsb[0]
    assert np.abs(out).max() < 32768, name
    events = [[i // merge, {"closed": "eyes closed", "open": "eyes open"}[what]] for i, what in R.excerpts().get(record, {}).get("events", [])]
    return {"rate": rec.fs / merge if (rec.fs / merge) % 1 else int(rec.fs / merge), "unit": rec.unit, "lsb": float(f"{lsb:.9g}"), "events": events,
            "codes": base64.b64encode(out.astype("<i2").tobytes()).decode("ascii")}


def credits() -> str:
    rows = []
    for key in SOURCE.values():
        what, title, url, by = CREDIT[key]
        rows.append(f'<p>{what}: <a href="{url}">{html.escape(title)}</a>, {html.escape(by)}. Licence: {html.escape(R.SOURCES[key].licence)}.</p>')
    rows.append("<p>Estimator, page and repository: Abdolvahab Khalili Sadaghiani, MIT License. Lettering derived from Routed Gothic by Darren Embry and text in STIX Two, both under the SIL Open Font License 1.1.</p>")
    return "".join(rows)


def build() -> str:
    page, style, estimator, files, app = ((WEB / f).read_text(encoding="utf-8") for f in ("page.html", "style.css", "estimator.js", "files.js", "app.js"))
    fonts = "".join(f'@font-face {{ font-family: "{name}"; src: url(data:font/woff2;base64,{base64.b64encode((WEB / "fonts" / f).read_bytes()).decode("ascii")}) format("woff2"); }}\n'
                    for name, f in FONTS.items())
    signals = f"const SIGNALS = {json.dumps({k: signal(k) for k in RECORDS}, indent=1)};\nconst CREDITS = {json.dumps(credits(), ensure_ascii=False)};"
    parts = {"STYLE": fonts + style, "ESTIMATOR": estimator, "FILES": files, "SIGNALS": signals, "APP": app, "REPO": REPO}
    assert "</script" not in estimator + files + signals + app
    return re.sub(r"/\*(STYLE|ESTIMATOR|FILES|SIGNALS|APP|REPO)\*/", lambda m: parts[m.group(1)].rstrip("\n"), page)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare instead of writing")
    a = ap.parse_args(argv)
    text = build()
    if a.check:
        same = PAGE.exists() and PAGE.read_text(encoding="utf-8") == text
        print("docs/demo/index.html is what web/ gives" if same else "docs/demo/index.html is out of date: run python python/scripts/make_demo.py")
        return 0 if same else 1
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"docs/demo/index.html: {len(text.encode('utf-8')) / 1000:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
