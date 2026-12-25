"""Turns a moving picture of this repository into an MP4 file for a talk or a lecture.

    python python/scripts/film_to_mp4.py docs/films/fft_light.svg fft.mp4 [--width 1920] [--fps 30]

It opens the picture in Chromium, sets its clock forward frame by frame and hands the frames to ffmpeg, so no frame is lost
however slow the computer is.  Needs Playwright (pip install playwright, playwright install chromium) and ffmpeg; nothing else
in the repository needs them."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", type=Path)
    ap.add_argument("mp4", type=Path)
    ap.add_argument("--width", type=int, default=1920, help="pixels (default 1920)")
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright

    text = a.film.read_text(encoding="utf-8")
    w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', text).groups())
    seconds = float(re.search(r"animation:k\d+ ([\d.]+)s", text).group(1))
    high = 2 * round(a.width * h / w / 2)
    part = a.mp4.with_name(a.mp4.stem + ".part.mp4")
    encode = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-",
              # screenshots are BT.601, players expect BT.709: convert, and say so in the file
              "-vf", "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709"
              ":flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic,format=yuv420p",
              "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
              "-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-crf", "23", "-movflags", "+faststart", str(part)]
    with sync_playwright() as p, subprocess.Popen(encode, stdin=subprocess.PIPE) as ffmpeg:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": a.width, "height": high})
        page.set_content("<style>body{margin:0}svg{display:block;width:100vw;height:100vh}</style>" + text)
        page.evaluate("document.getAnimations().forEach(a => a.pause())")
        count = round(seconds * a.fps)
        for n in range(count):
            page.evaluate("t => new Promise(done => { document.getAnimations().forEach(a => { a.currentTime = t }); requestAnimationFrame(() => requestAnimationFrame(done)) })",
                          1000 * n / a.fps)
            ffmpeg.stdin.write(page.screenshot(type="jpeg", quality=92))
            if n % (5 * a.fps) == 0:
                print(f"{n / a.fps:.0f} of {seconds:g} s", flush=True)
        ffmpeg.stdin.close()
        browser.close()
    if ffmpeg.returncode:
        return ffmpeg.returncode
    part.replace(a.mp4)
    print(f"{a.mp4}: {a.mp4.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
