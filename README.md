# Power spectrum and bispectrum of biomedical signals

<a href="docs/demo/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/figures/hero_dark.svg"><img src="docs/figures/hero_light.svg" width="100%" alt="Signals run over chart paper: an ECG, an EEG, three waves in step and out of step, four waves in step and out of step, and the ECG again. Below each: its power spectrum in 12-bit words and in double precision, its bispectrum and, for the last three, its trispectrum as a turning pile of plates."></picture></a>

**The power spectrum says how strong each frequency is. The bispectrum says which frequencies belong together.** This repository
computes both from one 512-point FFT, for EEG, EOG, EMG and ECG: in Python for your data, in Verilog for your FPGA, and in the browser to
try it out. All three give the same integers. The estimator is published: A. Khalili Sadaghiani, B. Forouzandeh, *Integration, the VLSI Journal* 99
(2024) 102241, [doi:10.1016/j.vlsi.2024.102241](https://doi.org/10.1016/j.vlsi.2024.102241).

[![ci](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/actions/workflows/ci.yml) [![reproduce](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/actions/workflows/reproduce.yml/badge.svg)](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/actions/workflows/reproduce.yml) [![DOI](https://img.shields.io/badge/DOI-10.1016%2Fj.vlsi.2024.102241-blue)](https://doi.org/10.1016/j.vlsi.2024.102241) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Open the notebook in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/blob/main/notebooks/quickstart.ipynb)

[**Interactive demo**](docs/demo/) | [**Films**](#four-films) | [**Notebook**](notebooks/quickstart.ipynb) | [**Your own signal**](#try-it-on-your-own-signal) | [**Verilog**](#take-the-verilog) | [**Reproduce**](REPRODUCE.md) | [**Guides**](docs/README.md) | [**Build on it**](CONTRIBUTING.md)

<!-- artifact-tags -->

<p>
<a href="docs/RECORDINGS.md"><img src="docs/figures/tags/tag_recordings.svg" width="49%" alt="Public recordings: 5907 recorded signals; EEG, EOG, EMG, ECG and sleep from five sources; 13 excerpts included, checksums for the rest"></a> <a href="#experiments-on-recorded-signals"><img src="docs/figures/tags/tag_experiments.svg" width="49%" alt="Experiments: 8 questions to recordings; closed eyes, imagined movements, sleep, a tiring muscle, gestures, the heartbeat"></a>
<a href="REPRODUCE.md"><img src="docs/figures/tags/tag_reproduce.svg" width="49%" alt="Reproducible: 533 files come out again; one command deletes every result and figure, computes it again and compares it"></a> <a href="reproduce/"><img src="docs/figures/tags/tag_environment.svg" width="49%" alt="Frozen environment: 25 versions fixed; Docker or Codespaces: Ubuntu 24.04, Yosys, nextpnr, two simulators, Python packages"></a>
<a href="rtl/"><img src="docs/figures/tags/tag_verilog.svg" width="49%" alt="Verilog, bit for bit: 67 simulated configurations; two top levels, 9 testbenches, two simulators; 26 624 words on recordings, none differs"></a> <a href="docs/HARDWARE.md"><img src="docs/figures/tags/tag_hardware.svg" width="49%" alt="Hardware runs: 23 synthesised configurations; Yosys and nextpnr: area, 12 routed runs, timing, clock cycles and switching activity"></a>
<a href="data/synthetic/"><img src="docs/figures/tags/tag_synthetic.svg" width="49%" alt="Data with known answers: 14 synthetic records; coupled and uncoupled signals, references and golden outputs for third and fourth order"></a> <a href="sim/vectors/"><img src="docs/figures/tags/tag_vectors.svg" width="49%" alt="Golden vectors: 17 vector files; inputs and expected words of every block for your own simulator or board"></a>
<a href="python/btpsd/smoke.py"><img src="docs/figures/tags/tag_smoke.svg" width="49%" alt="Smoke test: 20 checks, one command; make smoke: sources, models, data sets, the paper&#x27;s tables, testbenches, figures"></a> <a href="docs/figures/"><img src="docs/figures/tags/tag_figures.svg" width="49%" alt="Figures: 63 figure sheets; PNG and SVG, and 111 large single plots; the paper&#x27;s 32 figures with their counterparts"></a>
<a href="docs/"><img src="docs/figures/tags/tag_guides.svg" width="49%" alt="Explanations: 10 guides; 4 films; the FFT, the estimator, the trispectrum, hardware, recordings, the paper"></a> <a href="results/"><img src="docs/figures/tags/tag_results.svg" width="49%" alt="Results with provenance: 56 result tables; CSV files with versions and SHA-256; the model&#x27;s are computed again on every push"></a>
</p>

<!-- /artifact-tags -->

## Try it on your own signal

```bash
pip install matplotlib git+https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal
btpsd --demo                     # two artificial signals: same power spectrum, different bispectra
btpsd recording.csv --fs 250     # also .edf, .wav, .npy and the .hea of PhysioNet; btpsd --help
```

The command writes a picture and two tables, and says what it found. For 78 seconds of EEG over the motor cortex (`data/recordings/eeg3.hea`) it finds
the mu rhythm near 11.5 Hz, and that its double at 23 Hz keeps step with it:

<!-- rec-table: command -->
```
$ btpsd data/recordings/eeg3.hea --lowest 3
eeg3.hea, C3: 19456 samples at 250 Hz, 77.8 s
power spectrum  37 segments of 1024 samples, hann window, 12 bits: 24.6 dB against double precision
                strongest lines 11.47 Hz, 4.639 Hz (4 dB lower), 23.44 Hz (9 dB lower)
bispectrum      75 frames of 512 samples, pairs up to 31.25 Hz, gain 32
                11.23 + 11.72 = 22.95 Hz    squared bicoherence 0.55, noise below 0.53: in step
                11.72 + 22.95 = 34.67 Hz    squared bicoherence 0.41, noise below 0.40: in step
                4.395 + 8.789 = 13.18 Hz    squared bicoherence 0.08, noise below 0.16: perhaps chance
```
<!-- /rec-table -->

In Python:

```python
from btpsd import analyse

s = analyse(x, fs=250)           # x: samples in any unit; 12-bit words, or wl=8 ... 24
s.f, s.psd, s.sqnr_db            # Hz, power density, accuracy against double precision
s.pairs(3)                       # pairs of frequencies that keep step, with the limit of noise
```

No installation is needed for the [interactive demo](docs/demo/), which reads your CSV, EDF or WAV file without sending it anywhere, and for the
[notebook](https://colab.research.google.com/github/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal/blob/main/notebooks/quickstart.ipynb), which runs in Colab.

## Take the Verilog

Both top levels take one sample per clock when `in_ready` is high and hold their result in a memory that you read. They are Verilog-2001 without
vendor primitives:

```verilog
bt_psd_top #(.WL(12)) psd (
    .clk(clk), .rst_n(rst_n), .avg_shift(5'd2),                     // sum of the segments / 2^2
    .in_valid(sample_valid), .in_data(sample), .in_ready(ready),    // 12-bit samples
    .busy(busy), .res_addr(bin), .res_data(power)                   // 1024 bins
);
```

<!-- hw-table: brief -->
|  | Power spectrum, 1024 points | Bispectrum, 32 x 32 points |
|---|---:|---:|
| Top level | `bt_psd_top` | `bt_bispectrum_top` |
| LUTs, flip-flops, DSP slices, 36-kb RAMs (Yosys, Xilinx 7 series, 12 bits) | 16 400, 3 134, 128, 2 | 8 575, 1 698, 72, 3.5 |
| Clock cycles per sample (simulation) | 76.6 | 23.2 |
| Clock for 22 EEG channels at 250 samples per second | 0.42 MHz | 0.13 MHz |
<!-- /hw-table -->

Nine self-checking testbenches compare them with the Python model word by word (`make sim`), also on recorded signals. Ports, parameters and
files: `rtl/README.md`. Measurements: [Hardware analysis](#hardware-analysis).

## Four films

The picture at the top is one of five that move. These four go further: into the FFT, and from three waves in step to four. Nothing in them is drawn by hand;
every number, colour and position comes from the models that are tested against the Verilog. [docs/FILMS.md](docs/FILMS.md) explains them second by second, and
how to make MP4 files of them for a talk.

### Inside the FFT

<a href="docs/FILMS.md#1-inside-the-fft"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/films/fft_dark.svg"><img src="docs/films/fft_light.svg" width="100%" alt="One second of signal fills eight memories; one butterfly runs in slow motion through its 12 clock cycles; after three passes and 207 cycles only six bright words are left: the spectrum."></picture></a>

One second of signal, 512 samples, becomes six words. Butterfly 19 goes through its 12 clock cycles in slow motion: eight words from eight different memories,
the crossbar, three stages, the turns, and back to the same places. The other 191 pass at one per clock cycle, and after 207 cycles the spectrum stands in the memory.

### How a bispectrum grows

<a href="docs/FILMS.md#2-how-a-bispectrum-grows"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/films/bispectrum_dark.svg"><img src="docs/films/bispectrum_light.svg" width="100%" alt="The same three waves in step and out of step. Every half second adds an arrow. In step the arrows make a straight line and one bright spot stays in the map; out of step they curl up and nothing stays."></picture></a>

Two records with the same power spectrum. Every half second adds one arrow for every pair of frequencies. Where three waves keep step, the arrows make a straight line;
everywhere else they curl up, and the fog in the map clears.

### The trispectrum, plate by plate

<a href="docs/FILMS.md#3-the-trispectrum-plate-by-plate"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/films/trispectrum_dark.svg"><img src="docs/films/trispectrum_light.svg" width="100%" alt="The trispectrum of a heartbeat as a turning pile of plates, a lattice in space; four waves of 3, 7, 12 and 22 hertz in step light six places in a cube; out of step the cube is empty."></picture></a>

Three frequencies are a place in space, and the fourth is their sum. A heartbeat fills this space with a lattice. Four waves of 3, 7, 12 and 22 Hz light six places when they
keep step, and none when they do not, while the power spectrum stays the same and the bispectrum is empty in both cases.

### The whole cube, and the part that is enough

<a href="docs/FILMS.md#4-the-whole-cube"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/films/cube_dark.svg"><img src="docs/films/cube_light.svg" width="100%" alt="A turning cube of three frequencies. The three planes of pairs in Gaussian noise are taken off and nothing remains; one coupling of four waves has 48 images; a magenta tetrahedron, one part in 72 of the cube, holds one of them."></picture></a>

Why a trispectrum is more than a triple product, and why it can be computed at all: the pairs of Gaussian noise have to be taken off first, and of the 48 images of one
coupling one is enough. For a 512-point FFT that is 1 908 168 products instead of 134 217 728.

## Reproduce every number

Every test vector, result table and figure here is computed by a script. One command deletes all of them in a copy of the repository, computes
them again from the sources, and compares each new file with the stored one, pictures pixel by pixel:

```bash
make reproduce-container     # in the frozen environment, with Docker: ten minutes the first time
make reproduce               # the same on your own Ubuntu 24.04; REPRODUCE.md says what to install
```

![What one reproduction run does](docs/figures/reproduction.png)\
What a complete run, `make reproduce PARTS=all`, does: the steps from the sources to the documents, one square for every file that came out again, and the time of each part

<!-- repro-table: brief -->
| Part | What is computed again | Needs | Files | Time | Last complete run |
|---|---|---|---:|---:|---|
| `model` | Everything that Python computes and draws: Verilog constants, test vectors, the synthetic data set, experiments, figures, tables in the documents, the interactive page | Python | 325 | 6&nbsp;min | 160 byte for byte, 165 the same content |
| `verilog` | The Verilog in simulation: nine testbenches in two simulators, 25 configurations, 16 numbers of segments | Icarus Verilog, Verilator, g++ | 9 | 63&nbsp;min | 9 byte for byte |
| `hardware` | The hardware runs: 23 syntheses, a gate-level simulation, clock cycles, switching activity, 12 routed blocks, the crossbar experiment | Yosys, nextpnr, Icarus Verilog, a C compiler | 139 | 2.1&nbsp;h | 125 byte for byte, 14 the same content |
| `recordings` | The experiments on public recordings: fetched, checked, cut and evaluated, and the Verilog on the excerpts | 1 GB of downloads, Verilator, g++ | 53 | 23&nbsp;min | 52 byte for byte, 1 the same content |
| `tests` | The unit tests, both checks of the Verilog and the smoke test, on the files that were just written | Python; Node.js for the browser's estimator |  | 3&nbsp;min | passed |
| `paper` | What was read from the article: its tables and the lines of Fig. 17, and a second, independent reading of all ten tables | the PDF of the article (`--pdf`), pdfplumber, PyMuPDF | 7 | 2&nbsp;min | 7 byte for byte |
<!-- /repro-table -->

`reproduce/` fixes every version: the Ubuntu packages by the day of the archive, the Python packages by their checksums. GitHub repeats the part `model` on
every push and all parts once a month. [`REPRODUCE.md`](REPRODUCE.md) leads from each file to its command, says what of the paper comes out here
and what does not, and what may differ on another machine. In a fork, `make reproduce` tells which files a change touches.

## Build on it

Everything here is meant to be taken further: the code is under the MIT License, every number comes out of a script, and the tests tell within
minutes whether a change still gives the right words. Good places to start a fork:

| If you have | You could | Begin with |
|---|---|---|
| an FPGA board or Vivado | measure area, clock and power on real hardware | `fpga/`, `docs/HARDWARE.md` |
| a recording | ask it a new question: epilepsy, tremor, sleep stages, speech | `docs/RECORDINGS.md`, `python/btpsd/analysis.py` |
| an interest in architecture | use the symmetry of the bispectrum and save more than a third of its clock cycles | `rtl/bispectrum_engine.v` |
| an interest in higher orders | turn the model of the trispectrum into an engine | `docs/TRISPECTRUM.md` |
| a microcontroller | port the estimator to C or Rust; the JavaScript version has 400 lines and a test for every word | `web/estimator.js`, `sim/vectors/` |

`CONTRIBUTING.md` describes these projects and more, with files, checks and size. Questions and results are welcome as issues. **If the repository
is useful to you, please give it a star: it helps others to find it.**

## The paper behind it

Bit-accurate Python models, a reference RTL implementation, golden test vectors and figures for the estimator published in

> A. Khalili Sadaghiani, B. Forouzandeh, *High-performance power spectral/bispectral estimator for biomedical signal
> processing applications using novel memory-based FFT processor*, Integration, the VLSI Journal 99 (2024) 102241,
> [doi:10.1016/j.vlsi.2024.102241](https://doi.org/10.1016/j.vlsi.2024.102241).

The design computes a 1024-bin power spectrum from overlapping 512-sample chunks of EEG, EOG or EMG signals with one
memory-based radix-8 FFT, a 6-tap fractional-delay merge of the chunk spectra, a frequency-domain window and a
sum-of-odds squarer, and a direct bispectrum `B(f1, f2) = F(f1) F(f2) F*(f1 + f2)` from the same FFT core.

Author of this repository: Abdolvahab Khalili Sadaghiani ([ORCID 0000-0003-4870-2768](https://orcid.org/0000-0003-4870-2768)).

## Experiments on recorded signals

Eight questions to public recordings of the brain, the eyes, muscles and the heart, each answered twice: from the spectrum in double precision and
from the integers of the bit-accurate hardware model. `docs/RECORDINGS.md` describes the data, the methods and the limits; the data set of the
BCI Competition IV is set 001-2014 of the database that the paper names for its test signals.

<!-- rec-table: summary -->
| Experiment | Recordings | Double precision | 12-bit hardware model | 10-bit hardware model | Sheet |
|---|---|---:|---:|---:|---|
| Accuracy of the spectrum, 5 907 records | EEG, EOG, EMG, ECG, sleep | 19.2 to 22.5 dB (six-tap merge in double precision) | 18.1 to 22.0 dB | 7.8 to 18.6 dB | `fig55` |
| Eyes closed or open, from 4.1 s of alpha rhythm | biosignalsnotebooks | AUC 0.992 | AUC 0.993 | AUC 0.993 | `fig56` |
| Which of four movements a person imagines | BCI Competition IV 2a, nine people | 59.8 % (chance 25 %) | 58.4 % | 55.9 % | `fig57` |
| Mu rhythm locked to its double (squared bicoherence of the strongest electrode) | BCI Competition IV 2a, nine people | 0.016 to 0.513, chance below 0.01 | 0.016 to 0.514 |  | `fig58` |
| Slow waves and spindles through a night | CAP Sleep Database | reference | correlation 0.9990 and 0.9899 |  | `fig59` |
| Median frequency of a muscle that tires | biosignalsnotebooks | −8.9 Hz per minute | −9.3 Hz per minute | −10.5 Hz per minute, 7.5 Hz too high | `fig60` |
| Which of eleven gestures a hand makes | 3DC data set, 21 people | 92.5 % (chance 9 %) | 92.2 % | 90.0 % | `fig61` |
| Heart rate from the spectrum, error against the annotated beats | MIT-BIH Arrhythmia Database | 1.1 beats per minute | 1.0 beats per minute | fails in 50 of 79 records | `fig62` |
<!-- /rec-table -->

What the recordings show:

* **Twelve bits are enough, ten are not always.** With 12-bit words the hardware model is as accurate as its six-tap merge allows, on every kind of
  signal, and its spectra answer every question like those in double precision. With 10 bits the heart rate is lost.
* **The bispectrum finds what the spectrum cannot.** In all nine people the mu rhythm of the motor cortex near 11 Hz is locked in phase to its double
  near 22 Hz; of 200 surrogates per electrode, none reaches half of the value of the strongest one.
* **Real signals needed one change in the Verilog.** Their spectral words are small, and the 12-bit bispectrum engine rounded nearly all products to zero.
  The new parameter `GAIN` moves the words up before they are multiplied, at no cost in multipliers or cycles, and brings 4 to 34 dB. The default, 0, is the
  engine as it was.
* **The Verilog gives the model's words on recordings too**: 26 simulations of the two top levels, 26 624 output words, none differs.

<!-- rec-panels -->

<img src="docs/figures/panels/fig54_eeg3.png" width="822" alt="fig54 EEG-3 (BCI Competition IV, data set 2a, electrode C3): the record and its PSD, 12-bit hardware model against double precision">\
`fig54` EEG-3 (BCI Competition IV, data set 2a, electrode C3): the record and its PSD, 12-bit hardware model against double precision

<img src="docs/figures/panels/fig54_eog2.png" width="828" alt="fig54 EOG-2 (BCI Competition IV, data set 2a): eye movements and their PSD">\
`fig54` EOG-2 (BCI Competition IV, data set 2a): eye movements and their PSD

<img src="docs/figures/panels/fig54_emg1.png" width="830" alt="fig54 EMG-1 (biosignalsnotebooks): a contraction of the biceps and its PSD">\
`fig54` EMG-1 (biosignalsnotebooks): a contraction of the biceps and its PSD

<img src="docs/figures/panels/fig54_ecg1.png" width="826" alt="fig54 ECG-1 (MIT-BIH Arrhythmia Database, record 100): the first 14 heartbeats and their PSD">\
`fig54` ECG-1 (MIT-BIH Arrhythmia Database, record 100): the first 14 heartbeats and their PSD

<img src="docs/figures/panels/fig55_a_accuracy.png" width="754" alt="fig55 (a): SQNR of the power spectrum on 5907 recorded signals; coloured: 12-bit words, white: 10-bit words, hollow diamonds: the paper&#x27;s Table 8 (its own excerpts, WL = 10)">\
`fig55` (a): SQNR of the power spectrum on 5907 recorded signals; coloured: 12-bit words, white: 10-bit words, hollow diamonds: the paper's Table 8 (its own excerpts, WL = 10)

<img src="docs/figures/panels/fig56_a_spectrogram.png" width="854" alt="fig56 (a): four minutes of EEG as the 12-bit hardware sees them: the alpha rhythm near 11 Hz comes when the eyes close">\
`fig56` (a): four minutes of EEG as the 12-bit hardware sees them: the alpha rhythm near 11 Hz comes when the eyes close

<img src="docs/figures/panels/fig56_b_alpha.png" width="816" alt="fig56 (b): alpha power, record by record, 12-bit hardware model against double precision">\
`fig56` (b): alpha power, record by record, 12-bit hardware model against double precision

<img src="docs/figures/panels/fig57_a_maps.png" width="866" alt="fig57 (a): 8 to 12 Hz power while nine people imagine a movement, against the other three movements, 12-bit hardware model: the side opposite to the hand goes down">\
`fig57` (a): 8 to 12 Hz power while nine people imagine a movement, against the other three movements, 12-bit hardware model: the side opposite to the hand goes down

<img src="docs/figures/panels/fig57_b_people.png" width="694" alt="fig57 (b): imagined movements recognised, person by person (four classes, dashed: chance)">\
`fig57` (b): imagined movements recognised, person by person (four classes, dashed: chance)

<img src="docs/figures/panels/fig58_c_bicoherence.png" width="702" alt="fig58 (c): squared bicoherence of one session at electrode C3, 12-bit engine: the mu rhythm near 11.5 Hz is locked to its double and its triple">\
`fig58` (c): squared bicoherence of one session at electrode C3, 12-bit engine: the mu rhythm near 11.5 Hz is locked to its double and its triple

<img src="docs/figures/panels/fig58_e_heads.png" width="835" alt="fig58 (e): where the mu rhythm is locked to its double, all nine people; every map from 0 to its largest value">\
`fig58` (e): where the mu rhythm is locked to its double, all nine people; every map from 0 to its largest value

<img src="docs/figures/panels/fig59_a_night.png" width="860" alt="fig59 (a): one night of sleep, 8.5 hours, spectrogram from the integers of the 12-bit hardware model">\
`fig59` (a): one night of sleep, 8.5 hours, spectrogram from the integers of the 12-bit hardware model

<img src="docs/figures/panels/fig59_b_bands.png" width="803" alt="fig59 (b): slow waves (delta) and spindles (sigma) through the night, 12-bit hardware model against double precision">\
`fig59` (b): slow waves (delta) and spindles (sigma) through the night, 12-bit hardware model against double precision

<img src="docs/figures/panels/fig60_a_recording.png" width="836" alt="fig60 (a): EMG of a biceps over 30 contractions until it tires">\
`fig60` (a): EMG of a biceps over 30 contractions until it tires

<img src="docs/figures/panels/fig60_c_median.png" width="770" alt="fig60 (c): the median frequency of the EMG falls as the muscle tires">\
`fig60` (c): the median frequency of the EMG falls as the muscle tires

<img src="docs/figures/panels/fig61_b_confusion.png" width="767" alt="fig61 (b): eleven gestures of the hand recognised from the 12-bit spectra of ten EMG channels, 21 people, % of each row">\
`fig61` (b): eleven gestures of the hand recognised from the 12-bit spectra of ten EMG channels, 21 people, % of each row

<img src="docs/figures/panels/fig61_d_wordlength.png" width="749" alt="fig61 (d): gestures recognised against the word length">\
`fig61` (d): gestures recognised against the word length

<img src="docs/figures/panels/fig62_b_spectrum.png" width="828" alt="fig62 (b): 23 seconds of ECG: the heartbeat is a comb of lines; ticks on top: multiples of the heart rate">\
`fig62` (b): 23 seconds of ECG: the heartbeat is a comb of lines; ticks on top: multiples of the heart rate

<img src="docs/figures/panels/fig62_c_heart_rate.png" width="812" alt="fig62 (c): heart rate read from the 12-bit spectrum against the annotated heartbeats, 30 minutes">\
`fig62` (c): heart rate read from the 12-bit spectrum against the annotated heartbeats, 30 minutes

<img src="docs/figures/panels/fig62_d_bispectrum.png" width="708" alt="fig62 (d): bispectrum of 3.8 minutes of ECG, 12-bit engine: every pair of harmonics is locked">\
`fig62` (d): bispectrum of 3.8 minutes of ECG, 12-bit engine: every pair of harmonics is locked

<img src="docs/figures/panels/fig63_b_gain.png" width="873" alt="fig63 (b): the bispectrum of 78 s of EEG from the 12-bit Verilog, without and with the gain; the ring marks the coupling of the mu rhythm">\
`fig63` (b): the bispectrum of 78 s of EEG from the 12-bit Verilog, without and with the gain; the ring marks the coupling of the mu rhythm

<img src="docs/figures/panels/fig63_c_sqnr.png" width="804" alt="fig63 (c): SQNR of the bispectrum of the ten signals at 10, 12 and 16 bits; open: without the gain, filled: with it">\
`fig63` (c): SQNR of the bispectrum of the ten signals at 10, 12 and 16 bits; open: without the gain, filled: with it

<!-- /rec-panels -->

The ten sheets, with everything that belongs to these plots:

| Sheet | Content |
|---|---|
| [`fig54`](docs/figures/fig54_recordings.png) | ten recorded signals and their spectra |
| [`fig55`](docs/figures/fig55_accuracy.png) | accuracy on 5907 records: kinds of signals, word length, windows, input shift |
| [`fig56`](docs/figures/fig56_eyes.png) | eyes closed and open: spectrogram, alpha power, average spectra |
| [`fig57`](docs/figures/fig57_imagery.png) | imagined movements: maps in both arithmetics, recognition, word length, confusion matrix |
| [`fig58`](docs/figures/fig58_mu_coupling.png) | the mu rhythm and its double: the wave, bicoherence, engine against double precision, nine heads |
| [`fig59`](docs/figures/fig59_sleep.png) | a night of sleep: spectrogram, slow waves and spindles, what 12 bits change |
| [`fig60`](docs/figures/fig60_muscle_fatigue.png) | a muscle that tires: recording, spectra, median frequency |
| [`fig61`](docs/figures/fig61_gestures.png) | eleven gestures: muscles around the forearm, confusion matrix, people, word length |
| [`fig62`](docs/figures/fig62_heartbeat.png) | the heartbeat: ECG, comb of lines, heart rate, bispectrum |
| [`fig63`](docs/figures/fig63_rtl_recordings.png) | the Verilog on recordings: signal flow, the gain, accuracy, the clock that keeps up |

## The architecture explained: Figs. 3 and 17, Tables 1, 2 and 6

Five items of the paper describe its hardware: Fig. 3 the whole estimator, Tables 1 and 2 the order in which 128 registers
feed its butterfly, Fig. 17 the unit that multiplies with shifts and adders, and Table 6 the 128 rotations of this unit. The
eight sheets below redraw and explain them. `docs/ESTIMATOR_EXPLAINED.md` is the full guide, with a job for every block, one
word followed through the registers clock by clock, and one rotation worked out in numbers.

### Fig. 3: the whole estimator

One radix-8 butterfly computes the 512-point FFT. Eight memory banks give it eight words per clock and take eight back, and
every word makes this round three times, because 512 = 8 x 8 x 8. The last round goes to the memory `M_9`. There the spectra of two
neighbouring chunks meet and become one spectrum of 1024 bins, which then passes the filter chain at the bottom from right to left:
half-sample delay, window, square, sum. The three green blocks are one unit in hardware, the central rotational unit (CRU).

![Fig. 3 of the paper, block by block](docs/figures/fig46_estimator_explained.png)\
`fig46` Fig. 3 of the paper, block by block: the numbers in the drawing lead to the list at the bottom

![Fig. 3 at work](docs/figures/fig47_estimator_steps.png)\
`fig47` Fig. 3 at work: the blocks and paths that each of the six steps from samples to spectrum uses, and who uses the CRU

### Tables 1 and 2: two register sequences keep the butterfly busy

A bank gives one word per clock, but a butterfly needs eight at once, and here all eight come from the same bank. So each bank
first fills eight registers of its own (Table 1). After eight clocks, eight complete butterflies are waiting, and one of them is
computed in every clock. The second sequence (Table 2) takes the results back into bank order. Drawn as 8 x 8 arrays, the tables
are two transpositions: written by columns and read by rows, then the other way round.

![Tables 1 and 2 as register arrays](docs/figures/fig48_register_arrays.png)\
`fig48` Tables 1 and 2 as two 8 x 8 arrays: which clock fills which register, every clock of both tables, and the overlap of the groups

![Tables 1 and 2 as printed](docs/figures/fig49_register_timeline.png)\
`fig49` Tables 1 and 2 as printed: all 128 registers, the address each one holds and when; small signed numbers mark entries that leave the rule

### Fig. 17: multiplication with shifts and adders

`10 x` is `8 x + 2 x`, two shifted copies and one adder. Fig. 17 builds all its constants in this way and uses switches to share the adders
between them: 71 adders in 43 trees form 24 different multiples, 28 more adders join them to the real and imaginary parts, and there is
no multiplier. The sheet keeps every block and wire of the printed figure and writes at the end of each tree the multiple it forms.
Filled orange numbers are coefficients of Table 6. A dashed ring marks the 18 trees whose copies come through different switches; there
the number holds when all copies carry the same operand.

![Fig. 17 redrawn wire by wire](docs/figures/fig50_cru_network.png)\
`fig50` Fig. 17 of the paper, redrawn wire by wire, with the multiple that each shift-and-add tree forms

### Table 6: the 128 rotations

A rotation multiplies by a pair of small integers `a + jb` that points in the wanted direction, and then scales the length back.
For `45 pi/512` the pair is 25 + j7: three adders, three shifts, and an angle error of 0.003 rad.

![One rotation worked through](docs/figures/fig51_cru_rotation.png)\
`fig51` one row of Table 6 worked through: choosing the pair, the shift-and-add products in numbers, the geometry, the row as printed

The 128 pairs use only eleven values of `a`. Rotations with the same `a` need the same product `a x`, so they can share hardware.

![Table 6 as geometry](docs/figures/fig52_table6_pairs.png)\
`fig52` Table 6 as geometry: the 128 integer pairs in the plane, the small ones enlarged, and how the rows spread over the values of `a`

If every angle had hardware of its own, the 128 rotations would take 529 adders and 580 shifts. The shared network of Fig. 17 has
99 adders and 77 shifts.

![Table 6 as hardware](docs/figures/fig53_table6_cost.png)\
`fig53` Table 6 as hardware: adders and shifts of every rotation, mean cost by value of `a`, and 128 separate rotations against one network

## Higher-order spectra: the bispectrum and the trispectrum

The paper estimates the power spectrum and the bispectrum. The **trispectrum** T(f1, f2, f3) is the next order: the
Fourier transform of the fourth-order cumulant. From the FFT it averages X(f1) X(f2) X(f3) X\*(f1 + f2 + f3) over the
segments and takes off the three products of pairs that a Gaussian signal also produces. Like the bispectrum it is zero
for a Gaussian signal; unlike the bispectrum it is not zero for a symmetric non-Gaussian signal (surface EMG is the usual
example), and it sees **cubic phase coupling**: four components with f1 + f2 + f3 = f4 and locked phases, such as the third
harmonic of a non-sinusoidal rhythm. `docs/TRISPECTRUM.md` explains the concept, the estimator, the symmetry and the
principal domain, the word length and a hardware engine; `python/btpsd/trispectrum.py` implements it in the repository's
arithmetic, with a bit-accurate version on the memory-based FFT; `data/synthetic` holds the test records with their
known answers, reference values and golden outputs; `make smoke` checks both orders against the theory.

What the model shows (synthetic signals; `results/hos_*.csv`):

1. **A coupling only the trispectrum sees.** Four lines, the fourth phase locked to the sum of the other three: tricoherence
   0.9997 at the coupled point over 128 segments, 0.0089 with independent phases. The locked and the unlocked record have
   the same power spectrum, and the bicoherence of neither has a peak: its largest value over the plane is 0.25 in both
   (32 segments of `data/synthetic`).
2. **Non-Gaussianity the bispectrum misses.** I.i.d. Laplacian and uniform noise have a bispectrum of zero (levels -0.04 and
   -0.00 of sigma^3) and trispectrum levels of 3.08 and -1.20 of sigma^4, their excess kurtosis 3 and -1.2.
3. **48 symmetries, one tetrahedron.** A cubic coupling estimated on the whole 64^3 cube appears at exactly its 48
   images. The inner principal domain f1 >= f2 >= |f3|, f1 + f2 + f3 <= 1/2 holds 1 908 168 of the 2 845 697
   independent points at N = 512 (the bispectrum has 22 102).
4. **One more rounding breaks the fixed point.** Rounding each partial product back to WL bits, as the bispectrum engine
   does, leaves -4.7 to 2.8 dB at WL = 12 on the coupled and EEG-like records; keeping the partial products at 2 WL bits
   gives 40.4 to 51.3 dB.
5. **A trispectrum engine is bound by its memory (projected).** Scaled from the measured bispectrum engine: a band of 32
   bins (16 Hz at 256 Hz) needs 11 440 points and 0.96 Mbit of accumulators and serves 742 EEG channels at 52.05 MHz;
   64 bins need 7.51 Mbit, about twice the block RAM of the LFE5U-85F.
6. **Resolution costs variance.** From the same 40 960 samples, the trispectrum of the EOG-like linear process is within
   0.16 (NMSE) of its closed form at 64-point segments; at 512-point segments the error is eighteen times the signal.

<!-- hos-panels -->

<img src="docs/figures/panels/fig38_d_iid_levels.png" width="662" alt="fig38 (d): flat levels of i.i.d. noise: the bispectrum sees only the skewed exponential law, the trispectrum every non-Gaussian one (bars: measured, black ticks: skewness and excess kurtosis)">\
`fig38` (d): flat levels of i.i.d. noise: the bispectrum sees only the skewed exponential law, the trispectrum every non-Gaussian one (bars: measured, black ticks: skewness and excess kurtosis)

<img src="docs/figures/panels/fig39_a_bispectrum_sectors.png" width="684" alt="fig39 (a): bicoherence of qpc_coupled over the whole (f1, f2) plane: one coupling, twelve images, one in each sector; blue: the inner and outer triangles">\
`fig39` (a): bicoherence of qpc_coupled over the whole (f1, f2) plane: one coupling, twelve images, one in each sector; blue: the inner and outer triangles

<img src="docs/figures/panels/fig39_b_trispectrum_images.png" width="573" alt="fig39 (b): tricoherence above 0.5 on the whole 64³ grid: exactly the 48 images of one cubic coupling; the ring marks the one inside the inner domain">\
`fig39` (b): tricoherence above 0.5 on the whole 64³ grid: exactly the 48 images of one cubic coupling; the ring marks the one inside the inner domain

<img src="docs/figures/panels/fig39_c_inner_domain.png" width="566" alt="fig39 (c): the inner principal domain of the trispectrum, a tetrahedron of volume 1/72; grey: the Gaussian face f3 = -f2">\
`fig39` (c): the inner principal domain of the trispectrum, a tetrahedron of volume 1/72; grey: the Gaussian face f3 = -f2

<img src="docs/figures/panels/fig39_d_points_vs_n.png" width="726" alt="fig39 (d): independent points per segment against the FFT size: N/2 + 1, about N²/12 and about N³/48">\
`fig39` (d): independent points per segment against the FFT size: N/2 + 1, about N²/12 and about N³/48

<img src="docs/figures/panels/fig40_b_bicoherence_qpc.png" width="667" alt="fig40 (b1): bicoherence of qpc_coupled: the quadratic coupling at (104, 32) and its mirror">\
`fig40` (b1): bicoherence of qpc_coupled: the quadratic coupling at (104, 32) and its mirror

<img src="docs/figures/panels/fig40_c_tricoherence_cpc.png" width="662" alt="fig40 (c1): tricoherence of cpc_coupled on the slice k3 = 20: the cubic coupling at (56, 40) and its mirror; the bispectrum of the same record shows nothing">\
`fig40` (c1): tricoherence of cpc_coupled on the slice k3 = 20: the cubic coupling at (56, 40) and its mirror; the bispectrum of the same record shows nothing

<img src="docs/figures/panels/fig40_d_slices.png" width="581" alt="fig40 (d): four slices of the tricoherence cube of cpc_coupled; only the slice k3 = 20 lights up">\
`fig40` (d): four slices of the tricoherence cube of cpc_coupled; only the slice k3 = 20 lights up

<img src="docs/figures/panels/fig40_e_detection.png" width="774" alt="fig40 (e): coherence at the coupling point against the number of segments: coupled stays at 1, uncoupled falls as 1/K">\
`fig40` (e): coherence at the coupling point against the number of segments: coupled stays at 1, uncoupled falls as 1/K

<img src="docs/figures/panels/fig41_c_resolution.png" width="733" alt="fig41 (c): error against the closed form for the same 40 960 samples: finer frequency resolution costs the trispectrum far more than the bispectrum">\
`fig41` (c): error against the closed form for the same 40 960 samples: finer frequency resolution costs the trispectrum far more than the bispectrum

<img src="docs/figures/panels/fig42_eeg_cubic_overview.png" width="668" alt="fig42: |T| of eeg_cubic on the slice k3 = 20, fixed-point model at WL = 14 (Hann window): the third harmonic&#x27;s lock at (20, 20)">\
`fig42`: |T| of eeg_cubic on the slice k3 = 20, fixed-point model at WL = 14 (Hann window): the third harmonic's lock at (20, 20)

<img src="docs/figures/panels/fig43_c_trispectrum_wl.png" width="709" alt="fig43 (c): bit-accurate trispectrum against floating point: narrow partial products (dotted, the bispectrum engine&#x27;s rounding) against wide ones">\
`fig43` (c): bit-accurate trispectrum against floating point: narrow partial products (dotted, the bispectrum engine's rounding) against wide ones

<img src="docs/figures/panels/fig44_d_channels.png" width="710" alt="fig44 (d): EEG channels at 256 Hz that one engine serves, against the band (trispectrum engine: projected)">\
`fig44` (d): EEG channels at 256 Hz that one engine serves, against the band (trispectrum engine: projected)

<img src="docs/figures/panels/fig45_b_reference_vs_theory.png" width="687" alt="fig45 (b): reference values of data/synthetic against the closed forms: 64-point segments settle on the diagonal, 512-point ones scatter">\
`fig45` (b): reference values of data/synthetic against the closed forms: 64-point segments settle on the diagonal, 512-point ones scatter


<!-- /hos-panels -->

## Hardware analysis

The reference RTL was put through open-source hardware flows (`docs/HARDWARE.md` explains every run; results, reports
and logs are in `results/hw_*` and `results/hw/`, with tools, versions, commands and hashes in
`results/hw_provenance.json`):

* **synthesis** for Xilinx 7-series cells with Yosys 0.33, hierarchy kept so that every cell is charged to its block:
  both top levels at WL = 10 to 16, both again with the multipliers in LUTs, and the FFT core alone at WL = 8 to 16
  (23 configurations, `make hw-synth`);
* **place and route** on a Lattice ECP5 (LFE5U-85F) with nextpnr-ecp5 0.6, block by block (12 runs, `make hw-pnr`);
* **gate-level simulation** of the synthesised FFT core (8 762 Xilinx cells) on its RTL testbench: bit-exact to the
  golden vectors, 207 clock cycles per transform, as the RTL (`make hw-gatesim`, and CI job `hw-synth` on every push);
* **clock cycles** of ten configurations, the **state timeline** and the **bit toggles of every net** of the PSD,
  bispectrum and FFT testbench runs, measured with Icarus Verilog 12.0 (`make hw-cycles hw-activity`);
* an **experiment**: the FFT core's bank crossbar written as multiplexers, simulated, synthesised and routed like the
  reference (`make hw-xbar`; the RTL in `rtl/` is not changed).

The paper's own figures come from its Vivado implementation on an Artix-7 (Table 9, drawn in `fig37`, power included)
and stay apart from these runs, which estimate no power.

<!-- hw-table: summary -->
| WL = 12 | PSD top level | bispectrum top level |
|---|---:|---:|
| LUTs / flip-flops / DSP48E1 / BRAM36 (Yosys `synth_xilinx`, 7-series cells) | 16 400 / 3 134 / 128 / 2 | 8 575 / 1 698 / 72 / 3.5 |
| the same with the multipliers in LUTs (`-nodsp`): LUTs / MUXF7, MUXF8 | 68 544 / 18 527 | 38 716 / 10 422 |
| routed Fmax on an ECP5 (LFE5U-85F, speed 6): FFT core / engine | 40.9 / 51.7 MHz (serial squarer), 52.4 MHz (multiplier) | 40.9 / 52.0 MHz |
| clock cycles per input sample, pipeline full (simulation) | 76.6 (serial squarer), 60.4 (multiplier) | 23.2 |
| input samples per second at the slower block's Fmax (derived, upper bound) | 534 k (serial), 677 k (multiplier) | 1 763 k |
| bit toggles per clock cycle over the testbench run (simulation; clock not counted) | 619 | 310 |
<!-- /hw-table -->

What the runs show:

1. **The rotators hold the multipliers**: 120 of the 128 DSP48E1 of the PSD top level. With the multipliers mapped to
   LUTs, the rotators take 53 500 LUTs instead of 3 180: the reference RTL multiplies by ROM coefficients, where the
   paper's rotators shift and add (DSP 0 in Table 9).
2. **The FFT core's bank crossbar costs what its word width says.** Its indexed part-selects (`x[k·W +: W]`) become
   shifters whose size swings from 1 080 LUTs at WL = 8 to 7 462 at WL = 14 and back to 1 928 at WL = 16, and on the
   ECP5 one of their index products, mapped to an 18 × 18 multiplier, lies on the core's critical path (24.4 ns at
   WL = 12, 72 % of it routing). Written as plain multiplexers (an experiment: same results and clock cycles in all three
   testbenches), the crossbar grows steadily with the word length, the core at WL = 12 needs 5 084 LUTs instead of 7 879,
   and its routed Fmax rises from 40.9 to 54.6 MHz (at WL = 16, where the original selects are plain shifts, the
   variant is the slower one).
3. **The engines take the clock cycles, not the FFT**: 209 cycles per 512-point transform against 38 487 per segment
   of the PSD engine (97 % of a run), which works one filter tap per three cycles; the serial squarer adds 10 cycles per
   bin at WL = 12 and 116 at WL = 16. With the pipeline full that is 76.6 clock cycles per input sample (serial
   squarer), 60.4 (multiplier squarer) and 23.2 for the bispectrum, where the paper's overlapped design reports 0.88
   samples per cycle.
4. **The FFT datapath switches while its outputs are not used**: 96 % of the rotators' bit toggles in a PSD run fall
   while the engine reads the spectra out of the FFT memory, at two thirds to three quarters of their rate during the
   transforms; nothing holds the butterfly's inputs still when the core is idle.
5. **The PSD top level does not fit the largest ECP5** as written: its two FFT cores alone need 202 of the 156
   18 × 18 multipliers of the LFE5U-85F.

The plots below are drawn large from the hardware sheets (all six sheets are in [Figures](#hardware-analysis-1)).

<!-- hw-panels -->

<img src="docs/figures/panels/fig32_a_psd_logic_map.png" width="750" alt="fig32 (a): where the LUTs of the PSD top level go, block by block (Yosys, 7-series cells, WL = 12; tile area = LUTs, hatched: LUT-RAM and shift registers)">\
`fig32` (a): where the LUTs of the PSD top level go, block by block (Yosys, 7-series cells, WL = 12; tile area = LUTs, hatched: LUT-RAM and shift registers)

<img src="docs/figures/panels/fig32_d_dsp_or_luts.png" width="752" alt="fig32 (d): LUTs per block with the multipliers on DSP48E1 slices and with -nodsp">\
`fig32` (d): LUTs per block with the multipliers on DSP48E1 slices and with -nodsp

<img src="docs/figures/panels/fig33_a_psd_luts_wl.png" width="690" alt="fig33 (a): LUTs of the PSD top level against word length, by block (×: multiplier squarer)">\
`fig33` (a): LUTs of the PSD top level against word length, by block (×: multiplier squarer)

<img src="docs/figures/panels/fig33_d_fft_crossbar.png" width="817" alt="fig33 (d): the FFT core alone at WL = 8 to 16; the crossbar block is a sawtooth, the same crossbar written as multiplexers (triangles) is not">\
`fig33` (d): the FFT core alone at WL = 8 to 16; the crossbar block is a sawtooth, the same crossbar written as multiplexers (triangles) is not

<img src="docs/figures/panels/fig34_a_fmax.png" width="714" alt="fig34 (a): maximum clock frequency of each routed block on an ECP5 (nextpnr; triangles: the multiplexer crossbar)">\
`fig34` (a): maximum clock frequency of each routed block on an ECP5 (nextpnr; triangles: the multiplexer crossbar)

<img src="docs/figures/panels/fig34_b_critical_path.png" width="754" alt="fig34 (b): the critical path of the FFT core at WL = 12, step by step">\
`fig34` (b): the critical path of the FFT core at WL = 12, step by step

<img src="docs/figures/panels/fig34_d_ecp5_share.png" width="657" alt="fig34 (d): share of the LFE5U-85F that the blocks use; the PSD top level needs 130 % of the 18 × 18 multipliers">\
`fig34` (d): share of the LFE5U-85F that the blocks use; the PSD top level needs 130 % of the 18 × 18 multipliers

<img src="docs/figures/panels/fig34_e_throughput.png" width="705" alt="fig34 (e): input samples per second at the routed clock (derived: measured cycles × routed Fmax)">\
`fig34` (e): input samples per second at the routed clock (derived: measured cycles × routed Fmax)

<img src="docs/figures/panels/fig35_a_psd_timeline.png" width="824" alt="fig35 (a): the states of one PSD run (WL = 12): the engine takes 97 % of the clock cycles">\
`fig35` (a): the states of one PSD run (WL = 12): the engine takes 97 % of the clock cycles

<img src="docs/figures/panels/fig35_e_engine_schedule.png" width="682" alt="fig35 (e): clock cycles per bin and segment of the PSD engine, by stage">\
`fig35` (e): clock cycles per bin and segment of the PSD engine, by stage

<img src="docs/figures/panels/fig35_f_cycles_per_sample.png" width="708" alt="fig35 (f): clock cycles per input sample with the pipeline full (derived from the measured states)">\
`fig35` (f): clock cycles per input sample with the pipeline full (derived from the measured states)

<img src="docs/figures/panels/fig36_a_psd_activity.png" width="854" alt="fig36 (a): toggles per clock cycle of each block over one PSD run, under its state lanes">\
`fig36` (a): toggles per clock cycle of each block over one PSD run, under its state lanes

<img src="docs/figures/panels/fig36_c_activity_by_state.png" width="788" alt="fig36 (c): toggles per clock cycle of each block in each state of the PSD run">\
`fig36` (c): toggles per clock cycle of each block in each state of the PSD run

<img src="docs/figures/panels/fig37_b_paper_power.png" width="672" alt="fig37 (b): power against throughput as printed in Table 9 of the paper (paper-reported, hollow marks)">\
`fig37` (b): power against throughput as printed in Table 9 of the paper (paper-reported, hollow marks)


<!-- /hw-panels -->

## Results

The two blocks below are never compared digit by digit: the paper's records are not available here, and its SQNR
formula and test signals are not fully specified (`docs/PAPER_NOTES.md`, section 2.3).

**Paper-reported** (Table 9, Artix-7, WL = 10; reproduced here as `data/paper_table9_fpga_comparison.csv`)

| Design | DSP | LUT | FF | Throughput | Frequency | Power | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| Proposed estimator | 0 | 4834 | 4420 | 205 Msps (R = 0.88) | 232 MHz | 191 mW | 1252 cycles |

**Measured in this repository** (model on synthetic signals, 5 seeds, `results/`; the RTL rows are cycle counts and pass/fail results from the Icarus Verilog testbenches)

| Quantity | Value |
|---|---|
| 512-point FFT, RTL pipeline (rotator 4, butterfly 10, loop latency 12) | 196 issue cycles + 11 = 207 cycles, 4 stall cycles (schedule model); the testbench measures 207 cycles from the start edge to `done`, 209 per chunk in the FFT phase of the PSD and bispectrum top levels |
| Bispectrum engine, 32 x 32 bins (RTL simulation) | 5219 cycles per frame (FSM count 5216), plus 209 for the FFT |
| PSD segment engine (RTL simulation, serial squarer, vectors with a full-scale tail) | 115 462 cycles for 3 segments, 38.5 k per segment, of which 7.3 k are squarer cycles on average; a sequential reference engine, not comparable to the overlapped design of the paper |
| Constant-rotator ROM, tolerance 0.01 rad | 129 entries, maximum angle error 0.0097 rad, 7.6 adders per rotation on average, 512-point FFT SNR 46.6 dB at WL = 16 |
| Odd-bin accuracy of the 6-tap merge | 11.7 dB (analytic bound 11.74 dB); Table 3 of the paper reports 50.08 dB |
| PSD SQNR against the exact Welch average, WL = 10 / 12 / 16 | white 15.4 / 23.9 / 23.5 dB; pink 28.4 / 31.9 / 29.0 dB; EEG-like 28.7 / 40.0 / 44.2 dB |
| Bispectrum magnitude SQNR (coupled signal), WL = 10 / 12 / 14 / 16 / 18 | 22.7 / 34.6 / 43.1 / 52.2 / 59.6 dB |
| Serial sum-of-odds squarer, squarer pairs needed for R = 0.88 | 1.0 to 1.6 at WL = 10, 44 to 96 at WL = 16 |
| RTL against the model, 25 configurations (RTL simulation, `fig23`) | all bit-exact: PSD (16) and bispectrum (9) top levels at WL = 10 to 16, four windows, ROUND = 1 and 0, serial and multiplier squarer; with rounding the vectors reach the butterfly clamp 4 (PSD) and 13 (bispectrum) times |
| Periodic windows, equivalent noise bandwidth (bins) and peak sidelobe, rectangular / Hann / Hamming / Blackman (`fig21`) | 1.000 / 1.500 / 1.363 / 1.727 and -13.3 / -31.5 / -42.7 / -58.1 dB; the frequency-domain kernels of 1 / 3 / 3 / 5 bins are exact |
| PSD at WL = 10 on the 5120-sample records of `fig22`: SQNR against the float Welch average, EEG-like / AR(2) narrow-band / white | 27.8 / 18.1 / 12.9 dB; one LSB of the PSD word is -21.6 dB, so low-power bins quantise to zero (119 and 200 of 513 bins for the first two signals) |
| Model Composer wrapper, clock cycles to `done`: RTL simulation / model prediction (`results/rtl_mc_cycles.csv`) | PSD record, 4 chunks: 120 396 / 120 396; the same with a sample every third cycle: 124 492 / 124 492; self-test record, from reset: 109 545 / 109 545 |

Reading the table: from WL = 14 the PSD SQNR is set by the merge, not by the word length, because six taps keep
about 93 % of the interpolation kernel energy. `docs/PAPER_NOTES.md` explains this, lists what the paper leaves open,
and lists nineteen candidate errata with the printed and the expected form (one of them: the window panels of the paper's
Figs. 13-15 are drawn with symmetric windows, whose frequency-domain kernel is not the exact 3- or 5-bin kernel of Eq. 13).

## Signal generators and Vitis Model Composer

`modelcomposer/` wraps the estimator as a Black Box for AMD Vitis Model Composer (formerly System Generator for DSP) and
feeds it from Simulink signal sources (Signal Generator, Sine Wave with Random Number, Chirp Signal, From Workspace) through
Gateway In blocks. Because a Black Box has no back-pressure, `bt_psd_mc` records the samples and replays them into
`bt_psd_top`. A small generator written in Verilog (`sig_gen.v`: phase accumulator, sine table, LFSR noise) does the same
job inside the fabric, so the estimator can be exercised in the Vivado simulator or on a board without MATLAB. The guide
`docs/MODEL_COMPOSER.md` has the block-by-block bench, the Black Box interface, the AMD DDS Compiler recipe, the expected
spectrum and the clock cycles to `done` (predicted by the model and equal to what the simulation prints).

```bash
python3 python/scripts/export_mc_stimulus.py --source tone   # a stimulus file and the expected spectrum words
make -C sim sg st mc mcb                                     # generator, self-test and wrapper testbenches (Icarus Verilog)
bash sim/xsim_smoke.sh sg st mc mcb                          # the same in the Vivado simulator (not executed here)
```

```matlab
>> addpath('modelcomposer/matlab'); mdl = bt_mc_build('sine'); res = bt_mc_run(mdl);   % in MATLAB started through Model Composer
```

What was run: the Verilog (Icarus Verilog, in CI) and the Python tools. What was not: the MATLAB scripts, Simulink, Model
Composer and the Vivado simulator, because none of them is available where this repository was written; the guide lists
what is established and what is not.

## Figures

The 63 sheets in `docs/figures/` (PNG for reading, SVG for editing) are drawn by `python/scripts/make_*.py`; each one is
based on the model, on the Verilog sources, on the simulation traces, on the hardware runs or on the printed tables and diagrams
of the paper, never on a mixture on one number
(`docs/figures/README.md` lists script and basis of every sheet). The paper's own figures are in `docs/paper_figures/`
(manifest and rights note in that folder's `README.md`).

The plots of signals, spectra and bispectra are shown a second time below their sheets, one plot per row and drawn
large with readable labels by `python/scripts/make_readme_panels.py` (`docs/figures/panels/`, same data and curves as the
sheet); the paper's figures of the recorded signals are shown the same way at the end. Click a figure to open it at full
resolution.

### Architecture and datapath

The architecture as the paper draws it, `fig46` to `fig53`, is shown in the section
[The architecture explained](#the-architecture-explained-figs-3-and-17-tables-1-2-and-6). The sheets here show the datapath of the model.

![System overview](docs/figures/fig01_system_overview.png)\
`fig01` system overview

Plots (b) and (c) of `fig01`, drawn large:

<img src="docs/figures/panels/fig01_b_psd.png" width="772" alt="fig01 (b): PSD of a synthetic record, the floating-point Welch average and the model at WL = 12">\
`fig01` (b): PSD of a synthetic record, the floating-point Welch average and the model at WL = 12

<img src="docs/figures/panels/fig01_c_bispectrum.png" width="569" alt="fig01 (c): |B(f1, f2)| in dB of the same kind of record, model at WL = 14">\
`fig01` (c): |B(f1, f2)| in dB of the same kind of record, model at WL = 14

![Memory FFT architecture](docs/figures/fig02_memory_fft_architecture.png)\
`fig02` memory-based FFT architecture

![Bank address map](docs/figures/fig09_bank_address_map.png)\
`fig09` conflict-free bank and row map

![FFT schedule](docs/figures/fig10_fft_schedule.png)\
`fig10` schedule, latency and the pass 0 to 1 stall

### Reference RTL

Structure read from the Verilog; timing and cycle counts from the Icarus Verilog simulation.

![RTL hierarchy](docs/figures/fig15_rtl_hierarchy.png)\
`fig15` module hierarchy and interfaces

![Top-level state machines](docs/figures/fig16_fsm_top_levels.png)\
`fig16` state machines of the top levels and the FFT core

![Engine state machines](docs/figures/fig17_fsm_engines.png)\
`fig17` state machines of the PSD and bispectrum engines

![Pipeline timing](docs/figures/fig18_pipeline_timing.png)\
`fig18` rotator and butterfly pipelines, write-back hazard and slack

![Interface timing](docs/figures/fig19_interface_timing.png)\
`fig19` simulated waveforms of the FFT core and the squarer

![Cycle budget](docs/figures/fig20_cycle_budget.png)\
`fig20` simulated cycles per state and per phase

![RTL configuration matrix](docs/figures/fig23_rtl_config_matrix.png)\
`fig23` the 25 simulated configurations of the two top levels, each bit-exact to the model

### Model results

Computed by the Python model on synthetic signals.

![Word-length study](docs/figures/fig12_wordlength_study.png)\
`fig12` word-length and error budget

![Bispectrum atlas](docs/figures/fig13_bispectrum_atlas.png)\
`fig13` 2-D bispectrum atlas, three windows

The twelve maps of `fig13`, drawn large (colour: |B(f1, f2)| in dB relative to the peak of the floating-point estimator with the same window; rings: the coupled bin pairs of the signal; SQNR: model against the floating-point estimator):

<img src="docs/figures/panels/fig13_eeg_overview.png" width="672" alt="fig13 EEG-like with a phase-locked harmonic: overview, Hann window">\
`fig13` EEG-like with a phase-locked harmonic: overview, Hann window

<img src="docs/figures/panels/fig13_eeg_rect.png" width="650" alt="fig13 EEG-like with a phase-locked harmonic: zoom, rectangular window">\
`fig13` EEG-like with a phase-locked harmonic: zoom, rectangular window

<img src="docs/figures/panels/fig13_eeg_hann.png" width="650" alt="fig13 EEG-like with a phase-locked harmonic: zoom, Hann window">\
`fig13` EEG-like with a phase-locked harmonic: zoom, Hann window

<img src="docs/figures/panels/fig13_eeg_hamming.png" width="650" alt="fig13 EEG-like with a phase-locked harmonic: zoom, Hamming window">\
`fig13` EEG-like with a phase-locked harmonic: zoom, Hamming window

<img src="docs/figures/panels/fig13_qpc_overview.png" width="672" alt="fig13 quadratic phase coupling: overview, Hann window">\
`fig13` quadratic phase coupling: overview, Hann window

<img src="docs/figures/panels/fig13_qpc_rect.png" width="656" alt="fig13 quadratic phase coupling: zoom, rectangular window">\
`fig13` quadratic phase coupling: zoom, rectangular window

<img src="docs/figures/panels/fig13_qpc_hann.png" width="656" alt="fig13 quadratic phase coupling: zoom, Hann window">\
`fig13` quadratic phase coupling: zoom, Hann window

<img src="docs/figures/panels/fig13_qpc_hamming.png" width="656" alt="fig13 quadratic phase coupling: zoom, Hamming window">\
`fig13` quadratic phase coupling: zoom, Hamming window

<img src="docs/figures/panels/fig13_pink_overview.png" width="672" alt="fig13 pink noise, no coupling: overview, Hann window">\
`fig13` pink noise, no coupling: overview, Hann window

<img src="docs/figures/panels/fig13_pink_rect.png" width="646" alt="fig13 pink noise, no coupling: zoom, rectangular window">\
`fig13` pink noise, no coupling: zoom, rectangular window

<img src="docs/figures/panels/fig13_pink_hann.png" width="646" alt="fig13 pink noise, no coupling: zoom, Hann window">\
`fig13` pink noise, no coupling: zoom, Hann window

<img src="docs/figures/panels/fig13_pink_hamming.png" width="646" alt="fig13 pink noise, no coupling: zoom, Hamming window">\
`fig13` pink noise, no coupling: zoom, Hamming window

![Window responses](docs/figures/fig21_window_responses.png)\
`fig21` the four windows: kernels, responses, figures of merit

![PSD examples](docs/figures/fig22_psd_examples.png)\
`fig22` records and WL = 10 PSD against the float Welch average

The records and PSDs of `fig22`, drawn large:

<img src="docs/figures/panels/fig22_a_record.png" width="803" alt="fig22 (a) EEG-like: the record">\
`fig22` (a) EEG-like: the record

<img src="docs/figures/panels/fig22_a_psd.png" width="815" alt="fig22 (a) EEG-like: PSD of the model at WL = 10 against the floating-point Welch average">\
`fig22` (a) EEG-like: PSD of the model at WL = 10 against the floating-point Welch average

<img src="docs/figures/panels/fig22_b_record.png" width="803" alt="fig22 (b) AR(2) narrow-band: the record">\
`fig22` (b) AR(2) narrow-band: the record

<img src="docs/figures/panels/fig22_b_psd.png" width="816" alt="fig22 (b) AR(2) narrow-band: PSD">\
`fig22` (b) AR(2) narrow-band: PSD

<img src="docs/figures/panels/fig22_c_record.png" width="803" alt="fig22 (c) white noise: the record">\
`fig22` (c) white noise: the record

<img src="docs/figures/panels/fig22_c_psd.png" width="815" alt="fig22 (c) white noise: PSD">\
`fig22` (c) white noise: PSD

### The FFT

Explained step by step in [`docs/FFT.md`](docs/FFT.md).

![FFT index space](docs/figures/fig24_fft_index_space.png)\
`fig24` index cubes, address digits, bank map, factorisation

![FFT pass snapshots](docs/figures/fig25_fft_pass_snapshots.png)\
`fig25` memory contents after the load and after each pass

![FFT core block diagram](docs/figures/fig26_fft_core_blocks.png)\
`fig26` block diagram of the FFT core at signal level, butterfly pipeline

![Twiddle atlas](docs/figures/fig27_twiddle_atlas.png)\
`fig27` twiddle factors of each pass, rotation counts, ROM error

![FFT accuracy](docs/figures/fig28_fft_accuracy.png)\
`fig28` fixed-point accuracy against word length, rounding and per-pass error

![Spectral study](docs/figures/fig29_spectral_study.png)\
`fig29` tone between bins, leakage, two-tone resolution, the hardware model against the exact Welch average

The plots of `fig29`, drawn large (the numbers in the cards of the sheet are not repeated here):

<img src="docs/figures/panels/fig29_a_tone_zoom.png" width="841" alt="fig29 (a) a tone between two bins: bins 276 to 326">\
`fig29` (a) a tone between two bins: bins 276 to 326

<img src="docs/figures/panels/fig29_a_tone_band.png" width="860" alt="fig29 (a) a tone between two bins: the whole one-sided band">\
`fig29` (a) a tone between two bins: the whole one-sided band

<img src="docs/figures/panels/fig29_b_leakage.png" width="792" alt="fig29 (b) leakage floor against tone position (solid: hardware, dashed: exact)">\
`fig29` (b) leakage floor against tone position (solid: hardware, dashed: exact)

<img src="docs/figures/panels/fig29_c_equal.png" width="714" alt="fig29 (c) resolving two tones of equal amplitude: valley depth between the peaks">\
`fig29` (c) resolving two tones of equal amplitude: valley depth between the peaks

<img src="docs/figures/panels/fig29_c_20db.png" width="718" alt="fig29 (c) resolving two tones, the second 20 dB lower: valley depth between the peaks">\
`fig29` (c) resolving two tones, the second 20 dB lower: valley depth between the peaks

<img src="docs/figures/panels/fig29_d_averaging.png" width="770" alt="fig29 (d) averaging: spread of the PSD estimate of white noise, Hann window">\
`fig29` (d) averaging: spread of the PSD estimate of white noise, Hann window

### Model Composer

Explained in [`docs/MODEL_COMPOSER.md`](docs/MODEL_COMPOSER.md).

![Model Composer bench](docs/figures/fig30_mc_test_bench.png)\
`fig30` the Simulink bench, how a run is checked, the Black Box interface

![Wrapper and generator](docs/figures/fig31_mc_wrapper_generator.png)\
`fig31` record-and-replay wrapper, predicted cycle timeline, in-fabric generator and its spectrum

Plots (d) and (e) of `fig31`, drawn large:

<img src="docs/figures/panels/fig31_d_record.png" width="850" alt="fig31 (d) the self-test record of the in-fabric generator (first 160 samples)">\
`fig31` (d) the self-test record of the in-fabric generator (first 160 samples)

<img src="docs/figures/panels/fig31_e_spectrum.png" width="836" alt="fig31 (e) its spectrum: exact Welch average, floating-point six-tap merge and the model&#x27;s words">\
`fig31` (e) its spectrum: exact Welch average, floating-point six-tap merge and the model's words

Also in `docs/figures/`: `fig03` radix-8 butterfly network, `fig04` segment merge, `fig05` six-tap filter, `fig06`
rotator, `fig07` window, squarer and accumulator, `fig08` bispectrum datapath, `fig11` fractional-delay kernels,
`fig14` bispectrum views.

### Hardware analysis

Drawn from the hardware runs (`docs/HARDWARE.md`); their plots are shown large in [Hardware analysis](#hardware-analysis).

![Resources per block](docs/figures/fig32_hw_floorplan.png)\
`fig32` where the logic goes: the LUTs of both top levels by block, each resource shared out, DSP slices or LUTs

![Resources against word length](docs/figures/fig33_hw_wordlength.png)\
`fig33` LUTs, flip-flops and DSP slices against word length, the FFT core's crossbar and the multiplexer experiment

![Routed timing](docs/figures/fig34_hw_timing.png)\
`fig34` routed Fmax on an ECP5, the critical path step by step, logic and routing, share of the device, throughput

![Clock cycles](docs/figures/fig35_hw_cycles.png)\
`fig35` state timelines, the PSD engine's cycles per bin, cycles per input sample

![Switching activity](docs/figures/fig36_hw_activity.png)\
`fig36` toggles per cycle of each block over the runs and per state, when the FFT blocks switch, RAM write ports

![Table 9 of the paper](docs/figures/fig37_paper_table9.png)\
`fig37` Table 9 of the paper, drawn (paper-reported values only)

### Higher-order spectra

Drawn from the model on the records of `data/synthetic` and from `results/hos_*.csv` (`docs/TRISPECTRUM.md`); their plots
are shown large in [Higher-order spectra](#higher-order-spectra-the-bispectrum-and-the-trispectrum).

![The family of spectra](docs/figures/fig38_hos_family.png)\
`fig38` moment, cumulant and spectrum of order 2, 3 and 4 side by side; the interacting frequencies; four i.i.d. laws and
their flat levels

![Symmetry and principal domains](docs/figures/fig39_hos_domains.png)\
`fig39` the 12 sectors of the bispectrum and the 48 images of a trispectral coupling, the inner tetrahedron, points per
segment against N, the Gaussian face

![Phase coupling](docs/figures/fig40_hos_coupling.png)\
`fig40` quadratic coupling in the bispectrum, cubic coupling in the trispectrum, slices of the cube, detection against the
number of segments, the EEG-like harmonics

![Closed forms](docs/figures/fig41_hos_closed_forms.png)\
`fig41` linear processes against their closed-form bispectrum and trispectrum, and the error against the frequency
resolution

![Trispectrum atlas](docs/figures/fig42_trispectrum_atlas.png)\
`fig42` trispectrum atlas of the fixed-point model: four records, three windows (the counterpart of `fig13`)

![Word length](docs/figures/fig43_hos_wordlength.png)\
`fig43` the paper's Table 10, the model's bispectrum and trispectrum against word length, register widths, where the narrow
datapath fails

![Trispectrum engine](docs/figures/fig44_trispectrum_engine.png)\
`fig44` a trispectrum engine on the memory-based FFT: block diagram and projected memory, cycles and channels

![Synthetic data set](docs/figures/fig45_synthetic_dataset.png)\
`fig45` the synthetic data set: the records, their references against the closed forms, coherence at the designed points,
the files

### Recorded signals from the paper

Figs. 18 to 20 and 24 to 32 of the paper: the recorded EEG-1, EOG-1 and EMG-1 signals, their PSDs and their bispectra
with the rectangular, Hann and Hamming windows, cut into their single plots (`docs/paper_figures/panels/`). They are the
paper's figures (paper-reported, not produced by this repository); the uncut figures and their rights note are in
`docs/paper_figures/`.

#### EEG-1

<img src="docs/paper_figures/panels/paperfig18_a_signal.jpg" width="880" alt="Paper Fig. 18: the recorded EEG-1 signal">\
Paper Fig. 18: the recorded EEG-1 signal

<img src="docs/paper_figures/panels/paperfig18_b_psd.jpg" width="880" alt="Paper Fig. 18: PSD of EEG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator">\
Paper Fig. 18: PSD of EEG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator

<img src="docs/paper_figures/panels/paperfig24_a_cumulant.jpg" width="640" alt="Paper Fig. 24: EEG-1, rectangular window: third-order cumulant">\
Paper Fig. 24: EEG-1, rectangular window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig24_b_magnitude.jpg" width="640" alt="Paper Fig. 24: EEG-1, rectangular window: bispectrum magnitude">\
Paper Fig. 24: EEG-1, rectangular window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig24_c_phase.jpg" width="640" alt="Paper Fig. 24: EEG-1, rectangular window: bispectrum phase">\
Paper Fig. 24: EEG-1, rectangular window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig25_a_cumulant.jpg" width="640" alt="Paper Fig. 25: EEG-1, Hann window: third-order cumulant">\
Paper Fig. 25: EEG-1, Hann window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig25_b_magnitude.jpg" width="640" alt="Paper Fig. 25: EEG-1, Hann window: bispectrum magnitude">\
Paper Fig. 25: EEG-1, Hann window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig25_c_phase.jpg" width="640" alt="Paper Fig. 25: EEG-1, Hann window: bispectrum phase">\
Paper Fig. 25: EEG-1, Hann window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig26_a_cumulant.jpg" width="640" alt="Paper Fig. 26: EEG-1, Hamming window: third-order cumulant">\
Paper Fig. 26: EEG-1, Hamming window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig26_b_magnitude.jpg" width="640" alt="Paper Fig. 26: EEG-1, Hamming window: bispectrum magnitude">\
Paper Fig. 26: EEG-1, Hamming window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig26_c_phase.jpg" width="640" alt="Paper Fig. 26: EEG-1, Hamming window: bispectrum phase">\
Paper Fig. 26: EEG-1, Hamming window: bispectrum phase

#### EOG-1

<img src="docs/paper_figures/panels/paperfig19_a_signal.jpg" width="880" alt="Paper Fig. 19: the recorded EOG-1 signal">\
Paper Fig. 19: the recorded EOG-1 signal

<img src="docs/paper_figures/panels/paperfig19_b_psd.jpg" width="880" alt="Paper Fig. 19: PSD of EOG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator">\
Paper Fig. 19: PSD of EOG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator

<img src="docs/paper_figures/panels/paperfig27_a_cumulant.jpg" width="640" alt="Paper Fig. 27: EOG-1, rectangular window: third-order cumulant">\
Paper Fig. 27: EOG-1, rectangular window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig27_b_magnitude.jpg" width="640" alt="Paper Fig. 27: EOG-1, rectangular window: bispectrum magnitude">\
Paper Fig. 27: EOG-1, rectangular window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig27_c_phase.jpg" width="640" alt="Paper Fig. 27: EOG-1, rectangular window: bispectrum phase">\
Paper Fig. 27: EOG-1, rectangular window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig28_a_cumulant.jpg" width="640" alt="Paper Fig. 28: EOG-1, Hann window: third-order cumulant">\
Paper Fig. 28: EOG-1, Hann window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig28_b_magnitude.jpg" width="640" alt="Paper Fig. 28: EOG-1, Hann window: bispectrum magnitude">\
Paper Fig. 28: EOG-1, Hann window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig28_c_phase.jpg" width="640" alt="Paper Fig. 28: EOG-1, Hann window: bispectrum phase">\
Paper Fig. 28: EOG-1, Hann window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig29_a_cumulant.jpg" width="640" alt="Paper Fig. 29: EOG-1, Hamming window: third-order cumulant">\
Paper Fig. 29: EOG-1, Hamming window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig29_b_magnitude.jpg" width="640" alt="Paper Fig. 29: EOG-1, Hamming window: bispectrum magnitude">\
Paper Fig. 29: EOG-1, Hamming window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig29_c_phase.jpg" width="640" alt="Paper Fig. 29: EOG-1, Hamming window: bispectrum phase">\
Paper Fig. 29: EOG-1, Hamming window: bispectrum phase

#### EMG-1

<img src="docs/paper_figures/panels/paperfig20_a_signal.jpg" width="880" alt="Paper Fig. 20: the recorded EMG-1 signal">\
Paper Fig. 20: the recorded EMG-1 signal

<img src="docs/paper_figures/panels/paperfig20_b_psd.jpg" width="880" alt="Paper Fig. 20: PSD of EMG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator">\
Paper Fig. 20: PSD of EMG-1: 64-bit floating-point periodogram, the proposed Blackman-Tukey estimator at WL = 10 and a floating-point ARMA(18,20) estimator

<img src="docs/paper_figures/panels/paperfig30_a_cumulant.jpg" width="640" alt="Paper Fig. 30: EMG-1, rectangular window: third-order cumulant">\
Paper Fig. 30: EMG-1, rectangular window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig30_b_magnitude.jpg" width="640" alt="Paper Fig. 30: EMG-1, rectangular window: bispectrum magnitude">\
Paper Fig. 30: EMG-1, rectangular window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig30_c_phase.jpg" width="640" alt="Paper Fig. 30: EMG-1, rectangular window: bispectrum phase">\
Paper Fig. 30: EMG-1, rectangular window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig31_a_cumulant.jpg" width="640" alt="Paper Fig. 31: EMG-1, Hann window: third-order cumulant">\
Paper Fig. 31: EMG-1, Hann window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig31_b_magnitude.jpg" width="640" alt="Paper Fig. 31: EMG-1, Hann window: bispectrum magnitude">\
Paper Fig. 31: EMG-1, Hann window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig31_c_phase.jpg" width="640" alt="Paper Fig. 31: EMG-1, Hann window: bispectrum phase">\
Paper Fig. 31: EMG-1, Hann window: bispectrum phase

<img src="docs/paper_figures/panels/paperfig32_a_cumulant.jpg" width="640" alt="Paper Fig. 32: EMG-1, Hamming window: third-order cumulant">\
Paper Fig. 32: EMG-1, Hamming window: third-order cumulant

<img src="docs/paper_figures/panels/paperfig32_b_magnitude.jpg" width="640" alt="Paper Fig. 32: EMG-1, Hamming window: bispectrum magnitude">\
Paper Fig. 32: EMG-1, Hamming window: bispectrum magnitude

<img src="docs/paper_figures/panels/paperfig32_c_phase.jpg" width="640" alt="Paper Fig. 32: EMG-1, Hamming window: bispectrum phase">\
Paper Fig. 32: EMG-1, Hamming window: bispectrum phase

## What is tested

**Status.** Everything below is repeated by GitHub Actions on every push, except where it says so.

* **Python model**: 1022 tests, with the oldest and the newest versions of numpy, scipy and matplotlib and with the packages of Ubuntu 24.04.
* **Verilog in simulation**: `make -C sim all` compiles it with Icarus Verilog (`iverilog -g2005 -Wall`) and runs nine self-checking testbenches,
  which match the golden vectors of the model bit for bit: six for the estimator (rotator 9216 vectors, butterfly 2048, squarer 1024, FFT 4 chunks,
  PSD 1024 bins, bispectrum 32 x 32 bins) and three for the Model Composer pack. The inputs of the top levels end in full-scale, hard-clipped
  segments, on which the butterfly clamp fires.
* **More configurations**: `make matrix` runs both top levels with word lengths of 10 to 16 bits, the four windows, rounding and truncation, serial and
  multiplier squarer (25 configurations), `make segments` with 1, 2, 4 and 9 segments; all agree with the model bit for bit. Verilator, a second
  simulator, runs the same testbenches, and its logs agree with those of Icarus Verilog line by line, cycle traces included.
* **Hardware flows**: synthesis for Xilinx 7-series cells with Yosys (23 configurations), place and route on a Lattice ECP5 with nextpnr (12 runs), and
  a gate-level simulation of the synthesised FFT core; clock cycles and the switching activity of every net were measured in simulation. The complete
  set takes an hour and a half; GitHub repeats five syntheses and the gate-level run on every push, and everything once a month (`docs/HARDWARE.md`).
* **Recorded signals**: `docs/RECORDINGS.md` runs the estimator on public recordings of EEG, EOG, EMG and ECG, among them the database that the paper
  names, and both top levels on ten of these signals. GitHub repeats a subset.
* **Higher orders**: `docs/TRISPECTRUM.md` takes the estimator one order further, to the trispectrum, with a bit-accurate model and a synthetic data set
  with known answers (`data/synthetic`).
* **Films**: the tests read the key frames of every film as a browser does, compare them with the models, check the drawing in space against the textbook
  formula, and look for lettering that collides, moment by moment (`python/tests/test_films.py`).
* **Browser**: every word of the JavaScript estimator (`web/estimator.js`) is compared with the Python model.
* **Reproduction**: `make reproduce` deletes every generated file in a copy and computes it again; pictures are compared pixel by pixel in a frozen
  environment. GitHub does this on every push for all that Python computes and once a month for everything, the hour and a half of hardware runs included.
* **The paper**: `docs/ESTIMATOR_EXPLAINED.md` explains Figs. 3 and 17 and Tables 1, 2 and 6, `docs/FFT.md` the 512-point FFT; the printed tables were
  read a second time by an independent method (once, it needs the PDF). Sixty-three figure sheets are drawn from the models, the Verilog sources, the simulation traces, the
  hardware runs, the recordings and the paper's tables; the 32 figures of the paper are included with a manifest.

Not done: running the MATLAB, Simulink and Vivado simulator parts of the Model Composer pack (`docs/MODEL_COMPOSER.md`; there is no MATLAB or Vivado
where this repository was written), Vivado synthesis and timing on the paper's Artix-7, and power. The numbers of the paper are quoted as *paper*;
everything measured here is *model*, *RTL simulation* or a *hardware run* of the open-source tools, on synthetic signals except where a recording is
named.

| Part | Where | State |
|---|---|---|
| Floating-point references, fixed-point models, schedule model | `python/btpsd/` | tested |
| Reference RTL (rotator, butterfly, FFT core, PSD and bispectrum engines) | `rtl/` | simulated (Icarus Verilog), lint-clean; synthesised (Yosys, 7-series cells), routed block by block (nextpnr, ECP5), FFT core simulated at gate level |
| Hardware analysis: resources per block, word-length sweep, routed timing and critical paths, clock cycles, switching activity, a crossbar experiment | `docs/HARDWARE.md`, `results/hw_*`, `fig32` to `fig37` | `make hw` (about an hour and a half; synthesis alone eight minutes); CI job `hw-synth` resynthesises and simulates the netlist |
| Testbenches and golden vectors | `tb/`, `sim/` | 9 of 9 pass (`make sim`, CI; the wrapper testbench runs on the sources and on the bundle); 25 of 25 configurations (`make matrix`, CI) |
| Higher-order spectra: the trispectrum explained, estimated (direct, indirect, bit-accurate), its symmetry and principal domain, coupling and closed-form demonstrations, word length, an engine sketch | `docs/TRISPECTRUM.md`, `python/btpsd/trispectrum.py`, `results/hos_*`, `fig38` to `fig45` | model tested; the engine is projected from the measured bispectrum engine, not implemented |
| Synthetic data set: 14 records with known answers, bispectrum and trispectrum references, integer golden outputs | `data/synthetic/` (`data/synthetic/README.md`) | regenerated and compared by `make smoke` |
| Experiments on public recordings: accuracy on 5907 records, closed eyes, imagined movements, the mu rhythm and its double, a night of sleep, a tiring muscle, gestures, the heartbeat; the Verilog on ten recorded signals | `docs/RECORDINGS.md`, `python/btpsd/recordings.py`, `python/btpsd/recstudy.py`, `data/recordings/`, `results/rec_*`, `fig54` to `fig63` | `make recordings` (after `make recordings-fetch`); a subset is computed again and compared by `make recordings-check` and by the CI job `recordings` |
| Smoke test: files, generated sources, vectors, models, higher-order spectra, synthetic data set, the paper's register tables and rotational unit, Model Composer pack, lint, testbenches, figures | `python/scripts/smoke_test.py`, `make smoke` | CI job `smoke`; the Vivado simulator script `sim/xsim_smoke.sh` is not executed |
| Experiments (model on synthetic signals; RTL simulation data with provenance) | `results/` (`results/README.md`) | `make experiments` |
| Reproduction: every generated file deleted, computed again and compared; the frozen environment; the map from every file to its command | `REPRODUCE.md`, `python/scripts/reproduce.py`, `reproduce/` | `make reproduce`; workflow `reproduce` |
| Figure sheets, 63 (architecture, RTL, simulation, windows, PSD examples, bispectra, FFT, spectral study, Model Composer, hardware analysis, higher-order spectra, recorded signals, the paper's Figs. 3 and 17 and Tables 1, 2 and 6 explained) | `docs/figures/` (`docs/figures/README.md`) | `make figures`; byte-identical on re-runs |
| Films: the FFT on the clock of the Verilog, how a bispectrum grows, the trispectrum plate by plate, the whole cube; the moving picture at the top | `docs/FILMS.md`, `docs/films/`, `python/scripts/make_films.py` | drawn from the models, tested (`make films`) |
| The 512-point FFT: mathematics, address map, block diagram, pass snapshots, twiddles, fixed-point accuracy | `docs/FFT.md`, `docs/figures/fig24` to `fig28` | model, Verilog, simulation traces |
| Model Composer pack: Black Box wrapper, Simulink bench with signal-generator sources, in-fabric test-signal generator and self-test | `modelcomposer/`, `docs/MODEL_COMPOSER.md`, `fig30`, `fig31` | Verilog simulated (Icarus), cycles equal the model's prediction; MATLAB, Simulink and Vivado simulator parts not executed |
| The paper's Figs. 3 and 17 and Tables 1, 2 and 6 explained: the estimator block by block, the register sequences clock by clock, the shift-and-add network with the multiple of every tree, the 128 rotations as geometry and as hardware | `docs/ESTIMATOR_EXPLAINED.md`, `python/btpsd/regseq.py`, `python/btpsd/crunet.py`, `data/paper_fig17_*.csv`, `fig46` to `fig53` | every number tested against the tables and the drawing of the paper |
| The 32 figures of the paper, with the counterpart sheet of each | `docs/paper_figures/` | manifest and rights note in its `README.md` |
| Notes on the paper (findings, candidate errata) | `docs/PAPER_NOTES.md` | |
| Paper-to-code map: sections, equations (1)-(32), tables 1-10, figures 1-32 | `docs/PAPER_TO_CODE.md` | complete |
| The ten tables of the paper, as printed | `data/` | all ten present, loaders and tests |
| Architecture, arithmetic contract, differences from the paper | `docs/ARCHITECTURE.md` | |

## Work on the repository

On Ubuntu 24.04 the system's own packages are enough. The first line is for the Python part (Inter is the typeface of the figures), the
second adds two simulators, synthesis, and place and route:

```bash
sudo apt install make python3-numpy python3-scipy python3-matplotlib python3-pil python3-pytest fonts-inter
sudo apt install iverilog verilator yosys nextpnr-ecp5 g++
```

With pip, use a virtual environment; recent systems, Ubuntu 24.04 among them, refuse `pip install` outside one:

```bash
python3 -m venv .venv && . .venv/bin/activate     # Ubuntu needs the package python3-venv for this
pip install -r requirements.txt                   # numpy, scipy, matplotlib, pillow, pytest
```

Every push is tested with the packages of Ubuntu 24.04, with the oldest versions that `requirements.txt` allows (Python 3.10, numpy 1.24,
scipy 1.10, matplotlib 3.6), and with the newest versions on Python 3.12 and 3.14. Two further jobs delete all generated files and compute
them again, in the frozen environment and with Ubuntu's packages ([`REPRODUCE.md`](REPRODUCE.md)). Then:

```bash
make reproduce     # everything that Python computes and draws, again and compared, in a copy (PARTS=all: with simulations, hardware runs, recordings)
make test          # unit tests of the model and of the RTL transliteration
make lint          # structural check of the Verilog
make strict        # the Verilog through slang, a strict language front end (pip install pyslang)
make smoke         # whole-repository check in seconds; with Icarus Verilog installed it also runs the testbenches (about four minutes)
make sim           # RTL testbenches (Icarus Verilog); prints TB_RESULT: PASS/FAIL per testbench (make traces: also stores their cycle traces)
make verilator     # the same testbenches in a second simulator; the two logs must agree line by line
make matrix        # both top levels against the model for 25 configurations (Icarus Verilog; about a quarter of an hour)
make segments      # the same with 1, 2, 4 and 9 segments, with rounding and with truncation (about seven minutes)
make experiments   # results/*.csv from the models (about half a minute)
make figures       # docs/figures/* (63 sheets; fig19, fig20, fig23, fig31, fig32 to fig36 and fig38 to fig63 read results/ or data/) and the README's large plots
make hw            # synthesis, place and route, gate-level simulation, cycles, switching activity (Yosys, nextpnr, Icarus Verilog)
make hos           # higher-order spectra: experiments, the synthetic data set, fig38 to fig45, tables (a few minutes)
make recordings-check   # the experiments on recorded signals, a subset (fetches 80 MB), compared with the stored results
```

```python
import sys; sys.path.insert(0, "python")
from btpsd import estimator as E, bispectrum as B, signals as sg
from btpsd.metrics import sqnr_db

x = sg.pink(20480, seed=0)                                    # synthetic test signal
res = E.psd_fixed(x, E.HwConfig(wl=12, window="hann"))        # bit-accurate hardware model, 12-bit words
print(sqnr_db(E.psd_exact_welch(x, window="hann"), res.to_float()))

x2, _ = sg.qpc(512 * 8, coupled=True, seed=0)                 # quadratic phase coupling at (f1, f2)
re, im, S, shift = B.bispectrum_fixed(x2, B.BispecConfig(wl=12, max_bin=32))
Bxy = B.bispectrum_hw_to_float(re, im, 12, S, shift)          # 32 x 32 bispectrum, analytic scale

from btpsd import trispectrum as T
x3, _ = sg.cpc(512 * 32, coupled=True, seed=0)                # cubic phase coupling at (56, 40, 20)
pts, t2 = T.tricoherence(x3, L=512, f_max=64)                 # inner principal domain, k1 < 64
cfg = T.TrispecConfig(wl=12)                                  # bit-accurate, wide partial products
Txyz = T.trispectrum_fixed_to_float(T.trispectrum_fixed(x3, pts, cfg), "hann")
```

The Vivado script `fpga/synth_ooc.tcl` (untested) produces out-of-context utilisation and timing reports.

## Repository layout

```text
python/btpsd/        models: fixedpoint, windows, fdfilter, reference (Welch), cordic (rotator ROM), r8fft + schedule,
                     squarer, estimator (PSD), bispectrum, rtlmodel (transliteration of the RTL), vectors, signals,
                     metrics, paperdata, rtlparse (reads the Verilog), viz; fftstudy, spectralstudy (the studies behind
                     fig24 to fig29); mcmodel, siggen (Model Composer wrapper and test-signal generator); smoke;
                     hwreport (reads the Yosys and nextpnr reports); trispectrum (fourth order, principal domain,
                     bit-accurate), synthetic (the data set of data/synthetic); regseq (the register sequences of
                     Tables 1 and 2), crunet (the network of Fig. 17 as a netlist); recordings (readers for the public
                     recordings), recstudy (what is read from their spectra); analysis, files, picture, cli (the call `analyse`
                     and the command `btpsd` for signals of your own); compare (when two generated files count as the same)
python/tests/        1022 tests: model, RTL transliteration, structure of the Verilog, simulation results, figure data,
                     configuration matrix, Model Composer pack and its guide, smoke test, the README's large plots,
                     the hardware runs, the higher-order spectra and the synthetic data set, the licence and the citation,
                     Figs. 3 and 17 and Tables 1, 2 and 6 of the paper with their guide, the recorded signals, the JavaScript
                     estimator, the command, the notebook, the films, the tables and links of the Markdown pages
python/scripts/      run_experiments; make_diagrams_a/b/c, make_plots, make_rtl_figures, make_sim_figures,
                     make_signal_figures, make_fft_figures, make_spectral_figures, make_mc_figures, make_hw_figures (the
                     figure sheets); make_readme_panels (the large single plots of this README); make_hw_tables;
                     run_hw_synth, run_hw_pnr, run_hw_gatesim, run_hw_cycles, run_hw_activity (+ vcd_activity.c),
                     run_hw_xbar_variant, hw_provenance (the hardware runs, docs/HARDWARE.md);
                     run_hos_experiments, make_hos_figures, make_hos_tables, gen_synthetic (higher-order spectra,
                     docs/TRISPECTRUM.md, data/synthetic);
                     make_paper_figures (fig46 to fig53, docs/ESTIMATOR_EXPLAINED.md), extract_paper_fig17;
                     fetch_recordings, cut_recordings, run_recordings, run_recordings_rtl, make_recording_figures,
                     make_recording_tables (recorded signals, fig54 to fig63, docs/RECORDINGS.md); make_tags (the tags at the top);
                     make_hero (the picture at the top), make_films (docs/films) with _motion (the engine), _films and
                     _film_fft, _film_bispectrum, _film_trispectrum, _film_cube (one film each), film_to_mp4 (for talks);
                     make_demo (docs/demo/index.html); make_release (the files that
                     GitHub attaches to a release);
                     run_rtl_matrix (25 configurations against the model); store_simulation (the cycle traces of the testbenches
                     -> results/); smoke_test;
                     reproduce (everything again in a copy, compared with the stored files), _steps (the list of all steps with their
                     commands and files), compare_generated (the same comparison for files written in place), make_reproduce_figure,
                     make_reproduce_tables (REPRODUCE.md);
                     gen_mc, export_mc_stimulus, compare_mc_result (Model Composer pack);
                     measure_paper_window_stems; gen_cru_rom, gen_rtl, gen_vectors, extract_paper_tables;
                     check_paper_data (all ten tables and Fig. 17 against the PDF, a second and independent reading)
rtl/                 Verilog-2001 reference implementation (see rtl/README.md)
modelcomposer/       Black Box wrapper, in-fabric signal generator and self-test (hdl/), Simulink bench scripts (matlab/);
                     see its README.md and docs/MODEL_COMPOSER.md
tb/                  nine self-checking testbenches (six for the estimator, three for the Model Composer pack)
sim/                 Makefile for Icarus Verilog (all, matrix), xsim_smoke.sh for the Vivado simulator (not executed),
                     golden vectors (sim/vectors, see its README.md)
scripts/lint_rtl.py  structural check of the Verilog sources
fpga/                out-of-context Vivado synthesis script (untested; the open-source runs are in results/hw*)
data/                the ten tables of the paper as printed, values read from its figures, Fig. 17 as blocks and wires,
                     generated ROM tables;
                     synthetic/: 14 test records with known answers, references and golden outputs;
                     recordings/: 13 excerpts of public recordings and one complete ECG, with their licences
results/             model experiments (provenance.json), RTL simulation data (rtl_*.csv, rtl_sim_provenance.json),
                     hardware runs (hw_*.csv, hw/: Yosys and nextpnr reports, logs, raw activity counts; hw_provenance.json),
                     higher-order spectra (hos_*.csv, hos_provenance.json), recorded signals (rec_*.csv, rec_provenance.json)
docs/                ARCHITECTURE.md, ESTIMATOR_EXPLAINED.md, FFT.md, FILMS.md with films/, HARDWARE.md, MODEL_COMPOSER.md, PAPER_NOTES.md,
                     PAPER_TO_CODE.md, RECORDINGS.md, TRISPECTRUM.md, demo/ (the interactive page), figures/ (63 sheets; panels/:
                     their plots drawn large; tags/),
                     paper_figures/ (32; panels/: Figs. 18-20 and 24-32 cut into plots)
web/                 the estimator in JavaScript (estimator.js) and the sources of the interactive page (web/README.md)
REPRODUCE.md         how to compute every number again; reproduce/: the frozen environment (Dockerfile, requirements.lock) and the report
                     of the last complete run; .devcontainer/: the same environment for GitHub Codespaces
notebooks/           quickstart.ipynb: both spectra of an EEG, of artificial signals, of an ECG or of your own file
CONTRIBUTING.md      how to set up a fork, the rules of the repository, starter projects; CODE_OF_CONDUCT.md, .github/ (forms, checks)
CITATION.cff         how to cite this repository (author: Abdolvahab Khalili Sadaghiani) and the article it implements; .zenodo.json: the same for an
                     archive with a DOI
LICENSE              MIT License for the repository's own files (the article's figures in docs/paper_figures/ and the recordings
                     in data/recordings/ excepted)
legacy/              the original files of the repository, unchanged (legacy/README.md)
```

The original files of the repository are kept unchanged in `legacy/`; the maintained sources are the ones listed in
`rtl/README.md` and `python/btpsd/`.

## Further reading

0. `REPRODUCE.md` - every file and its command, what of the paper comes out here and what does not, the frozen environment, tolerances, limits.
1. `docs/ARCHITECTURE.md` - dataflow, arithmetic contract shared by model and RTL, FFT schedule, differences from the
   paper's overlapped design, verification map.
2. `docs/PAPER_NOTES.md` - findings on the paper's claims, SQNR definitions, squarer throughput, candidate errata.
3. `docs/PAPER_TO_CODE.md` - every section, equation, table and figure of the paper and where it lives here.
4. `docs/figures/README.md`, `docs/paper_figures/README.md` - the 63 sheets with their basis, the paper's 32 figures.
5. `results/README.md` - which file is model output, which is RTL simulation output, and how each is produced.
6. `rtl/README.md`, `sim/vectors/README.md`, `data/README.md` - RTL files, parameters, vector formats, tables.
7. `docs/FFT.md` - the 512-point memory-based FFT: mathematics, address map, block diagram, timing, twiddles, accuracy.
8. `docs/MODEL_COMPOSER.md`, `modelcomposer/README.md` - the Black Box, the Simulink bench, the signal generators, the
   expected results and the clock cycles; what was run and what was not.
9. `docs/HARDWARE.md` - the hardware runs: resources per block, the crossbar and its experiment, routed timing and
   critical paths, gate-level simulation, clock cycles, switching activity; how to reproduce them.
10. `docs/TRISPECTRUM.md`, `data/synthetic/README.md` - the trispectrum: concept, estimator, symmetry, demonstrations,
    word length, an engine sketch; the synthetic data set and its files.
11. `docs/ESTIMATOR_EXPLAINED.md` - Figs. 3 and 17 and Tables 1, 2 and 6 of the paper, explained with eight sheets: blocks,
    control word, register sequences, shift-and-add network, rotations and their cost.
12. `docs/demo/README.md`, `notebooks/quickstart.ipynb` - the interactive page and the notebook.
13. `docs/FILMS.md` - the four films and the picture at the top, second by second: what is seen, where every number comes from, how
    they are made.
14. `docs/RECORDINGS.md`, `data/recordings/README.md` - the estimator on public recordings: data, methods, eight experiments, the
    gain that real signals need, the Verilog on recordings; the excerpts and their licences.

## Citation

Please cite the article that this repository implements:

> A. Khalili Sadaghiani, B. Forouzandeh, *High-performance power spectral/bispectral estimator for biomedical signal
> processing applications using novel memory-based FFT processor*, Integration, the VLSI Journal 99 (2024) 102241,
> [doi:10.1016/j.vlsi.2024.102241](https://doi.org/10.1016/j.vlsi.2024.102241).

```bibtex
@article{KhaliliSadaghiani2024,
  author  = {Khalili Sadaghiani, AbdolVahab and Forouzandeh, Behjat},
  title   = {High-performance power spectral/bispectral estimator for biomedical signal processing applications using novel memory-based {FFT} processor},
  journal = {Integration, the VLSI Journal},
  volume  = {99},
  pages   = {102241},
  year    = {2024},
  doi     = {10.1016/j.vlsi.2024.102241}
}
```

This repository is the work of Abdolvahab Khalili Sadaghiani; where you use its models, RTL, test vectors or figures,
please cite it as well:

```bibtex
@software{KhaliliSadaghiani2026,
  author  = {Khalili Sadaghiani, Abdolvahab},
  title   = {Memory-based radix-8 {FFT} power spectral and bispectral estimator: models, reference {RTL} and figures},
  url     = {https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal},
  year    = {2026},
  license = {MIT}
}
```

`CITATION.cff` holds both: the repository's citation, which GitHub shows under "Cite this repository", and the article
under `references`.

## License

The code, RTL, test vectors, data files, documents and the figures drawn by this repository's scripts are released under
the [MIT License](LICENSE), copyright 2025-2026 Abdolvahab Khalili Sadaghiani.

The figures of the article in `docs/paper_figures/`, and the plots cut from them in `docs/paper_figures/panels/`, are
not covered: they are reproduced from the published article, copyright 2024 Elsevier B.V., and their re-use follows the
publisher's terms.

The recorded signals in `data/recordings/` belong to their authors and keep their licences (CC BY-ND 4.0, ODC-BY 1.0, MIT);
`data/recordings/README.md` names them file by file. Four of them are part of the interactive page, which names them, too. The two typefaces in
`web/fonts/` are licensed under the SIL Open Font License 1.1.
