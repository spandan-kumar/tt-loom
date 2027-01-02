#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Observe a complete sweep on the ULX3S USB port and optionally challenge it."""
import argparse
from pathlib import Path
import re
import runpy
import sys
import time

vector = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                             "verification/blind/peer/oracle.py"))["vector"]


def decode(line, expected):
    m = re.fullmatch(rb"([0-9A-F]{2})/([0-3]) (\+ ---|! [0-9A-F]{3})\r\n", line)
    if not m:
        raise ValueError(f"invalid line or timeout {line!r}")
    byte, variant = int(m[1], 16), int(m[2])
    index = (variant << 8) | ((byte - 0xa6) % 256)
    if expected is not None and index != expected:
        raise ValueError(f"expected position {expected}, got {index}")
    fault = m[3].startswith(b"!")
    if fault:
        tick = int(m[3][2:], 16)
        if tick != vector(byte, variant)[1].index(12):
            raise ValueError(f"unexpected first error in {line!r}")
    return (index + 1) % 1024, fault


def observe(port, challenge, emit=print):
    # A terminal may attach in the middle of a character. Sync once at LF.
    if not port.readline(32).endswith(b"\n"):
        raise ValueError("cannot synchronize, check US1 and 115200 8N1")
    expected = None
    for _ in range(1024):
        line = port.readline(32)
        expected, fault = decode(line, expected)
        if fault:
            raise ValueError(f"error during clean sweep {line!r}")
    emit("1,024 consecutive clean reports, all four schedules.")
    if not challenge:
        return
    emit("Hold FIRE1 until the first late reply appears.")
    deadline = time.monotonic() + 30
    late = recovered = 0
    while time.monotonic() < deadline:
        line = port.readline(32)
        expected, fault = decode(line, expected)
        if fault:
            if not late:
                emit(f"{line.decode().strip()}  First mismatch at tick {int(line[-5:-2], 16)}. Release FIRE1.")
            late += 1
            recovered = 0
        elif late:
            recovered += 1
            if recovered == 32:
                emit(f"{late} delayed frames, 32 clean reports after release. Check LED7, then reset with FIRE2.")
                return
    raise ValueError("challenge timed out")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("port")
    cli.add_argument("--challenge", action="store_true")
    args = cli.parse_args()
    try:
        import serial
        with serial.Serial(args.port, 115200, timeout=2) as link:
            observe(link, args.challenge, lambda msg: print(msg, flush=True))
    except (ValueError, OSError, ImportError) as exc:
        sys.exit(str(exc))
