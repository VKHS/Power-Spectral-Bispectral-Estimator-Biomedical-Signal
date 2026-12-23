# Contributing

Forks, questions, bug reports and pull requests are welcome. This page says how to set up a copy, what the checks expect, and where to begin.

## Set up a copy

```bash
git clone https://github.com/YOUR-NAME/Power-Spectral-Bispectral-Estimator-Biomedical-Signal
cd Power-Spectral-Bispectral-Estimator-Biomedical-Signal
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
make check        # tests of the model and structural check of the Verilog, about three minutes
make smoke        # the whole repository at a glance
```

Without installing anything: open your fork in GitHub Codespaces (*Code*, *Codespaces*). It starts in the frozen environment of
[`reproduce/`](REPRODUCE.md), with every tool of the table below.

Other tools are needed only for the part they belong to:

| Tool | For | Target |
|---|---|---|
| Icarus Verilog, Verilator | testbenches | `make sim`, `make verilator`, `make matrix` |
| Yosys, nextpnr-ecp5 | area and timing | `make hw-synth`, `make hw-pnr` |
| Node.js | the estimator in JavaScript | `python/tests/test_demo.py` |

In a fork, GitHub runs all checks on every push once you allow Actions in the *Actions* tab. No secret or account is needed.

## Four rules

1. **The Python model defines the words.** The Verilog and the JavaScript have to give the same integers. A change of the arithmetic starts in
   `python/btpsd`, goes on to `rtl/` and `web/estimator.js`, and ends with new golden vectors (`make vectors`).
2. **Every number comes out of a script.** Tables, figures and the numbers in the text are generated or tested. Generated files are committed.
   `make reproduce` computes all of them again in a copy and says which ones your change touches; `make reproduce ARGS=--update` takes them over. A new
   script gets a line in `python/scripts/_steps.py`. [`REPRODUCE.md`](REPRODUCE.md) explains it.
3. **Values keep their origin.** Numbers of the paper are marked *paper*, projections are marked as such, and neither is mixed with measurements.
4. **Recordings keep their licence.** A new source goes into `data/recordings/sources.json` with a fixed version, the SHA-256 of its files and its
   licence; an excerpt goes into the repository only if the licence allows it.

A change comes with a test that fails without it. `python/tests` has examples for every part.

## Starter projects

Each of these stands on its own. Size: S is an evening, M a few days, L a few weeks.

| Project | What there is | Begin with | Done when | Size |
|---|---|---|---|---|
| **Vivado on the paper's Artix-7**, or any other board | results of the open-source tools only; the script `synth_ooc.tcl` has never been run | `fpga/README.md`, `docs/HARDWARE.md` | a table with part, tool version, LUTs, flip-flops, DSPs, RAMs, clock and power | S |
| **Run the Model Composer pack** | wrapper, MATLAB scripts and comparison tool; written without access to MATLAB | `docs/MODEL_COMPOSER.md` | `compare_mc_result.py` accepts the log of your run | S |
| **A stream interface** | valid and ready on the input, a memory on the output | `rtl/bt_psd_top.v` | an AXI4-Stream wrapper with a testbench that uses the golden vectors | S |
| **Your own recording** | readers for CSV, EDF, WAV and PhysioNet files, eight experiments as examples | `python/btpsd/analysis.py`, `docs/RECORDINGS.md` | a question, a script, a table and a figure | S to M |
| **Half of the bispectrum** | the engine computes all 1024 points, although B(f1, f2) = B(f2, f1); 4 of its 5 cycles per point are the triple product | `rtl/bispectrum_engine.v` | the same words from 528 points, 3 235 instead of 5 219 cycles per frame | M |
| **Two channels in one FFT** | the imaginary input of the FFT is zero | `rtl/fft512_mem.v`, `python/btpsd/r8fft.py` | two real signals per transform, separated by symmetry, with the loss of accuracy measured | M |
| **The estimator in C, Rust or Julia** | JavaScript in 400 lines, golden vectors for every block | `web/estimator.js`, `sim/vectors/` | the same words for all vectors | M |
| **Bicoherence in hardware** | the engine gives the bispectrum; the page and the Python call divide it by the strength of the waves | `python/btpsd/analysis.py`, `rtl/bispectrum_engine.v` | two more accumulators, and the noise limit in fixed point | M to L |
| **A smaller crossbar and a faster FFT** | the critical path runs through the bank crossbar; an experiment with multiplexers reached 54.6 instead of 40.9 MHz | `docs/HARDWARE.md`, `rtl/fft512_mem.v` | a pipelined crossbar that keeps the 207 cycles or explains the change | M to L |
| **A trispectrum engine** | the theory, a bit-accurate model, golden outputs and an estimate of its cost | `docs/TRISPECTRUM.md`, `data/synthetic/` | Verilog that matches the golden outputs | L |

If you start one of them, open an issue so that others know, and ask there whatever you need.

## Questions and results

Use the forms under *Issues*: a question, a bug, or a result of your own (a board, a recording, a port). Results are as welcome as code.
