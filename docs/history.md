# Can you copy a device whose replies depend on the past?

Open [the offline workbench](../demo/live.html#history) and choose **Echo · discover hidden state**. Compare the first two buttons labelled **B0 · 7** and **B1 · 7**. Both requests last seven clocks. They get different replies because the intervening twelve-clock request changed the teacher's state. That request gave exactly the same reply as a short one.

![Two requests of width seven on either side of a silent bank change](../demo/history.png)

Engine B runs [a 2-bank peripheral](../examples/banks.loom). Engine A knows neither its program nor its current bank. A sends requests and measures a single reply wire. The browser connects the pins. The search, verification, state transitions and timed replies all run in the chip design.

| Starting bank | Request width | Reply delay | Reply length | Next bank |
|---|---:|---:|---:|---:|
| 0 | 1–11 | 8 | 3 | 0 |
| 0 | 12–63 | 8 | 3 | 1 |
| 1 | 1–17 | 14 | 6 | 1 |
| 1 | 18–63 | 5 | 8 | 0 |

Fast training took 112 probes and 15,908 clocks in the workbench, about 398 µs at 40 MHz. Both engines then got the same eight client requests. Their replies matched on every clock.

## Try to fool it

Switch to [Faulty · silent switch at 7](../examples/banks_exception.loom). In bank 1, a seven-clock request returns the expected pulse but secretly switches back to bank 0. Only five of the eight comparisons now match. Select **Search + full scan**. Probe 195 exposes the unexpected successor and A releases its outputs. The offending request is the one *before* the last probe.

There is also a limit to the full scan. Imagine a five-state counter that changes its answer on every fifth request since idle. All training words have at most four requests. Even the full scan can accept a constant replica that fails on request five.

## What the learner assumes

Each device starts in a known state after a long idle. It has at most two distinguishable states. Within a state one unknown width threshold divides requests into two classes. Each class has one fixed reply and one fixed successor. Identical classes are allowed. The only observation is a synchronous reply pulse with the [same timing contract as command 55](query.md#hardware-contract). Widths are 1–63 clocks, delays 4–31 and durations 1–31. The teacher must retain state across 74 low clocks, return to its initial state across 196 low clocks and be ready for the first probe after 128 idle clocks. Timing jitter, spontaneous traffic and independent clocks are outside this mode's contract.

## How the chip learns a transition

1. **Find a witness.** Ask about widths 1 and 63 individually, then ask each after both possible endpoint prefixes. If a reply changes, the prefix reaches a second state and the question distinguishes the two. One request suffices to reach any reachable second state under the assumed model.
2. **Check for a hidden boundary.** If both endpoints agree across histories, first fit a single state. Ask about the last short and first long width after both prefixes. If the two states share endpoint replies but use different boundaries, one of these questions exposes it. If the immediate reply functions agree for all widths, no input sequence can reveal which of two states is active.
3. **Learn the rows.** Start from idle, enter the desired bank if necessary, send a candidate width and repeat the distinguishing question. The first answer gives the timing and the second identifies the successor. Binary search compares the complete timing-and-successor tuple. A third answer to the distinguishing question, a changed prefix or an inconsistent tuple rejects the model.
4. **Verify before driving.** The optional scan checks all 63 widths in each discovered state, including the successor when there is a witness. Every successful run must also predict all 16 four-request words over widths 1 and 63, starting each word from idle. These checks cannot establish arbitrary device equivalence.

The endpoint-only prototype missed a teacher with boundaries 11 and 17, identical short and long reply pairs across banks, a long transition from 0 to 1, and every other transition to 0. Its shortest failure was **12, 12**. The second request is short in bank 1. The boundary check now discovers the difference. See [the pin regression](../test/history_test.py), [the planner](../src/history.v) and [the local SAT checks](../formal/history.py).

## Run on pins

1. Use the [active learner wiring](query.md#hardware-contract). To try the example, load and start B first. Connect A3 to B1 and B0 to A0. Leave A2 free. All host commands below are hex.
2. Select an empty Echo loader with **78** then issue **55** without writing any chunks in between. Hold A1 low for fast or high for full from before arming through acknowledgment, then low until trained. A standalone 55 from normal mode retains the original single-boundary search.
3. Poll **00**. Before lock, bit 0 indicates full scan and bit 1 indicates rejection. After lock, bit 6 is set and the low six bits give the current bank's cut. **01** after lock returns the two-state flag in bit 1 and current bank in bit 0. **7A** exits. Repeat the two-command sequence to retrain.
4. Disconnect A3 from B1 before driving both B1 and A1 from the client. Leave both low for 180 clocks to reset the example. Use 40 low clocks between requests for this teacher. A0 samples B0 one clock later. Compare that sample against A2.
5. For standalone replica use, leave at least two low clocks between requests. Each accepted request advances the state even if [Ribbon](echo.md) merges overlapping reply pulses. At least 128 low clocks reset the replica to bank 0 without discarding the learned rows. A teacher can have a different reset interval or handle overlap differently.

Run `tools/test.sh COCOTB_TEST_FILTER=history_test`, `tools/mapped.sh COCOTB_TEST_FILTER=history_test`, `python3 formal/history.py` and `python3 live/check.py`. The pin tests include an independent peripheral with extreme legal reply timing, a dropped reply and an exception visible only in one state. The SAT checks cover individual planner decisions. The local cell simulation excludes routing delays. These are simulation and analysis results, with no fabricated hardware measurements.
