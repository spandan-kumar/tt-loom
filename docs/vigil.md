# What happens when a peripheral changes its mind?

Choose **Echo · verify live replies** in [the offline workbench](../demo/live.html#vigil). Engine B runs [a peripheral with a hidden transition](../examples/banks_exception.loom). Echo on engine A questions B, learns a two-bank model and starts answering new requests. Keep the two wires between them connected.

![The fourth reply arrives early. OE goes low and the replica stops driving.](../demo/vigil.png)

1. **Silent switch.** The third request returns the expected pulse but changes B's bank. No observation of that reply alone reveals the problem.
2. **Disagreement.** On the fourth request B answers earlier than the model predicts. The yellow output-enable trace falls. Echo disconnects both its forwarding and replica outputs.
3. **After stop.** Client pulses continue. The disconnected outputs stay released. Long idle does not pardon a failed model.
4. Choose **Two banks** to try the clean device. Both programs pass the fast training sequence of 656 probes. Only the clean teacher passes all eight live comparisons. Select the faulty teacher and **Search + full scan** to catch the hidden transition at probe 195 before enabling service.

The browser supplies client pulses and connects pins. The [learner](../src/history.v), [monitor](../src/vigil.v) and [replay logic](../src/echo.v) are hardware. The browser reads status after the experiment. No host commands choose individual probes or intervene to stop the chip.

## Why the sequence length changes

The [state learner](history.md) fits a deterministic, resettable one- or two-state device. The original four-request verification cannot see a device that answers differently on request five. In monitored mode, each of the 16 starting words over endpoint widths 1 and 63 now grows according to the learned trajectory.

| Behavior during the repeated four-request block | Blocks | Total requests including suffix |
|---|---:|---:|
| No transition, nonperiodic prefix | 1 | 14 |
| Changes bank with distinguishable row replies | 3 | 22 |
| Changes bank with identical row replies, or prefix repeats after two symbols | 7 | 38 |

The longest applicable rule wins. A missed prediction stops training immediately. The chip keeps the predicted state between blocks and through a ten-request suffix. Only the next test word starts from idle.

The suffix is a compact way to test recent history. Continue repeating the four bits, flipping suffix positions 4, 6, 7 and 10, counting from one. In the final 14 bits the XOR of each bit and the bit four places later is **0001011100**. Its eight overlapping triples are all distinct. Each triple identifies one of eight starting offsets for a seven-bit window. At that offset the first four bits range over all 16 values as the starting word varies. Together the 16 words exercise every seven-bit window, with no 128-entry table.

This covers **sliding** patterns over two endpoint widths. Only 16 of 128 seven-bit patterns occur immediately after reset. A device waiting for exactly 1, 1, 1, 1, 63, 1, 1 from reset can pass. So can a counter that changes on request 39 or a device waiting for five identical interior widths. The optional full scan tests individual widths from each discovered bank. It cannot exhaust arbitrary sequences of them.

## Use the connected monitor

Use the [synchronous teacher contract](history.md#what-the-learner-assumes). Start B first and connect A3 to B1 and B0 to A0, or use an equivalent synchronous teacher. A2 and A3 must have no competing drivers. A1 is the client input. Use pull resistors as needed so a released request wire returns to idle low.

* Issue **7B then 55** in hex without writing anything between. Keep A1 low for fast search or high for the full scan from before arming through acknowledgment, then low until lock. Direct 55 and 78 then 55 retain their earlier behavior.
* The last 68-clock listen is followed by a 128-clock quiet guard to complete the teacher reset. A2 stays released until service. In service A3 mirrors synchronized A1. Leave the wiring in place. Use 74 low clocks between requests and at least 196 to reset both devices. The replica resets its bank after 128, so other gaps can desynchronize the pair.
* Read **00** for status. Codes 0 and 1 indicate training and 2 and 3 mean training failed, with the low bit selecting scan depth. On success bit 6 is set with the current cut in bits 5–0. **01** then reads the two-state flag and bank. **02** counts accepted client requests up to 63, freezing on fault. With overlapping requests it can include requests after the offending one.
* A latched stop overrides 00 and 01. **4** means a missing high sample, **5** an unexpected high and **6** activity during the quiet guard. Exit with **7A** or rearm with **7B then 55**. The supervisor does not silently restart a failed model.

## Detection latency and blind spots

A2 still uses the learned response delay. Forwarding through A3 puts the teacher's waveform on A0 two clocks behind A2. The monitor synchronizes A0, aligns a copy of A2 and compares every clock, including idle. A mismatch at replica time T releases both outputs at T+4, two clocks after its counterpart is sampled at A0. At 40 MHz that is 100 ns from T. **An incorrect pulse can already have reached the client.** A one-clock pulse may escape in full. Use this mode for observation and stopping subsequent traffic, never as a guarantee that every delivered bit has been checked first.

Overlapping replies combine by OR. If one covers a missing high sample from another, the wire remains identical. A disconnected teacher that stays low is invisible until a high is expected. Unexpected idle traffic, timing drift or a different reset interval can trip the same stop as a wrong model. This monitor requires the original teacher to remain available.

## Reproduce

```sh
tools/test.sh COCOTB_TEST_FILTER=vigil_test
tools/mapped.sh COCOTB_TEST_FILTER=vigil_test
python3 formal/history.py
python3 formal/vigil.py
python3 live/check.py
```

The [pin tests](../test/vigil_test.py) drive the real B program and an independent counter. The counter loses a single leading sample. Changing every fifth answer fails training. Changing every 39th passes training and trips the deployed monitor four clocks after the first wrong sample. The [SAT properties](../formal/vigil.vh) cover alignment, guard progression, verdicts and the sticky stop. They do not prove the whole system equivalent to an unknown device. Measurements here are digital simulations and synthesis estimates.
