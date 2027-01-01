# Loom · two programmable wire engines and a learning responder

[![RTL and formal](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml/badge.svg?branch=competition%2Fecho-period)](https://github.com/spandan-kumar/tt-loom/actions/workflows/test.yaml)
[![Tiny Tapeout](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml/badge.svg?branch=competition%2Fecho-period)](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml?query=branch%3Acompetition%2Fecho-period)

**[Run Loom in your browser](https://spandan-kumar.github.io/tt-loom/demo/live.html)** · [Design](docs/design.md) · [Instruction set](docs/isa.md) · [Examples](examples) · [Evidence and AI disclosure](docs/verification.md) · [Datasheet](docs/info.md)

Loom lets you invent a protocol after fabrication and program both ends of it on the same chip. Each engine has 64 writable instructions, four outputs and access to all eight inputs. The engines share a clock and exchange bytes through FIFOs. They can talk to each other, bridge two buses, or split packet construction and line coding between them.

This is our design for the [Jane Street protocol emulator challenge](https://tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) on Tiny Tapeout IHP CMOS5L, 8×4 tiles. [The earlier layout passed GDS, precheck and gate simulation](https://github.com/spandan-kumar/tt-loom/actions/runs/53097436521). This revision lets Echo learn from a live mistake and test the replacement before reconnecting. Check the badges for this revision.

## Clock or counter?

[Try two devices that agree until trial 33](docs/period.md). Both fail on trials 11 and 22. Echo adds a single clock to a request gap and the two devices finally disagree. It predicts when the clock fault will return, checks that prediction and reports the period over the host bus.

[![One extra clock separates two otherwise identical traces](demo/period.png)](docs/period.md)

## Would you reconnect after seven clean tests?

[Try the intermittent peripheral](docs/trials.md). A single replay lets the same fault back into service. Echo varies the gap between replays and catches it on trial eight. Switch to a stable timing change to see the chip learn the new delays and reconnect.

[![Trial eight catches a missing sample while the client output stays disabled](demo/trials.png)](docs/trials.md)

## Would the new model make the same mistake?

[Try autonomous recovery](docs/recall.md). Move the teacher’s timing boundary and Echo comes back with a corrected model. Switch to a counter that cheats on every 39th request. The counter passes both training rounds. Echo then replays the actual failure with the client output disconnected, catches the same error and refuses service.

[![A private replay while the client output stays disabled](demo/recall.png)](docs/recall.md)

## Teach it, then try to fool it

[Watch Echo stop on the fourth request](docs/vigil.md). Engine A adapts its training sequences from 14 to 38 requests. A bad peripheral can still pass training. Keep the teacher connected and watch A release both outputs when their replies disagree. The monitor takes four clocks to stop, so the first wrong pulse can escape.

[![An early teacher reply shuts down the replica](demo/vigil.png)](docs/vigil.md)

## Same question, different reply

[Discover a peripheral’s hidden state](docs/history.md). Send 7 clocks, then 12, then 7 again. The middle request silently changes the teacher’s bank. Echo learns that transition and both timing boundaries in hardware. Try the faulty teacher to see the full scan catch a change the fast search missed.

[![Two seven-clock requests get different replies from the teacher and its learned copy](demo/history.png)](docs/history.md)

## One chip, two engines, no teacher program on the learner

[Try the active learner](docs/query.md). Engine A sends engine B a series of pulse widths. In 9–10 questions it learns the boundary, delay and duration of two replies. Then both engines answer the same requests. Give the teacher a secret exception at width 7 and see why the optional full scan matters.

[![Echo compares the teacher and its replica](demo/query.png)](docs/query.md)

## Show the chip 39 different messages on the same wire

In [the offline workbench](demo/live.html#consensus), choose **Echo · when to stay silent**. Move the missing gap and compare the sender with the wire. The chip cannot tell which pulse hides two requests. Mode 57 withholds disputed answers. On 94 held-out sensor frames it answered all 3,760 requests. [Try the faster sender that defeats the learned limits](docs/consensus.md).

[![Intended message, wire, internal sample and two output lanes](demo/consensus.png)](docs/consensus.md)

## Delete a pulse and watch the receiver recover

Open [demo/live.html](demo/live.html) locally and choose **Echo · self-healing sync**. Inject 80 bursts into one packet. The old receiver misses all 40 replies. The new one gets all 40. Now erase a complete gap between two marks. Echo skips the damaged pair and keeps the remaining replies aligned. [See how it works and the hidden loss that still fools it](docs/sync.md).

[![Wire, internal sample and response strobes in the synchronization experiment](demo/sync.png)](docs/sync.md)

## Swap the device without telling the chip

[Try autonomous recovery](docs/recovery.md). A bad lesson arrives first. Echo retries on its own, then two devices send identical pulses that require opposite answers. The chip gets all 72 scored marks right. Change the stream to **Limit · three outliers** to see exactly where it fails and when it recovers. For this branch's workbench open [demo/live.html](demo/live.html) locally. The hosted workbench follows the latest deployed layout.

[![Echo recovers after a broken lesson and a change of device](demo/recover.png)](docs/recovery.md)

## Try to break the link

1. Open the [dual-rail experiment](https://spandan-kumar.github.io/tt-loom/demo/live.html#rails) or open [demo/live.html](demo/live.html) offline. A sends hex `96`, low bit first. B acknowledges every bit, reports `96`, then sends `96 XOR A5` back through the link. A reports `33`.
2. In B change `nop @4` to `nop @8` and press **Run**. The gaps stretch and the bytes survive. Now replace B’s `drive 1 1` with `drive 1 0`. A holds the first bit forever waiting for the missing acknowledgement. Click a trace to inspect the instructions.
3. Switch to [two-engine SPI](https://spandan-kumar.github.io/tt-loom/demo/live.html#pair). The same silicon now exchanges two bytes simultaneously on a serial clock. Edit either program, export the binary or [write a protocol from scratch](docs/live.md).

[![Loom workbench showing data rails, acknowledgement and both programs](demo/live.png)](https://spandan-kumar.github.io/tt-loom/demo/live.html)

The workbench executes a model generated from Verilog. The separate [packet viewer](demo/index.html) lets you inspect individual bytes in captured Ethernet and USB waveforms.

## Can the chip learn the timing itself?

[Give Echo a two-clock error](https://spandan-kumar.github.io/tt-loom/demo/live.html#echo). With counter `5D`, all 40 probes get the wrong reply. Select `59` to recover all 40 using the same training frame. Then choose **Limit · ambiguous** to see why even perfect timing measurements cannot always settle the answer.

Echo can take over engine A while B stays programmable. The chip learns pulse timing autonomously. For stateful devices the host probes a resettable peripheral, infers a bounded model and loads a response table. [See the frozen Loom baseline](https://github.com/spandan-kumar/tt-loom/tree/baseline-zero).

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

**[Try preflight](docs/echo.md#test-a-device-before-loading-it)** with `python3 tools/teach.py`. See two devices agree in training, then watch one fail a two-pulse test.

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
