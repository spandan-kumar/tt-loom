# Needle Pass on ULX3S

Make a working peripheral miss its first deadline by **40 ns**. Hold FIRE1 and the fixture loads a version of the [16-word program](../verification/blind/peer/program.loom) with one extra wait clock. The same controller keeps asking for bits. Release the button to recover. The alarm stays lit until reset.

**Built and simulated, awaiting a physical board.** This targets the ULX3S v3.0.8 with LFE5U-85F-6CABGA381 and a 25 MHz clock. The host and controller live in the FPGA. No external drivers or wiring are needed. [Try the related browser experiment](https://spandan-kumar.github.io/tt-loom/demo/blind.html).

## One USB cable

From the repository root, build with the commands below or use the matching needle.bit. Use the board's US1 data port with other FTDI programmers disconnected, the serial terminal closed and expansion headers free. Confirm the board revision visually and check the detected part before loading.

```sh
openFPGALoader -b ulx3s --detect
# Proceed only with LFE5U-85F, ID 0x41113043
openFPGALoader -b ulx3s build/fpga/needle.bit
```

This loads volatile SRAM. Omit the flash flag. Power cycling restores the previous flash image. See the [ULX3S manual](https://github.com/emard/ulx3s/blob/master/doc/MANUAL.md), [board definition](https://github.com/trabucayre/openFPGALoader/blob/master/src/board.hpp) and [programming guide](https://trabucayre.github.io/openFPGALoader/guide/first-steps.html).

1. LED6 should light after the first passing frame. LED7 should stay off. The five low LEDs count rapidly.
2. Hold **FIRE1**. LED5 indicates the late program. LED7 latches on the first mismatch. LED6 goes out after the failed frame.
3. Release FIRE1. LED6 should return alongside LED7, showing recovery and the earlier failure together. Press **FIRE2** to clear the alarm and restart at A6. Leave the power button alone.

For a guided test, install pyserial 3.5 in a virtual environment, find the US1 port and run the watcher. Use the port name printed on your system.

```sh
python3 -m serial.tools.list_ports -v
python3 fpga/watch.py /dev/ttyUSB0 --challenge
```

Keep FIRE1 released until prompted. The watcher checks 1,024 consecutive reports, then waits up to 30 seconds for a late reply followed by 32 clean frames. It uses the [original oracle](../verification/blind/peer/oracle.py) to check every reported first error during the challenge. It cannot confirm the physical button press. Omit `--challenge` for just the clean sweep. Resetting during the watcher interrupts the stream. Restart the watcher after reset.

A terminal at 115200 8N1 also works. The following simulation selects the late program for just A7.

```text
A6/0 + ---
A7/0 ! 04C
A8/0 + ---
```

The first two fields are the byte and schedule variant. The last field gives the first mismatch in hex. **04C means tick 76**. A6's first request starts at 40 and its answer at 80. A7 requests at 44 but needs a reply at 76. With FIRE1 held, the first driven tick slips to 77. A status-only failure prints 3FF. A loader timeout or wrong image length latches LED7 and stops reports until reset.

## Probe the actual exchange

The [pin file](ulx3s.lpf) follows the [v3.0.8 constraints](https://github.com/emard/ulx3s/blob/v3.0.8/doc/constraints/ulx3s_v20.lpf) and [PCB](https://github.com/emard/ulx3s/blob/v3.0.8/ulx3s.kicad_pcb). Use the default 3.3 V I/O configuration. With power off, connect high-impedance 3.3 V compatible analyzer inputs to J1's **+** pads labelled 0–7 and a separate GND pad. The **−** pads carry other signals. Never connect them to ground. All eight GP pads are outputs.

| GP | Probe |
|---|---|
| 0 | 25 MHz clock, sample on falling edges |
| 1 | Active, including tick 0 and the final idle tail |
| 2, 3 | REQUEST, TURN |
| 4, 5 | Lane 0, lane 1, disabled levels masked to zero |
| 6 | Both lane enables asserted |
| 7 | Latched failure, high one sample after the first bad tick |

Trigger on GP1 rising after FIRE2. Record at least 40 µs per frame at 200 MS/s or faster, including idle samples on each side. For the fault, reset first with FIRE1 held and trigger on GP7 rising with pre-trigger history. The probes are a registered copy of the digital transaction. The controller does not require an external loopback.

## Reproduce the build

Tested with Python 3.14, Icarus Verilog 13, Yosys 0.68, nextpnr-ecp5 0.11.1 and Project Trellis 1.4. For the Python distribution of nextpnr, install `yowasp-nextpnr-ecp5==0.11.1.0.post826` and append `PNR=yowasp-nextpnr-ecp5` to the build command.

```sh
make -C fpga test        # quick RTL, serial and reset tests
make -C fpga -j2 verify  # full sweep, route, mapped smoke test and bitstream round trip
```

The image is `build/fpga/needle.bit`. The [Makefile](Makefile) also has a `bit` target for the build alone. The mapped test uses the Yosys lattice simulation library. We used distributed memory to keep the synthesized design simulatable with that library.

The fixture reloads through the ordinary Tiny Tapeout host interface, checks the committed length, queues one byte and starts A. There is no host traffic during a frame. The schedule ROM holds only input timing and TURN choices. The comparator calculates expected drives from the protocol rules, checks all eight enables and driven bits each tick and polls engine status at the end. It sweeps A6…FF, 00…A5 for each of four schedules, then repeats. Each frame reloads the image chosen at the boundary. A two-stage synchronizer samples the buttons. Contact bounce may change the selected image across adjacent frames.

| Test | Local result |
|---|---|
| RTL, accelerated serial idle time | All 1,024 cases, wrap, reset during reply and reload, delayed program, recovery. 803,541 active ticks including extra cases |
| Mapped ECP5 cells at default divider | Six complete frames plus one interrupted reply, 4,797 active ticks |
| Independent UART receiver | Correct clean, delayed and recovered lines at 8,507, 8,681 and 8,854 ns per bit |
| Routed build | 4,665 TRELLIS_COMB and 450 TRELLIS_FF. Estimated 88.49 MHz against a 25 MHz constraint |

The first wrapper compared pre-edge outputs with current inputs. The external test caught a missing drive at A6 tick 80. The corrected design presents the input before the edge and captures it alongside the corresponding post-edge output. [The pin test](test_pins.py) reads only external signals and compares them with the locked protocol model.

The RTL in `src/` is unchanged. Synthesis can remove logic unreachable from the fixture, including unused operating modes. This demonstrates one reactive program on engine A. Echo learning, external device timing, analog behavior and the fabricated ASIC require separate tests. The mapped simulation is functional and the routed clock estimate comes from static timing analysis.
