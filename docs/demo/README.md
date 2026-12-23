# Interactive demo

**Open it:** download [index.html](index.html) (the button *Download raw file* at the top right of that page) and open the file in any browser.
It is one file of about 470 kB and needs no server, no installation and no network.

[![The page: an ECG runs over chart paper; below it its power spectrum and its bispectrum](page.png)](index.html)

A recording runs over chart paper, as it would come out of a recorder. Below it stand its power spectrum and its bispectrum, computed while it runs, with
the same integers as the Python model and the Verilog.

* **Six signals**: a heart, the motor cortex, eyes that close and open, deep sleep, and three artificial waves in step and out of step.
* **Your own file**: CSV or text, WAV or EDF, by button or dropped on the page. It is read in the browser and sent nowhere.
* **Word length**: from 16 bits down to 8, where the spectrum falls apart into zeros and ones.
* **The bispectrum by hand**: point at a pair of frequencies. The spectrum marks the two and their sum, and one arrow per frame shows whether they keep step.

The sources are in [`web/`](../../web/README.md); `python python/scripts/make_demo.py` writes them into the page. The recordings keep the licences that are
named at the bottom of the page.
