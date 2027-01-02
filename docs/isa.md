# Programming Loom

Each of two identical engines issues one instruction on a rising edge when ready. Both observe synchronized inputs 0–7. A drives pins 0–3 and B drives 4–7. Output masks always use **local** bit numbers 0–3. Only the input selectors in `sample`, `if` and `wait` use absolute pin numbers.

## How to draw one symbol

```
# Generate a two-wire differential symbol on pins 0 and 1.
get host
drive 3 1 3 @2
lsb   3 2 3 @2
halt
```

Load this program into A. Supply a byte with low bit 1. On the first launch, the base pattern 01 XOR 11 drives 10. Two clocks later, the second launch drives 01 and shifts TX right. A low bit of 0 reverses both patterns. Changing the masks turns the same operations into a clocked data bus, open-drain signalling or a single output.

## Encoding and time

Each 24-bit word holds an opcode in bits 23..20, a delay in 19..12 and an argument in 11..0. Append `@N` to occupy N clocks (1–256, default 1). The stored delay is N−1. Side effects happen on the **first** clock. A blocking instruction retries with no repeated side effects. Its duration begins on success or timeout. A branch costs its stated duration on either outcome. HALT releases immediately.

The PC advances modulo 64. A fetch outside the loaded prefix faults and releases all four pins after the previous instruction's delay. An exact 64-word image wraps. Use an explicit loop or halt. Programs are local, contiguous and loaded from PC zero. No self-modification.

The assembler accepts one operation per line, optional `label:` before it, whitespace between operands, Python-style integers (e.g. 0xff) and # comments. Labels are case-insensitive. Listings display hexadecimal PCs. The timing checker takes decimal PCs. Use `-o` to produce three big-endian bytes per instruction.

## Instruction reference

In this table, N is a byte, P an absolute pin, L a logic level, T a label, C one of x or y, Q one of host or link. A vertical bar separates alternatives. The argument column gives the complete encoding as a sum of disjoint fields. Omitted bits are zero.

| Op | Assembly | Argument | Action |
|---|---|---|---|
| 0 | `drive E V [M]` | 256E + 16V + M | Launch using the selected TX end |
| 1 | `lsb E V [M]` | same | Launch using TX bit 0, then shift right |
| 2 | `msb E V [M]` | same | Launch using TX bit 7, then shift left |
| 3 | `sample P lsb/msb [plain/crc]` | P + 8 if msb + 16 if crc | Shift input into RX, optionally fold it into CRC |
| 4 | `wait P L [T]` | 512P + 256L + optional (128 + T) | Block for level, snapshot elapsed clocks, optionally jump on timeout |
| 5 | `if P L T` | 512P + 256L + T | Jump if synchronized level matches |
| 6 | `count C N` | 2048 if y, plus N | Set an 8-bit loop counter |
| 7 | `loop C T [Q]` | 2048 if y, plus T, optionally 1024 for host or 1536 for link | If nonzero, decrement and jump. Optional fetch replaces TX only on taken path |
| 8 | `get Q` | 512 if link | Pop a byte into TX, blocking if empty |
| 9 | `put Q S [N]` | 2048 if link, plus 256S + optional N | Push selected byte, blocking if full |
| A | `cfg F [N]` | 256F + N | Configure engine |
| B | `alu F [N]` | 256F + N | Update TX |
| C | `br [!]condition T` | 256 × condition + 128 if inverted + T | Jump on predicate. `br always T` jumps unconditionally |
| D | `halt` | 0 | Release outputs and stop. Queued data remains readable |
| E | `tap E V [M]` | as drive | Launch with the complement of CRC bit 0 |
| F | `drain E V [M]` | as drive | Same as tap, then shift CRC right with zero fill |

`nop` encodes C with reserved false condition 15 and target 0. It preserves pins. In all launch operations E, V and optional M (default 0) are four-bit vectors. The desired level is V XOR M when the source bit is 1, otherwise V. With open-drain mask D, the two registered outputs are `OUT = level & ~D` and `OE = E & ~(D & level)`. Changing D affects the next launch. After changing bus type, first release the pins. TX shifts zero-fill. LSB-first sampling inserts at the top of RX and shifts right, MSB-first sampling does the reverse.

### Function numbers

The following lists are in encoding order, starting at zero.

* **put** selects `rx tx imm lo hi pins crc yx`. Only imm takes N. lo/hi read the elapsed-time snapshot, crc reads the uncomplemented low byte, yx concatenates the low nibbles of Y then X.
* **alu** selects `load xor and or add rx pins ror rol lo crc`. The first five take N. Addition wraps to eight bits. Rotates move one bit. The last two copy the low byte of the time snapshot or CRC.
* **br** tests `always tx0 rx0 bit host link timeout equal crc0 parity x0 y0`. The suffix 0 means equal to zero. bit reads the selected TX end. host and link mean data available to GET. timeout is sticky. equal compares TX and RX. parity means an odd number of ones in RX. Prefix the name with ! to invert.

| cfg | Operand | Effect |
|---|---|---|
| 0 od | mask 0..15 | Set open-drain bits |
| 1 limit_lo, 2 limit_hi | byte | Set low/high byte of the wait limit |
| 3 mode | 0..3 | Bit 1 selects TX bit 7 for drive and br bit. Bit 0 enables CRC on lsb/msb |
| 4 seed | 0 or 1 | Fill CRC with that bit |
| 5 poly | byte | Shift polynomial right 8, insert N at the top. Load four bytes least significant first |
| 6 rx | byte | Replace RX |
| 7 mark | none | Snapshot elapsed clocks and clear the timer |

