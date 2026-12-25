"""Every step that writes files of this repository: its command, its files, the tools it needs.

``reproduce.py`` runs the steps in this order and compares what they write with the stored files.  ``make_reproduce_tables.py`` writes the
tables of ``REPRODUCE.md`` from this list.  ``python/tests/test_reproduce.py`` checks that every file of the repository is written by
one step, or comes from outside (:data:`EXTERNAL`), or was written by hand.
"""
from __future__ import annotations

import fnmatch
from dataclasses import dataclass

#: part -> what it computes again
PARTS = {
    "model": "everything that Python computes and draws: Verilog constants, test vectors, the synthetic data set, experiments, figures, "
             "tables in the documents, the interactive page",
    "verilog": "the Verilog in simulation: nine testbenches in two simulators, 25 configurations, 16 numbers of segments",
    "hardware": "the hardware runs: 23 syntheses, a gate-level simulation, clock cycles, switching activity, 12 routed blocks, the "
                "crossbar experiment",
    "recordings": "the experiments on public recordings: fetched, checked, cut and evaluated, and the Verilog on the excerpts",
    "tests": "the unit tests, both checks of the Verilog and the smoke test, on the files that were just written",
    "paper": "what was read from the article: its tables and the lines of Fig. 17, and a second, independent reading of all ten tables",
}
S = "python/scripts/"
PY = "{python}"  # the interpreter that runs reproduce.py
PDF = "{pdf}"  # the article, which is not part of the repository (--pdf)


@dataclass(frozen=True)
class Step:
    name: str
    part: str
    what: str
    commands: tuple[tuple[str, ...], ...]
    files: tuple[str, ...] = ()  # patterns of the files that it writes
    blocks: tuple[str, ...] = ()  # names of the marked blocks that it fills in the documents (<!-- NAME ... -->)
    tools: tuple[str, ...] = ()  # programs beyond Python
    modules: tuple[str, ...] = ()  # Python modules without which the step is left out
    also: tuple[str, ...] = ()  # a file of another step that this one brings up to date
    network: bool = False


def _sheets(numbers: str, script: str, what: str, more: tuple[str, ...] = ()) -> Step:
    """A script that draws sheets: ``numbers`` like ``"1 to 3"`` or ``"19, 20, 23"``."""
    a, _, b = numbers.partition(" to ")
    sheets = range(int(a), int(b) + 1) if b else [int(n) for n in numbers.split(",")]
    return Step(f"sheets {numbers}" if b or "," in numbers else f"sheet {numbers}", "model", what, ((PY, f"{S}{script}.py"),),
                tuple(f"docs/figures/fig{n:02d}_*.{e}" for n in sheets for e in ("svg", "png")) + more)


