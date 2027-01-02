<!-- SPDX-License-Identifier: MIT -->
# Needle Pass

The host loads one octet before launch. A controller requests its eight bits
in order, least significant first. On each request the controller decides
whether the device must switch lanes halfway through the reply. The finishing
lane also determines the reply's start time.

## Clock and controller

All times are integer pin ticks. Tick 0 is the launch acknowledgement.
An interval [a, b) includes a and excludes b. Times refer to external pins.
The device's two clocks of input synchronization count toward the reply delay.

- Pin 0 is REQUEST. Pin 1 is TURN. Pins 2 and 3 are the two reply lanes.
- The controller starts with both inputs low. Its first REQUEST rises at
  tick 32, 36, 40 or 44. Each subsequent rise comes 84, 88, 92 or 96 ticks
  after the previous rise. No schedule or turn choices are supplied to the host.
- For each rise at tick s, REQUEST is high throughout [s, s+60).
  TURN is a single controller-selected bit held constant over that interval.
  Both inputs are zero between requests and after the eighth. All other
  external inputs are zero. Respond once per rise.

## Device reply

Let b be the next host bit and d be TURN for this request. Define the exit
bit e as b XOR d. The first reply tick is a = s + 32 + 8e.

Both reply pins must be enabled for exactly [a, a+16), with no gap.
For [a, a+8) drive lane b high. For [a+8, a+16) drive lane e high.
Lane 0 means pin 2 and lane 1 means pin 3. Drive the other lane low.
If TURN is zero the same lane stays high for all 16 ticks.

| b | TURN | a − s | first 8 ticks | next 8 ticks |
|---|------|-------|---------------|--------------|
| 0 | 0 | 32 | 0x04 | 0x04 |
| 0 | 1 | 40 | 0x04 | 0x08 |
| 1 | 0 | 40 | 0x08 | 0x08 |
| 1 | 1 | 32 | 0x08 | 0x04 |

The table gives full output bytes. OE is 0x0C during each reply.
At every other tick, including launch, all outputs are disabled. Disabled
bits are recorded as zero. Never drive any other pin. There are no bytes
to return to the host.

Let L be the eighth rise. The final exchange ends at L+64, followed by
48 idle ticks [L+64, L+112). The device must release on time after the
last reply and be halted by the end of that tail. It may halt earlier
once the last reply is complete. The last observed tick is L+111.

## Example

With host byte 0xA6 the first two bits are 0 and 1. Suppose the first
rise is at 40, the second at 132, and both have TURN high. The controller
drives 0x03 on [40,100) and [132,192). The device replies as follows.

| ticks | OE | output |
|-------|----|--------|
| [0,80) | 0x00 | 0x00 |
| [80,88) | 0x0C | 0x04 |
| [88,96) | 0x0C | 0x08 |
| [96,164) | 0x00 | 0x00 |
| [164,172) | 0x0C | 0x08 |
| [172,180) | 0x0C | 0x04 |
| [180,192) | 0x00 | 0x00 |

Six more requests follow.
