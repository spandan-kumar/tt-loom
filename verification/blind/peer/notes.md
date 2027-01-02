<!-- SPDX-License-Identifier: MIT -->
# Needle Pass timing notes

I assumed the external level at tick s is available to an instruction at
s+2, counting both synchronizer clocks. A launch changes the observed pins
on its issue tick. These follow the spec's delay convention and the ISA's
first-clock rule. The only timing distinction worth calling out is that the
WAIT duration includes its successful issue tick. I found no open ambiguity.

A starts with its documented reset state and exactly one byte queued. GET
issues at tick 1 and COUNT at tick 2. WAIT first issues at tick 3, before
any possible synchronized rise. For each rise s, WAIT succeeds at s+2 and
occupies 28 ticks, so IF reads TURN at s+30 and the branch reads TX bit 0
at s+31. The branch takes the extra eight-tick path exactly when the exit
bit is one.

The mask 0xC exchanges 0x4 and 0x8 when TX bit 0 is set. Without a turn,
a single LSB holds the first pattern for 16 ticks. With a turn, DRIVE holds
it for eight ticks, then LSB selects the opposite pattern. Its seven ticks
plus the branch tick preserve that pattern for eight ticks. Both paths
consume one bit and release at s+48 or s+56.

The low wait succeeds at s+62. LOOP at s+63 starts another high wait at
s+64, at least 22 ticks before the next synchronized rise. On the eighth
request LOOP falls through to HALT at L+64. All pins remain released.

## Verification

The public assembler produced 16 words. I checked the encoded instructions
with an independent local tick model for the subset used here. All 4,080
single-request cases passed. At each of eight positions I tested all
possible remaining TX values, both TURN choices and all four legal arrival
times relative to launch or the previous rise. I checked OE and output on
every tick and verified the state at the next wait, or halt and the complete
idle tail for the final request. The next wait always begins with TX shifted
once and X decremented, so the cases compose across arbitrary legal streams.
This was an ISA-level check only.