STEPS = (
    Step("constants", "model", "constants of the Verilog and the ROM of the rotator", ((PY, S + "gen_rtl.py"),),
         ("rtl/btpsd_consts.vh", "rtl/cru_rom.v")),
    Step("vectors", "model", "golden vectors of every block", ((PY, S + "gen_vectors.py"),), ("sim/vectors/*",)),
    Step("model composer", "model", "Verilog bundle, signal table and settings of the Model Composer pack", ((PY, S + "gen_mc.py"),),
         ("modelcomposer/hdl/bt_psd_mc_bundle.v", "modelcomposer/hdl/sig_rom.v", "modelcomposer/matlab/bt_mc_params.m",
          "modelcomposer/matlab/bt_psd_mc_config.m")),
    Step("rotator tables", "model", "the rotator's ROM for two tolerances, and the window stems read from Figs. 13 to 15",
         ((PY, S + "gen_cru_rom.py"), (PY, S + "gen_cru_rom.py", "--tol", "0.0025", "--out", "data/cru_rom_tol0.0025.csv"),
          (PY, S + "measure_paper_window_stems.py")),
         ("data/cru_rom_generated.csv", "data/cru_rom_tol0.0025.csv", "data/paper_figs13_15_stems_read.csv")),
    Step("synthetic data", "model", "14 records with known answers, references and golden outputs", ((PY, S + "gen_synthetic.py"),),
         ("data/synthetic/*.csv", "data/synthetic/manifest.json")),
    Step("testbenches", "verilog", "nine self-checking testbenches in Icarus Verilog; their cycle traces and counts",
         (("make", "-C", "sim", "-k", "all"), (PY, S + "store_simulation.py")),
         ("results/rtl_trace_*.csv", "results/rtl_state_occupancy.csv", "results/rtl_squarer_wait_hist.csv", "results/rtl_mc_cycles.csv",
          "results/rtl_sim_provenance.json"), tools=("make", "iverilog", "vvp")),
    Step("second simulator", "verilog", "the same testbenches in Verilator; both logs must agree line by line",
         (("make", "-C", "sim", "-k", "all", "SIM=verilator"), ("make", "-C", "sim", "agree")), tools=("make", "verilator", "g++")),
    Step("configurations", "verilog", "both top levels against the model, bit for bit, in 25 configurations", ((PY, S + "run_rtl_matrix.py"),),
         ("results/rtl_config_matrix.csv", "results/rtl_config_matrix_provenance.json"), tools=("iverilog", "vvp")),
    Step("segments", "verilog", "both top levels with 1, 2, 4 and 9 segments", ((PY, S + "run_rtl_matrix.py", "--segments"),),
         ("results/rtl_segment_counts.csv",), tools=("iverilog", "vvp")),
    Step("synthesis", "hardware", "Yosys, Xilinx 7-series cells, 23 configurations", ((PY, S + "run_hw_synth.py"),),
         ("results/hw_synth_xc7.csv", "results/hw_synth_xc7_blocks.csv", "results/hw/xc7/*"), tools=("yosys",)),
    Step("gate level", "hardware", "the synthesised FFT core on its testbench", ((PY, S + "run_hw_gatesim.py"),),
         ("results/hw_gatesim.csv", "results/hw/gatesim/*"), tools=("yosys", "iverilog", "vvp", "make")),
    Step("clock cycles", "hardware", "cycles per state in ten configurations", ((PY, S + "run_hw_cycles.py"),), ("results/hw_cycles.csv",),
         tools=("iverilog", "vvp")),
    Step("switching activity", "hardware", "toggles of every net, state by state", ((PY, S + "run_hw_activity.py"),),
         ("results/hw_activity_*.csv", "results/hw_memory_writes.csv", "results/hw_state_timeline.csv", "results/hw/activity/*"),
         tools=("iverilog", "vvp", "cc")),
    Step("place and route", "hardware", "nextpnr on a Lattice ECP5, 12 runs", ((PY, S + "run_hw_pnr.py"),),
         ("results/hw_pnr_ecp5.csv", "results/hw/ecp5/*"), tools=("yosys", "nextpnr-ecp5")),
    Step("crossbar experiment", "hardware", "the FFT core with another crossbar: simulation, synthesis, place and route",
         ((PY, S + "run_hw_xbar_variant.py"),), ("results/hw_xbar_variant.csv", "results/hw/xbar/*"),
         tools=("yosys", "nextpnr-ecp5", "iverilog", "vvp", "make")),
    Step("hardware record", "hardware", "tools, commands and checksums of the hardware runs", ((PY, S + "hw_provenance.py"),),
         ("results/hw_provenance.json",), tools=("yosys", "nextpnr-ecp5", "iverilog", "cc")),
    Step("fetch", "recordings", "the complete recordings from their sources, about 1 GB, each checked by its SHA-256",
         ((PY, S + "fetch_recordings.py"),), network=True),
    Step("excerpts", "recordings", "the 13 excerpts and record 100", ((PY, S + "cut_recordings.py"),),
         ("data/recordings/*.dat", "data/recordings/*.hea", "data/recordings/*.atr", "data/recordings/excerpts.json"), modules=("h5py",)),
    Step("verilog on recordings", "recordings", "both top levels on ten recorded signals, bit for bit",
         ((PY, S + "run_recordings_rtl.py", "--sim", "verilator"),), ("results/rec_rtl.csv",), tools=("verilator", "g++", "make"),
         also=("results/rec_provenance.json",)),
    Step("recorded signals", "recordings", "ten experiments on 5907 records", ((PY, S + "run_recordings.py"),),
         tuple(f"results/rec_{n}.csv" for n in ("sqnr_records", "sqnr", "eyes", "eyes_psd", "eyes_summary", "imagery", "imagery_confusion",
                                                "imagery_power", "coupling", "coupling_plane", "sleep_bands", "sleep_spectrogram", "fatigue",
                                                "fatigue_fit", "gestures", "gestures_confusion", "gestures_power", "heart_rate",
                                                "heart_rate_summary", "bispectrum_sqnr", "resting_blocks")) + ("results/rec_provenance.json",)),
    Step("experiments", "model", "accuracy against word length, taps, tolerance; cycle models", ((PY, S + "run_experiments.py"),),
         ("results/fd_merge_snr_vs_taps.csv", "results/sqnr_vs_wordlength.csv", "results/cru_rom_tradeoff.csv",
          "results/bispectrum_sqnr_vs_wordlength.csv", "results/fft512_cycles_vs_latency.csv", "results/squarer_cycle_model.csv",
          "results/model_sqnr_wl10_synthetic.csv", "results/provenance.json")),
    Step("higher orders", "model", "experiments on the bispectrum and the trispectrum", ((PY, S + "run_hos_experiments.py"),), ("results/hos_*",)),
    _sheets("1 to 3", "make_diagrams_a", "architecture"),
    _sheets("4 to 8", "make_diagrams_b", "datapath"),
    _sheets("9 to 11", "make_diagrams_c", "address map, schedule, filter kernels"),
    _sheets("12 to 14", "make_plots", "word lengths and bispectra"),
    _sheets("15 to 18", "make_rtl_figures", "the Verilog: hierarchy, state machines, pipeline"),
    _sheets("19, 20, 23", "make_sim_figures", "simulated waveforms, cycle budget, configurations"),
    _sheets("21, 22", "make_signal_figures", "windows and spectra of synthetic signals", ("results/model_psd_examples_wl10.csv",)),
    _sheets("24 to 28", "make_fft_figures", "the 512-point FFT", ("results/model_fft_accuracy.csv",)),
    _sheets("29", "make_spectral_figures", "leakage, resolution, spread", ("results/model_spectral_study.csv",)),
    _sheets("30, 31", "make_mc_figures", "Model Composer bench and wrapper"),
    _sheets("32 to 37", "make_hw_figures", "the hardware runs and Table 9 of the paper"),
    _sheets("38 to 45", "make_hos_figures", "higher-order spectra"),
    _sheets("46 to 53", "make_paper_figures", "Figs. 3 and 17 and Tables 1, 2 and 6 of the paper explained"),
    _sheets("54 to 63", "make_recording_figures", "recorded signals"),
    Step("large plots", "model", "the README's large single plots, and the paper's figures cut into plots", ((PY, S + "make_readme_panels.py"),),
         ("docs/figures/panels/*", "docs/paper_figures/panels/*")),
    Step("hardware tables", "model", "tables of the README and of docs/HARDWARE.md", ((PY, S + "make_hw_tables.py"),),
         blocks=("hw-table", "hw-panels")),
    Step("higher-order tables", "model", "tables of the README, docs/TRISPECTRUM.md and data/synthetic", ((PY, S + "make_hos_tables.py"),),
         blocks=("hos-table", "hos-panels")),
    Step("recording tables", "model", "tables of the README, docs/RECORDINGS.md and data/recordings", ((PY, S + "make_recording_tables.py"),),
         blocks=("rec-table", "rec-panels")),
    Step("top picture", "model", "the moving picture at the top of the README", ((PY, S + "make_hero.py"),),
         ("docs/figures/hero_light.svg", "docs/figures/hero_dark.svg")),
    Step("films", "model", "the four films of docs/FILMS.md", ((PY, S + "make_films.py"),), ("docs/films/*.svg",)),
    Step("tags", "model", "the large tags at the top of the README, with their numbers", ((PY, S + "make_tags.py"),), ("docs/figures/tags/*",),
         blocks=("artifact-tags",)),
    Step("interactive page", "model", "docs/demo/index.html with four recordings inside", ((PY, S + "make_demo.py"),), ("docs/demo/index.html",)),
    Step("reproduction guide", "model", "figure and tables of REPRODUCE.md, from the report of the last complete run",
         ((PY, S + "make_reproduce_figure.py"), (PY, S + "make_reproduce_tables.py")), ("docs/figures/reproduction.svg", "docs/figures/reproduction.png"),
         blocks=("repro-table",)),
    Step("unit tests", "tests", "every number in the documents, every table against its source", ((PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"),),
         modules=("pytest",)),
    Step("structure of the Verilog", "tests", "structural check of the sources", ((PY, "scripts/lint_rtl.py"),)),
    Step("strict front end", "tests", "the Verilog through slang", ((PY, "scripts/strict_verilog.py"),), modules=("pyslang",)),
    Step("smoke test", "tests", "the whole repository in short checks", ((PY, S + "smoke_test.py", "--quick"),)),
    Step("tables of the article", "paper", "Tables 1, 2, 4, 5 and 7, read from the PDF", ((PY, S + "extract_paper_tables.py", PDF),),
         ("data/paper_table[12457]_*.csv",), modules=("pdfplumber",)),
    Step("Fig. 17 of the article", "paper", "blocks and wires of the figure, read from the PDF", ((PY, S + "extract_paper_fig17.py", PDF),),
         ("data/paper_fig17_*.csv",), modules=("pdfplumber",)),
    Step("second reading", "paper", "all ten tables and Fig. 17 against the PDF, with another library and other rules",
         ((PY, S + "check_paper_data.py", PDF),), modules=("pymupdf",)),
)

#: files from outside -> (where they come from, how the copy here can be checked)
EXTERNAL = {
    "docs/paper_figures/paperfig*": ("the 32 figures of the article", "the PDF, by eye"),
    "data/paper_table3_fd_taps_snr.csv": ("Table 3 of the article", "`--parts paper`, second reading"),
    "data/paper_table8_sqnr_wl10.csv": ("Table 8 of the article", "`--parts paper`, second reading"),
    "data/paper_table9_fpga_comparison.csv": ("Table 9 of the article", "`--parts paper`, second reading"),
    "data/paper_table10_bispectrum_sqnr.csv": ("Table 10 of the article", "`--parts paper`, second reading"),
    "data/table6_printed.csv": ("Table 6 of the article", "`--parts paper`, second reading"),
    "web/fonts/*": ("two typefaces under the SIL Open Font License", "web/fonts/LICENSE.txt"),
    "data/recordings/LICENSE.biosignalsnotebooks": ("the licence of biosignalsnotebooks", "its repository"),
}
#: the report of the last complete run (make reproduce PARTS=all): a record, like a measurement
RECORDS = ("reproduce/report.json", "reproduce/REPORT.md")
#: pictures taken by hand in a browser: nothing is computed from them
SCREENSHOTS = ("docs/demo/page.png", "docs/figures/social_preview.png")


def matches(path: str, patterns) -> bool:
    """``*`` in a pattern stands for anything but a slash."""
    return any(path.count("/") == p.count("/") and fnmatch.fnmatchcase(path, p) for p in patterns)


def step_of(path: str) -> Step | None:
    """The step that writes the whole file ``path``."""
    return next((s for s in STEPS if matches(path, s.files)), None)


def select(parts: list[str]) -> list[Step]:
    """The steps of these parts, in order; ``all`` is every part but ``paper``, which needs the PDF."""
    names = [p for p in PARTS if p != "paper" or p in parts] if "all" in parts else parts
    unknown = [p for p in names if p not in PARTS]
    if unknown:
        raise ValueError(f"unknown part {', '.join(unknown)}; there are {', '.join(PARTS)} and all")
    return [s for s in STEPS if s.part in names]


def shown(command: tuple[str, ...]) -> str:
    """A command as a reader types it."""
    return " ".join({PY: "python", PDF: "article.pdf"}.get(c, c) for c in command)
