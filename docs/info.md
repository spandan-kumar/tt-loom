## How it works

Loom runs two programmable wire engines on a common clock. Each has 64 instructions of 24 bits, four bidirectional outputs, access to all eight synchronized inputs, two counters, separate TX and RX shifts, a timer and a programmable CRC register. Engine A drives uio 0 through 3. Engine B drives uio 4 through 7. Each engine has eight-byte host input and result FIFOs and an eight-byte link to the other engine.

A launch sets four pin levels and enables on the same clock. It can apply an XOR mask selected by a data bit, shift TX and update CRC. The duration field holds that decision for 1 to 256 cycles. A loop can also fetch the next byte. This lets one program generate a packet and a second program maintain the line code.

The repository includes the assembler, a Python host, example programs and a waveform viewer. Open demo/live.html offline to edit programs, inspect pin timing and export binaries. Try rails_a and rails_b together to exchange a byte using per-bit acknowledgements, or spi_pair and spi_target to exchange bytes in both directions. The programming manual is in docs/isa.md.

For a randomized timing test, send 7B, 20, H, L, 55 hex. H and L are the two six-bit halves of a fresh 12-bit challenge from the host, high half first. After a live fault and full retraining, the controller tests a recorded request sequence and can schedule sixteen timing challenges to check a possible fault period. Up to 48 private words may be sent. Keep A1 low during recovery. Read 00 bit 6 for service, 03 for phase and 05 for the estimated period. A private mismatch prevents reconnection. See docs/shuffle.md for examples and limits.

To infer a fault period, send 7B, 10, 55 hex. Echo checks up to 16 private replays after relearning. A private error prevents reconnection. Up to 64 replays in total let Echo measure recurrence and test a one-clock timing change. Keep A1 low during recovery. Read 03 for phase and 05 for the inferred period of 2–16 clocks or zero if unknown. Check 00 bit 6 before resuming service. Only use a teacher that tolerates repeated requests. See docs/period.md for the assumptions.

For eight private replays after one automatic retraining, send 7B, 08, 55 hex. Read 04 for completed trials from 0 to 8. The gaps between trials vary from 196 to 205 clocks to cover every phase of free-running periods of two through eight clocks. Wait for 00 bit 6 before resuming requests. See docs/trials.md.

For one automatic recovery attempt, send 7B, 01, 55 hex. This variant of the connected monitor below records a request sequence and retries with a full scan. Keep A1 low until 00 bit 6 indicates service. During the private trial A3 repeats the saved requests and A2 stays disabled. Read 03 for the recovery phase. Use only a teacher that tolerates repeated requests. See docs/recall.md for the recording limits.

Send 7B then 55 hex with no intervening writes for adaptive verification. Keep the same teacher connected after lock. A3 forwards client pulses from A1 and the chip compares the teacher on A0 with the replica on A2. Use 74 idle clocks between requests or at least 196 for reset. After a mismatch the chip releases A2 and A3, four clocks after the divergent replica sample. An incorrect pulse can escape. Read 00 for status and 02 for the request count. Codes 4, 5 and 6 on 00 mean missing high, unexpected high or activity during the quiet guard. See docs/vigil.md.

Send 78 then 55 hex with no intervening writes to learn a resettable two-bank device. Use the same wiring and scan selection as 55 below. The teacher must retain its state across 74 idle clocks and reset across 196. On lock, 00 gives 64 plus the active boundary and 01 gives the two-state flag and current bank in bits 1 and 0. Hold A1 low for 128 clocks to reset the replica bank. See docs/history.md for the model and limits.

From normal mode send 55 hex to actively learn an external two-class pulse device. Keep A2 and A3 free of other drivers. A3 generates the probes and A0 receives the teacher's response. Hold A1 high through acknowledgment for a full scan or low for a fast search, then keep it low until lock. Read status with 00. Bit 6 marks success. Then send new requests on A1 and observe the learned response on A2. A teacher with an isolated exception can fool fast search.

Send 56 hex for conservative replies or 57 for limits learned from a clean lesson. Allow 352 low clocks before each header. Both modes withhold uncertain strobes. Mode 57 relies on future symbols lasting at least the shortest training symbol minus four clocks, clamped to 27 through 127, and lows no longer than the longest training low plus three clocks. A faster device can defeat it.

Send 5c hex for input repair. Keep A0 low for 160 clocks or more. Follow with 20 high, 50 low and 55 high, then 40 symbols. Subsequent packets receive replies eight clocks after the corresponding falling edges. Detected merged symbols cost two slots. Command 5e selects this mode for a loaded table. See docs/sync.md for timing assumptions and omissions.

Send 58 hex to teach Echo with automatic recovery. An accepted 40-symbol lesson enables replies at the next frame. Each new frame supplies fresh evidence for disputed symbols. Leave A0 low for at least 192 clocks between frames and send two header pulses before the data. See docs/recovery.md for response eligibility and deliberate omissions.

An optional Echo mode replaces engine A with a learned pulse responder. Its host compiler infers a bounded two-state machine from black-box observations. Two 58-bit rolling schedules merge overlapping replies. Engine B can drive internal test pulses while A1 and A2 emit replies. See docs/echo.md for the full image format.

Echo can also learn a pulse width threshold directly from 40 high pulses. With A0 low, send host command 0x7c. Alternate high pulses of 12 and 40 clocks with two low clocks between them. After twenty pairs the chip accepts a cut of 26. Subsequent short and long pulses produce three-clock strobes on A1 and A2 respectively. Command 0x7a leaves Echo mode. See docs/calibration.md for framed input and programmable replies. For a framed signal with a low time reference before each high, use 0x5d for built-in strobes or 0x5f to arm a loaded table. See docs/tracking.md for the timing limits. Commands 0x59 and 0x5b use the same frame and response options with independent timing errors on the low and high. See docs/skew.md for bounds and proof.

## How to test

Select the project and supply a 40 MHz clock. Hold ui_in at zero for several clocks during reset. For each operation put the engine number on ui[6], the command on ui[5:0] and toggle ui[7]. Keep the bus stable until uo[7] matches ui[7]. The reply is on uo[6:0].

For a first scope test, clear A with command 0x10. Send six commands 0, 0, 0, 1, 1, 0 to stage the word 0x000110, then 0x11 to append it. Repeat with 12, 0, 0, 0, 0, 0 and 0x11 to append 0xc00000. Command 0x12 starts A. Pin A0 should stay high. Command 0x13 stops A and releases the pin. Reprogram after reset or deselection.

For a longer capture, load examples/manchester_a.loom and examples/arp_b.loom into A and B. Command 0x14 starts both together. Observe the two complementary Manchester outputs on A0 and A1. The frame occupies 2304 clocks.

## External hardware

The host needs eight outputs and eight inputs. A logic analyzer can observe the demonstrations. Use pull-ups for open-drain I2C. The USB program expects a 36 MHz clock and pad readback. Ethernet and USB demonstrations produce digital waveforms. A suitable external physical interface is required for connection to a cable.
