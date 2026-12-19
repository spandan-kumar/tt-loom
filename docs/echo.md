# Echo · teach one device to impersonate another

[Relearn a changed peripheral and compile its failing test onto engine B](relearn.md).

An input can request a late reply and the very next input can request an earlier one. A program that waits for the first deadline can miss the second request. Echo records a promise to drive a pin on particular future clocks. Two 58-bit shift registers hold all outstanding promises, including overlapping ones. The state transition commits in input order even if replies come out in reverse order. A simultaneous high on the same pin merges by OR. This representation cannot withdraw an earlier promise.

## What learns, what executes

[On-chip calibration](calibration.md) learns a two-class timing boundary. The full four-class model below uses host training.

The Python host conducts active experiments on a resettable device and compiles the observations. The ASIC executes the result. The learner assumes a deterministic two-state device, with four contiguous input-width classes shared between states. Every high pulse of 1 to 63 clocks, separated by at least two low clocks, requests a pulse on A1, A2 or both. The delay from the first low sample is 4 to 31 clocks and the pulse lasts 1 to 31 clocks. State depends on the prior state and width class alone. The class limits and rule table are unknown to the learner.

The learner uses at most 371 short reset queries under those assumptions. It probes equal widths first. If no equal pair exposes a change of state, every width that can distinguish the states leaves the reset state unchanged. This makes a triple x,y,x useful for detecting both orderings of an access width and a distinguishing width. The remaining trials need only neighboring widths and endpoints to cover all pairs of bins. Once a distinguishing width is known, append it after each tested transition to identify the successor state. Merge consecutive equivalent columns and pad redundant cuts to fit the fixed image.

This is bounded identification. Three-state devices, analog timing variation, noisy edges, gap-dependent behavior and arbitrary protocols lie outside this model. Active Mealy machine learning and timed ports have prior art. No priority claim is made.

## Reproduce in a minute

Run these from the repository root with the standard test dependencies installed.

```sh
python3 tools/echo.py examples/specimen.json
tools/test.sh
```

The JSON file contains 131 reset-and-probe observations from an independent, simulation-only banked device in the AI Silicon Lab. It contains only input and output samples. The learner recovers cuts 5, 12 and 47 and eight transitions. The two Echo tests run the result on new traffic, including overlaps. One drives A0 from the test bench. The other loads a second program on B that supplies the questions internally. No host traffic is needed during execution.

For a new device, supply a synchronous callback to `learn.learn_pins(probe)`. Each call resets the target, supplies one input level per clock and returns one byte of output per clock with bit 1 and bit 2 carrying the two responses. The caller must validate sample alignment, output enables and settling. Feed the resulting dict to `echo.commands(profile)`. For each returned seven-bit value c call `chip.cmd(c & 63, c >> 6)` on the Python host driver.

## Pin contract

The normal Loom instruction set is available after reset. Four formerly reserved **seven-bit** host commands select the overlay. Entering destroys A's program and queues. B retains its program and continues to run. Avoid using inter-engine FIFO traffic in this mode.

| Hex | Action |
|---|---|
| 78 | Clear and select external Echo on A0 |
| 7b | Clear and select internal B0 output as Echo stimulus |
| 00–3f | While selected, write a six-bit image chunk. Entries after the 22nd or while running are ignored |
| 79 | Arm only a complete image. Reply bit 6 identifies Echo, bit 5 is prior running state, bits 4..0 are chunk count |
| 7a | Exit, release A1 and A2 and restore the normal A loader |

The 132-bit MSB-first stream begins with two padding zeros. Three six-bit cuts occupy bits 129..112, highest cut first. The remaining eight 14-bit rules start at bit 0 for row 0. Row index is four times current state plus the number of cuts strictly below the measured width. A row holds next state (1 bit), pin mask (2), start (5) and exclusive end (6). Start is delay minus four and end is start plus duration. The host validates ranges. Firmware must not arm malformed images.

The first sampled low edge at F passes through two synchronizer stages. At F+2 the classifier inspects width. At F+3 it reads a transition. At F+4 the mask can first affect a pin. In loopback mode B's registered output is sampled on the next edge, adding one external clock relative to its output change.

[Lab experiment and reproducibility materials](https://github.com/spandan-kumar/ai-silicon-lab/tree/experiment/protocol-forge/experiments/protocol-forge)

## Test a device before loading it

Run `python3 tools/teach.py`. The two demo peripherals answer isolated requests identically. Only one can rearm after two low clocks. The preflight returns a short reproducer with the first wrong pin sample for the other device and withholds the commands.

With tools on your Python path, call `teach.teach(probe, workloads=[[(3, 2), (17, 64)]])`. Supply a callback that resets the isolated target, samples one input bit per clock, checks output enables and returns one byte per clock on bits 1 and 2. Each workload starts at reset with twelve idle clocks, followed by (high width, low gap) pairs and 66 extra low clocks. Include real startup sequences and modes here. Exercise only a target that can safely accept arbitrary test pulses.

The host tests repeated requests, idle gaps, every ordered pair of widths in context, and long mixed bursts. It counts calls and clocks and hashes the observations. Defaults are 30,000 calls and 20 million sampled clocks including reduction. A failure, malformed capture or exhausted budget produces no commands. Only a finite pass produces a load image. A rare hidden command sequence can evade every check. This host option leaves the chip unchanged.
