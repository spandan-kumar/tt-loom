<!-- SPDX-License-Identifier: MIT -->
# Shuttle-8 sensor readout

A sensor sends one octet on a strobe and two alternating data wires. Each strobe carries a fresh bit and an echo of the previous fresh bit. An echo fault must be reported without losing the reading.

## Electrical timing

The receiver only listens. Keep output enables and output data at zero on every clock. There is no host input. Port bits 0 and 1 are wires A and B respectively. Bit 2 is the active-high strobe. Bits 3 through 7 are always zero.

Clock 0 is the launch acknowledgment. All times are integer clock indices. A run of N clocks beginning at t includes t through t + N − 1.

* The port reads zero for the first 40 to 55 clocks inclusive. The first rising edge occurs at the next clock, e.g. at clock 40 for a 40-clock idle.
* There are eight high runs, each exactly 48 clocks long. Both wires are stable for the entire high run, including its first and last clocks. Read one symbol per high run.
* Between consecutive high runs the port reads zero for 32 to 52 clocks inclusive. Each gap may vary independently.
* After the final high run there are 64 clocks of zero input. Queue both result bytes and halt by the last of those clocks. If the last high run starts at t, the deadline is t + 111.

## Wire assignment and results

Number the high runs 0 through 7 in arrival order. On even runs A carries the fresh bit and B carries the echo. On odd runs B carries the fresh bit and A carries the echo. Thus each wire holds a bit for one turn as fresh data and repeats it on the following turn as an echo, with idle levels between turns.

The expected echo on run 0 is 1. On every subsequent run it is the fresh bit read on the immediately preceding run. Any subset of echoes can be inverted, including the initial echo. Always trust the fresh wire, even when the echo disagrees. A bad echo does not change the expected echo for the next run.

Queue exactly two bytes in order.

1. The reading consists of the eight fresh bits, most significant bit first.
2. The fault mask has bit 7 − i set exactly when run i had an incorrect echo. A clean reading has mask zero.

## Example

With 40 initial idle clocks and alternating gaps of 32 and 48 clocks, the reading 0xB2 with a faulty echo on run 2 produces the following input. Each port value is held for 48 clocks. All unlisted clocks through clock 759 inclusive read zero.

| Run | Start clock | Port (hex) | Fresh | Echo | Expected echo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 40  | 07 | 1 | 1 | 1 |
| 1 | 120 | 05 | 0 | 1 | 1 |
| 2 | 216 | 07 | 1 | 1 | 0 |
| 3 | 296 | 07 | 1 | 1 | 1 |
| 4 | 392 | 06 | 0 | 1 | 1 |
| 5 | 472 | 04 | 0 | 0 | 0 |
| 6 | 568 | 05 | 1 | 0 | 0 |
| 7 | 648 | 05 | 0 | 1 | 1 |

The receiver queues 0xB2 followed by 0x20 and halts by clock 759.
