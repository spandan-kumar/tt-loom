# SPDX-License-Identifier: MIT
"""Counterlace 8 wire reference."""


def vector(byte, variant):
    """Return input, enable, output and result lists. All variants are identical."""
    if not 0 <= byte < 256:
        raise ValueError("Expected one byte")
    inputs = [0] * 852
    oe = [0] * 12 + [7] * 800 + [0] * 40
    out = [0] * 852
    out[12:44] = [7] * 32
    for i in range(8):
        start = 76 + 88 * i
        bit = (byte >> i) & 1
        width = 16 * (1 + bit)
        lead = 2 << bit
        out[start:start + width] = [lead] * width
        out[start + width + 16:start + 64] = [7 ^ lead] * (48 - width)
    out[780:812] = [1] * 32
    return inputs, oe, out, []
