## How it works

Loom runs two independent 64-word programs on one clock. Each engine can
drive four pins and read all eight. The engines exchange bytes through
two eight-byte queues. The board host can independently load each program
and supply or collect data while both run.

## How to test

Use a 40 MHz clock. Hold ui_in at zero through reset. To issue a command,
put the engine number on ui[6], command on ui[5:0] and invert ui[7].
Keep inputs stable until uo[7] matches ui[7]. Read the reply on uo[6:0].

Clear A with command 0x10. Send the six nibbles of 0x000110 in order
from the most significant nibble, one command each. Send 0x11 to commit.
Repeat for 0xc00000. Send 0x12 to start. A0 should stay high. Send 0x13
to stop and release it. Reload programs after reset or deselection.

## External hardware

A host with eight outputs and eight inputs is needed. Use a logic analyzer
on the bidirectional pins and external pull-ups for open-drain buses.
