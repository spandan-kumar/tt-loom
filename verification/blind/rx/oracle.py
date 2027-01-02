# SPDX-License-Identifier: MIT
"""Shuttle-8 stimulus and expected host queue."""


def vector(byte, variant):
    if not 0 <= byte <= 255 or not 0 <= variant <= 3:
        raise ValueError("expected an octet and a variant from 0 through 3")
    # Two clean transfers, a single echo fault, and two or three echo faults.
    position = byte & 7
    mask = (0, 0, 1 << position,
            (1 << position) | (1 << ((position + 1) % 8)) |
            (1 << ((byte >> 3) & 7)))[variant]
    inputs = [0] * (40 + ((byte * 7 + variant * 5) % 16))
    previous = 1
    for i in range(8):
        if i:
            inputs.extend([0] * (32 + ((byte * 5 + i * 11 + variant * 8) % 21)))
        fresh = (byte >> (7 - i)) & 1
        echo = previous ^ ((mask >> (7 - i)) & 1)
        level = 4 | (fresh << (i % 2)) | (echo << (1 - i % 2))
        inputs.extend([level] * 48)
        previous = fresh
    inputs.extend([0] * 64)
    return inputs, [0] * len(inputs), [0] * len(inputs), [byte, mask]
