# Reproduce every number

Every test vector, result table and figure of this repository, and every generated table in its documents, comes out of a script. One
command deletes all of them in a copy of the repository, computes them again from the sources, and compares each new file with the
stored one:

```bash
git clone https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal
cd Power-Spectral-Bispectral-Estimator-Biomedical-Signal
make reproduce-container     # needs Docker; ten minutes, four of them for building the environment once
```

![What one reproduction run does](docs/figures/reproduction.png)\
What `make reproduce PARTS=all` does: the steps from the sources to the documents, one square for every file that came out again, and the time of each part

<!-- repro-table: run -->
|  |  |
|---|---|
| Result | **Everything came out again: 533 generated files, 353 identical, 180 same content.** |
| When, how long | 2026-12-25 10:20 UTC, 3:42:43 hours of computing; in 4 runs of the same commit, up to 3 at the same time on 2 processors, so that each took longer than alone; the duration is their sum |
| Where | Intel(R) Xeon(R) Processor @ 2.10GHz, 2 processors, Ubuntu 24.04 LTS, the frozen environment |
| Of which state | commit `1376e7eb4077` |
| Before the run | 527 files deleted, 44 tables and lists in 6 documents emptied |
<!-- /repro-table -->

The full report is [`reproduce/REPORT.md`](reproduce/REPORT.md). GitHub's machines computed the same commit on 23 December 2026 as well, all parts but
`paper`, which needs the PDF of the article, in a container that they built themselves from this folder, and came to the same result for every file.

GitHub repeats the part `model` in the frozen environment on every push and all parts once a month; the reports stand on the pages of the workflow
[`reproduce`](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/actions/workflows/reproduce.yml). (After 60 days without a
commit GitHub switches monthly runs off; *Enable workflow* on that page switches them on again, *Run workflow* starts one by hand.)

## Contents

