# What happens when a pulse disappears?

Open [the workbench](../demo/live.html) offline and choose **Echo · self-healing sync**. Compare **58 · Unfiltered** with **5C · Repair**. The first packet trains Echo. The second has damage. The third tests whether the chip recovers with no host command.

![Wire noise above the reconstructed input and both reply lanes](../demo/sync.png)

A0 shows the sampled external signal. RX is the internal signal after synchronization and optional repair. Both come from the simulated design. The browser keeps a separate copy of the intended request times to grade the responses. Click **Next packet** to move past the fault.

| Damaged packet | What 5C does |
|---|---|
| 80 bursts | Removes a three-clock spike in each low and a two-clock notch in each high. All 40 replies arrive on time. The unfiltered receiver misses all 40. |
| Missing mark | Two lows and the missing mark become one 96-clock low. Echo skips two requests, then resumes. |
| Missing gap | Two marks fuse into a 116-clock high following a 40-clock low. Echo skips both. |
| Truncation | Answers the 11 requests that arrived, then restarts at the next header. |
| Hidden loss | A missing mark leaves a legal-looking 58-clock low. Echo misses one request, mislabels the following one and answers the trailer. |

All five cases return to 40 correct, zero extra in the next packet. The last case is a deliberate counterexample. No receiver observing that same prefix can always distinguish a legal request from this deletion.

## A four-clock decision

A single bad transition can consume one of the forty slots and displace every subsequent response. We tried three designs at the same latency. A median of seven samples blurs edges. Waiting for four consecutive samples erased all twenty six-clock pulses in a trace with one hole per pulse. Looking for two matching endpoints four clocks apart preserved those pulses but accepted two isolated spikes.

The [integrated filter](../src/repair.v) retains the leading sample and checks the next four. A run of four solid samples qualifies. Alternatively, the first and last samples of the five must agree, with at least one matching interior observation. After a transition, the output must dwell high for at least six clocks or low for sixteen. The filter tolerates the punctured pulse train and rejects the two isolated spikes. It can still miss a real six-clock mark reduced to two fragments by a three-clock dropout.

The cost is four clocks of additional latency, 100 ns at 40 MHz. The [fixed timing modes](skew.md) and [recovery commands](recovery.md) keep their existing schedules.

## Pin contract

1. Hold A0 low and send hex command 5c. For the [programmable table](echo.md), enter with 78 or 7b, load all 22 chunks, then send 5e. Leave the host idle.
2. Start each packet with at least **160 low clocks**. A high of 8–63 clocks, a low of 16–159 and a high of 32–127 form the header. A gap of 160 or more always restarts the search. The second falling edge confirms the packet. A malformed header leaves the receiver waiting for another gap.
3. Send 40 symbols using the [timing model](skew.md#what-the-guarantee-covers). For example, repeat a 40-clock low and 16-clock high, then a 40-clock low and 60-clock high, twenty times. Finish low. The first complete qualified lesson enables service at the next confirmed header.
4. The built-in three-clock strobes start at F+8 for a repaired mark ending at F on the original wire. Table delays increase by four clocks. An edge displaced by interference shifts this origin. The [current-frame voting rules](recovery.md) can withhold uncertain replies.

In a data slot a low of 96–159, high above 180, or high longer than twice the greater of 27 and the measured low plus one clock flags a possible merged pair. More precisely, the ratio test is `H > 2 × max(27,L) + 1`. Even the largest permitted ratio 1.8 with a true low up to L+3, rounding and a one-clock high error cannot exceed this bound. The [parser](../src/framer.v) consumes up to two remaining slots without using the mark for learning. The built-in responder continues on the next intact symbol. The table suppresses further transitions and replies until the next confirmed header resets its state. A truncated frame also sets the damage flag when a new search begins.

Command 00 reads bit 6 for service, bit 5 for detected damage, and bits 4–0 for the current short boundary while in service or the fitter fault flag while listening. A confirmed header clears bit 5. This flag cannot report invisible damage. Command 7a exits.

## Evidence and scope

```sh
python3 formal/resync.py
tools/test.sh COCOTB_TEST_FILTER=resync
tools/mapped.sh COCOTB_TEST_FILTER=resync
python3 live/check.py
```

[Fourteen checks](../formal/resync.py) cover the filter and frame transitions. Filter induction assumes legal dwell, four clean samples at an edge and isolated interior disturbances under the [exact local conditions](../formal/repair.vh). A sufficient example is a single burst of up to three samples with at least four clean samples on each side before any edge. The [parser checks](../formal/framer.vh) cover interruption, header acceptance and rejection, bounded slots and erasure accounting. The separate pin test exercises both built-in and programmable operation.

AI Silicon Lab erased a mark or following space at each of 39 adjacent positions in the alternating 40-symbol packet. Each detectable loss cost exactly two replies. Every other slot and subsequent packet matched, including silence on the trailer. These 78 cases use deliberate overflows. The hidden loss in the demo sits outside that guarantee.

The lab also prepended a bad lesson to one recorded teaching frame and 94 resampled [sensor frames](field.md), varied speed and both edges, then flipped one to three consecutive samples near the middle of every eligible run. Across 8,253 bursts and 410,982 clocks, RTL and local cell simulation produced identical traces and all 3,760 expected replies. This is digital replay with injected noise. No physical board was tested.
