# Loom Echo · teach a chip by probing another

**[When both edges move](docs/skew.md)**

Two sensors teach the same old counter values and then demand opposite replies. Echo can now tell them apart. One frame trains the chip to handle independent errors of three clocks on the low and one on the high under the [timing model](docs/skew.md#what-the-guarantee-covers). [Try the proof](formal/skew.py) with `python3 formal/skew.py` and the pin test with `tools/test.sh COCOTB_TEST_FILTER=skew`.

**[Two identical pulses, opposite answers](docs/tracking.md)**

Send one command and a training frame. Then change speed on every bit. A 32-clock high following a 64-clock low fires A1. The same high following a 24-clock low fires A2. Echo learns the split and measures each new symbol against its own low interval. [Run the pin test](test/echo_test.py) with `tools/test.sh COCOTB_TEST_FILTER=tracking`.

**[One frame teaches the chip](docs/calibration.md)**

Send one command, then leave the host idle. Echo learns a pulse-width boundary from 40 unlabeled requests. The next frame drives two output lanes or a programmable response table. The [pin test](test/echo_test.py) trains on a recorded AM2302 reply and reads a DHT11 payload.

[Run the calibration proof](docs/calibration.md#what-is-proved) with `python3 formal/calibration.py`. Six Yosys checks cover arbitrary pulse order, minimum support and timing margin.

**[Turn a real sensor capture into a working emulator](docs/field.md)** · [Offline scope](demo/field.html)

One recording teaches Loom to play a humidity sensor on engine B and read the result with Echo. All five bytes fit on the chip before playback. Run `python3 tools/sensor.py` or open `demo/field.html` after cloning. The lab tested the same learned threshold on 94 further recorded frames.

[![Sensor capture and simulated engine B pins](demo/field.png)](docs/field.md)

**[Watch Echo correct a missing state transition](docs/relearn.md)** · [Pin replay](demo/repair.html) · [Generated test program](examples/repair.loom)

Two writes exposed a protocol change. The host learned the new behavior and compiled the failure into a 14-instruction regression test. Engine B asks the questions and displays the reference. Echo answers from its new image. Run `python3 tools/selftest.py` or open `demo/repair.html` after cloning to compare both simulations.

**Try it without examples.** Run `python3 tools/selftest.py --no-examples`. Given only the old profile and access to resettable pins, the host discovers which two writes and read expose the change. [Why pairs miss it and 63 extra checks suffice under the two-state model](docs/relearn.md#take-the-usage-examples-away).

**[Try the learned peripheral demo](docs/echo.md)** · [Frozen baseline zero](https://github.com/spandan-kumar/tt-loom/tree/baseline-zero)

**[Try preflight](docs/echo.md#test-a-device-before-loading-it)** with `python3 tools/teach.py`. See two devices agree in training, then watch one fail a two-pulse test.

This experimental branch adds a pulse-response scheduler. Probe a resettable device through pins, infer a bounded state machine on the host and load 22 chunks into the chip. One engine schedules overlapping replies while the other remains programmable. The normal dual-engine personality remains available after reset.

## Original Loom architecture

[![RTL and formal](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml/badge.svg?branch=competition%2Fecho-skew)](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml)
[![Tiny Tapeout](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml/badge.svg?branch=competition%2Fecho-skew)](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml)

**[Design story](docs/design.md)** · [Instruction set and host bus](docs/isa.md) · [Example programs](examples) · [Verification](docs/verification.md) · [Datasheet](docs/info.md)

Give Loom two programs and a clock. One program can decide what to say while the other puts each edge on the wire. For a different job, one can listen to a UART and forward bytes to the other, which translates them to SPI without host intervention.

This is an entry for the [Jane Street protocol emulator challenge](https://tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) on Tiny Tapeout IHP CMOS5L, 8×4 tiles. Both engines have the same RTL. There are no protocol selectors.

![Ethernet start delimiter from the pin simulation](demo/preview.png)

Open [demo/index.html](demo/index.html) locally after cloning. Pick any of 72 Ethernet bytes or eight USB bytes. The plots use recorded RTL samples. Select USB byte 2 to see where the serializer inserted an extra bit.

The skew branch changes RTL. Its physical results are tracked by the GDS badge above. The [earlier physical build](https://github.com/spandan-kumar/tt-loom/actions/runs/50668506478) covers the tracking design.


## Reproduce the results

Use Python 3.11 or 3.12, GNU Make, Icarus Verilog 13, Yosys and Verilator. The assembler uses only the Python standard library.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
python tools/loom.py examples/uart_tx.loom -o uart.bin
python -m unittest discover -s test -p test_tools.py
tools/test.sh
python tools/capture.py
yosys formal/fifo.ys
verilator --lint-only -Wall -Wno-DECLFILENAME src/*.v
tools/mapped.sh
```

The last command downloads IHP cell models and a typical-corner Liberty file into build/. It runs a separate synthesis and functional simulation. For the official flow use [GDS](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml). It runs on changes to RTL, hardening configuration or info.yaml and can also be dispatched manually.

## Try a program

[tools/host.py](tools/host.py) works with MicroPython or CPython. Provide two callbacks to write the board's eight dedicated inputs and read its eight dedicated outputs. Leave all eight bidirectional pins free for the protocol. Hold ui_in low during reset. After selection and reset, a typical host sequence is

```python
from host import Loom
chip = Loom(write_ui_byte, read_uo_byte)
with open("uart.bin", "rb") as f:
    chip.load(f.read())
assert chip.send(0x96)
chip.start(0)
```

Capture A0 at a 40 MHz chip clock. Expect an idle high, a start bit, 0x96 low bit first and a high stop bit. Each bit lasts 347 clocks. For paired examples, load the two binaries with lane arguments 0 and 1, preload any required data and call `chip.start()` without a lane. Reload both engines after reset or deselection.

## Demonstrations

All rates below are calculated from tested clock counts. Use 40 MHz except for USB. These are digital simulations. USB and Ethernet require suitable external physical interfaces for electrical use.

| Program under examples/ | Pins and prerequisites | Scope |
|---|---|---|
| uart_tx, uart_rx | A0 | 115,274 baud, 8N1. RX checks start and stop |
| spi0 through spi3 | A0 MOSI, A1 SCK, A2 CS#, A3 MISO | 2 MHz full duplex, one byte per select |
| spi_target | Same wiring, response queued first | Mode 0 target, one byte per select, tested at 2 MHz |
| bridge_a + bridge_b | UART on A0, SPI on B0–B3 | Hardware UART-to-mode-0 bridge. SPI replies reach host queue B |
| i2c | A0 SDA, A1 SCL, pull-ups. Queue wire address and data | 400 kHz write, ACK, NACK, clock stretching and timeout |
| i2c_read | Same wiring. Queue wire address with read bit | 100 kHz read, two bytes then status. Final byte receives NACK |
| ps2 | A0 data, A1 clock | Receive with odd parity and stop validation |
| pulse | A0 | High time in clocks, subtract-one encoding, 16-bit wrap |
| manchester_a + arp_b | A0 and A1 | 10 Mbit/s Manchester ARP frame, preamble through computed FCS |
| usb_a + usb_b | A0 D−, A1 D+, read back A0. Queue four payload bytes on B | 36 MHz clock, 1.5 Mbit/s DATA0, stuffing, CRC-16 and EOP |

Original Loom sources use [MIT](LICENSE-MIT). The [Tiny Tapeout template](https://github.com/TinyTapeout/ttihp-verilog-template/tree/3b87b05) and its modified scaffolding retain [Apache 2.0](LICENSE). The template's project metadata, clock, workflows, test bench, makefile and documentation have been adapted for Loom.
