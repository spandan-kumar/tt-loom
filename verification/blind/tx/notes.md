<!-- SPDX-License-Identifier: MIT -->

# Counterlace 8 timing notes

The same 16 words run on engine A for every byte. I assumed a single byte is queued before start, tick 0 acknowledges start with zero outputs, and the first instruction issues at tick 1. Engine B stays idle. The start defaults select TX bit 0 and push-pull outputs. No further host traffic or pin input is needed.

The two setup instructions occupy ticks 1 through 11. The start and separator each occupy 32 ticks, so the first cell starts at tick 76. The mask 6 exchanges rails without affecting the marker. Both branches read the same unshifted bit, and exactly one 16-tick extension executes per cell. Each pulse includes its one-tick branch. The 16-tick gap and the two pulses total 64 ticks. The shift and loop use the remaining 23 + 1 ticks, including when the loop falls through. Seven taken jumps give eight cells, ending at tick 780.

After the latch, an explicit zero launch clears both value and enable at tick 812. HALT follows at tick 813. This avoids any reliance on how HALT treats the value register of a released pin. No unresolved ambiguity affected the implementation.

I assembled the source with loom.py and checked the resulting words against the table for all 256 inputs across ticks 0 through 851 using a local desk model of the instructions used. Each case consumed one byte and halted at tick 813. This check covers the documented ISA only.
