# A failing experiment becomes a chip program

[Open the pin replay after cloning](../demo/repair.html) · [Generated assembly](../examples/repair.loom) · [Echo instruction format](echo.md)

A device revision changes the meaning of a write. A pulse lasting 47 clocks used to **set** a flag. Now it **toggles** the flag. A one-clock read reports the flag and clears it. Write once and read, and the old program looks correct. Write twice and read, and ten output samples disagree.

Loom turns that disagreement into a program for its other engine. Engine B plays the requests on B0 and a recorded reference on B1 and B2. Echo sees B0 alone and independently generates A1 and A2. An observer can compare both pairs of pins while the host stays idle. The same 14 instructions test the old and new images. **One bit changes in Echo's loaded image.**

## Run it

From the repository root, run the host experiment with Python 3.11 or later. No packages are required for this part.

```sh
python3 tools/selftest.py
python3 tools/loom.py examples/repair.loom
```

The first command prints both images, the minimized discrepancies and a rejection for a four-state counter. Add `--out my-test.loom` to write a new copy of the engine B program. For the simulated pin comparison, install the test environment described in the [README](../README.md) and run

```sh
tools/test.sh
python3 tools/capture.py
git diff --exit-code -- demo/repair.html demo/traces.js
```

The [loopback test](../test/echo_test.py) loads the two engines via their ordinary external command port. It compares every output byte and enable mask while the replay runs. It requires a mismatch with the old program, then zero mismatches with the new one. The offline viewer shows those recorded samples. The teacher is a synthetic Python peripheral. The ASIC executes the learned image. Neither the teacher nor the learning algorithm is built into the silicon.

## How a failure changes the model

The host starts from an existing profile. Each experiment resets the teacher. A word consists of pairs of low clocks **before** a request and high clocks **during** the request. Words end with 192 idle samples. Samples and clocks are numbered from zero.

| Round | What the learner tried | Evidence |
|---|---|---|
| 1 | Replay the prior two-state model | A shortened word with widths 47, 47, 1 fails at sample 144 |
| 2 | Rebuild the simplest table that fits isolated requests | Widths 47, 1 fail at sample 82. The final read distinguishes reset from the state after one write |
| 3 | Split histories using that read and learn each successor | All retained and new traces agree. The host emits 22 six-bit chunks between enter and arm |

The starting model has no claim on future samples. After finding a mismatch, the host repeats the query and tries deleting blocks until no single request can be dropped. It repeats the reduced input, then spaces requests apart to separate hidden state from overlap. If the spaced replies fit but the original timed trace fails, a width-only correction cannot explain this evidence.

For a wrong settled reply, replace successive prefixes of the failing input with the model's representative paths. Where that substitution changes the reply, two histories merged by the current table have different futures. The remaining suffix distinguishes them. The host uses this suffix to classify successor states for all 63 widths and repeats until the table is closed. This is a bounded application of active Mealy machine learning. The same idea can be used with more storage in the lab.

Each round starts by checking previously collected observations from the current device revision. A repeated table, an unstable response, too many states or width regions, a malformed capture or a depleted budget prevents command emission. Attempts default to at most 12 rounds, 30,000 resets and 20 million samples. This demo used 12,921 resets and 5,689,623 clocks. A fresh fit with [learn_pins](../tools/learn.py) is much cheaper under its original model assumptions. The extra work here tests the revised behavior, searches for exceptions and leaves a reproducible explanation of the change.

## Take the usage examples away

Run `python3 tools/selftest.py --no-examples`. The host still has the prior profile. With no sample transactions it discovers **47, 47, 1** by itself. The repair takes 4,494 resets and produces the same new image. This time every gap is 64 clocks, so the first error is at sample 293 and the generated test takes 479 clocks. The interactive replay above uses the shorter workload gaps.

Why would all 3,969 ordered pairs miss the change? A second write changes the flag silently. Only a later read reveals its value. The host finds a request A that reaches the second state and a read R whose reply distinguishes the states. It asks **A, x, R** for each of the 63 possible widths x. The read reveals the destination of every transition out of that second state.

### Where the argument holds

Assume reliable reset, deterministic behavior, at most two reachable states and one fixed additive reply per state and width. With 64 idle clocks the replies finish before the next input. Under these assumptions agreement on the pairs and the extra triples implies agreement on arbitrarily long words.

- If the candidate has one observable state, every reachable teacher state is at most one step from reset. The pairs test every reply from each such state.
- Otherwise the read from reset and the read after A differ. A matching teacher must therefore have two distinct states. The read identifies which one it occupies. The pairs test every reply and successor from reset. The triples do the same from the other state. Induction then gives identical replies, including their masks, delays and durations. With additive scheduling, combining these replies at shorter gaps preserves agreement.

[The host test](../test/test_tools.py) also compares all 65,536 ordered pairs of two-state machines with two inputs and two output values against an independent reachable-state traversal. Pairs alone miss 432 inequivalent comparisons. The extra probes close all 432 on that small alphabet.

The assumptions matter. A four-state counter can imitate the toggle through every triple. The host also repeats A three through sixteen times before reading. This catches the demo counter and withholds the image. Longer histories can still defeat a finite search. Usage examples remain useful for devices with exceptions tied to a particular sequence or gap.

## Bring another device

Call `relearn.relearn(probe, prior_profile, seeds)` from [tools](../tools/relearn.py). Each call to `probe` must reset the device, apply the supplied bit list and return one byte per tick with only the two reply bits set. The caller is responsible for alignment and electrical checks. Use only devices safe to exercise with arbitrary inputs. Supply up to five usage words with one to eight requests each, gaps from 2 to 127 and widths from 1 to 63. This differs from the older preflight API, which places the gap after the request.

A finite pass includes an external-input image by default. For an internal regression test, pass the failing word and its observed response to `selftest.compile_test`. It converts transitions on three pins into timed drive instructions and rejects programs exceeding the 64-word memory. On a reset board use `selftest.start(chip, source, profile)` with [host.Loom](../tools/host.py). Keep the protocol pins free of other drivers. During playback expect an output-enable mask of 0x76. Only the reference stream is delayed by one clock to account for internal sampling of B0. The first mismatch therefore appears at replay clock 145. Observe the comparison externally. The chip has no built-in pass indicator.

## Scope and AI assistance

The host probes workload variations including substitutions, two simultaneous one-clock edits, history splices and repeated blocks. It tests all ordered width pairs from reset at a fixed gap. These are finite experiments. Unseen histories, analog effects, reset drift and asynchronous input timing remain risks. The hardware supports two states with four shared contiguous width regions and additive timed responses.

Codex implemented the host and test harness. Three independent agent assignments produced synthetic latch, reservation and key-decoder families, including clocked Verilog models. Decisions were frozen before inspecting the hidden examples. Separate finite-state products checked the width-only models and pin simulations checked the actual load protocol. Two earlier decoder exceptions evaded the first version of this learner. Combining history changes with timing edits caught both on retest. The experiment compares implementations and gives no reliability estimate for arbitrary devices.
