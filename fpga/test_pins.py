#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Score the FPGA wrapper using only header signals and buttons. Run make rom first."""
import argparse
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
vector = runpy.run_path(str(HERE.parent / "verification/blind/peer/oracle.py"))["vector"]


def expected(index, *, delayed=False, sticky=False):
    """Header sampled on falling clocks. Delay only the reply, never the stimulus."""
    byte = (0xA6 + index) & 255
    variant = (index >> 8) & 3
    pins, oe, out, _ = vector(byte, variant)
    fault = oe.index(12) if delayed else len(pins)
    for t, inputs in enumerate(pins):
        src = t - int(delayed)
        enabled = src >= 0 and oe[src] == 12
        lanes = out[src] if enabled else 0
        yield (2 | inputs << 2 | lanes << 2 | int(enabled) << 6
               | int(sticky or t > fault) << 7)


BENCH = r"""
`timescale 1ns/1ps
module pins;
  reg clk=0;
  reg [2:1] btn=0;
  wire [7:0] gp, led;
  wire ftdi_rxd;
`ifdef MAPPED
  loom_board board(.*);
`else
  loom_board #(.BAUD_DIV(2)) board(.*);
`endif

  integer f, capture, stamp=0, frames=0, clocks=0;
  reg sticky=0, good=0;
  string vectors, csv;
  task tick;
    begin
      #19 clk=1;
      #19;
      if (gp[0] !== 1'b1) $fatal(1,"missing GP clock high");
      #1 clk=0;
      #1;
      if (gp[0] !== 1'b0) $fatal(1,"missing GP clock low");
      if (frames<2) begin
        $fdisplay(capture,"%0d,%02x",stamp,gp);
        stamp=stamp+1;
      end
    end
  endtask

  task quiet;
    if (gp !== {sticky,7'b0}) $fatal(1,"idle GP=%02x sticky=%b",gp,sticky);
  endtask

  // Interrupt either a live reply or the serial image loader. Bounce on release.
  task reset;
    begin
      btn=2'b10;
      repeat (6) tick;
      sticky=0;
      good=0;
      quiet;
      if (led!==0) $fatal(1,"LEDs not cleared");
      btn=0;
      tick;
      btn=2'b10;
      repeat (8) begin tick; quiet; end
      btn=0;
    end
  endtask

  task observe(input integer cut, input integer toggle_at, input late);
    integer count, index, t, waited;
    reg [7:0] want;
    begin
      if ($fscanf(f,"%d%d",index,count)!=2) $fatal(1,"missing vector");
      waited=0;
      while (gp[1]!==1'b1 && waited<40000) begin
        tick;
        if (gp[1]!==1'b1) quiet;
        waited=waited+1;
      end
      if (gp[1]!==1'b1) $fatal(1,"no frame %0d",index);
      for (t=0; t<count; t=t+1) begin
        if (t) tick;
        if ($fscanf(f,"%h",want)!=1) $fatal(1,"short trace");
        if (gp!==want) $fatal(1,"case %0d tick %0d expected GP=%02x got %02x",index,t,want,gp);
        if (led[6:0]!=={good,late,index[4:0]} || (t==0 && led[7]!==sticky))
          $fatal(1,"case %0d tick %0d wrong LED label %02x",index,t,led);
        if (t==toggle_at) btn[1]=~btn[1];
        sticky=want[7];
        clocks=clocks+1;
      end
      if (!cut) begin
        tick;
        quiet;
        frames=frames+1;
        good=!late;
      end
    end
  endtask

  initial begin
    if (!$value$plusargs("vectors=%s", vectors) || !$value$plusargs("csv=%s", csv))
      $fatal(1,"missing paths");
    f=$fopen(vectors,"r");
    capture=$fopen(csv,"w");
    if (!f || !capture) $fatal(1,"missing test files");
    $fdisplay(capture,"tick,gp");
    // No button press at power-on. Observe A6, A7 and optionally the full sweep.
    repeat (CLEAN_COUNT) observe(0,-1,0);
    // Abort midway through an enabled reply, then again during reload.
    reset;
    observe(1,-1,0);
    reset;
    repeat (137) begin tick; quiet; end
    reset;
    // Select late firmware during A6, release in A7. A8 recovers, alarm stays set.
    observe(0,84,0);
    observe(0,124,1);
    observe(0,-1,0);
    reset;
    observe(0,-1,0);
    $display("PASS frames=%0d checked_ticks=%0d",frames,clocks);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="also cover 1,024 frames and wrap")
    parser.add_argument("--csv", type=Path, help="export the first two clean frames")
    parser.add_argument("--mapped", action="store_true", help="use the routed build's synthesis netlist")
    args = parser.parse_args()
    clean = 1025 if args.full else 2
    with tempfile.TemporaryDirectory() as base:
        temp = Path(base)
        ticks = 0
        with (temp / "vectors.txt").open("w") as f:
            def write(index, *, cut=None, **options):
                nonlocal ticks
                trace = list(expected(index, **options))[:cut]
                print(index, len(trace), file=f)
                print(" ".join(f"{x:02x}" for x in trace), file=f)
                ticks += len(trace)

            for i in range(clean):
                write(i)
            write(0, cut=85)
            write(0)
            write(1, delayed=True)
            write(2, sticky=True)
            write(0)
        bench = temp / "pins.sv"
        source = BENCH.replace("CLEAN_COUNT", str(clean))
        inputs = ["board.v", *sorted((HERE.parent / "src").glob("*.v"))]
        if args.mapped:
            lib = Path(subprocess.check_output(["yosys-config", "--datdir"],
                                               text=True).strip()) / "lattice"
            inputs = ["-DMAPPED", "-DNO_INCLUDES", "-I", lib, lib / "cells_sim_ecp5.v", "../build/fpga/mapped.v"]
        bench.write_text(source)
        sim = temp / "sim"
        subprocess.run(["iverilog", "-g2012", "-s", "pins", "-o", sim, *inputs, bench],
                       cwd=HERE, check=True)
        result = subprocess.run(["vvp", sim, f"+vectors={temp/'vectors.txt'}",
                                 f"+csv={temp/'capture.csv'}"],
                                cwd=HERE, text=True, capture_output=True,
                                timeout=600 if args.full or args.mapped else 30)
        report = f"PASS frames={clean+4} checked_ticks={ticks}"
        if result.returncode or report not in result.stdout.splitlines():
            raise SystemExit(result.stdout + result.stderr or "missing result")
        if args.csv:
            shutil.copyfile(temp / "capture.csv", args.csv)
        print(report)


if __name__ == "__main__":
    main()
