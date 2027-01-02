# SPDX-License-Identifier: MIT
"""Reference traces for Needle Pass. Each list is indexed at the device pins."""

from random import Random


def vector(byte, variant):
    """Return (controller, output_enable, driven_levels, returned_bytes)."""
    if not (0 <= byte < 256 and 0 <= variant < 4):
        raise ValueError("expected an octet and a variant from 0 to 3")
    rng = Random(0x4E4545444C45 + 4 * byte + variant)
    start = 32 + 4 * ((variant + byte) % 4)
    turns = rng.randrange(1, 255)
    events = []
    for i in range(8):
        events.append((start, (turns >> i) & 1))
        start += 84 + 4 * rng.randrange(4)

    length = events[-1][0] + 64 + 48
    inputs = [0] * length
    oe = [0] * length
    out = [0] * length
    for i, (s, turn) in enumerate(events):
        inputs[s:s + 60] = [1 + 2 * turn] * 60
        bit = (byte >> i) & 1
        exit_bit = bit ^ turn
        first = s + 32 + 8 * exit_bit
        oe[first:first + 16] = [12] * 16
        out[first:first + 8] = [4 << bit] * 8
        out[first + 8:first + 16] = [4 << exit_bit] * 8

    return inputs, oe, out, []
