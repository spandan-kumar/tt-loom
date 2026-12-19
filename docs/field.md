# A captured sensor becomes two chip programs

[Offline scope](../demo/field.html) · [Capture compiler](../tools/sensor.py) · [Pin test](../test/echo_test.py)

The input is a real single-wire logic analyzer recording. One program makes engine B act like the sensor. The other sets up Echo on A to turn the pulse widths back into bits. A pull-up and a connection between B0 and A0 are modeled outside the chip. All five bytes fit in B's input FIFO before the request arrives. The host stays idle during the reply.

## Try it

Open `demo/field.html` from a checkout and choose a byte. Move the threshold below the short pulses and watch the decoded bytes change. The two traces above the slider are fixed measurements from the source capture and pin simulation. The slider runs a separate experiment in the browser.

Generate an assembly program, payloads and 24 Echo commands using Python 3.11 or newer.

```sh
python3 tools/sensor.py --out my-sensor
python3 tools/loom.py my-sensor/responder.loom
python3 tools/sensor.py examples/field/dht11_1mhz.sr
```

To reproduce the two pin comparisons, run `tools/test.sh` and `python3 tools/capture.py`. The [test](../test/echo_test.py) loads the program over the external command port, supplies the measured request duration, resolves the open-drain line and compares every output sample. The testbench uses accelerated digital clocks. One tick represents one microsecond in this application, corresponding to a 1 MHz chip clock. No live board measurement was made.

## What the host learns

The host knows the format. It looks for a long low request, release, acknowledgement, 40 data slots and the final low. It reads a 1 MHz sigrok channel named SDA. The biggest gap in the sorted data-high widths gives a decision threshold. The host takes medians of the short and long groups and of the framing intervals. It checks that the last byte equals the low byte of the sum of the first four. A different frame shape, missing separation or bad checksum stops compilation.

| First recorded reply | AM2302 | DHT11 |
|---|---:|---:|
| Reply bytes | 02 D1 00 EE C1 | 24 00 1B 00 3F |
| Short / long high in ticks | 27 / 73 | 24 / 71 |
| Decision threshold | 50 | 46 |
| Request release to reply | 22 | 44 |
| Acknowledgement low / high | 79 / 81 | 51 / 86 |
| Data low | 54 | 54 |

Engine B uses 22 words. Its two branch paths cost the same overhead, including at byte boundaries. A byte load on the final loop cycle of a byte replaces a one-cycle pad on the other path. Changing the payload requires five new FIFO bytes. Echo emits a three-clock pulse on A1 for a zero or A2 for a one, starting four clocks after a falling edge. Its width counter saturates at 63, safely above these two thresholds. The observer skips the release and acknowledgement strobes in this controlled replay.

The responder handles a single clean request. It samples for low again after 200 ticks, then waits for release. It does not implement detailed wake timing rejection, a conversion pipeline or a physical humidity model. The decoder assumes valid framing. The checksum can miss compensating errors. Echo has no on-chip checksum decision or input glitch filter in this mode.

## Transfer across recordings

The lab fixed the threshold at 50 from one AM2302 reply and applied it to 94 additional recorded 40-bit frames. It compared every output clock of loaded RTL and a functional cell mapping with a separate decoder that compares each high with its preceding low. All 3,760 bits agreed. Two AM2301 frames with 64 data slots were excluded by the format check. Across six recordings resampled in software at two time scales and four phases, all 48 additional RTL replays matched. These are tests on a particular corpus. The field measurements and the simulated perturbations are separate.

Try the long capture with the original threshold. From the [pinned sigrok directory](https://github.com/sigrokproject/sigrok-dumps/tree/0ad13477abc959d37fc9a5acbd23901c371c9c76/am230x/am2302/tests), save `am2302_1mhz_200s.sr` in the checkout root.

```sh
python3 tools/sensor.py --calibrate-on examples/field/am2302_1mhz.sr am2302_1mhz_200s.sr
```

That capture yielded 88 frames with 43 distinct payloads. The scope displays the first reply in each of the two bundled files. [Source and attribution](../examples/field/README.md).

## Learning without a known starting state

[The active learner](../tools/field.py) handles a different problem. It takes repeated samples of a four-command device with unknown state at attachment. Call `field.learn(record)` where `record(take, word)` returns one byte per clock on lanes 2 and 4 in response to `field.stimulus(word)`. Each take represents a new attachment. Use a simulator or a peripheral safe to exercise with those requests.

The learner tries a command that brings different starting histories to the same state. It checks successor replies after different lead commands. A missing pulse can be an erasure. A second coherent output lane for the same request vetoes that consensus even if rare. The learner limits each attempt to 3,000 takes and five million samples, and tests triples, repetitions and mixed histories before emitting commands.

The profile is qualified only for widths 6, 18, 30 and 42 with 64 idle clocks between pulses. Send the reported prefix to the original device and discard that reply. Start Echo from its loaded initial state for the subsequent traffic. The intermediate widths in the binary image have no qualification. A correlated failure or an unobserved third state can evade finite tests.

Codex wrote the host software and tests. Three separate agent assignments supplied synthetic clock drift, intermittent corruption and unknown histories. The first trial recovered six of nine compatible models and refused all six traps. After opening those results, separating erasures from contradictory replies recovered the remaining three on retest.
