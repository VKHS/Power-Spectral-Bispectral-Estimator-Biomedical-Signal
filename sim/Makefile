# RTL simulation with Icarus Verilog.  Run `make -C sim all` (or one of: cru bfly sq fft psd bsp mc mcb sg st) from anywhere.
# `make -C sim all SIM=verilator` runs the same testbenches in Verilator (5.020 or newer; needs a C++ compiler), a second and
# independent simulator, and `make -C sim agree` then compares the logs of the two line by line: results, cycle counts and traces.
# `make -C sim matrix` runs the PSD and bispectrum top levels for 25 further configurations, `make -C sim segments` with 1, 2, 4
# and 9 segments (both need numpy and scipy).
# The testbenches read sim/vectors/*.mem relative to the repository root, so every run starts there.  All paths are relative:
# the name of the folder may contain spaces.
# Regenerate the vectors and the generated RTL constants with `make -C sim vectors` (needs numpy and scipy).
IV     ?= iverilog
VVP    ?= vvp
PY     ?= python3
IVFLAGS = -g2005 -Wall -Irtl -Isim/vectors
SIM    ?= icarus
VLT    ?= verilator
VLTFLAGS = --binary --timing --language 1364-2005 --timescale 1ns/1ps -Wno-fatal -Wno-lint -Wno-style -Irtl -Isim/vectors
LOGS    = work$(if $(filter verilator,$(SIM)),/verilator)

CRU  := rtl/cru_rom.v rtl/cru_rotate.v
BFLY := rtl/delay_line.v $(CRU) rtl/r8_butterfly.v
FFT  := rtl/ram_1r1w.v $(BFLY) rtl/fft512_mem.v
PSD  := $(FFT) rtl/mag_sq_odd.v rtl/psd_engine.v rtl/bt_psd_top.v
BSP  := $(FFT) rtl/bispectrum_engine.v rtl/bt_bispectrum_top.v
MC   := $(PSD) modelcomposer/hdl/bt_psd_mc.v
MCB  := modelcomposer/hdl/bt_psd_mc_bundle.v
SG   := modelcomposer/hdl/sig_gen.v modelcomposer/hdl/sig_rom.v
ST   := $(MC) $(SG) modelcomposer/hdl/bt_psd_selftest.v

.PHONY: all cru bfly sq fft psd bsp mc mcb sg st matrix segments agree vectors clean
all: cru bfly sq fft psd bsp mc mcb sg st
	@echo "--- summary ---"; grep -h "TB_RESULT" $(foreach t,cru bfly sq fft psd bsp mc mcb sg st,$(LOGS)/$(t).log)

ifeq ($(SIM),verilator)
define run
	@rm -rf $(LOGS)/$(1) && mkdir -p $(LOGS)/$(1)
	cd .. && $(VLT) $(VLTFLAGS) --top-module $(basename $(notdir $(firstword $(2)))) -Mdir sim/$(LOGS)/$(1) -o tb $(2) > sim/$(LOGS)/$(1).build 2>&1 \
	  || { tail -n 20 sim/$(LOGS)/$(1).build; exit 1; }
	cd .. && sim/$(LOGS)/$(1)/tb | tee sim/$(LOGS)/$(1).log
	@grep -q "TB_RESULT: PASS" $(LOGS)/$(1).log
endef
else
define run
	@mkdir -p work
	cd .. && $(IV) $(IVFLAGS) -o sim/work/$(1).vvp $(2) && $(VVP) sim/work/$(1).vvp | tee sim/work/$(1).log
	@grep -q "TB_RESULT: PASS" work/$(1).log
endef
endif

cru:  ; $(call run,cru,tb/tb_cru_rotate.v $(CRU))
bfly: ; $(call run,bfly,tb/tb_r8_butterfly.v $(BFLY))
sq:   ; $(call run,sq,tb/tb_mag_sq_odd.v rtl/mag_sq_odd.v)
fft:  ; $(call run,fft,tb/tb_fft512_mem.v $(FFT))
psd:  ; $(call run,psd,tb/tb_psd_top.v $(PSD))
bsp:  ; $(call run,bsp,tb/tb_bispectrum_top.v $(BSP))
mc:   ; $(call run,mc,tb/tb_bt_psd_mc.v $(MC))
mcb:  ; $(call run,mcb,tb/tb_bt_psd_mc.v $(MCB))
sg:   ; $(call run,sg,tb/tb_sig_gen.v $(SG))
st:   ; $(call run,st,tb/tb_bt_psd_selftest.v $(ST))

matrix:
	cd .. && PYTHONPATH=python $(PY) python/scripts/run_rtl_matrix.py --iverilog $(IV) --vvp $(VVP)

segments:
	cd .. && PYTHONPATH=python $(PY) python/scripts/run_rtl_matrix.py --segments --iverilog $(IV) --vvp $(VVP)

agree:
	@for t in cru bfly sq fft psd bsp mc mcb sg st; do \
	  grep -v '[$$]finish' work/$$t.log > work/$$t.a && grep -v '^- ' work/verilator/$$t.log > work/$$t.b && cmp work/$$t.a work/$$t.b \
	  && echo "$$t: Icarus Verilog and Verilator agree, $$(wc -l < work/$$t.a) lines" || exit 1; done

vectors:
	cd .. && PYTHONPATH=python $(PY) python/scripts/gen_rtl.py && PYTHONPATH=python $(PY) python/scripts/gen_vectors.py

clean:
	rm -rf work
