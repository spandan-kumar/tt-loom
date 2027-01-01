# Clock or counter?

In [the offline workbench](../demo/live.html#period), choose **Echo · clock or counter?** Two teachers agree on every pin sample until trial 33. They miss the first sample of the same reply on trials 11 and 22. One has a clock running through idle. The other counts matching words. Can the chip tell which one it has?

![Trial 33 after Echo delays the word one clock. The yellow client enable stays low.](../demo/period.png)

Switch **Fault source** between **Every 11 clocks** and **Every 11 words**. At the cursor the green reply starts on time for the first device. For the counter it starts a clock late. The chip withholds the replica in both cases.

| Private trial | Interval from previous start | Clock fault | Word counter |
|---|---:|---|---|
| 11 and 22 | 659 clocks | Sample missing | Sample missing |
| 33 | 660 clocks | Sample present | Sample missing, stop |
| 34 | 669 clocks | Sample present | Stopped |
| 44 | 659 clocks | Sample missing, report 11 | Stopped |

The [browser teacher](../live/runtime.js) measures the pulses on A3. Its clock fault depends on the ending phase of the six widths **1, 1, 63, 7, 7, 11**. The first live error establishes the bad phase. Its counter variant misses the original reply and every eleventh matching word thereafter. The host arms the experiment once and reads the result at the end. The [chip](../src/recall.v) makes every scheduling decision.

## What Echo infers

After a live mismatch Echo disconnects the client and performs [one full relearning pass](recall.md). The new mode tests the recorded word up to 16 times. If all 16 comparisons are clean, service can resume under continuous observation. **A single private disagreement rules out restoration.** Echo can continue driving A3 privately to diagnose the failure.

1. **Search.** Space starts by the smallest interval at least 196 clocks longer than the saved word that is coprime to 30,030. The existing modulo-210 decoder and two four-bit counters exclude factors 2, 3, 5, 7, 11 and 13. A normal reset gap is 196–217 clocks.
2. **Measure.** For a device that fails at one fixed phase of a free-running integer period p from 2 through 16, this interval visits all p phases before repeating. The first two failing words are exactly p trials apart. A consecutive failure or no recurrence within 16 more trials stops with no estimate.
3. **Challenge.** Wait p trials but delay the predicted third failure by one clock. The clock model predicts a clean word. A counter that simply repeats every p words fails this check.
4. **Return.** Add p−1 extra clocks to the following gap. The two changes total one full period. Now require the failure to return exactly p trials after the shifted word. An unexpected failure or a missing return cancels the estimate.

The longest search and diagnosis uses 64 private words after the full scan. The [monitor](../src/vigil.v) compares every clock, including idle. Multiple divergent samples in one replay count as one failed word.

## Connecting a teacher

Use the [Vigil wiring](vigil.md#use-the-connected-monitor) and send **7B, 10, 55** in hex. No period is supplied. Leave A1 low during recovery. A3 sends requests and A0 receives replies. A2 data and its output enable stay low throughout private diagnosis. A new client request aborts the attempt.

- **00 bit 6** is the service lock. The original live error can still reach the client during the four-clock shutdown latency.
- **03** reports the [recovery phase](recall.md#status). In decimal, 10 and 11 are playback and drain, 1 means service restored, and 12 means retraining or private testing failed.
- **05** returns the inferred period in chip clocks after a successful diagnosis. Zero means no estimate. An estimate never authorizes service. Read the lock separately.

Use a repeatable, read-only fixture that returns to the same protocol state after 196 low clocks. Repeated requests can repeat side effects. The [recording limits](recall.md#how-the-recording-fits) still apply. The one-replay and [eight-replay](trials.md) settings remain available.

## What can fool it?

A device that deliberately drops samples on matching trials 1, 12 and 34 can impersonate an eleven-clock fault. The chip would report 11 and stay stopped. A finite transcript cannot uniquely identify the underlying mechanism. Drifting clocks, multiple failing phases, different histories and periods above 16 are outside the inference model.

The [two pad regressions](../test/period_test.py) use a different short reply delay from the demo. They check the actual intervals, the missing samples, A2 isolation, the terminal status and the estimate on both RTL and a local IHP netlist. Run `python3 formal/period.py` for 17 local SAT checks. The [browser comparison](../live/check.js) verifies where the two input traces first diverge.

In a separate controller experiment, every one of the 135 single-phase placements for periods 2–16 yielded the correct estimate. A separate full-chip pin simulation reproduced all three eleven-clock escapes of the eight-trial design and diagnosed all ten eleven-clock cases here. **One of ten seventeen-clock cases escaped.** These measurements use simulated teachers. They do not establish analog timing margins or board behavior.
