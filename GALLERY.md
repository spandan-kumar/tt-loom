# Echo experiments

[Return to Loom](README.md) · [Run the workbench](docs/live.md) · [Challenge a recorded script](docs/shuffle.md)

## Clock or counter?

[Try two devices that agree until trial 33](docs/period.md). Both fail on trials 11 and 22. Echo adds a single clock to a request gap and the two devices finally disagree. It predicts when the clock fault will return, checks that prediction and reports the period over the host bus.

[![One extra clock separates two otherwise identical traces](demo/period.png)](docs/period.md)

## Would you reconnect after seven clean tests?

[Try the intermittent peripheral](docs/trials.md). A single replay lets the same fault back into service. Echo varies the gap between replays and catches it on trial eight. Switch to a stable timing change to see the chip learn the new delays and reconnect.

[![Trial eight catches a missing sample while the client output stays disabled](demo/trials.png)](docs/trials.md)

## Would the new model make the same mistake?

[Try autonomous recovery](docs/recall.md). Move the teacher’s timing boundary and Echo comes back with a corrected model. Switch to a counter that cheats on every 39th request. The counter passes both training rounds. Echo then replays the actual failure with the client output disconnected, catches the same error and refuses service.

[![A private replay while the client output stays disabled](demo/recall.png)](docs/recall.md)

## Teach it, then try to fool it

[Watch Echo stop on the fourth request](docs/vigil.md). Engine A adapts its training sequences from 14 to 38 requests. A bad peripheral can still pass training. Keep the teacher connected and watch A release both outputs when their replies disagree. The monitor takes four clocks to stop, so the first wrong pulse can escape.

[![An early teacher reply shuts down the replica](demo/vigil.png)](docs/vigil.md)

## Same question, different reply

[Discover a peripheral’s hidden state](docs/history.md). Send 7 clocks, then 12, then 7 again. The middle request silently changes the teacher’s bank. Echo learns that transition and both timing boundaries in hardware. Try the faulty teacher to see the full scan catch a change the fast search missed.

[![Two seven-clock requests get different replies from the teacher and its learned copy](demo/history.png)](docs/history.md)

## One chip, two engines, no teacher program on the learner

[Try the active learner](docs/query.md). Engine A sends engine B a series of pulse widths. In 9–10 questions it learns the boundary, delay and duration of two replies. Then both engines answer the same requests. Give the teacher a secret exception at width 7 and see why the optional full scan matters.

[![Echo compares the teacher and its replica](demo/query.png)](docs/query.md)

## Show the chip 39 different messages on the same wire

In [the offline workbench](demo/live.html#consensus), choose **Echo · when to stay silent**. Move the missing gap and compare the sender with the wire. The chip cannot tell which pulse hides two requests. Mode 57 withholds disputed answers. On 94 held-out sensor frames it answered all 3,760 requests. [Try the faster sender that defeats the learned limits](docs/consensus.md).

[![Intended message, wire, internal sample and two output lanes](demo/consensus.png)](docs/consensus.md)

## Delete a pulse and watch the receiver recover

Open [demo/live.html](demo/live.html) locally and choose **Echo · self-healing sync**. Inject 80 bursts into one packet. The old receiver misses all 40 replies. The new one gets all 40. Now erase a complete gap between two marks. Echo skips the damaged pair and keeps the remaining replies aligned. [See how it works and the hidden loss that still fools it](docs/sync.md).

[![Wire, internal sample and response strobes in the synchronization experiment](demo/sync.png)](docs/sync.md)

## Swap the device without telling the chip

[Try autonomous recovery](docs/recovery.md). A bad lesson arrives first. Echo retries on its own, then two devices send identical pulses that require opposite answers. The chip gets all 72 scored marks right. Change the stream to **Limit · three outliers** to see exactly where it fails and when it recovers. For this branch's workbench open [demo/live.html](demo/live.html) locally. The hosted workbench follows the latest deployed layout.

[![Echo recovers after a broken lesson and a change of device](demo/recover.png)](docs/recovery.md)

## Can the chip learn the timing itself?

[Give Echo a two-clock error](https://spandan-kumar.github.io/tt-loom/demo/live.html#echo). With counter `5D`, all 40 probes get the wrong reply. Select `59` to recover all 40 using the same training frame. Then choose **Limit · ambiguous** to see why even perfect timing measurements cannot always settle the answer.

Echo can take over engine A while B stays programmable. The chip learns pulse timing autonomously. For stateful devices the host probes a resettable peripheral, infers a bounded model and loads a response table. [See the frozen Loom baseline](https://github.com/spandan-kumar/tt-loom/tree/baseline-zero).

**[When both edges move](docs/skew.md)**

Two sensors teach the same old counter values and then demand opposite replies. Echo can now tell them apart. One frame trains the chip to handle independent errors of three clocks on the low and one on the high under the [timing model](docs/skew.md#what-the-guarantee-covers). [Try the proof](formal/skew.py) with `python3 formal/skew.py` and the pin test with `tools/test.sh COCOTB_TEST_FILTER=skew`.

**[Two identical pulses, opposite answers](docs/tracking.md)**

Send one command and a training frame. Then change speed on every bit. A 32-clock high following a 64-clock low fires A1. The same high following a 24-clock low fires A2. Echo learns the split and measures each new symbol against its own low interval. [Run the pin test](test/echo_test.py) with `tools/test.sh COCOTB_TEST_FILTER=tracking`.

**[One frame teaches the chip](docs/calibration.md)**

Send one command, then leave the host idle. Echo learns a pulse-width boundary from 40 unlabeled requests. The next frame drives two output lanes or a programmable response table. The [pin test](test/echo_test.py) trains on a recorded AM2302 reply and reads a DHT11 payload.

[Run the calibration proof](docs/calibration.md#what-is-proved) with `python3 formal/calibration.py`. Six Yosys checks cover arbitrary pulse order, minimum support and timing margin.

**[Turn a real sensor capture into a working emulator](docs/field.md)** · [Offline scope](demo/field.html)

One recording teaches Loom to play a humidity sensor on engine B and read the result with Echo. All five bytes fit on the chip before playback. Run `python3 tools/sensor.py` or open `demo/field.html` after cloning. The lab tested the same learned threshold on 94 further recorded frames.

[![Sensor capture and simulated engine B pins](demo/field.png)](docs/field.md)

**[Watch Echo correct a missing state transition](docs/relearn.md)** · [Pin replay](demo/repair.html) · [Generated test program](examples/repair.loom)

Two writes exposed a protocol change. The host learned the new behavior and compiled the failure into a 14-instruction regression test. Engine B asks the questions and displays the reference. Echo answers from its new image. Run `python3 tools/selftest.py` or open `demo/repair.html` after cloning to compare both simulations.

**Try it without examples.** Run `python3 tools/selftest.py --no-examples`. Given only the old profile and access to resettable pins, the host discovers which two writes and read expose the change. [Why pairs miss it and 63 extra checks suffice under the two-state model](docs/relearn.md#take-the-usage-examples-away).

**[Try preflight](docs/echo.md#test-a-device-before-loading-it)** with `python3 tools/teach.py`. See two devices agree in training, then watch one fail a two-pulse test.
