# Seven clean replays can hide a fault

Open [the offline workbench](../demo/live.html#trials) and choose **Echo · catch an intermittent fault**. The teacher skips the first sample of a reply only when two conditions coincide. It has to see the exact six requests **1, 1, 63, 7, 7, 11** and the last falling edge has to land on one particular phase of its eight-clock cycle. Its clock keeps running through idle. Neither training round triggers that combination.

![A missing sample on trial eight keeps the replica disabled](../demo/trials.png)

Select **Intermittent · one trial**. Echo catches a live error, learns again and passes the private replay. When the client repeats the sequence at the bad phase, the error returns in service.

Select **Intermittent · eight phases**. Compare trials 7 and 8. The leading sample vanishes on the last trial. The yellow enable stays low and Echo refuses the replacement. In **Stable change · eight phases**, the teacher permanently shifts both reply delays by two clocks. Echo learns the change, completes eight trials and reconnects.

The [browser](../live/runtime.js) supplies the client and the simulated teacher. The chip records the requests, decides when to replay them and controls the outputs. No host software schedules a retry.

## Why the gap matters

The six pulses take 90 clocks high plus five gaps of 74 clocks, so the word lasts 460 clocks. A 196-clock reset gap would start every replay 656 clocks after the previous one. That is exactly 82 turns of the teacher's clock. Even a thousand trials could all miss the same fault.

Adding one clock solves that example but creates a different blind spot. A stride of 657 always reaches the same phase on a three-clock device. Echo chooses 659 instead.

For a recorded word of duration W, the [controller](../src/recall.v) chooses the smallest gap G of at least 196 clocks for which W + G is coprime to 210. The prime factors of every period from two through eight are among 2, 3, 5 and 7. So each start advances by a step coprime to each such period. The first p starts visit all p residues for any one of these periods p. The same holds for a fixed edge within the repeated word.

A counter wraps at 210 and a decoder recognizes the 48 eligible residues. The longest wait adds nine clocks to a reset gap. During replay the chip rotates the ten saved width/count pairs through the existing 120 bits, completing each rotation during idle. It needs no second copy. A successful check costs eight words, seven gaps of 196–205 clocks and a final 196-clock guard after retraining.

## Using the chip

Follow the [connected teacher wiring](vigil.md#use-the-connected-monitor) and arm with **7B, 08, 55** in hex. The [single replay](recall.md) remains available with **7B, 01, 55**. Keep A1 low throughout recovery. Use a read-only teacher that tolerates repeated probes and returns to its initial protocol state after 196 low clocks.

- **00 bit 6** permits service. **04** reports fully completed trials from 0 to 8 in the eight-trial mode.
- **03** returns the [recovery phase](recall.md#status). Decimal 10 and 11 alternate during playback and reset. A failed comparison gives 12. Only a final clean guard permits phase 1.
- A3 sends the saved requests. A0 carries the teacher replies. Echo checks every clock with A2 data and output enable held low. A new client request during recovery stops the attempt.
- The [recording limits](recall.md#how-the-recording-fits) still apply. Widths are 1–63 clocks, with exactly 74 low clocks between requests. Store up to ten runs of at most 63 identical widths each. There is one full retraining attempt per arming. After restoration the monitor remains active and another fault stops service.

## What the tests establish

The [pad regressions](../test/trials_test.py) observe the actual request wire and both output enables. RTL and local IHP cell simulation saw start phases **4, 7, 2, 5, 0, 3, 6, 1** modulo eight. The display uses its own clock origin. Run `python3 formal/trials.py` for 13 local transition checks, including rotation, phase selection and release conditions.

A separate lab experiment measured starts on 333 controller inputs including every duration modulo 210. For each word it scored all 35 possible single bad residues across periods 2–8. The first two rows are timing comparisons. The last row uses the measured eight starts.

| Schedule | Bad residues visited out of 11,655 |
|---|---:|
| One replay | 2,331 |
| Eight with a fixed 196-clock gap | 8,370 |
| Eight with the selected gap | 11,655 |

A separate simulated peripheral at the chip pins escaped one replay in 7 of 14 paired cases and escaped eight replays in 0 of 14. **An eleven-clock device escaped in 3 of 10 cases.** These are simulations. The guarantee covers phase visits for a stable free-running integer period of 2–8 chip clocks. It gives no statistical independence and cannot rule out drift, reset-relative faults, hidden state changes or a different failing word. The [live monitor](vigil.md) takes four clocks to release the outputs after a divergent sample. A wrong pulse can still reach the client.
