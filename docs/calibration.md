# One frame teaches the chip

Start with A0 low. Send one 7-bit command, `0x7c`, then stop touching the host bus. Give A0 twenty repetitions of a 12-clock and a 40-clock high pulse separated by low clocks. A1 and A2 remain released. When the fortieth pulse ends the chip learns 26 as its decision boundary. A pulse of width 26 now produces a three-clock A1 strobe. Width 27 produces A2. Both start four ticks after the first low sample.

Run `tools/test.sh COCOTB_TEST_FILTER=calibration` with the [test environment](../README.md). The test also interrupts a real AM2302 recording, supplies a complete training frame, then switches to a DHT11 capture. The chip finds the 40 data slots, locks and classifies the next payload with no host intervention. [Capture provenance](../examples/field/README.md). The recordings are replayed in simulation.

## Interface

Use the [host handshake](isa.md). A 7-bit command C is `chip.cmd(C & 63, C >> 6)` with the Python driver. The first two commands below replace A immediately. B remains programmable.

| Command | Operation |
|---|---|
| 7c | Learn from the next 40 raw high pulses on A0. Use the built-in strobes |
| 7d | Learn from a framed sensor transaction on A0. Use the built-in strobes |
| 7e | Arm a full Echo image with raw training instead of 79 |
| 7f | Arm a full Echo image with framed training instead of 79 |
| 7a | Exit Echo and release A |

For programmable responses, enter with 78 for A0 or 7b for internal B0. Load all 22 chunks of an [Echo image](echo.md), then send 7e or 7f. The learned split selects columns 0 and 1 of each state. The image still controls state transitions, masks, delays and durations. Its three original cuts and columns 2 and 3 are ignored. An incomplete image cannot arm. Ordinary 79 retains the original four-column behavior.

Once training has started, an A command such as 00 reads status. Zero means waiting, one means rejected, and bit 6 set means locked with the cut in bits 5 through 0. Do not poll with 00 while loading an image because it appends a chunk. A rejection is sticky. Re-enter to start fresh. Keep A1 and A2 free of other drivers. They are high impedance before lock and on rejection, then driven low between replies.

In raw mode supply the training pulses with at least one low sample between them. Leave the line low while entering. In framed mode a low interval of 192 clocks starts a transaction. The next two high pulses are turnaround and acknowledgment. The following 40 highs are data. A new long low restarts incomplete training. After lock the same framing rule selects data for the responder. At 1 MHz a tick represents one microsecond in the bundled sensor captures. This framing gate assumes clean edges. It does not validate the sensor checksum or distinguish every malformed frame.

## What is inferred

The [fitter](../src/calibration.v) counts pulse widths after synchronization. Widths saturate at 63. The first observation seeds an interval. Subsequent pulses join it if its diameter stays at most four ticks, otherwise they feed a second interval. The chip remembers four endpoints, two counts and no raw training frame. The first interval can be the long one.

After 40 pulses both groups must have at least four members, span at most four ticks each and have at least eight ticks between their nearest endpoints. The short group must stay within 4 through 44 and the long group must start at 16 or later. These checks allow nominal centers in 6 through 42 for short pulses and at least 12 ticks higher for long pulses, with up to two ticks of training jitter. They reject a stationary 7/15 pair that fooled the first interval design. The learned cut is the floor of the midpoint between the largest short and the smallest long. The time scale stays fixed until re-entry.

The 40-pulse format, two classes and the meaning of each class are supplied by design. The split is learned on silicon. The general [state machine learner](relearn.md) still runs on the host. There is no claim of general protocol discovery. Two stationary classes at 10 and 18 can look identical to 8 and 20 observed with inward jitter. Three physical populations at 10, 14 and 34 can look like two. A lock means that an admissible explanation exists.

## Competition between architectures

Three Codex agent assignments independently implemented interval bounds, streaming centroids and a pair-width occupancy histogram. A common Icarus test applied the same frames to each RTL implementation and its functional CMOS5L mapping. The interval core and histogram both handled 1,240 positives and refused 800 negatives. Centroids missed six positive cases. The initial standalone estimates were 4,532, 3,810 and 5,947 µm² respectively. The interval design retained precise endpoints. Peer attacks then motivated the feasibility checks above. Estimates exclude placement and routing. See [pin tests](../test/echo_test.py) for the integrated design.

## What is proved

Run `python3 formal/calibration.py` with Yosys installed. The [harness](../formal/calibration.vh) adds reference counters and assertions in a temporary copy of the production fitter. Six SAT queries check two inductive arguments.

* **Coverage and soundness.** Let the solver select any observed sample. After reset, the tracked sample stays inside its assigned interval as the endpoints expand. At lock, the two intervals admit centers separated by at least 12. The first center is the larger of 6 and the largest short minus two. The second is the smaller of 63 and the smallest long plus two. These same centers cover any selected sample with at most two ticks of error. Both classes have at least four observations.
* **Recovery and margin.** Fix any allowed pair of centers. Each valid width can come from either center with up to two ticks of error. The first sample can belong to either population. The reference counts and intervals remain consistent after every valid pulse, idle cycle and clear. After 40 pulses, four or more observations per class guarantee lock. The threshold still separates future pulses with up to three ticks of error. Insufficient support gives a fault.

These properties cover the synchronous fitter, including arbitrary arrival order. They do not prove what a sensor intended, the electrical behavior of a wire, or framing under noise. A separate simulation checks synchronization, framing, output enables and response timing.

For a second test, the lab started the full RTL with one 7d command and a recorded AM2302 training frame. Without further commands, it replayed the 94 supported frames from the [transfer experiment](field.md). All 3,760 strobes matched a decoder comparing each mark with the preceding low. The test also ran at 0.50, 0.75, 1.15 and 1.35 times the recorded durations. Each run used a fresh training frame at the new scale. The threshold stays fixed within a run.

The three agents contributed 23 peer challenges. After adding the center bounds, the selected core handled all ten supported positives and rejected eight distinguishable negatives. Three further negative examples were indistinguishable from allowed jittered signals and locked. Two wider-jitter examples were refused. The lab also weakened each of the lower timing bound, minimum support and interval update in turn. The proofs caught all three changes.
