# Convenience targets. Needs python3 with numpy, scipy, matplotlib, pillow, pytest (see requirements.txt);
# `make sim` additionally needs Icarus Verilog (iverilog, vvp); the hw-* targets need Yosys, nextpnr-ecp5, Icarus Verilog
# and a C compiler (on Ubuntu 24.04: apt install yosys nextpnr-ecp5 iverilog gcc), `make verilator` needs Verilator and g++.
PY ?= python3
HW = PYTHONPATH=python $(PY) python/scripts
# make reproduce: model (default), verilog, hardware, recordings, tests, or all; more options in ARGS
PARTS ?= model
OUT ?= reproduction
IMAGE ?= btpsd-reproduce
# BUILD=no takes the image that Docker already has (docker load), instead of building it
BUILD ?= yes

.PHONY: help reproduce container reproduce-container test lint strict smoke sim traces verilator matrix segments vectors experiments figures films demo compare check hw hw-synth hw-pnr hw-gatesim hw-cycles hw-activity hw-xbar hos synthetic recordings recordings-fetch recordings-check

help:
	@echo "reproduce    computes and draws everything again in a clean copy and compares it with the stored files, file by file (PARTS=model: about six minutes;"
	@echo "             PARTS=verilog, hardware, recordings, tests or all; report in reproduction/report.md; see REPRODUCE.md)"
	@echo "reproduce-container   the same in the frozen environment of reproduce/ (needs Docker)"
	@echo "test         unit tests of the Python model and of the RTL transliteration"
	@echo "lint         structural check of the Verilog sources"
	@echo "strict       the Verilog sources through slang, a strict language front end (pip install pyslang)"
	@echo "smoke        check of the whole repository: files, generated sources, vectors, models, higher-order spectra, synthetic data set, the paper's register tables and Fig. 17, Model Composer pack, lint, figures (about 15 s); with iverilog installed the testbenches add about 4 minutes"
	@echo "sim          RTL testbenches with Icarus Verilog (needs the golden vectors in sim/vectors)"
	@echo "traces       the same, and their cycle traces and counts as results/rtl_*.csv"
	@echo "verilator    the same testbenches in a second simulator, and both logs compared line by line (Verilator 5.020 or newer, a C++ compiler)"
	@echo "matrix       RTL against the model for 25 word-length, window, rounding and squarer variants (Icarus Verilog)"
	@echo "segments     RTL against the model with 1, 2, 4 and 9 segments, rounding and truncation (Icarus Verilog, about seven minutes)"
	@echo "vectors      regenerate rtl/cru_rom.v, rtl/btpsd_consts.vh, sim/vectors/*, the generated files of modelcomposer/ and the ROM tables in data/"
	@echo "experiments  regenerate results/*.csv (about half a minute)"
	@echo "figures      regenerate docs/figures/* (63 sheets; fig19, fig20, fig23, fig31, fig32 to fig36 and fig38 to fig63 read results/ or data/), the README's large single plots and tags"
	@echo "films        the four films docs/films/*.svg and the moving picture at the top of the README (about half a minute)"
	@echo "demo         the interactive page docs/demo/index.html from web/ and data/recordings"
	@echo "compare      are the files that you have just generated here what the commit holds (after vectors synthetic experiments hos figures)"
	@echo "check        test + lint"
	@echo "hw           all hardware runs below, in order (about an hour and a half on two cores; results/hw_*.csv, results/hw/)"
	@echo "hw-synth     Yosys synth_xilinx of 23 configurations, resources per block (about seven minutes)"
	@echo "hw-pnr       Yosys synth_ecp5 and nextpnr-ecp5 of the FFT core and the engines, 12 routed runs (40 to 60 minutes)"
	@echo "hw-gatesim   gate-level simulation of the synthesised FFT core on its RTL testbench (about four minutes)"
	@echo "hw-cycles    clock cycles of 10 configurations of the two top levels (Icarus Verilog, about six minutes)"
	@echo "hw-activity  switching activity and state timeline of the PSD, bispectrum and FFT testbenches (about a minute)"
	@echo "hw-xbar      the FFT core with its crossbar written as multiplexers: simulation, synthesis, place and route (15 to 20 minutes)"
	@echo "hos          higher-order spectra: experiments (results/hos_*.csv), the synthetic data set, fig38 to fig45, tables (a few minutes)"
	@echo "synthetic    regenerate data/synthetic (records, bispectrum and trispectrum references, golden outputs)"
	@echo "recordings-check  the experiments on public recordings, a subset (fetches 80 MB), compared with results/rec_*.csv (a few minutes)"
	@echo "recordings-fetch  the complete recordings (about 1 GB) into data/recordings/download, checked by their SHA-256"
	@echo "recordings   all experiments on them, both top levels on the excerpts, fig54 to fig63, tables (needs recordings-fetch; REC_SIM=verilator is faster)"

reproduce:
	$(PY) python/scripts/reproduce.py --parts $(PARTS) --out $(OUT) $(ARGS)

container:
	docker build --platform linux/amd64 -t $(IMAGE) reproduce

