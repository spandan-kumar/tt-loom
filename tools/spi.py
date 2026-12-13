#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a full duplex controller. D0 MOSI, D1 SCLK, D2 CS#, D3 MISO."""
import argparse


def controller(mode, lane=0, source="host"):
    if mode not in range(4) or lane not in (0, 1):
        raise ValueError("bad mode or lane")
    idle = mode & 2
    first = idle ^ ((mode & 1) << 1)
    return f"""# SPI mode {mode}, 2 MHz, engine {'AB'[lane]}
drive 7 {idle+4}
again: get {source}
count x 7
drive 7 {idle} @10
bit: drive 7 {first} 1 @10
msb 7 {first ^ 2} 1 @7
sample {lane*4+3} msb @2
loop x bit
drive 7 {idle} @10
drive 7 {idle+4} @10
put host rx
br always again
"""


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", type=int, choices=range(4))
    p.add_argument("--bridge", action="store_true")
    a = p.parse_args()
    print(controller(a.mode, int(a.bridge), "link" if a.bridge else "host"), end="")
