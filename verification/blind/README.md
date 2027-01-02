# Could Loom speak a bus invented tomorrow?

We froze the hardware. Three agents each invented a wire protocol and wrote a reference generator. Three fresh agents each got one rule sheet, the [ISA](../../docs/isa.md) and the assembler. Could they program one 64-word engine without seeing the RTL or getting a single simulation result?

All three first programs passed on the frozen RTL. Try the [live challenge](https://spandan-kumar.github.io/tt-loom/demo/blind.html) or run the [offline challenge](../../demo/blind.html) by downloading the HTML file and opening it in a browser. No server or build tools needed.

[![Needle Pass at clock 80, the first reply](preview.png)](https://spandan-kumar.github.io/tt-loom/demo/blind.html)

Leave **Needle Pass** on byte `A6`, schedule A. The first request arrives at clock 40. The low bit is zero and TURN is high, so the reply must start on lane 0 at clock 80, cross to lane 1 at 88 and release both at 96. Press **Delay one tick**. The test catches the missing enable at clock 80, even though the payload never changed. Restore the program and flip the rightmost bit to see why the first reply now starts earlier.

## What ran

| Rule sheet and reference | Program | Words | Frames | Observed clocks |
|---|---|---:|---:|---:|
| [Counterlace 8](tx/spec.md) · [reference](tx/oracle.py) | [Transmit pulse pairs on opposing rails](tx/program.loom) | 16 | 256 | 218,112 |
| [Shuttle-8](rx/spec.md) · [reference](rx/oracle.py) | [Recover a reading and locate corrupted echoes](rx/program.loom) | 28 | 1,280 | 1,010,546 |
| [Needle Pass](peer/spec.md) · [reference](peer/oracle.py) | [Answer requests with data-dependent delay and lane switching](peer/program.loom) | 16 | 1,280 | 999,192 |
| Total | | | **2,816** | **2,227,850** |

Each program loads once through the host pins. TX and peer take one byte before each frame. RX gets no host data. The host stays silent from launch through the idle tail. The [testbench](bench.sv) compares all eight output enables and values on every observed clock, including disabled values. It checks status at the first subsequent poll, drains the exact result bytes and checks for unused input. The count excludes host setup and polling.

Each role sees all 256 octets. For RX and peer each octet runs on four authored schedules and one extra [boundary case](run.py) that uses extreme gaps and cycles through all 256 fault or TURN masks across the sweep. This pairs each byte with one extra mask. It does not cover every byte and mask combination.

## Replay from the repository root

Use Python 3.11+, Icarus Verilog and, for the browser checks, Node.js.

```sh
python3 verification/blind/run.py --sample --controls
python3 verification/blind/run.py --controls
python3 verification/blind/bundle --check
node verification/blind/smoke.mjs
```

The small run covers four frames per program. The full run prints counts and hashes of the assembled images and input files containing the expected traces. Both runs also test three bad programs on the small set. The transmitter starts one tick late, the receiver repeats the reading in place of the fault mask, and the peer answers one tick late. Expect the checker to reject all three. The browser runs a [model generated from the Verilog](../../live) against the same vectors. Its smoke test samples 44 cases plus the three faults.

A separate functional gate simulation on the [passing layout](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172) matched all 9,797 clocks in the 12-frame sample and rejected all three bad programs at the same first failures as RTL. The [full demo comparison](../review/README.md) covers all 2,816 cases in the embedded model. To repeat it, extract that build with its sibling `src` and `tt_submission` folders intact. Pass `--sample --controls --submission path/to/tt_submission --cells path/to/models` to the runner. It checks the RTL, PDK version and IHP model hashes against [the freeze](freeze.json). This is digital simulation without back-annotated delays or board measurements.

## How blind was it?

1. [Freeze the RTL, ISA and assembler](https://github.com/spandan-kumar/tt-loom/commit/d50b3184bbcf96cb3d6fedbefc7c41fdc60b9351). The runner checks their hashes. Use this branch to reproduce the round after the design evolves.
2. [Record the three rules and generators](https://github.com/spandan-kumar/tt-loom/commit/1b859446d19564d0d9f772352ae18c61ab27f8b0). Authors got pin, time and workload budgets. Firmware writers received only their rule sheet and public programming tools. All six were fresh sessions of the same AI model. Separate folders and instructions provided the separation. They shared a machine and had no enforced access barrier.
3. [Lock the first programs and design notes](https://github.com/spandan-kumar/tt-loom/commit/550f742a29d6d5c4ebe42d8cc4fb80c60c55aeb5) before RTL feedback. The first scoring attempt incorrectly reported an unused byte on TX. The checker read bit 3 of status command `37` instead of bit 2. We corrected the checker and reran the same sealed programs.

This tests programming by new readers on three bounded, invented tasks. The agents wrote the assembly. Echo did not infer these programs. The result leaves open how well a human would do, how far the timing can be pushed and how a physical peripheral would behave.
