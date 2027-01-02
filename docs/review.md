# A protocol invented after the RTL froze

[Try the experiment](https://spandan-kumar.github.io/tt-loom/demo/blind.html) · [Inspect the routed chip](https://gds-viewer.tinytapeout.com/?pdk=ihp-sg13cmos5l&model=https%3A%2F%2Fspandan-kumar.github.io%2Ftt-loom%2Ftinytapeout.oas) · [Reproduce the checks](../verification/review/README.md)

We wanted to know what someone could build on Loom once the cost of adding another instruction was a new tapeout. We froze the Verilog, assembler and instruction manual. Three AI agents invented protocols. Three fresh agents each received one rule sheet and the public programming tools. We locked their first programs before giving them any RTL feedback.

All three programs worked. The most interesting one fits in **16 words**.

## Ask later, answer earlier

[Needle Pass](../verification/blind/peer/spec.md) is a made-up bus. A controller requests the bits of a byte one at a time, low bit first. Each reply starts on the lane selected by the next bit. If the controller raises TURN, the reply crosses to the other lane halfway through. The *finishing* lane decides when the reply must *start*. Exit on lane 0 and the device must answer after 32 clocks. Exit on lane 1 and it must wait 40.

[Open the scope](https://spandan-kumar.github.io/tt-loom/demo/blind.html) with the default byte `A6`. Press **Delay one tick**. The reply still carries the right data, but at clock 80 the device should already own both wires. The red marker finds the first missing enable. Restore the program and flip the rightmost bit to get `A7`.

[![Schedule A. For A6 the request starts at 40 and the reply at 80. For A7 they start at 44 and 76.](../verification/review/first-reply.svg)](https://spandan-kumar.github.io/tt-loom/demo/blind.html)

Schedule A varies the requests with the byte. Both first requests have TURN high. Changing the low bit moves the request four clocks later and cuts the required delay by eight. The answer starts **four clocks earlier**. The diagram comes from the [reference generator](../verification/blind/peer/oracle.py). The scope runs a model generated from the Verilog.

Here is the part of the [program](../verification/blind/peer/program.loom) that crosses lanes.

```text
turn:
    br !bit late_turn
change:
    drive 0xC 0x4 0xC @8
    lsb   0xC 0x8 0xC @7
    br always release
late_turn:
    br always change @8
```

The input synchronizer takes two clocks. A successful `wait` occupies 28, then the TURN test and the bit test take one each. That accounts for 32. A zero bit takes the extra eight-clock branch. Both launches enable pins 2 and 3. The last operand, `0xC`, flips both levels when the data bit is one. Only `lsb` consumes that bit. **Why seven clocks on the second launch?** The return branch takes the eighth while the pins hold their levels. The next instruction releases both pins.

## What a second engine buys

Each engine has 64 writable 24-bit instructions. Both can see all eight synchronized pins. Each owns four outputs and their enables. Two eight-byte queues carry bytes in opposite directions. A stalled engine gives up its own issue slots while its peer keeps running. The [architecture diagram](design.md) shows how the host loads programs and where backpressure reaches the wires.

At 40 MHz, a 10 Mbit/s Ethernet bit has just four clocks. A builds the two Manchester halves. On the last bit of a byte it shifts and updates the checksum on clock 30, then branches and takes the next byte on clock 31. B supplies the frame body. Missing that deadline would stretch a bit on the wire. [Inspect all 32 clocks](design.md#four-clocks-per-bit) or [decode the captured frame](https://spandan-kumar.github.io/tt-loom/demo/index.html).

With different programs the same pair [bridges UART to SPI](../examples/bridge_a.loom) or emits a low-speed USB DATA0 packet at a 36 MHz chip clock. The [I²C controller](../examples/i2c_read.loom) uses output enables to release the bus and waits through clock stretching. Ethernet and USB demonstrations cover digital packet generation. Both need external electrical interfaces. Neither is a complete network stack.

## When the manual is missing

The three new protocols used hand-specified rules and AI-written assembly. **Echo** answers a narrower question in hardware. Can engine A learn a pulse responder from examples, then notice when it stops matching? Engine B can run the original responder. A only sees what comes back on the wire.

1. [Teach A with B](https://spandan-kumar.github.io/tt-loom/demo/live.html#query). Select **Exception at 7**. A boundary search can fit all its observations and still be wrong at width 7. Run **Search + full scan** to expose the contradiction before A answers clients.
2. [Try a teacher that memorized the test](https://spandan-kumar.github.io/tt-loom/demo/live.html#shuffle). Under **Recorded script**, replay `A35`. The controller infers a fault every eleven clocks. Switch to `A25` and run again. On trial 27 the script misses a sample, invalidating the diagnosis.

Across [4,096 schedules](shuffle.md) for that fixture, the script matched one and the periodic model matched all. A teacher tracking elapsed time can still agree on every observed word and change on the next. A diagnosis after a mismatch keeps the client disconnected. The [limits of the test](shuffle.md) matter as much as the successful diagnosis.

## What we checked

| Question | Observation | Remaining limit |
|---|---|---|
| Can fresh programmers use the ISA? | [Three first submissions](../verification/blind/README.md) used 16, 28 and 16 words. RTL matched all 2,816 frames and 2,227,850 observed clocks. | Same AI model, separate instructions and folders on a shared machine. No human usability study. |
| Does the demo tell the same story? | [Every embedded case](../verification/review/demo.mjs) reproduced the locked program and trace hashes from the external-pin test. | The browser model is two-state. It cannot expose every initialization error. |
| Can a passing test miss a bug? | In Shuttle-8, clear all bits, select Clean A and break fault reporting. Repeating the zero reading also returns the expected zero mask. Switch to Single fault to see `00 00` where `00 01` is required. | Some inputs hide errors even with perfect pin timing. |
| Does it survive implementation? | [41 gate tests](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172) passed and [all 41 passed again](https://github.com/spandan-kumar/tt-loom/actions/runs/53327072831). A separate 12-frame blind sample passed on the routed netlist and rejected all three damaged images. | Functional gate simulations, separate static timing analysis, no fabricated chip measurements. |

The first version of our blind checker misread the host-input-empty bit. We fixed the checker and kept the three submissions unchanged. A separate gate failure exposed uninitialized threshold bits. We changed reset behavior and retested from cold start. Later, a placement change increased the number of overloaded nets from two to seventeen. The [physical report](verification.md#physical-checks) explains why the clock tree needed its own fix.

OpenAI Codex developed the design, tools, tests and write-up. The [verification notes](verification.md#ai-assistance) describe shared assumptions and independent checks. The [commit sequence](../verification/blind/README.md#how-blind-was-it) records what was frozen at each stage.