# The repository is mounted read-only unless ARGS says --update or --store, and there is no network unless the recordings are to be fetched.
# On GitHub the result also stands on the page of the run.
FETCH = $(filter recordings all,$(PARTS))
ACCESS = $(if $(findstring --update,$(ARGS))$(findstring --store,$(ARGS)),rw,ro)
reproduce-container: $(if $(filter no,$(BUILD)),,container)
	mkdir -p $(OUT) $(if $(FETCH),data/recordings/download)
	docker run --rm --platform linux/amd64 --user $$(id -u):$$(id -g) $(if $(FETCH),-v "$(CURDIR)/data/recordings/download":/recordings,--network none) \
	  $(if $(GITHUB_ACTIONS),-e GITHUB_ACTIONS) -v "$(CURDIR)":/repository:$(ACCESS) -v "$(abspath $(OUT))":/reproduction $(IMAGE) --parts $(PARTS) $(ARGS)

test:
	$(PY) -m pytest -q

lint:
	$(PY) scripts/lint_rtl.py

strict:
	$(PY) scripts/strict_verilog.py

smoke:
	$(PY) python/scripts/smoke_test.py

compare:
	$(PY) python/scripts/compare_generated.py

check: test lint

sim:
	$(MAKE) -C sim -k all

# the cycle traces and counts of the testbenches as results/rtl_*.csv
traces: sim
	$(PY) python/scripts/store_simulation.py

verilator: sim
	$(MAKE) -C sim -k all SIM=verilator
	$(MAKE) -C sim agree

matrix:
	$(MAKE) -C sim matrix

segments:
	$(MAKE) -C sim segments

vectors:
	$(MAKE) -C sim vectors
	$(PY) python/scripts/gen_mc.py
	$(PY) python/scripts/gen_cru_rom.py
	$(PY) python/scripts/gen_cru_rom.py --tol 0.0025 --out data/cru_rom_tol0.0025.csv
	$(PY) python/scripts/measure_paper_window_stems.py

experiments:
	$(PY) python/scripts/run_experiments.py

figures:
	$(PY) python/scripts/make_diagrams_a.py
	$(PY) python/scripts/make_diagrams_b.py
	$(PY) python/scripts/make_diagrams_c.py
	$(PY) python/scripts/make_plots.py
	$(PY) python/scripts/make_rtl_figures.py
	$(PY) python/scripts/make_sim_figures.py
	$(PY) python/scripts/make_signal_figures.py
	$(PY) python/scripts/make_fft_figures.py
	$(PY) python/scripts/make_spectral_figures.py
	$(PY) python/scripts/make_mc_figures.py
	$(PY) python/scripts/make_hw_figures.py
	$(PY) python/scripts/make_hos_figures.py
	$(PY) python/scripts/make_paper_figures.py
	$(PY) python/scripts/make_recording_figures.py
	$(PY) python/scripts/make_readme_panels.py
	$(PY) python/scripts/make_hw_tables.py
	$(PY) python/scripts/make_hos_tables.py
	$(PY) python/scripts/make_recording_tables.py
	$(PY) python/scripts/make_reproduce_figure.py
	$(PY) python/scripts/make_reproduce_tables.py
	$(PY) python/scripts/make_hero.py
	$(PY) python/scripts/make_films.py
	$(PY) python/scripts/make_tags.py
	$(PY) python/scripts/make_demo.py

films:
	$(PY) python/scripts/make_hero.py
	$(PY) python/scripts/make_films.py

demo:
	$(PY) python/scripts/make_demo.py

synthetic:
	$(PY) python/scripts/gen_synthetic.py

# The public recordings: see docs/RECORDINGS.md.  REC_SIM=verilator is much faster than Icarus Verilog here.
REC_SIM ?= icarus

recordings-fetch:
	$(PY) python/scripts/fetch_recordings.py

recordings:
	PYTHONPATH=python $(PY) python/scripts/run_recordings_rtl.py --sim $(REC_SIM)
	$(PY) python/scripts/run_recordings.py
	$(PY) python/scripts/make_recording_figures.py
	$(PY) python/scripts/make_readme_panels.py
	$(PY) python/scripts/make_recording_tables.py
	$(PY) python/scripts/make_tags.py

recordings-check:
	$(PY) python/scripts/fetch_recordings.py --small
	$(PY) python/scripts/run_recordings.py --small --check
	PYTHONPATH=python $(PY) python/scripts/run_recordings_rtl.py --signals ecg1 --sim $(REC_SIM) --check

hos: synthetic
	$(PY) python/scripts/run_hos_experiments.py
	$(PY) python/scripts/make_hos_figures.py
	$(PY) python/scripts/make_readme_panels.py
	$(PY) python/scripts/make_hos_tables.py

hw: hw-synth hw-gatesim hw-cycles hw-activity hw-pnr hw-xbar

hw-synth:
	$(HW)/run_hw_synth.py

hw-pnr:
	$(HW)/run_hw_pnr.py

hw-gatesim:
	$(HW)/run_hw_gatesim.py

hw-cycles:
	$(HW)/run_hw_cycles.py

hw-activity:
	$(HW)/run_hw_activity.py

hw-xbar:
	$(HW)/run_hw_xbar_variant.py
