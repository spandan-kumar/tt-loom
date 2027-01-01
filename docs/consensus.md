# Which replies can the wire justify?

Open [the offline workbench](../demo/live.html#consensus) and select **Echo · when to stay silent**. Try the 39 erased gap locations. The top row is the intended message, available only to the test harness. The chip sees A0. Change the receiver from 57 to 5C to watch it answer the wrong lane and respond to a trailer.

![Intended gap above the merged high on A0, with both reply pins silent](../demo/consensus.png)

Two 12-clock highs joined across a lost 40-clock gap look exactly like one valid 64-clock high. Replacing any one of 39 long symbols with that pair produces a distinct 40-symbol packet. The same complete sampled trace fits all 39 explanations, even with a perfect clock. Since every visible fall is disputed, both new modes withhold all 40 replies. On the following clean packet the 20 long symbols are still ambiguous. The 20 shorts get replies.

## Try it on the pins

With A0 low, send command **56** or **57** in hex. Leave the host idle. Each packet starts with at least **352 low clocks**, then 20 high, 50 low, 55 high and 40 data symbols. Each symbol starts with its low interval. A clean lesson with twenty repeats of (40 low, 16 high) and (40 low, 60 high) qualifies the next frame. Echo retries rejected lessons and freezes its first qualified fit. Send the mode command again to retrain or 7A to leave.

Both commands use the [four-clock input repair](sync.md). After the confirming header, a short reply drives A1 and a long reply drives A2 for three clocks starting eight clocks after the first low sample ending the high. Withholding a reply keeps both outputs low. These modes drive built-in strobes only. Use 5E for programmable state transitions.

| Command | Minimum symbol duration P | Maximum low | Clean replies on the example |
|---|---|---|---|
| 56, broad limits | 27 clocks | 93 clocks | 20 of 40 |
| 57, learned limits | Smallest lesson duration minus four, clamped to 27–127 | Longest lesson low plus three | 40 of 40 |

**57 assumes the source respects the learned bounds.** A visible symbol shorter than P silences the rest of the frame. Excess low duration can indicate an erased high, so Echo skips that observation and keeps listening. Neither check can verify the duration of a symbol hidden inside a merge.

Command 00 reads status. Bits 6 through 0 indicate service, parser damage, a visible duration below P, a withheld accepted observation, a disputed or invalid count, a possible join or limit violation, and selection of 57. The four observation flags in bits 4 through 1 clear on the next confirmed header. The parser separately accounts for visible erasures. A possible join can be flagged even on a correct reply.

## Why it sometimes answers through ambiguity

For the [skew model](skew.md#what-the-guarantee-covers) each measured low lasts 21–93 clocks and each high lasts 6–163. Even a lost high can join at most 349 low samples. A longer wake threshold prevents that deletion from masquerading as a packet boundary.

After [visible two-slot erasures](sync.md), consider a remaining measured low L and high H. Two joined symbols require both of these conditions.

* L + H is at least 2P because a deletion changes the sampled level and preserves elapsed time.
* Either L is at least P + 21 after losing a high, or H is at least P + 6 after losing a low.

The [guard](../src/consensus.v) treats these as necessary conditions. They can admit spurious explanations, which costs replies. Echo withholds normalized counts 13–16 rather than guessing a cut. For other accepted counts it makes these decisions.

* Without a plausible join, counts 4–12 mean short and 17–31 mean long.
* A short answer remains safe below 21 high clocks. A trailing long cannot fit. It is also safe when both L and H are below 48. A merged low needs at least 48 clocks, as does a fused high ending in a long.
* A long answer remains safe below 33 high clocks. No merged high fits. Losing a mark only increases the denominator of the surviving count, so it cannot turn a short into a long.
* After any possible join, the last apparent slot could be a trailer. Echo withholds it. The next confirmed header clears this uncertainty.

The argument assumes an intact lesson and headers, legal durations at the repaired input, 40 symbols, and at most one internal mark or gap inversion per packet. It concerns the lane for a surviving falling edge. It does not reconstruct an erased response, tolerate arbitrary insertions, or certify the contents of a packet.

## Measurements and a failure

| Digital replay | 5C | 56 | 57 |
|---|---:|---:|---:|
| 94 held-out sensor frames, correct of 3,760 | 3,760 | 0 | 3,760 |
| 78 consecutive damaged packets and one clean follow-up, correct of 3,160 | 76 | 0 | 3,004 |
| Wrong or extra strobes across those two tests | 0 | 0 | 0 |

The sensor replay retains the recorded data durations with standardized idle and trailer timing. It uses one sample per clock. The deletion sweep repeats short, short, long, long with 54-clock lows and 26/74-clock highs. It erases each internal mark and each internal gap once. Mode 5C loses service after repeated incomplete lessons. Mode 57 withholds the affected pairs and retains service. Mode 56 allows so much timing variation that all these pulses could conceal merges.

Select **Limit · faster sender**. The lesson gives P = 52. A short (40,16) followed by a faster short (30,14) with the gap erased looks like (40,60), exactly the trained long. The second duration is only 44. Mode 57 sends a wrong reply and an extra trailer strobe. Mode 56 avoids both at the cost of 21 silent positions.

Run `python3 formal/consensus.py`, `tools/test.sh COCOTB_TEST_FILTER=consensus` and `python3 live/check.py`. The formal harness enumerates 40,194 timing cases and runs 12 SAT checks on the guard. It starts with measured durations and normalized counts. Full-chip timing, parser behavior and the intentional failure are tested separately in simulation. Local IHP cell mapping estimates 383,479 µm², up 1.43% from the synchronization design. This excludes routing and clock-tree work.
