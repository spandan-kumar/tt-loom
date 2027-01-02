# SPDX-License-Identifier: MIT
OUT = ../build/fpga
PNR ?= nextpnr-ecp5
RTL = $(sort $(wildcard ../src/*.v)) board.v
.PHONY: rom bit test
rom:
	python3 rom.py
bit: rom
	yosys -ql $(OUT)/synth.log -p 'read_verilog $(RTL); synth_ecp5 -nobram -top loom_board -json $(OUT)/board.json; write_verilog -noattr -noexpr $(OUT)/mapped.v'
	$(PNR) --85k --package CABGA381 --speed 6 --freq 25 --seed 1 --json $(OUT)/board.json --lpf ulx3s.lpf --textcfg $(OUT)/board.config --report $(OUT)/route.json --log $(OUT)/route.log
	ecppack --compress $(OUT)/board.config $(OUT)/needle.bit

.PHONY: uart full mapped verify
uart: rom
	python3 -m unittest test_watch
	iverilog -g2012 -s uart -o $(OUT)/uart $(RTL) uart.sv
	for ns in 8507 8681 8854; do vvp $(OUT)/uart +period=$$ns || exit 1; done

test: uart
	python3 test_pins.py --csv $(OUT)/frames.csv

full: uart
	python3 test_pins.py --full --csv $(OUT)/frames.csv

mapped: bit
	python3 test_pins.py --mapped --csv $(OUT)/mapped.csv
	ecpunpack $(OUT)/needle.bit $(OUT)/round.config
	grep -Fx '.device LFE5U-85F' $(OUT)/round.config
	ecppack --compress $(OUT)/round.config $(OUT)/round.bit
	cmp $(OUT)/needle.bit $(OUT)/round.bit

verify: full mapped
