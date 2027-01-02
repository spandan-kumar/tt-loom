# Did the device learn our test?

Open [the workbench](../demo/live.html#shuffle) locally and choose **Echo · catch a recorded script**. A peripheral that counts requests has memorized the errors an eleven-clock fault would produce under challenge **A35**. The original live failure and the first two private failures are identical in every example below.

![Trial 27, where the A35 script loses a sample and Echo drops its estimate](../demo/shuffle.png)

1. With **Recorded script**, click **Replay A35**. The script matches every prediction. Read 05 reports an eleven-clock period even though this teacher has no clock model.
2. Change the challenge to **A25** and press **Run**. The fifth bit is different. Trial 27 should have a complete reply. The green trace starts a clock late and the controller cancels the estimate.
3. Select **11-clock fault**. Press **Shuffle** a few times. Different requests now land on the bad phase, and the period estimate stays at eleven.
4. Select **Gap watcher**, then **Phase follower**. One guesses from the last interval. The other tracks elapsed time and can reproduce the whole test. Choose **Verdict** to see why.

**Every private mismatch keeps the client disconnected**, even when Echo identifies the period. The challenge tests a diagnosis. It cannot establish that a peripheral is safe to reconnect.

## How the chip asks a different question

The [previous diagnostic](period.md) used one fixed sequence. A teacher could count matching words, drop samples on trials 11, 22 and 44, and get an eleven-clock diagnosis without measuring time. Changing the number of repetitions simply gives such a script a different target.

Echo starts with the same recorded word and the same [search for two failures](period.md#what-echo-infers). It checks up to sixteen words after retraining. Sixteen clean words let it resume under observation. A disagreement permanently rules out service on this attempt. If another disagreement arrives p trials later, for p from 2 through 16, Echo tests a conditional prediction. Can it choose exactly which of the next sixteen words will disagree?

The idea is to start timing **before** the period is known. On the first word after a failure, the [four-bit counter](../src/recall.v) counts modulo one. On the next word it counts modulo two, then three, and so on. It resets at each new start. When the second error arrives, the modulus already equals the measured recurrence distance. Echo keeps counting from the start of that failed word, even through the reset gap.

For each new word it waits at least 196 idle clocks, then starts at the first eligible phase. Phase zero should produce a mismatch. A clean prediction uses phase one on odd probes and phase two on even probes. A two-clock period has just one clean phase, so it always uses phase one. This costs at most p−1 extra clocks per challenge gap. The original A3 recording circulates through the same 120 bits on each replay. A2 remains off.

The [host](../tools/host.py) supplies twelve choices at arming. The chip consumes them low bit first, then always asks for two clean words and two failures. These four controls expose a constant answer and a simple repeating counter. A wrong prediction, a client interruption or a failed training scan ends the attempt. The worst case is 16 search words, 16 more to measure a recurrence and 16 challenges. No host intervention is needed during any of them.

## Use it on the pins

Follow the [connected teacher wiring](vigil.md#use-the-connected-monitor) and [recording limits](recall.md#how-the-recording-fits). Use a fixture that tolerates repeated requests and returns to its initial protocol state after idle. A live error can escape before the four-clock shutdown. Pause the client on A1 during recovery.

```python
# chip is an initialized tools.host.Loom adapter.
seed = chip.challenge()       # reads two host random bytes and returns 12 bits
# Or use chip.challenge(0xa25) instead for reproducible timing.
```

The raw command sequence is **7B, 20, upper six bits, lower six bits, 55** in hex. A25 gives **7B, 20, 28, 25, 55**. On a host without os.urandom supply an explicit value. Read **00 bit 6** for permission to use the replica, **03** for [phase](recall.md#status) and **05** for the period. Zero means there is no estimate. A terminal phase of 12 with a nonzero estimate means Echo found a pattern in a failed replacement.

## What beat the first design?

Originally there was just one clean target. For our 460-clock word and an eleven-clock fault, two identical predictions produced a 660-clock start interval. A changed prediction produced 659 or 661 clocks. A teacher that repeated its previous answer at 660 and flipped it otherwise passed eight out of eight settings. Alternating two clean phases made different start intervals possible even when the answer stays the same. The same teacher failed in all eight settings.

A stronger teacher can still count elapsed clocks modulo eleven after the second failure, then change its behavior on word 39. All eight settings stopped at word 38 with an estimate. The observations alone cannot distinguish this device from one that keeps following the same rule forever. The test assumes a stable free-running integer period, one faulty phase and repeatable history.

## Reproduce the evidence

Run from the repository root using Python 3.11+, Verilator 5 with a C++17 compiler, Icarus and Yosys. The standard [RTL test setup](../README.md#reproduce-the-results) supplies cocotb.

```sh
python3 verification/shuffle/check.py --full
python3 verification/shuffle/pads.py
python3 formal/shuffle.py
tools/test.sh COCOTB_TEST_FILTER=shuffle_test
```

| Experiment | Observation |
|---|---|
| [Controller and independent schedule oracle](../verification/shuffle/check.py) | 8,404 cases. All 135 single-phase placements for periods 2–16 identified. Each of the sixteen flipped predictions and sixteen client interruptions stopped diagnosis. |
| Fixed A35 script and real periodic model | All 4,096 seeds produced distinct schedules for the same eleven-clock fixture. Only A35 let the fixed script match. The periodic model matched all 4,096. |
| [Whole chip with an external SystemVerilog teacher](../verification/shuffle/pads.sv) | 36 cases including all fifteen supported periods, a clean restoration, the old script, the gap watcher and the phase follower. |
| [Independent host and pins](../test/shuffle_test.py) | A25 rejected the prerecorded response on trial 27. The periodic teacher matched all sixteen predictions through trial 38. |

The one-in-4,096 figure applies to one fixed answer sequence and a uniformly sampled host value. A teacher can observe the timing on the wire. These are digital simulations with no physical teacher attached.
