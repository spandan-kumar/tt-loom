#!/usr/bin/env python3
"""Two-pass assembler for Loom. No dependencies outside Python 3.9+."""
# SPDX-License-Identifier: MIT
import argparse
import re
from pathlib import Path


def encode(tokens, labels):
    op, *args = tokens
    cycles = 1
    if args and args[-1].startswith("@"):
        cycles = int(args.pop()[1:], 0)
        if not 1 <= cycles <= 256:
            raise ValueError("duration outside 1..256")

    def take():
        if not args:
            raise ValueError("missing operand")
        return args.pop(0)

    def field(bits=8):
        value = int(take(), 0)
        if not 0 <= value < 1 << bits:
            raise ValueError(f"{value} does not fit {bits} bits")
        return value

    def target():
        label = take()
        if label not in labels:
            raise ValueError(f"undefined label {label}")
        return labels[label]

    def choice(names):
        return names.split().index(take())

    def word(code, arg=0):
        if args:
            raise ValueError(f"unexpected operand {args[0]}")
        return (code << 20) | ((cycles - 1) << 12) | arg

    emit = dict(drive=0, lsb=1, msb=2, tap=14, drain=15)
    if op in emit:
        oe, level = field(4), field(4)
        return word(emit[op], oe << 8 | level << 4 | (field(4) if args else 0))
    if op == "nop":
        return word(12, 0xf00)
    if op == "sample":
        pin, order = field(3), choice("lsb msb")
        crc = choice("plain crc") if args else 0
        return word(3, pin | order << 3 | crc << 4)
    if op in ("wait", "if"):
        spec = field(3) << 9 | field(1) << 8
        if op == "if":
            return word(5, spec | target())
        return word(4, spec | (128 | target() if args else 0))
    if op == "count":
        return word(6, choice("x y") << 11 | field())
    if op == "loop":
        spec = choice("x y") << 11 | target()
        if args:
            spec |= 1024 | choice("host link") << 9
        return word(7, spec)
    if op == "get":
        return word(8, choice("host link") << 9)
    if op == "put":
        dst = choice("host link")
        src = choice("rx tx imm lo hi pins crc yx")
        return word(9, dst << 11 | src << 8 | (field() if src == 2 else 0))
    if op == "cfg":
        sub = choice("od limit_lo limit_hi mode seed poly rx mark")
        widths = (4, 8, 8, 2, 1, 8, 8, 0)
        return word(10, sub << 8 | (field(widths[sub]) if sub != 7 else 0))
    if op == "alu":
        sub = choice("load xor and or add rx pins ror rol lo crc")
        return word(11, sub << 8 | (field() if sub < 5 else 0))
    if op == "br":
        cond = take()
        idx = "always tx0 rx0 bit host link timeout equal crc0 parity x0 y0".split().index(
            cond.removeprefix("!"))
        return word(12, idx << 8 | int(cond.startswith("!")) << 7 | target())
    if op == "halt":
        if cycles != 1:
            raise ValueError("halt releases pins immediately")
        return word(13)
    raise ValueError(f"unknown opcode {op}")


def assemble(source):
    labels, listing = {}, []
    for n, line in enumerate(source.splitlines(), 1):
        line = line.split("#")[0].strip().lower()
        if ":" in line:
            label, line = line.split(":", 1)
            if not re.fullmatch(r"[a-z_]\w*", label) or label in labels:
                raise ValueError(f"line {n}: bad or duplicate label {label}")
            labels[label] = len(listing)
        if line.strip():
            listing.append((n, line.strip()))
    if not 1 <= len(listing) <= 64:
        raise ValueError("expected 1..64 instructions")
    if len(listing) in labels.values():
        raise ValueError("label past program end")
    words = []
    for n, line in listing:
        try:
            words.append(encode(line.split(), labels))
        except ValueError as error:
            raise ValueError(f"line {n} ({line}): {error}") from error
    return words


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("-o", type=Path, help="raw image, three bytes per word, big endian")
    args = cli.parse_args()
    try:
        words = assemble(args.source.read_text())
    except ValueError as error:
        cli.error(str(error))
    if args.o:
        args.o.write_bytes(b"".join(w.to_bytes(3, "big") for w in words))
    else:
        for pc, w in enumerate(words):
            print(f"{pc:02x}  {w:06x}  {(w >> 12 & 255)+1:3d} clocks")
