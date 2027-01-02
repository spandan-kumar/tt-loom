# Loom · two programmable wire engines and a learning responder

[![RTL and formal](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml/badge.svg?branch=competition%2Fecho-closure)](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml)
[![Tiny Tapeout](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml/badge.svg?branch=competition%2Fecho-closure)](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml?query=branch%3Acompetition%2Fecho-closure)

**[Read the competition write-up](docs/review.md)** · [Run the FPGA demo](fpga/README.md) · [Try an unseen bus](https://spandan-kumar.github.io/tt-loom/demo/blind.html) · [Program both engines](https://spandan-kumar.github.io/tt-loom/demo/live.html) · [Inspect the layout](https://gds-viewer.tinytapeout.com/?pdk=ihp-sg13cmos5l&model=https%3A%2F%2Fspandan-kumar.github.io%2Ftt-loom%2Ftinytapeout.oas)

Loom is a programmable protocol emulator for the [Jane Street Tiny Tapeout challenge](https://tinytapeout.com/competitions/jane-street-tt-protocol-emulator/). Two engines share a clock, observe all eight pins and exchange bytes through queues. Each has 64 writable instructions and four outputs. Load one pair of programs to send an Ethernet frame, another to bridge UART to SPI, or write a protocol that did not exist when the hardware was designed.

## Can a new programmer use a frozen chip?

We froze the RTL, then asked three AI agents to invent protocols and three others to write assembly from the public manual. All three first programs passed **2,816 frames** on RTL. [Read the rules, programs and limits](verification/blind/README.md).

[![First reply in Needle Pass. Changing A6 to A7 moves the first request four clocks later and the answer four clocks earlier.](verification/review/first-reply.svg)](https://spandan-kumar.github.io/tt-loom/demo/blind.html)

[Open Needle Pass](https://spandan-kumar.github.io/tt-loom/demo/blind.html). Press **Delay one tick** to catch the first missing edge at clock 80. Restore the program and flip the rightmost bit. Why does a later request get an earlier reply? [Walk through the 16 instructions](docs/review.md#ask-later-answer-earlier).

## Verified build

[Revision c14394c](https://github.com/spandan-kumar/tt-loom/tree/c14394c87958177553bda9a25e23ddc76c7b38e0) fits 8×4 Tiny Tapeout IHP CMOS5L tiles. [Layout, precheck and 41 gate tests passed](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172). The [replay](https://github.com/spandan-kumar/tt-loom/actions/runs/53327072831) passed all 41 again. Fanout violations fell from 17 to zero at all three corners. Worst setup and hold slack at 40 MHz were +11.277 ns and +0.097 ns. These are pre-silicon results.

This branch adds the review guide, checks and a standalone ULX3S fixture. The badges track the hardware branch. [Compare this checkout to the build](verification/review/README.md) · [Architecture](docs/design.md) · [ISA](docs/isa.md) · [Examples](examples) · [Verification and AI disclosure](docs/verification.md) · [Datasheet](docs/info.md)

## Try to break the link

1. Open the [dual-rail experiment](https://spandan-kumar.github.io/tt-loom/demo/live.html#rails) or open [demo/live.html](demo/live.html) offline. A sends hex `96`, low bit first. B acknowledges every bit, reports `96`, then sends `96 XOR A5` back through the link. A reports `33`.
2. In B change `nop @4` to `nop @8` and press **Run**. The gaps stretch and the bytes survive. Now replace B’s `drive 1 1` with `drive 1 0`. A holds the first bit forever waiting for the missing acknowledgement. Click a trace to inspect the instructions.
3. Switch to [two-engine SPI](https://spandan-kumar.github.io/tt-loom/demo/live.html#pair). The same silicon now exchanges two bytes simultaneously on a serial clock. Edit either program, export the binary or [write a protocol from scratch](docs/live.md).

[![Loom workbench showing data rails, acknowledgement and both programs](demo/live.png)](https://spandan-kumar.github.io/tt-loom/demo/live.html)

The workbench executes a model generated from Verilog. The separate [packet viewer](demo/index.html) lets you inspect individual bytes in captured Ethernet and USB waveforms.

## What fits in a clock?

A 10 Mbit/s Manchester transmitter at 40 MHz gets four clocks per bit. On the last bit of each byte, it also has to finish the checksum update, branch and take the next byte. [Walk through all 32 clocks](docs/design.md#four-clocks-per-bit) to see how one instruction can launch an edge, shift data and update a polynomial register. The other engine builds the packet. For [USB](examples/usb_a.loom), the program instead inserts a zero after six ones without consuming another data bit.

| Try a different problem | What changes |
|---|---|
| [Bridge UART to SPI](examples/bridge_a.loom) | A qualifies the asynchronous start bit and sends a byte to [B](examples/bridge_b.loom). B owns the serial clock. |
| [Read an I²C device](examples/i2c_read.loom) | Program pin enables to release open-drain lines. Wait for clock stretching and NACK the final byte. |
| [Replay a recorded humidity sensor](docs/field.md) | Compile a capture into a transmitter on B. Echo learns to read it on A. |
| [Start with one symbol](docs/isa.md#how-to-draw-one-symbol) | Decide which pins change, how the data bit affects them and how long each level lasts. |

See [all demonstrated protocols and their limits](#demonstrations).

## What if there is no protocol manual?

Echo can take over engine A while B stays programmable. It can learn a restricted pulse-response model from a connected device, compare replies in service and privately replay a failed request sequence before reconnecting.

[Try the recorded script experiment](docs/shuffle.md). A peripheral has memorized a test for an eleven-clock fault. Change one bit of the challenge and the device gives itself away on trial 27. Switch to a phase follower and see what can still fool the chip.

[![An unexpected missing sample in a private challenge](demo/shuffle.png)](docs/shuffle.md)

[Browse the learning experiments](GALLERY.md) · [Read the verification notes](docs/verification.md) · [Inspect the original baseline](https://github.com/spandan-kumar/tt-loom/tree/baseline-zero)

## Reproduce the results

Use Python 3.11 or 3.12, GNU Make, Icarus Verilog 13, Yosys, Node.js 20+ and Verilator. The assembler uses only the Python standard library.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
python tools/loom.py examples/uart_tx.loom -o uart.bin
python -m unittest discover -s test -p test_tools.py
tools/test.sh
python tools/capture.py
python live/check.py
yosys formal/fifo.ys
python formal/calibration.py
python formal/skew.py
python formal/recover.py
python formal/resync.py
python formal/consensus.py
python formal/query.py
python formal/history.py
python formal/vigil.py
python formal/recall.py
python formal/trials.py
python formal/period.py
python formal/shuffle.py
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
| rails_a + rails_b | A0 zero, A1 one, B0 acknowledge. Queue a byte on A | Four-phase handshake, transformed reply via FIFO |
| spi_pair + spi_target | A0 MOSI, A1 SCK, A2 select, B3 MISO. Queue a byte on each | Two firmware peers exchange bytes |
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