1. [Three ways to run it](#1-three-ways-to-run-it)
2. [What a run does](#2-what-a-run-does)
3. [The parts](#3-the-parts)
4. [Where each file comes from](#4-where-each-file-comes-from)
5. [The article: what comes out here, and what does not](#5-the-article-what-comes-out-here-and-what-does-not)
6. [What may differ, and why](#6-what-may-differ-and-why)
7. [The frozen environment](#7-the-frozen-environment)
8. [What comes from outside](#8-what-comes-from-outside)
9. [If something does not come out](#9-if-something-does-not-come-out)
10. [After a change of your own](#10-after-a-change-of-your-own)
11. [What cannot be reproduced here](#11-what-cannot-be-reproduced-here)
12. [What the check has found](#12-what-the-check-has-found)

## 1. Three ways to run it

**In the frozen environment, with Docker.** Every version is fixed, down to the typeface of the figures, so that pictures can be compared
pixel by pixel. The container can only read the repository and has no network, except for the part `recordings`, which downloads its data:

```bash
make reproduce-container                       # the part model
make reproduce-container PARTS=all             # with the simulations, the hardware runs and the recordings
make reproduce-container PARTS="verilog tests" # some parts
```

The image is for x86-64. On a computer with an ARM processor, such as the newer Macs, Docker emulates one; that is several times slower and has not
been tried here.

**In the browser, with GitHub Codespaces.** *Code*, *Codespaces*, *Create codespace* opens the repository in the same container
(`.devcontainer/`). There, `make reproduce` is all.

**On your own computer.** Ubuntu 24.04 is what the container is made of:

```bash
sudo apt install make git g++ python3-venv fonts-inter nodejs iverilog verilator yosys nextpnr-ecp5
python3 -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r reproduce/requirements.lock
make reproduce                                 # PARTS as above
```

With other versions, `pip install -r requirements.txt` (Python 3.10 or newer) and `python python/scripts/reproduce.py` compare all numbers in the same
way. The figures are drawn, too, but not compared, because every version of matplotlib draws letters a little differently. GitHub tests this with the
packages of Ubuntu 24.04, which are two years older; Windows and macOS have not been tried.

**What it takes.** The image needs 2.3 GB of disk, the recordings 1 GB, the copies less than half a gigabyte. The largest program, the router, uses
1.2 GB of memory; the run at the top of this page was made with 8 GB and two processors. How long each part takes stands in [section 3](#3-the-parts).

## 2. What a run does

1. It copies the repository to a temporary folder. Your files are not touched.
2. In the copy it **deletes every file that the chosen steps write** and empties every generated table in the documents. Nothing can pass just
   because it was there before.
3. It runs the steps in order, with one thread, without your settings of Python, matplotlib, language and time zone, and with the same processor
   instructions on every x86-64 machine.
4. It compares every new file with the stored one ([section 6](#6-what-may-differ-and-why)). A file that is missing, a file too many, and a file
   that a step changed without naming it are errors as well.
5. It writes `reproduction/report.md` and `report.json`: the result of every step and file, times, versions, the machine. The new version of every
   file that differs lies in `reproduction/different/`, what the steps printed in `reproduction/logs/`. The exit status is 0 only if
   everything came out again.

With `PARTS=all` the chain is complete: the Verilog is simulated, synthesised and routed again, the recordings are fetched and evaluated again, and
the figures and tables are then made from these new results, not from the stored ones.

## 3. The parts

<!-- repro-table: parts -->
| Part | What is computed again | Needs | Files | Time | Last complete run |
|---|---|---|---:|---:|---|
| `model` | Everything that Python computes and draws: Verilog constants, test vectors, the synthetic data set, experiments, figures, tables in the documents, the interactive page | Python | 325 | 6&nbsp;min | 160 byte for byte, 165 the same content |
| `verilog` | The Verilog in simulation: nine testbenches in two simulators, 25 configurations, 16 numbers of segments | Icarus Verilog, Verilator, g++ | 9 | 63&nbsp;min | 9 byte for byte |
| `hardware` | The hardware runs: 23 syntheses, a gate-level simulation, clock cycles, switching activity, 12 routed blocks, the crossbar experiment | Yosys, nextpnr, Icarus Verilog, a C compiler | 139 | 2.1&nbsp;h | 125 byte for byte, 14 the same content |
| `recordings` | The experiments on public recordings: fetched, checked, cut and evaluated, and the Verilog on the excerpts | 1 GB of downloads, Verilator, g++ | 53 | 23&nbsp;min | 52 byte for byte, 1 the same content |
| `tests` | The unit tests, both checks of the Verilog and the smoke test, on the files that were just written | Python; Node.js for the browser's estimator |  | 3&nbsp;min | passed |
| `paper` | What was read from the article: its tables and the lines of Fig. 17, and a second, independent reading of all ten tables | the PDF of the article (`--pdf`), pdfplumber, PyMuPDF | 7 | 2&nbsp;min | 7 byte for byte |
<!-- /repro-table -->

With nothing else to do, two processors need about 25 minutes for `verilog`, an hour and a half for `hardware` and a quarter of an hour for `recordings`.

Single steps run by name: `make reproduce ARGS='--only "place and route"'`; `python python/scripts/reproduce.py --list` shows them all.

## 4. Where each file comes from

<!-- repro-table: origins -->
Of the 831 files of the repository, 527 are computed by the steps below, 42 come from outside ([section 8](#8-what-comes-from-outside)), 2 are screenshots, 2 are the report of the last complete run, and 258 were written by hand: the sources, the texts and the tests.
<!-- /repro-table -->

The number of a sheet is the number of its figure: `fig33` belongs to "sheets 32 to 37". What each sheet and each table shows is listed in
`docs/figures/README.md` and `results/README.md`.

<!-- repro-table: steps -->
| Step | Part | What it computes | What it writes | Command | Time | Last complete run |
|---|---|---|---|---|---:|---|
| constants | model | constants of the Verilog and the ROM of the rotator | `rtl/btpsd_consts.vh`<br>`rtl/cru_rom.v` | `python python/scripts/gen_rtl.py` | 0:04 | 2 byte for byte |
| vectors | model | golden vectors of every block | `sim/vectors/*` | `python python/scripts/gen_vectors.py` | 0:05 | 23 byte for byte |
| model composer | model | Verilog bundle, signal table and settings of the Model Composer pack | `modelcomposer/hdl/bt_psd_mc_bundle.v`<br>`modelcomposer/hdl/sig_rom.v`<br>`modelcomposer/matlab/bt_mc_params.m`<br>`modelcomposer/matlab/bt_psd_mc_config.m` | `python python/scripts/gen_mc.py` | 0:00 | 4 byte for byte |
| rotator tables | model | the rotator's ROM for two tolerances, and the window stems read from Figs. 13 to 15 | `data/cru_rom_generated.csv`<br>`data/cru_rom_tol0.0025.csv`<br>`data/paper_figs13_15_stems_read.csv` | `python python/scripts/gen_cru_rom.py`<br>`python python/scripts/gen_cru_rom.py --tol 0.0025 --out data/cru_rom_tol0.0025.csv`<br>`python python/scripts/measure_paper_window_stems.py` | 0:10 | 3 byte for byte |
| synthetic data | model | 14 records with known answers, references and golden outputs | `data/synthetic/*.csv`<br>`data/synthetic/manifest.json` | `python python/scripts/gen_synthetic.py` | 0:07 | 6 byte for byte |
| experiments | model | accuracy against word length, taps, tolerance; cycle models | `results/fd_merge_snr_vs_taps.csv`<br>`results/sqnr_vs_wordlength.csv`<br>`results/cru_rom_tradeoff.csv`<br>`results/bispectrum_sqnr_vs_wordlength.csv`<br>`results/fft512_cycles_vs_latency.csv`<br>`results/squarer_cycle_model.csv`<br>`results/model_sqnr_wl10_synthetic.csv`<br>`results/provenance.json` | `python python/scripts/run_experiments.py` | 0:31 | 7 byte for byte, 1 the same content |
| higher orders | model | experiments on the bispectrum and the trispectrum | `results/hos_*` | `python python/scripts/run_hos_experiments.py` | 1:19 | 6 byte for byte, 1 the same content |
| sheets 1 to 3 | model | architecture | `docs/figures/fig01_*.svg`<br>`docs/figures/fig01_*.png`<br>`docs/figures/fig02_*.svg`<br>`docs/figures/fig02_*.png`<br>`docs/figures/fig03_*.svg`<br>`docs/figures/fig03_*.png` | `python python/scripts/make_diagrams_a.py` | 0:06 | 2 byte for byte, 4 the same content |
| sheets 4 to 8 | model | datapath | `docs/figures/fig04_*.svg`<br>`docs/figures/fig04_*.png`<br>`docs/figures/fig05_*.svg`<br>`docs/figures/fig05_*.png`<br>`docs/figures/fig06_*.svg`<br>`docs/figures/fig06_*.png`<br>`docs/figures/fig07_*.svg`<br>`docs/figures/fig07_*.png`<br>`docs/figures/fig08_*.svg`<br>`docs/figures/fig08_*.png` | `python python/scripts/make_diagrams_b.py` | 0:09 | 4 byte for byte, 6 the same content |
| sheets 9 to 11 | model | address map, schedule, filter kernels | `docs/figures/fig09_*.svg`<br>`docs/figures/fig09_*.png`<br>`docs/figures/fig10_*.svg`<br>`docs/figures/fig10_*.png`<br>`docs/figures/fig11_*.svg`<br>`docs/figures/fig11_*.png` | `python python/scripts/make_diagrams_c.py` | 0:05 | 1 byte for byte, 5 the same content |
| sheets 12 to 14 | model | word lengths and bispectra | `docs/figures/fig12_*.svg`<br>`docs/figures/fig12_*.png`<br>`docs/figures/fig13_*.svg`<br>`docs/figures/fig13_*.png`<br>`docs/figures/fig14_*.svg`<br>`docs/figures/fig14_*.png` | `python python/scripts/make_plots.py` | 0:09 | 1 byte for byte, 5 the same content |
| sheets 15 to 18 | model | the Verilog: hierarchy, state machines, pipeline | `docs/figures/fig15_*.svg`<br>`docs/figures/fig15_*.png`<br>`docs/figures/fig16_*.svg`<br>`docs/figures/fig16_*.png`<br>`docs/figures/fig17_*.svg`<br>`docs/figures/fig17_*.png`<br>`docs/figures/fig18_*.svg`<br>`docs/figures/fig18_*.png` | `python python/scripts/make_rtl_figures.py` | 0:11 | 4 byte for byte, 4 the same content |
| sheets 19, 20, 23 | model | simulated waveforms, cycle budget, configurations | `docs/figures/fig19_*.svg`<br>`docs/figures/fig19_*.png`<br>`docs/figures/fig20_*.svg`<br>`docs/figures/fig20_*.png`<br>`docs/figures/fig23_*.svg`<br>`docs/figures/fig23_*.png` | `python python/scripts/make_sim_figures.py` | 0:07 | 3 byte for byte, 3 the same content |
| sheets 21, 22 | model | windows and spectra of synthetic signals | `docs/figures/fig21_*.svg`<br>`docs/figures/fig21_*.png`<br>`docs/figures/fig22_*.svg`<br>`docs/figures/fig22_*.png`<br>`results/model_psd_examples_wl10.csv` | `python python/scripts/make_signal_figures.py` | 0:11 | 3 byte for byte, 2 the same content |
| sheets 24 to 28 | model | the 512-point FFT | `docs/figures/fig24_*.svg`<br>`docs/figures/fig24_*.png`<br>`docs/figures/fig25_*.svg`<br>`docs/figures/fig25_*.png`<br>`docs/figures/fig26_*.svg`<br>`docs/figures/fig26_*.png`<br>`docs/figures/fig27_*.svg`<br>`docs/figures/fig27_*.png`<br>`docs/figures/fig28_*.svg`<br>`docs/figures/fig28_*.png`<br>`results/model_fft_accuracy.csv` | `python python/scripts/make_fft_figures.py` | 0:12 | 4 byte for byte, 7 the same content |
| sheet 29 | model | leakage, resolution, spread | `docs/figures/fig29_*.svg`<br>`docs/figures/fig29_*.png`<br>`results/model_spectral_study.csv` | `python python/scripts/make_spectral_figures.py` | 0:11 | 2 byte for byte, 1 the same content |
| sheets 30, 31 | model | Model Composer bench and wrapper | `docs/figures/fig30_*.svg`<br>`docs/figures/fig30_*.png`<br>`docs/figures/fig31_*.svg`<br>`docs/figures/fig31_*.png` | `python python/scripts/make_mc_figures.py` | 0:08 | 2 byte for byte, 2 the same content |
| sheets 32 to 37 | model | the hardware runs and Table 9 of the paper | `docs/figures/fig32_*.svg`<br>`docs/figures/fig32_*.png`<br>`docs/figures/fig33_*.svg`<br>`docs/figures/fig33_*.png`<br>`docs/figures/fig34_*.svg`<br>`docs/figures/fig34_*.png`<br>`docs/figures/fig35_*.svg`<br>`docs/figures/fig35_*.png`<br>`docs/figures/fig36_*.svg`<br>`docs/figures/fig36_*.png`<br>`docs/figures/fig37_*.svg`<br>`docs/figures/fig37_*.png` | `python python/scripts/make_hw_figures.py` | 0:11 | 5 byte for byte, 7 the same content |
| sheets 38 to 45 | model | higher-order spectra | `docs/figures/fig38_*.svg`<br>`docs/figures/fig38_*.png`<br>`docs/figures/fig39_*.svg`<br>`docs/figures/fig39_*.png`<br>`docs/figures/fig40_*.svg`<br>`docs/figures/fig40_*.png`<br>`docs/figures/fig41_*.svg`<br>`docs/figures/fig41_*.png`<br>`docs/figures/fig42_*.svg`<br>`docs/figures/fig42_*.png`<br>`docs/figures/fig43_*.svg`<br>`docs/figures/fig43_*.png`<br>`docs/figures/fig44_*.svg`<br>`docs/figures/fig44_*.png`<br>`docs/figures/fig45_*.svg`<br>`docs/figures/fig45_*.png` | `python python/scripts/make_hos_figures.py` | 0:28 | 3 byte for byte, 13 the same content |
| sheets 46 to 53 | model | Figs. 3 and 17 and Tables 1, 2 and 6 of the paper explained | `docs/figures/fig46_*.svg`<br>`docs/figures/fig46_*.png`<br>`docs/figures/fig47_*.svg`<br>`docs/figures/fig47_*.png`<br>`docs/figures/fig48_*.svg`<br>`docs/figures/fig48_*.png`<br>`docs/figures/fig49_*.svg`<br>`docs/figures/fig49_*.png`<br>`docs/figures/fig50_*.svg`<br>`docs/figures/fig50_*.png`<br>`docs/figures/fig51_*.svg`<br>`docs/figures/fig51_*.png`<br>`docs/figures/fig52_*.svg`<br>`docs/figures/fig52_*.png`<br>`docs/figures/fig53_*.svg`<br>`docs/figures/fig53_*.png` | `python python/scripts/make_paper_figures.py` | 0:13 | 8 byte for byte, 8 the same content |
| sheets 54 to 63 | model | recorded signals | `docs/figures/fig54_*.svg`<br>`docs/figures/fig54_*.png`<br>`docs/figures/fig55_*.svg`<br>`docs/figures/fig55_*.png`<br>`docs/figures/fig56_*.svg`<br>`docs/figures/fig56_*.png`<br>`docs/figures/fig57_*.svg`<br>`docs/figures/fig57_*.png`<br>`docs/figures/fig58_*.svg`<br>`docs/figures/fig58_*.png`<br>`docs/figures/fig59_*.svg`<br>`docs/figures/fig59_*.png`<br>`docs/figures/fig60_*.svg`<br>`docs/figures/fig60_*.png`<br>`docs/figures/fig61_*.svg`<br>`docs/figures/fig61_*.png`<br>`docs/figures/fig62_*.svg`<br>`docs/figures/fig62_*.png`<br>`docs/figures/fig63_*.svg`<br>`docs/figures/fig63_*.png` | `python python/scripts/make_recording_figures.py` | 0:26 | 3 byte for byte, 17 the same content |
| large plots | model | the README's large single plots, and the paper's figures cut into plots | `docs/figures/panels/*`<br>`docs/paper_figures/panels/*` | `python python/scripts/make_readme_panels.py` | 0:53 | 34 byte for byte, 78 the same content |
| hardware tables | model | tables of the README and of docs/HARDWARE.md | the generated tables of the README and of docs/HARDWARE.md | `python python/scripts/make_hw_tables.py` | 0:01 | passed |
| higher-order tables | model | tables of the README, docs/TRISPECTRUM.md and data/synthetic | the generated tables of the README, docs/TRISPECTRUM.md and data/synthetic | `python python/scripts/make_hos_tables.py` | 0:00 | passed |
| recording tables | model | tables of the README, docs/RECORDINGS.md and data/recordings | the generated tables of the README, docs/RECORDINGS.md and data/recordings | `python python/scripts/make_recording_tables.py` | 0:07 | passed |
| top picture | model | the moving picture at the top of the README | `docs/figures/hero_light.svg`<br>`docs/figures/hero_dark.svg` | `python python/scripts/make_hero.py` | 0:08 | 2 byte for byte |
| films | model | the four films of docs/FILMS.md | `docs/films/*.svg` | `python python/scripts/make_films.py` | 0:11 | 8 byte for byte |
| tags | model | the large tags at the top of the README, with their numbers | `docs/figures/tags/*` | `python python/scripts/make_tags.py` | 0:02 | 12 byte for byte |
| interactive page | model | docs/demo/index.html with four recordings inside | `docs/demo/index.html` | `python python/scripts/make_demo.py` | 0:00 | 1 byte for byte |
| reproduction guide | model | figure and tables of REPRODUCE.md, from the report of the last complete run | `docs/figures/reproduction.svg`<br>`docs/figures/reproduction.png` | `python python/scripts/make_reproduce_figure.py`<br>`python python/scripts/make_reproduce_tables.py` | 0:02 | 1 byte for byte, 1 the same content |
| testbenches | verilog | nine self-checking testbenches in Icarus Verilog; their cycle traces and counts | `results/rtl_trace_*.csv`<br>`results/rtl_state_occupancy.csv`<br>`results/rtl_squarer_wait_hist.csv`<br>`results/rtl_mc_cycles.csv`<br>`results/rtl_sim_provenance.json` | `make -C sim -k all`<br>`python python/scripts/store_simulation.py` | 10:04 | 6 byte for byte |
| second simulator | verilog | the same testbenches in Verilator; both logs must agree line by line | nothing: a check | `make -C sim -k all SIM=verilator`<br>`make -C sim agree` | 2:44 | passed |
| configurations | verilog | both top levels against the model, bit for bit, in 25 configurations | `results/rtl_config_matrix.csv`<br>`results/rtl_config_matrix_provenance.json` | `python python/scripts/run_rtl_matrix.py` | 31:33 | 2 byte for byte |
| segments | verilog | both top levels with 1, 2, 4 and 9 segments | `results/rtl_segment_counts.csv` | `python python/scripts/run_rtl_matrix.py --segments` | 18:38 | 1 byte for byte |
| synthesis | hardware | Yosys, Xilinx 7-series cells, 23 configurations | `results/hw_synth_xc7.csv`<br>`results/hw_synth_xc7_blocks.csv`<br>`results/hw/xc7/*` | `python python/scripts/run_hw_synth.py` | 9:34 | 47 byte for byte, 1 the same content |
| gate level | hardware | the synthesised FFT core on its testbench | `results/hw_gatesim.csv`<br>`results/hw/gatesim/*` | `python python/scripts/run_hw_gatesim.py` | 4:47 | 1 byte for byte, 1 the same content |
| clock cycles | hardware | cycles per state in ten configurations | `results/hw_cycles.csv` | `python python/scripts/run_hw_cycles.py` | 15:23 | 1 byte for byte |
| switching activity | hardware | toggles of every net, state by state | `results/hw_activity_*.csv`<br>`results/hw_memory_writes.csv`<br>`results/hw_state_timeline.csv`<br>`results/hw/activity/*` | `python python/scripts/run_hw_activity.py` | 2:08 | 26 byte for byte |
| place and route | hardware | nextpnr on a Lattice ECP5, 12 runs | `results/hw_pnr_ecp5.csv`<br>`results/hw/ecp5/*` | `python python/scripts/run_hw_pnr.py` | 1:14:57 | 29 byte for byte, 8 the same content |
| crossbar experiment | hardware | the FFT core with another crossbar: simulation, synthesis, place and route | `results/hw_xbar_variant.csv`<br>`results/hw/xbar/*` | `python python/scripts/run_hw_xbar_variant.py` | 17:33 | 21 byte for byte, 3 the same content |
| hardware record | hardware | tools, commands and checksums of the hardware runs | `results/hw_provenance.json` | `python python/scripts/hw_provenance.py` | 0:00 | 1 the same content |
| fetch | recordings | the complete recordings from their sources, about 1 GB, each checked by its SHA-256 | nothing: a check | `python python/scripts/fetch_recordings.py` | 1:01 | passed |
| excerpts | recordings | the 13 excerpts and record 100 | `data/recordings/*.dat`<br>`data/recordings/*.hea`<br>`data/recordings/*.atr`<br>`data/recordings/excerpts.json` | `python python/scripts/cut_recordings.py` | 0:08 | 30 byte for byte |
| verilog on recordings | recordings | both top levels on ten recorded signals, bit for bit | `results/rec_rtl.csv` | `python python/scripts/run_recordings_rtl.py --sim verilator` | 9:00 | 1 byte for byte |
| recorded signals | recordings | ten experiments on 5907 records | `results/rec_sqnr_records.csv`<br>`results/rec_sqnr.csv`<br>`results/rec_eyes.csv`<br>`results/rec_eyes_psd.csv`<br>`results/rec_eyes_summary.csv`<br>`results/rec_imagery.csv`<br>`results/rec_imagery_confusion.csv`<br>`results/rec_imagery_power.csv`<br>`results/rec_coupling.csv`<br>`results/rec_coupling_plane.csv`<br>`results/rec_sleep_bands.csv`<br>`results/rec_sleep_spectrogram.csv`<br>`results/rec_fatigue.csv`<br>`results/rec_fatigue_fit.csv`<br>`results/rec_gestures.csv`<br>`results/rec_gestures_confusion.csv`<br>`results/rec_gestures_power.csv`<br>`results/rec_heart_rate.csv`<br>`results/rec_heart_rate_summary.csv`<br>`results/rec_bispectrum_sqnr.csv`<br>`results/rec_resting_blocks.csv`<br>`results/rec_provenance.json` | `python python/scripts/run_recordings.py` | 13:11 | 21 byte for byte, 1 the same content |
| unit tests | tests | every number in the documents, every table against its source | nothing: a check | `python -m pytest -q -p no:cacheprovider` | 3:04 | passed |
| structure of the Verilog | tests | structural check of the sources | nothing: a check | `python scripts/lint_rtl.py` | 0:00 | passed |
| strict front end | tests | the Verilog through slang | nothing: a check | `python scripts/strict_verilog.py` | 0:00 | passed |
| smoke test | tests | the whole repository in short checks | nothing: a check | `python python/scripts/smoke_test.py --quick` | 0:15 | passed |
| tables of the article | paper | Tables 1, 2, 4, 5 and 7, read from the PDF | `data/paper_table[12457]_*.csv` | `python python/scripts/extract_paper_tables.py article.pdf` | 0:38 | 5 byte for byte |
| Fig. 17 of the article | paper | blocks and wires of the figure, read from the PDF | `data/paper_fig17_*.csv` | `python python/scripts/extract_paper_fig17.py article.pdf` | 0:51 | 2 byte for byte |
| second reading | paper | all ten tables and Fig. 17 against the PDF, with another library and other rules | nothing: a check | `python python/scripts/check_paper_data.py article.pdf` | 0:12 | passed |
<!-- /repro-table -->

Numbers in the running text of the README and of the guides are not generated. The step "unit tests" compares them with the result files, so
that a text cannot go on quoting an old value.

## 5. The article: what comes out here, and what does not

This repository implements the estimator of the article; it does not hold the authors' FPGA project or their nine test records. So some
results of the article come out exactly, some can be set beside a result of the same kind, and some are only quoted. Quoted values are marked
*paper* everywhere.

| Item of the article | Here | Look at |
|---|---|---|
| Fig. 3, Tables 1 and 2: architecture and register sequences | **The same.** One rule gives the address of every register in every clock; the printed entries that leave it are listed | `fig46` to `fig49`, `btpsd/regseq.py` |
| Fig. 17, Table 6: rotational unit | **The same network**, rebuilt block by block and wire by wire, with the multiple that each tree forms; the rows of Table 6 whose pair does not fit their label are listed | `fig50` to `fig53`, `btpsd/crunet.py` |
| Table 5, Fig. 16: micro-rotations and the choice of their angles | **The same angles**, computed next to the printed ones; four printed tangents stand one column too early | `data/paper_table5_dyadic_micro_rotations.csv`, `fig06`, `fig51` |
| Eqs. 3 to 6, Figs. 4 to 11: the merge filter and its responses | **The same six taps**, the outer ones rounded to 1/8 as in the article, and the kernels with three to eight taps | `fig04`, `fig05`, `fig11`, `btpsd/fdfilter.py` |
| Figs. 12 to 15, Table 4: windows and their significant taps | **The same numbers of taps** for the four windows of the design (1, 3, 3 and 5); the stems of Figs. 13 to 15, read from the pixels, belong to the symmetric windows | `fig21`, `data/paper_figs13_15_stems_read.csv` |
| Table 3: SNR against the number of taps | **Not reproduced.** The model agrees with the theory, 11.7 dB for six taps; the article prints 50.08 dB and does not define its SNR | `docs/PAPER_NOTES.md`, section 2.2 |
| Table 8, Figs. 18 to 20: accuracy and spectra at 10 bits | **The same kind of result on other records**, because the article does not name the samples it used: synthetic signals, and 5907 public records, some from the database that the article names | `results/model_sqnr_wl10_synthetic.csv`, `fig54`, `fig55` |
| Table 10, Figs. 24 to 32: bispectrum | **The same kind of result on other records**; the article gives its accuracy at one point of the plane | `results/bispectrum_sqnr_vs_wordlength.csv`, `results/rec_bispectrum_sqnr.csv`, `fig58`, `fig62` |
| Table 9: area, clock and power on an Artix-7 | **Quoted only.** The hardware runs here belong to this repository's own, sequential Verilog and open-source tools, and are not comparable | `fig37`, `docs/HARDWARE.md` |
| Table 7: names of the test records | **Quoted**; two of the names match no file of the database | `docs/PAPER_NOTES.md`, item 19 |

The values quoted from the article were read from its PDF. Whoever has the PDF can read them again:

```bash
pip install pdfplumber==0.11.11 pymupdf==2.3       # the versions of the last run
python python/scripts/reproduce.py --parts paper --pdf article.pdf
```

This extracts Tables 1, 2, 4, 5 and 7 and all lines of Fig. 17, and then checks all ten tables cell by cell, and the figure pixel by pixel, with
another library and other rules. `docs/PAPER_TO_CODE.md` leads from every section, equation, table and figure to its code.

## 6. What may differ, and why

`python/btpsd/compare.py` holds the rules:

| Verdict | Meaning |
|---|---|
| identical | the same bytes |
| the same content | a picture with exactly the same pixels in another compression, which depends on the zlib library of the system; a log or a table of a hardware run in which only the run times differ; a record of a run with another date |
| equal up to the last printed digit | the same text, with a floating-point number one unit away in its last printed digit |
| drawn, not compared | a figure made by another version of matplotlib than the frozen one |
| different, missing, additional | an error |

Integers, Verilog, test vectors and text have no tolerance. A floating-point number has the one of its last digit because the last bit of a sum may depend
on the processor. The frozen environment avoids even this: numpy and its linear algebra are told to use the same instructions on every x86-64
processor (AVX2), and one thread. All random numbers come from generators with fixed seeds; the seeds are in the scripts and in the provenance files.

## 7. The frozen environment

`reproduce/Dockerfile` fixes the base image by its digest, all Ubuntu packages by the day of the archive
([snapshot.ubuntu.com](https://snapshot.ubuntu.com) serves the archive as it was on that day), and all Python packages by their versions and SHA-256
(`reproduce/requirements.lock`):

<!-- repro-table: environment -->
| Component | Version |
|---|---|
| Ubuntu | 24.04, as its archive was on 2026-12-15 |
| Base image | `ubuntu:noble-20261214`, SHA-256 `2cdbdced2e49...` |
| Python | 3.12.3 |
| contourpy | 1.4.0 |
| h5py | 3.16.0 |
| matplotlib | 3.11.2 |
| numpy | 2.5.3 |
| pillow | 13.0.0 |
| pyslang | 12.2.0 |
| pytest | 9.2.0 |
| scipy | 1.18.1 |
| Icarus Verilog | 12.0 |
| Verilator | 5.020 |
| Yosys | 0.33 |
| nextpnr-ecp5 | 0.6-3build5 |
| g++ | 13.3.0 |
| Node.js | 18.19.1 |
| Inter, the typeface of the figures | 4.0 |
<!-- /repro-table -->

Ubuntu plans to keep its snapshots for at least two years. For later, every [release](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/releases)
carries the finished image as a file, and Docker loads it without any server:

```bash
docker load -i btpsd-1.0.0-environment.tar.gz && make reproduce-container BUILD=no
```

## 8. What comes from outside

<!-- repro-table: external -->
| Files | What they are | How to check them |
|---|---|---|
| `docs/paper_figures/paperfig*` | the 32 figures of the article | the PDF, by eye |
| `data/paper_table3_fd_taps_snr.csv` | Table 3 of the article | `--parts paper`, second reading |
| `data/paper_table8_sqnr_wl10.csv` | Table 8 of the article | `--parts paper`, second reading |
| `data/paper_table9_fpga_comparison.csv` | Table 9 of the article | `--parts paper`, second reading |
| `data/paper_table10_bispectrum_sqnr.csv` | Table 10 of the article | `--parts paper`, second reading |
| `data/table6_printed.csv` | Table 6 of the article | `--parts paper`, second reading |
| `web/fonts/*` | two typefaces under the SIL Open Font License | web/fonts/LICENSE.txt |
| `data/recordings/LICENSE.biosignalsnotebooks` | the licence of biosignalsnotebooks | its repository |
| `docs/demo/page.png`, `docs/figures/social_preview.png` | pictures of the interactive page and of the top picture, taken in Chrome | nothing is computed from them |
<!-- /repro-table -->

The complete recordings are not in the repository. `data/recordings/sources.json` names each file at a fixed version with its SHA-256, and
`python/scripts/fetch_recordings.py` accepts nothing else. For the two databases of PhysioNet it knows a second address and compares the checksums with the
ones that PhysioNet publishes. The 13 excerpts that the tests, the Verilog and the interactive page use are part of the repository, so everything but the
part `recordings` runs without a download.

## 9. If something does not come out

* Read `reproduction/report.md`: the section "What did not come out again" names the file, the line and both values.
* Look at the end of the report: a version that is not the frozen one is marked there. In the container all of them are.
* Compare `reproduction/different/` with your files, for example with `diff -r`.
* Does it differ in the frozen environment, too? Then please open an
  [issue](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/issues/new/choose) and attach `report.md`.

## 10. After a change of your own

`make reproduce` then says exactly which files your change touches. To take them over, look at them and run

```bash
make reproduce ARGS=--update                   # writes the new files into your copy of the repository
make reproduce-container ARGS=--update         # the same in the frozen environment, which the figures need: GitHub compares their pixels
```

A stored picture stays as it is when the new one has the same pixels, so that `git diff` shows only what has really changed. A new script that
writes files gets a line in `python/scripts/_steps.py`; a test fails for every generated file that no step names.

The figure at the top of this page, its tables and the tag of the README show `reproduce/report.json`, the report of the last complete run. After a new
one, `make reproduce PARTS=all ARGS=--store` keeps its report there, and `make figures` shows it.

## 11. What cannot be reproduced here

* The article's own measurements: its FPGA design with the Vivado reports and the power is not part of this repository, and the article does not say
  which channels and samples of its records it used.
* The Model Composer pack in MATLAB, Simulink and Vivado: its Verilog is simulated here, its MATLAB and Simulink part has not been run
  (`docs/MODEL_COMPOSER.md`, section 10).
* `fpga/synth_ooc.tcl`, the script for Vivado, has not been run either.

## 12. What the check has found

The first complete run was not clean. It brought five things to light, all of them corrected since:

* The drawings depended on two lines in the `matplotlibrc` of one computer. Everything that a drawing takes from matplotlib's settings is now stated in
  `python/btpsd/viz.py`.
* The tables of the simulations named logs on GitHub, which are deleted after 90 days. `make sim` and `make matrix` compute them on any computer now.
* The script that cuts the excerpts out of the recordings needs `h5py`, which no list of packages named.
* The header of record 100 of the MIT-BIH database was a variant from the tests of another program, with the same values. It is PhysioNet's own now.
* Two logs of the hardware runs named line numbers of testbenches that had moved.

No number in a result table changed through any of this.
