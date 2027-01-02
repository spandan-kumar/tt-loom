<!-- SPDX-License-Identifier: MIT -->
# Shuttle-8 receiver

The public assembler accepts `program.loom` as 28 words (84 bytes). Engine A
uses the normal start state. No instruction drives the pins or changes the
output enables. The result FIFO needs two free slots if the host leaves both
bytes queued through halt. I assume a fresh run with that space available.

## Data and faults

Before run i, RX holds the i fresh bits in order, TX holds the i fault bits
in order, and Y is the expected echo. Both prefixes start empty and Y starts
at 1. Sampling MSB first shifts RX left and inserts the fresh bit at bit 0.
Since i is at most 7, TX bit 7 is clear, so rotating TX left inserts zero.
The two conditional XORs toggle that bit once for Y = 1 and once for high
echo, leaving exactly the mismatch bit. The new Y comes only from the fresh
wire. The two halves exchange A and B. X starts at 3 and takes three backward
branches, giving four pairs. The example therefore yields B2 then 20 in hex.

## Timing

The first wait for high issues at clock 3. Relative to the synchronized high
edge, the sample issues at +1, the last wire test by +8 and the wait for low
by +10. That wait succeeds at +48. The next wait for high starts at +49 or
+50, ahead of the earliest next edge at +80. On the final pair the loop falls
through at +49, the two puts issue at +50 and +51, and halt issues at +52.

These offsets use the levels seen by the engine. If the input schedule is
specified before the synchronizers, their common delay adds to the offsets
relative to the external edge. The documented two-stage crossing fits easily
within the 59 clocks of slack to the +111 deadline.

## Checks

I checked the assembled listing and the prefix recurrence for all 65,536
reading and fault-mask combinations. Timing follows from the instruction
counts above. No RTL or external simulator was used.
