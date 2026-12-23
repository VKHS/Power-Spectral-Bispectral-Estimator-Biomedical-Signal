# Reproduction report

**Everything came out again: 317 generated files, 152 identical, 165 same content.**

| | |
|---|---|
| Commit | `2a9e59a202a258e97e16395d167467da0f221f2f`, with local changes |
| Started | 2026-12-23 21:54 UTC |
| Duration | 10:42 |
| Parts | model, tests |
| Machine | Intel(R) Xeon(R) Processor @ 2.10GHz, 2 processors, Ubuntu 24.04 LTS |
| Environment | the frozen one of `reproduce/` |
| Before the run | 311 files deleted, 44 tables and lists in 6 documents emptied |

## Steps

| Step | Part | What it computes | Files | Result | Time |
|---|---|---|---:|---|---:|
| constants | model | constants of the Verilog and the ROM of the rotator | 2 | 2 identical | 0:05 |
| vectors | model | golden vectors of every block | 23 | 23 identical | 0:05 |
| model composer | model | Verilog bundle, signal table and settings of the Model Composer pack | 4 | 4 identical | 0:00 |
| rotator tables | model | the rotator's ROM for two tolerances, and the window stems read from Figs. 13 to 15 | 3 | 3 identical | 0:09 |
| synthetic data | model | 14 records with known answers, references and golden outputs | 6 | 6 identical | 0:08 |
| experiments | model | accuracy against word length, taps, tolerance; cycle models | 8 | 7 identical, 1 same content | 0:32 |
| higher orders | model | experiments on the bispectrum and the trispectrum | 7 | 6 identical, 1 same content | 1:40 |
| sheets 1 to 3 | model | architecture | 6 | 2 identical, 4 same content | 0:08 |
| sheets 4 to 8 | model | datapath | 10 | 4 identical, 6 same content | 0:10 |
| sheets 9 to 11 | model | address map, schedule, filter kernels | 6 | 1 identical, 5 same content | 0:04 |
| sheets 12 to 14 | model | word lengths and bispectra | 6 | 1 identical, 5 same content | 0:12 |
| sheets 15 to 18 | model | the Verilog: hierarchy, state machines, pipeline | 8 | 4 identical, 4 same content | 0:09 |
| sheets 19, 20, 23 | model | simulated waveforms, cycle budget, configurations | 6 | 3 identical, 3 same content | 0:08 |
| sheets 21, 22 | model | windows and spectra of synthetic signals | 5 | 3 identical, 2 same content | 0:10 |
| sheets 24 to 28 | model | the 512-point FFT | 11 | 4 identical, 7 same content | 0:13 |
| sheet 29 | model | leakage, resolution, spread | 3 | 2 identical, 1 same content | 0:10 |
| sheets 30, 31 | model | Model Composer bench and wrapper | 4 | 2 identical, 2 same content | 0:08 |
| sheets 32 to 37 | model | the hardware runs and Table 9 of the paper | 12 | 5 identical, 7 same content | 0:11 |
| sheets 38 to 45 | model | higher-order spectra | 16 | 3 identical, 13 same content | 0:39 |
| sheets 46 to 53 | model | Figs. 3 and 17 and Tables 1, 2 and 6 of the paper explained | 16 | 8 identical, 8 same content | 0:15 |
| sheets 54 to 63 | model | recorded signals | 20 | 3 identical, 17 same content | 0:27 |
| large plots | model | the README's large single plots, and the paper's figures cut into plots | 112 | 34 identical, 78 same content | 1:03 |
| hardware tables | model | tables of the README and of docs/HARDWARE.md |  | passed | 0:01 |
| higher-order tables | model | tables of the README, docs/TRISPECTRUM.md and data/synthetic |  | passed | 0:00 |
| recording tables | model | tables of the README, docs/RECORDINGS.md and data/recordings |  | passed | 0:05 |
| tags | model | the large tags at the top of the README, with their numbers | 12 | 12 identical | 0:02 |
| top picture | model | the moving picture at the top of the README | 2 | 2 identical | 0:06 |
| interactive page | model | docs/demo/index.html with four recordings inside | 1 | 1 identical | 0:00 |
| reproduction guide | model | figure and tables of REPRODUCE.md, from the report of the last complete run | 2 | 1 identical, 1 same content | 0:02 |
| unit tests | tests | every number in the documents, every table against its source |  | passed | 3:00 |
| structure of the Verilog | tests | structural check of the sources |  | passed | 0:00 |
| strict front end | tests | the Verilog through slang |  | passed | 0:00 |
| smoke test | tests | the whole repository in short checks |  | passed | 0:15 |
| documents | model | README.md, REPRODUCE.md, data/recordings/README.md, docs/HARDWARE.md, docs/RECORDINGS.md, docs/TRISPECTRUM.md | 6 | 6 identical | |

## Environment

| | Frozen | Here |
|---|---|---|
| system | Ubuntu 24.04 | Ubuntu 24.04 LTS |
| processor | x86_64 | x86_64 |
| Python | 3.12.3 | 3.12.3 |
| contourpy | 1.4.0 | 1.4.0 |
| h5py | 3.16.0 | 3.16.0 |
| matplotlib | 3.11.2 | 3.11.2 |
| numpy | 2.5.3 | 2.5.3 |
| pillow | 13.0.0 | 13.0.0 |
| pyslang | 12.2.0 | 12.2.0 |
| pytest | 9.2.0 | 9.2.0 |
| scipy | 1.18.1 | 1.18.1 |
| Icarus Verilog | 12.0 | 12.0 |
| Verilator | 5.020 | 5.020 |
| Yosys | 0.33 | 0.33 |
| nextpnr-ecp5 | 0.6-3build5 | 0.6-3build5 |
| g++ | 13.3.0 | 13.3.0 |
| Node.js | 18.19.1 | 18.19.1 |
| typeface Inter | be6d709d | be6d709d |
