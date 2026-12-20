# One command, a different speed on every bit

A high pulse lasts 32 clocks. Which output should fire?

| Preceding low | High | Relative duration | Output in the first test |
|---|---|---|---|
| 64 | 32 | 0.50 | A1 |
| 24 | 32 | 1.33 | A2 |

Both appear in the same transaction. A threshold on high duration alone cannot distinguish them. Echo uses the low interval as a local time reference. The reference only lasts one symbol. A bad measurement cannot set the scale of all the following symbols.

The split itself is learned. The [pin test](../test/echo_test.py) trains on two different devices, then asks each the same question with a 50-clock low and 43-clock high. The first device teaches a split of 18, the second teaches 27. The same measured code of 23 now selects opposite table columns.

## Try it

Run `tools/test.sh COCOTB_TEST_FILTER=tracking` after [setup](../README.md#reproduce-the-results). For a functional cell simulation use `tools/mapped.sh COCOTB_TEST_FILTER=tracking`.

1. Keep A0 low, send the 7-bit [host command](isa.md#host-bus) `0x5d`, then stop accessing the host. Leave A1 and A2 free of external drivers.
2. Hold low at least 192 clocks. Send a 20-clock high, 50-clock low and 55-clock high. Echo skips these two highs.
3. Send 20 pairs of data symbols, each low for 50 clocks and high for 15 then 45 clocks respectively. Finish with a low and release high. The outputs stay high impedance until three clocks after the first low sample ending data symbol 40. Then A1 and A2 drive low.
4. Repeat the wake and two skipped highs, then alternate the two rows of the table above 20 times. Expect a three-clock strobe starting four clocks after each data high ends. The test also checks skipped pulses, partial training and a second complete transaction.

To program the responses, load an [Echo image](echo.md) with 78 or 7b and 22 chunks, then arm with 5f. Columns 0 and 1 select short and long. A 00 read after arming returns zero while waiting, one after rejection or 64 plus the learned code after lock. Send 7a to exit. For absolute time use the existing [7c through 7f modes](calibration.md).

## What runs on the chip

The [countdown](../src/normalize.v) subtracts 16 on each high clock, adding the measured low L back on each crossing. It retains overshoot. With L at least 16, one crossing per clock suffices. After H high samples the counter is the smaller of 31 and floor(16H/L). The code below feeds the existing [interval fitter](calibration.md#what-is-inferred).

| Count t | Code |
|---|---|
| 0–7 | 8 + t |
| 8–15 | 4 + floor(3t/2) |
| 16–18 | 12 + t |
| 19–21 | 11 + t |
| 22–31 | 10 + t |

The long marks in the recording tests occupy ticks 16 through 22. The encoding keeps those within four codes. It also separates any two counts seven ticks apart by at least five codes. The original countdown sometimes merged a third class. For example, a 24-clock low and highs of 9, 24 and 36 gave codes 14, 32 and 36. The last two fit within one group. The revised codes are 14, 28 and 34. The pin test requires rejection.

For a two-class device with a short H/L of 0.30–0.80 and long H/L of 0.90–1.80 separated by at least 0.60, suppose L is 24–90 and H is rounded to the nearest clock with at most one further clock of error. Each count before flooring differs from the ideal by at most one tick. Each group therefore spans at most two ticks, and the inner gap is at least seven ticks. Over the possible short counts 3–13 and long counts 13–29, the table limits each group to at most four codes and preserves at least eight codes of separation. Four or more observations per class in a 40-symbol frame suffice. Speed can change at any symbol boundary under these assumptions.

## Evidence and limits

In simulation the lab replayed one AM2302 training frame followed by 94 [recorded frames](field.md). It resampled each low and high together at rates from 0.50× to 1.35×, alternating extremes, sweeping and switching pseudo-randomly. Wake and final idle were shortened to 256 and 96 clocks. All 3,760 responses and output enables matched the expected trace. This is synthetic speed variation applied to recordings. No board measurement is implied.

The hardware accepts L of 16–120 clocks and H of 6–180. Outside those limits a pulse consumes its slot without contributing to training or advancing the table. The next wake restarts incomplete training. A low lasting 192 clocks starts a new frame. A complete rejected fit needs re-entry.

The two halves of each cell must track one another. A valid-looking low with an independent timing error can give a wrong reply. Training on alternating (low, high) pairs (25, 17) and (25, 31) yields cut 24. A shifted short symbol (24, 21) scores 25 and selects long. There is no checksum, extra-edge recovery or automatic revision of the fitted split. A wrong symbol can affect a stateful response program.
