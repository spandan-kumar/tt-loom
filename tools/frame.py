#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile a fixed, padded Ethernet frame body to link writes on B."""
from itertools import groupby

MAC = bytes.fromhex("020000000001")
ARP = (b"\xff"*6 + MAC + bytes.fromhex("0806 0001 0800 06 04 0001") +
       MAC + bytes([192, 0, 2, 1]) + bytes(6) + bytes([192, 0, 2, 2]))


def generate(data):
    if len(data) > 60:
        raise ValueError("this transmitter expects a 60-byte body")
    lines = ["# Engine B supplies a padded frame to A, run lengths in X."]
    for idx, (byte, run) in enumerate(groupby(data.ljust(60, b"\0"))):
        n = len(list(run))
        emit = f"put link imm 0x{byte:02x}"
        if n > 3:
            lines.extend([f"count x {n-1}", f"r{idx}: {emit}", f"loop x r{idx}"])
        else:
            lines.extend([emit] * n)
    return "\n".join(lines + ["halt"])


if __name__ == "__main__":
    print(generate(ARP))
