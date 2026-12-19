# SPDX-License-Identifier: MIT
"""Turn an observed disagreement into a standalone Loom engine B program."""

import argparse
from itertools import groupby
from pathlib import Path

from echo import commands
from learn import learn_pins
from loom import assemble
from relearn import encode, relearn


def compile_test(word, teacher):
    """Drive B0 into Echo and B1/B2 as the reference on the same clock."""
    bits = encode(word)
    if (
        not word
        or len(teacher) != len(bits)
        or not set(teacher) <= {0, 2, 4, 6}
        or teacher[-1]
    ):
        raise ValueError("invalid or undrained capture")
    # Echo consumes B0 on the cycle AFTER the drive instruction.
    levels = bytes(bit | value for bit, value in zip(bits, b"\0" + teacher[:-1]))
    source = []
    for level, run in groupby(levels):
        left = sum(1 for _ in run)
        while left:
            duration = min(256, left)
            source.append(f"drive 7 {level} @{duration}")
            left -= duration
    source.append("halt")
    program = "\n".join(source) + "\n"
    assemble(program)  # Check the 64-word limit. Never truncate a test.
    return program, levels


def start(chip, source, profile):
    """Load the diagnostic on a reset board using host.Loom."""
    image = b"".join(x.to_bytes(3, "big") for x in assemble(source))
    program = commands(profile, loopback=True)
    chip.load(image, lane=1)
    for c in program:
        response = chip.cmd(c & 63, c >> 6)
    if response != 86:
        raise OSError("incomplete Echo load")
    chip.start(1)


def peripheral(bits, revision):
    """Synthetic revision of a pulse-operated phase register."""
    count = width = 0
    output = bytearray(len(bits))
    for i, bit in enumerate(bits):
        if bit:
            width += 1
        elif width:
            selected = width == 1 and count == 1
            lane, start, end = (4, 7, 12) if selected else (2, 6, 16)
            for j in range(i + start, min(len(bits), i + end)):
                output[j] |= lane
            if width == 47:
                count = (
                    1
                    if revision == "sticky"
                    else (count + 1) % (2 if revision == "toggle" else 4)
                )
            elif width == 1 or width >= 48:
                count = 0
            width = 0
    return bytes(output)


def demonstrate(revision="toggle", *, examples=True):
    original = learn_pins(lambda b: peripheral(b, "sticky"))
    seeds = [
        [(10, 47), (15, 47), (15, 47), (13, 1)],
        [(8, 45), (8, 18), (9, 1), (8, 48)],
        [(11, 47), (11, 48), (16, 1)],
        [(13, 46), (10, 47), (20, 47), (16, 47), (10, 1)],
    ]
    result = relearn(lambda b: peripheral(b, revision), original, seeds if examples else (), loopback=True)
    return original, result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, help="write a new .loom file")
    cli.add_argument("--no-examples", action="store_true", help="withhold all usage examples")
    args = cli.parse_args()
    initial, result = demonstrate(examples=not args.no_examples)
    for number, trial in enumerate(result["rounds"], 1):
        failure = trial["failure"]
        print("Round", number, "retained", trial["retained"], "prior traces")
        if failure:
            print(
                " ",
                failure["word"],
                "tick",
                failure["tick"],
                "predicted",
                failure["predicted"],
                "observed",
                failure["observed"],
            )
        if "split" in trial:
            print("  Separating experiment", trial["split"])
    if "commands" not in result:
        raise SystemExit(result["status"])
    word = result["rounds"][0]["failure"]["word"]
    source, levels = compile_test(word, peripheral(encode(word), "toggle"))
    if args.out:
        with args.out.open("x") as f:
            f.write(source)
    print(len(assemble(source)), "engine B instructions,", len(levels), "cycles")
    print("Old profile", commands(initial, True))
    print("Relearned profile", result["commands"])
    print("Resets", result["cost"]["calls"], "ticks", result["cost"]["ticks"])
    _, negative = demonstrate("counter", examples=not args.no_examples)
    if "commands" in negative:
        raise SystemExit("counter unexpectedly accepted")
    print("Four-state control", negative["status"], negative["reason"])
