# When both edges move

Two devices teach the chip different meanings for a pulse. The previous counter turns both lessons into the same numbers. Changing the learned threshold alone cannot fix this.

| Device | Short (low, high) | Long (low, high) | Probe (low, high) | Old counts | New counts | Learned cut | Reply |
|---|---|---|---|---|---|---|---|
| A | 22, 11 | 21, 23 | 27, 23 | 8, 17 → 13 | 7, 15 → 15 | 12 | A2, long |
| B | 27, 15 | 26, 29 | 22, 18 | 8, 17 → 13 | 10, 19 → 12 | 15 | A1, short |

[Run the pin experiment](../test/echo_test.py) with `tools/test.sh COCOTB_TEST_FILTER=skew` after [setup](../README.md#reproduce-the-results). Each teacher sends 36 long symbols then four short ones. No host reads or writes occur between the first training pulse and the last response. The test also checks a programmable response with overlapping timing ranges, interrupted training, insufficient support and a third timing class.

## Host controls

Send 7-bit [command](isa.md#host-bus) 59 hex with A0 low. Keep A1 and A2 free for the response. Use the same [framing](tracking.md#try-it) as 5d. A low of at least 192 clocks starts a frame. Echo skips two high pulses, then treats the next 40 highs as data. Each data symbol consists of its preceding low and its high, measured in clock periods. Outputs remain released until a successful fit. A short or long response drives A1 or A2 respectively for three clocks starting four clocks after the first low sample ending that symbol.

To program the response, enter with 78 or 7b, load all 22 [image chunks](echo.md) and arm with 5b. Columns zero and one of the current state now respond to the learned classes. Once armed, command 00 reads zero while waiting, one after rejection or 64 plus the cut after locking. Re-enter after rejection. Command 7a exits. Commands 5d and 5f retain the earlier behavior.

## What the guarantee covers

Choose any two fixed nominal ratios in 0.30–0.80 and 0.90–1.80, separated by at least 0.60. For **each** symbol choose a true low L of 24–90 whole clocks. The measured low can differ by up to three clocks. The measured high can differ by one clock from the nearest integer to L times the ratio, with ties rounded up. Both errors can change independently on every symbol, including training. Four or more of each class must occur among the 40 training symbols. No random-error assumption is necessary.

The [countdown](../src/normalize.v) computes the smaller of 31 and floor(18 × measured high / max(27, measured low)). Clamping the denominator limits how far an early edge can inflate a short pulse's count. The circuit subtracts 18 each clock and keeps the remainder at every crossing. It uses no hardware divider.

The [learner](../src/skew.v) records which counts have occurred and counts votes for four possible splits in parallel. The lowest occupied count bounds the largest possible short symbol. The minimum nominal spacing also bounds the smallest long symbol. The chip checks support and rejects incompatible combinations of endpoints.

| Minimum training count | Maximum possible short | Minimum possible long | Cut |
|---|---|---|---|
| 4–8 | 12 | 13 | 12 |
| 9 | 14 | 15 | 14 |
| 10 | 15 | 16 | 15 |
| 11–16 | 16 | 17 | 16 |

A count strictly above the learned cut selects long. The cut stays fixed until re-entry. A single distorted observation cannot change the calibration of later frames.

## Reproduce the proof

Run `python3 formal/skew.py` with Yosys. The [script](../formal/skew.py) partitions both real-valued ratio ranges at every half-integer rounding transition for all 67 low durations. It includes the minimum spacing boundary. Because the measured count is monotone in each duration, checking opposite corners of both error ranges bounds every possible count. The resulting 376 pairs of count intervals fit inside 55 maximal pairs.

The [inductive checks](../formal/skew.vh) verify the actual fitter after reset, through an arbitrary admissible input or idle clock, and at decision time. They track which bins can be occupied and which counters must equal the true number of short symbols. For every supported order the learner locks and places the cut between the two entire intervals. The proof starts at the counter output. The countdown and full-chip pin timing are checked separately in simulation.

## Why the bound stops at three

With four clocks of low error, repeat training pairs (28,16) and (23,30) twenty times. Then ask about (28,24). These two explanations of the exact same sampled wire are both possible.

| Nominal ratios | True low lengths for short, long, probe | Meaning of probe |
|---|---|---|
| 0.46 and 1.06 | 32, 27, 24 | Long |
| 0.71 and 1.31 | 24, 24, 32 | Short |

No observer can always choose correctly from this history. A lock also cannot count physical modes. For example, (30,17), (26,33) and (26,41) can come from ratios 0.55, 1.15 and 1.75, or from just 0.55 and 1.42. Missing edges, inserted edges, changing device history and the checksum are outside the guarantee. An idle high ending at the next wake can count as a missing final high. Keep the line low through a restart if training was cut short.

In simulation, one recorded training frame followed by 94 [recorded replies](field.md) gave 3,760 correct decisions. The lab changed speed within frames, then independently shifted low lengths by ±3 and highs by ±1 on the held-out data. The previous counter also decoded that particular stream. The deliberately conflicting teachers above distinguish the designs. These are digitally resampled recordings, with no live hardware measurements.