CRC uses the reflected recurrence `(crc >> 1) ^ (poly if (crc[0] XOR bit) else 0)`. A sample marked crc always folds its input. Shorter CRCs work by clearing unused high bits of both seed and polynomial. USB initializes 16 ones by draining 16 of the initial 32 with OE zero.

The 16-bit elapsed counter advances every running clock, including delays and stalls. A completed WAIT or MARK captures the old count and resets it to zero. Consecutive captures D clocks apart report D−1 modulo 65536. A WAIT with a target and nonzero limit K times out on its Kth unmatched issue, sets the sticky flag and branches. A matching level wins on that clock. Without a target or with limit zero, WAIT can stall forever.

## Host bus

Hold ui_in zero during reset. Keep reset asserted for multiple rising edges with the project selected. Bring it high away from a rising edge. Assert ui[6] for B, put command on ui[5:0], then toggle ui[7]. Hold all bits stable until uo[7] follows the toggle. Sample the seven-bit response after settling. The driver reads a second time for this reason. A new toggle acknowledges exactly one operation. This is a bundled-data crossing, so do not send a second request early. Protocol pins pass through two flip-flops and are consumed on a subsequent edge. Inputs must last long enough to be sampled. This does not guarantee simultaneous sampling of changing multi-bit buses.

| Command (hex) | Operation |
|---|---|
| 00–0f | Shift low nibble into the bottom of a 24-bit staging register |
| 10 | Clear selected engine, image length, staging, errors and its three outgoing/host queues |
| 11 | Append staged instruction. Reject when running or at capacity |
| 12 / 13 | Start at PC 0 / stop and release pins |
| 14 | Start both on one clock, ignoring lane select |
| 20–2f | Enqueue byte made from staging low nibble followed by command low nibble |
| 30 | Status, bits 6..0 are rejected, fault, timed out, running, host input full, host result available, stalled |
| 31 | Current PC. During a delay this points at the next instruction |
| 32 / 33 | Peek result high nibble / return low nibble and pop. Empty pop rejects |
| 34 | Loaded word count, 0..64 |
| 35 / 36 | Synchronized pins low/high nibble |
| 37 | Bits 6..0 are incoming link empty, outgoing link full, outgoing link empty, result full, host input empty, stalled, current PC valid |

Send 7B, 20, H, L, 55 for [seeded diagnosis](shuffle.md). H and L are the upper and lower six bits of a host-supplied challenge from 0 through 4095. For example, 7B, 20, 28, 25, 55 selects A25. Keep A1 idle throughout recovery. Read 00 bit 6 for service, 03 for phase and 05 for the inferred period. A period estimate means the client remains disconnected.

Send 7B, 10, 55 to [diagnose a periodic disagreement](period.md). 16 clean trials are required for service after a retraining pass. Any private failure prevents reconnection and may trigger further diagnostic replays. Read 05 for an inferred period of 2–16 clocks or zero if unresolved, 03 for phase and 00 bit 6 for service. Keep A1 idle throughout recovery.

Send 7B, 08, 55 to [check eight replay phases](trials.md) after one full retraining. Read 04 for the number of complete trials (0–8), 03 for recovery phase and 00 bit 6 for service. Keep A1 low during recovery. The teacher must tolerate repeated requests.

Send 7B, 01, 55 to enable [one automatic recovery attempt](recall.md). During recovery the client must remain idle. Read 03 for phase and use 00 bit 6 for service authorization.

For [adaptive tests and continuous verification](vigil.md), send 7B then 55 with no intervening writes. Keep the teacher connected. A3 forwards requests in service. Read 00 for status, 01 for bank flags after lock and 02 for the saturating request count. Stop codes 4, 5 and 6 indicate a missing high, unexpected high or activity during the reset guard. Re-arm explicitly.

To learn [hidden state](history.md), send 78 then 55 without loading any chunks. After lock 00 reads the current cut with bit 6 set and 01 reads the two-state flag and bank in bits 1 and 0. From normal mode the full seven-bit value 55 starts [active interrogation](query.md). The values 56 and 57 select [uncertainty-aware strobes](consensus.md), 5c and 5e select [self-healing synchronization](sync.md), 58 and 5a select [autonomous recovery](recovery.md), 59 and 5b select [independent edge timing](skew.md), 5d and 5f select [relative timing](tracking.md), 78–7b control [Echo](echo.md) and 7c–7f select [absolute calibration](calibration.md). These use lane B encodings that otherwise have no engine operation.

Command effects occur at acknowledgment. Mutations reply with **pre-operation** status. Other unassigned commands return status. A rejected operation sets bit 6 until clear. Push into full and pop from empty leave queue state unchanged on that side even if a peer transfers on the same edge.

Start and stop reset the execution registers, delays, timers, fault and timeout. CRC resets to all ones and polynomial to 0xedb88320. Other data/configuration registers reset to zero. Queues and loaded words survive start and stop. Clear both engines when replacing a pair, since the sender owns each link. Reset and deselection invalidate all state. Program and FIFO storage cells need no power-up value because only committed entries are accessible.
