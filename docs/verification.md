# Evidence and limits

The [verified build](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172) passed all 41 gate tests. The [replay](https://github.com/spandan-kumar/tt-loom/actions/runs/53327072831) passed the same 41, including both seeded diagnosis cases. The [blind wire challenge](../verification/blind/README.md) is a separate experiment. All 2,816 frames ran on RTL and the embedded model. A 12-frame sample ran on the routed gate netlist. [Check the results](../verification/review/README.md).

The aim is to catch a correct-looking program that puts an edge in the wrong place. The [pin tests](../test/protocols.py) can only touch the Tiny Tapeout interface. They assemble programs, load every nibble over the host bus, interact with the pins and inspect replies. The [boot test](../test/test.py) uses literal words to avoid depending on the assembler.

## Reproduction

See the [quick start](../README.md). The [RTL workflow](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362164) includes the proof harnesses, host tests, blind challenge and cocotb suite. The separate local [Yosys mapping](../tools/map.ys) produces a functional cell netlist without interconnect delays. The test clock period is 25 ns throughout. Tests count cycles, including the USB schedule of 24 cycles per bit. Run USB at 36 MHz for 1.5 Mbit/s.

| Check | Independent observation |
|---|---|
| Boot and adversarial loader | Start an empty image, overflow a 64-word image, wrap the PC, deselect, attempt a live program write, run into an invalid fetch and pop an empty result |
| Random launch sequences | Seed 0x4024 generates eight 62-word programs. Compute pin data and output enables from the requested patterns, directions and masks before assembling. Compare every occupied cycle |
| Backpressure | Seed 0xf1f0. Stop consuming until 26 bytes fill three FIFOs and two working registers, then drain 80 transformed bytes in order |
| UART | Test each transmitted clock. Inject a false start, bad stop and back-to-back frames with 341, 347 and 353 clocks per bit |
| SPI | Check both clock edges and simultaneous MOSI/MISO, four seeded transfers per mode. Drive an external controller against the mode-0 target. Decode the UART-to-SPI bridge on B |
| I²C | Resolve low drives against pull-ups. Assert no active highs. Check address, data, 37-clock stretch, both NACK positions, STOP and stuck-low timeout. In the read test a target supplies two bytes and checks ACK then NACK |
| PS/2 and pulse time | Accelerated PS/2 frames with bad parity and bad stop, then both parity cases. Pulse widths include single clocks and a low-byte rollover |
| Ethernet | Decode differential levels for all 576 bit cells. Check the preamble, delimiter, literal ARP request, padding and little-endian zlib CRC-32. Expected FCS bytes are 51 a7 8d 1c |
| USB | Feed pad state back to the transmitter. Decode NRZI, discard mandatory stuff bits, check every 24-clock cell, two SE0 cells and final J. An independent MSB-first CRC implementation checks polynomial division and the 123456789 vector. Include stuffing at packet end |

The [demo](../demo/index.html) reads captured levels. Rebuild its data with `tools/test.sh && python3 tools/capture.py`. The separate [Python tests](../test/test_tools.py) check assembler errors, the host driver, generated example consistency and launch timing, including a deliberately corrupted program.

## Further protocol checks

[Seeded challenges](shuffle.md) compare a clock-driven fault with a script learned under a different seed. Both tests passed on the local IHP netlist. [Clock diagnosis](period.md) tests a periodic teacher and a counter. [Eight timed replays](trials.md) cover a periodic fault and a stable change. The offline workbench matched Icarus for 1,390,432 clocks. [Counterexample replay in hardware](recall.md) tests a moving boundary and a delayed fault. [Continuous verification](vigil.md) covers delayed changes and stopping in service. [Hidden state](history.md) adds a two-bank program and an independent peripheral. [Active interrogation](query.md) adds a reactive teacher and a second program running on B. [Consensus](consensus.md) checks ambiguous pulses, trailer suppression and a known timing violation. [Input repair](sync.md) adds noisy headers, slot erasures and clean reentry. [Autonomous recovery](recovery.md) exercises one-command recovery and response-table reentry. Two other tests exercise [two firmware peers](live.md) using a four-phase handshake and full-duplex SPI. Earlier additions cover [independent timing errors](skew.md), [tracking](tracking.md), [autonomous calibration](calibration.md), [sensor emulation](field.md) and [counterexample replay](relearn.md).

## What the formal check proves

The [miter](../formal/fifo.v) compares the synthesized circular FIFO with an abstract oldest-first shift register. The [Yosys script](../formal/fifo.ys) exposes the read and write pointers and all eight storage words for this comparison. The invariant checks size, pointer difference modulo 16, both flags, the front byte when valid and **every live byte** at its wrapped physical index.

1. Starting with arbitrary state, a clear must establish the invariant.
2. Given the invariant, every combination of clear, push, pop and eight-bit input must preserve it.

Both SAT queries return no counterexample. Together they establish FIFO refinement for arbitrary trace length after a clear. This includes simultaneous push and pop and the conservative full and empty boundaries. Neither obligation assumes initialized storage. The proof concerns a single FIFO implementation reused six times. It does not prove host timing, forward progress, or the whole engine.

## Physical checks

The [final physical check](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172/job/165128396524) passed. The independent lab comparison matched 126,665 pin connections between routed Verilog and the nominal SPEF, including all 4,839 register clocks. Maximum clock fanout was four. One data net reached the limit of eight. Eight antenna cells protected eight different nets. Each protected net had at most three total loads.

| CMOS5L corner | Setup slack (ns) | Hold slack (ns) | Fanout violations |
|---|---:|---:|---:|
| Fast, 1.32 V, −40 °C | 13.338 | 0.097 | 0 |
| Typical, 1.20 V, 25 °C | 12.582 | 0.273 | 0 |
| Slow, 1.08 V, 125 °C | 11.277 | 0.590 | 0 |

### How a fix made fanout worse

The [reset build](https://github.com/spandan-kumar/tt-loom/actions/runs/53280164866) passed precheck and all 41 gate tests. Two buffers exceeded the library fanout limit of eight in all three reported corners. Each drove eight logic inputs. Antenna protection added three loads to `fanout196/X` and one to `fanout1242/X`. Setup and hold slack remained positive.

The [four-load placement experiment](https://github.com/spandan-kumar/tt-loom/actions/runs/53299456306/job/165089005416) failed with 17 violations at each corner. Sixteen internal clock buffers each drove 16 sinks even though each register cluster contained at most four. The longest routed wire, `net5014` (1,241.79 µm), drove four logic inputs and nine antenna cells. Worst setup and hold slack were still positive at 11.430 ns and 0.098 ns.

The [passing route](https://github.com/spandan-kumar/tt-loom/commit/c14394c87958177553bda9a25e23ddc76c7b38e0) requests 65 µm between clock buffers and 180 µm maximum wire length during placement repair. Spacing addresses internal tree branches. Shorter data paths aim to reduce the number of diodes on any one net. Neither target guarantees the final routed length or fanout. The [placement constraints](../src/pnr.sdc) retain a four-load target. [Signoff](../src/signoff.sdc) keeps the library limit of eight, the 25 ns clock and antenna repair. Run `python3 tools/physical.py path/to/tt_submission` to check the resolved settings, electrical limits and timing at all three corners, final DRC, LVS, antenna and filtered annotation counts.

The new tree uses 2,435 clock buffers, up from 2,185. Utilization rose from 60.14% to 61.09%. The longest non-clock net shrank from 1,241.79 µm to 440.625 µm. Several settings changed together, so this experiment cannot identify which one contributed most.

### What a cold start exposed

The [seeded diagnosis build](https://github.com/spandan-kumar/tt-loom/actions/runs/53256834487) at 248e562 passed layout and precheck. It passed 40 of 41 gate tests. Replaying the routed netlist from cold start reproduced the failure in `echo_test.echo_external` at sample 208. Both enabled outputs were unknown (`00000XX0`) instead of low. The first three chunks had each retained one unknown bit in the shared image, leaving thresholds `000X01`, `001X00` and `101X11`. The standalone local mapping missed this. An unknown in four-state simulation does not establish a silicon failure.

The [reset branch](https://github.com/spandan-kumar/tt-loom/actions/workflows/gds.yaml?query=branch%3Acompetition%2Fecho-reset) clears the whole image on entry and while inactive. A preset captures the old seed on that same edge. The typical-corner estimate before placement is 422,448 µm² in the lab, up from 421,667 µm². The separate mapped test script reports 422,885 µm². These estimates exclude routing.

The [previous clock diagnosis layout](https://github.com/spandan-kumar/tt-loom/actions/runs/53178217489) passed precheck and all 39 gate tests at 9e65203. The [eight-trial build](https://github.com/spandan-kumar/tt-loom/actions/runs/53170609603) passed precheck and all 37 gate tests at 1e472ae. The [previous recovery build](https://github.com/spandan-kumar/tt-loom/actions/runs/53162434546) passed precheck and all 35 gate tests at 1c20f97. The [previous monitoring build](https://github.com/spandan-kumar/tt-loom/actions/runs/53158281788) passed precheck and all 33 gate tests at 3e932d6. The [previous hidden-state layout](https://github.com/spandan-kumar/tt-loom/actions/runs/53097436521) passed precheck and all 31 of its gate tests. The [active interrogation run](https://github.com/spandan-kumar/tt-loom/actions/runs/53094252207) covers 97759c8. The [consensus run](https://github.com/spandan-kumar/tt-loom/actions/runs/53086613880) applies only to the preceding design at c319cc9.

### Previous skew layout

The [Echo layout at bdbafa5](https://github.com/spandan-kumar/tt-loom/actions/runs/50703877810) passed the official GDS, precheck and gate-level jobs with the tests present at that commit. Run `git diff bdbafa5 c9ea4b8 -- src info.yaml` to check physical inputs. The two new peer programs use the same layout. All 24 tests passed on [the previous routed replay](https://github.com/spandan-kumar/tt-loom/actions/runs/52510044394).

### Historical baseline

The [original Tiny Tapeout workflow](https://github.com/spandan-kumar/tt-loom/actions/runs/49093710635) builds the physical design from commit eefa4fb. Verify consistency with `git diff eefa4fb HEAD -- src info.yaml`. The workflow runs gate simulation against the tests present at the build commit. The wider protocol suite was added after starting that build.

The local mapping estimate uses Yosys 0.68+post and the CMOS5L typical 1.20 V, 25 °C library. It reports 12,954 cells and 336,031 µm² before placement. The area excludes clock-tree work, routing and physical-only cells. Use the official run for sign-off.

## AI assistance

OpenAI Codex read the brief, chose the architecture, implemented the RTL, assembler, host driver, programs, tests, proof harness, browser compiler, workbench, demo and write-up, and ran the tools. The same assistant authored the design and its tests. Common misunderstandings can therefore survive both. Independent checks include zlib for Ethernet, a reversed-bit-order USB CRC implementation, pin-level decoders, a separate queue representation, a one-clock timing mutation and cell simulation. There has been no physical board test. In particular these results do not validate pad jitter, metastability margins or compliance with USB or Ethernet electrical specifications.

## Replay an existing layout

Successful GDS builds on the default competition branch trigger a replay. To replay after test-only changes, run the [replay workflow](https://github.com/spandan-kumar/tt-loom/actions/workflows/replay.yaml) with the numeric ID from a successful GDS run. It verifies the source files, hardening configuration and metadata against the layout artifact, feeds that artifact to the official TT gate simulator with the current tests and compares the two captured packet traces byte for byte with RTL. When those checks pass it installs the interactive demo alongside the standard TT layout viewer. An expired artifact requires a new GDS run.
