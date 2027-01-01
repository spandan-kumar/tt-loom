# Would the replacement make the same mistake?

Open [the offline workbench](../demo/live.html#recall) and choose **Echo · relearn after a fault**. A simulated peripheral has changed. Echo has to decide whether it can safely resume answering. After the host arms it, hardware chooses the probes, learns the timing and controls the output enables.

![Six saved requests replayed on the teacher wire. The replica stays disabled until the trial and reset gap finish.](../demo/recall.png)

## Two devices, two outcomes

**Boundary moves.** The teacher used to reply after eight clocks for widths through 11, and after twelve clocks for longer requests. The boundary moves to 23 just before a request of width 12. Echo predicts the old delay. When the earlier reply arrives, Echo releases the replica, learns again and tests the replacement on the exact sequence **1, 1, 63, 7, 7, 12**. Select **Reconnected**. Now 12 and 23 receive short-class replies and 24 receives a long-class reply.

**Counter.** Switch to **Counter · every 39th reply**. The first clock of every 39th reply since idle goes missing. The longest adaptive training word is 38 requests, so this device passes both the original training and the fresh full scan. Replay reaches the 39th request and exposes the same error. **Still stopped** shows that later traffic does not reopen the output. This is why repeating the ordinary training sequence alone would have been insufficient.

The workbench models the external peripheral and drives client traffic. It obtains the saved widths for display by measuring A3 during the private trial. It sends no recovery command. See [the browser driver](../live/runtime.js) and the separate [cocotb pin tests](../test/recall_test.py).

## Hardware sequence

1. Use the [Vigil wiring and teacher contract](vigil.md#use-the-connected-monitor). Arm with **7B, 01, 55** in hex. The middle command writes a single six-bit chunk into the empty loader. Keep A1 low for fast initial training or high through acknowledgment for the initial full scan, then low until service. Ordinary 7B then 55 still stops permanently on disagreement.
2. In service A3 forwards synchronized requests from A1 to the teacher. A2 gives the client's reply. Echo compares A0 to an aligned copy of that reply. A mismatch releases both output enables four clocks after the divergent replica sample. An incorrect pulse can escape before the stop.
3. A recoverable mismatch freezes the current word. Keep A1 low throughout recovery. The chip reserves 196 clocks for idle, retrains from scratch with a mandatory full scan per discovered bank and repeats the adaptive tests. Only A3 drives probes. The first model is discarded.
4. After the normal post-training guard, Echo replays the saved word on A3. The new model answers **internally**. The same monitor compares every clock while the A2 driver remains off. After the last request Echo waits 196 more low clocks for late replies and bank reset. A clean comparison allows service again.
5. There is one automatic attempt per arming. New client traffic during recovery, failed retraining, a failed replay or a later relapse stops the chip. Use **7A** to exit or deliberately rearm for a new experiment. The interface has no request buffer. Pause the client until the lock bit returns.

Use a teacher that tolerates repeated probes from idle. Replaying requests can repeat side effects on a real device. Use a test fixture or a read-only interface.

## How the recording fits

The learned responder has no need for the manual response image while it runs. The [controller](../src/recall.v) reuses 120 of those 130 bits as ten pairs of six-bit width and six-bit repetition count. The existing shift register in [Echo](../src/echo.v) appends a width followed by a count of one. Repetitions increment the last count. On a fault the controller pads the unused positions with zeros, placing the first recorded pair at a fixed read position. It consumes one pair at a time during replay. Thirty-nine identical requests need just one pair.

This records widths of 1–63 clocks with exactly 74 low clocks between requests. At least 196 low clocks before the next request start a fresh recording. A different gap inside the word, a pulse longer than 63, an eleventh run or a 64th repetition makes the recording unusable for automatic recovery. The replica can still serve until a mismatch. It will refuse the retry instead of trusting a truncated recording. Idle noise outside the reply window is also ineligible.

## Status

Poll **00** for the service lock and current boundary as in Vigil. **03** returns the recovery phase independently. During quarantine and after terminal failure the phase also appears on 00. Initial learner failure uses the ordinary training failure codes on 00. Codes below are decimal.

| Code | Meaning |
|---:|---|
| 0 | First attempt, including initial learning and first service |
| 1 | Restored under observation, retry spent |
| 8 | Idle after disagreement |
| 9 | Mandatory retraining and post-training guard |
| 10 | Private playback |
| 11 | Checking trailing replies and waiting for reset |
| 12 | Retraining or trial failed |
| 13 | Missing or ineligible recording |
| 14 | Another disagreement after restoration |
| 15 | Client active during recovery |

In service **01** reads the state flags. After recovery **02** includes the private trial requests in the monitor count, saturating at 63. Use 00 bit 6 to decide when the client can resume.

## Evidence and limits

```sh
tools/test.sh COCOTB_TEST_FILTER=recall_test
tools/mapped.sh COCOTB_TEST_FILTER=recall_test
python3 formal/recall.py
python3 live/check.py
```

The [SAT checks](../formal/recall.vh) cover individual controller steps including isolation, terminal states, overflow, progress and the one-attempt rule. The pin tests check complete transactions. A new model can still be wrong on an untested word. A fault that disappears during verification can return later. As with Vigil, overlapping pulses may hide disagreements on the wire. No physical peripheral or fabricated device was used for these results.
