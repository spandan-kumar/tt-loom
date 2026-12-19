#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fit single-wire humidity sensor timing from a 1 MHz sigrok recording."""

from configparser import ConfigParser
from pathlib import Path
import re
from statistics import median_low
from zipfile import ZipFile

import echo
from loom import assemble


def runs(path):
    """Stream one-byte sample blocks, preserving edges across chunk boundaries."""
    with ZipFile(path) as z:
        if len(z.infolist()) > 512 or sum(f.file_size for f in z.infolist()) > 256000000:
            raise ValueError("capture too large")
        cfg = ConfigParser(interpolation=None)
        cfg.read_string(z.read("metadata").decode())
        dev = cfg["device 1"]
        if dev["samplerate"] != "1 MHz" or dev["unitsize"] != "1":
            raise ValueError("expected 1 MHz eight-bit capture")
        channel, = [i for i in range(8) if dev.get(f"probe{i+1}") == "SDA"]
        levels = bytes((x >> channel) & 1 for x in range(256))
        level, count = None, 0
        blocks = [n for n in z.namelist() if n.startswith("logic-1-")]
        if not blocks or set(blocks) != {f"logic-1-{i+1}" for i in range(len(blocks))}:
            raise ValueError("incomplete sample blocks")
        for i in range(len(blocks)):
            for m in re.finditer(b"\x00+|\x01+", z.read(f"logic-1-{i+1}").translate(levels)):
                if count and level != m[0][0]:
                    yield level, count
                    count = 0
                level = m[0][0]
                count += m.end() - m.start()
        if count:
            yield level, count


def packets(path):
    """Split at host requests. Keep truncated and malformed replies visible."""
    frame = []
    for bit, n in runs(path):
        if bit == 0 and n >= 400:
            if frame:
                yield frame
            frame = [n]
        elif frame:
            if len(frame) > 256:
                raise ValueError("excessive activity in frame")
            frame.append(n)
    if frame:
        yield frame


def check_shape(frame):
    if len(frame) != 86 or any(type(n) is not int or n < 1 for n in frame):
        raise ValueError("incomplete frame")
    if not (400 <= frame[0] <= 60000 and 8 <= frame[1] <= 120
            and all(30 <= w <= 130 for w in frame[2:4])
            and all(25 <= w <= 95 for w in frame[4:85:2])
            and all(10 <= w <= 110 for w in frame[5:84:2])):
        raise ValueError("unrecognized framing")


def decode(frame, cut):
    check_shape(frame)
    bits = "".join("1" if n > cut else "0" for n in frame[5:84:2])
    payload = int(bits, 2).to_bytes(5, "big")
    if sum(payload[:4]) % 256 != payload[4]:
        raise ValueError("sensor checksum")
    return payload


def fit(frames):
    """Find the widest gap between data-high populations, then verify checksums."""
    frames = list(frames)
    for f in frames:
        check_shape(f)
    highs = sorted(n for f in frames for n in f[5:84:2])
    if not highs:
        raise ValueError("no training frames")
    gap, left = max((b - a, a) for a, b in zip(highs, highs[1:]))
    cut = left + gap // 2
    if gap < 12 or not 12 <= cut <= 61:
        raise ValueError("ambiguous data clusters")
    for f in frames:
        decode(f, cut)
    lead, ack, ready, tail = (median_low([f[i] for f in frames]) for i in (1, 2, 3, 84))
    return dict(cut=cut, lead=lead, ack=ack, ready=ready, tail=tail,
                low=median_low([n for f in frames for n in f[4:84:2]]),
                zero=median_low([n for n in highs if n <= cut]),
                one=median_low([n for n in highs if n > cut]))


def classifier(timing):
    # Highs saturate at 63 in the RTL. Only the learned decision boundary matters.
    cut = timing["cut"]
    rules = [[0, mask, 4, 3] for mask in (1, 1, 2, 2)]
    return echo.commands(dict(cuts=[1, cut, 62],
                              rules=rules * 2))


def responder(t):
    """B0 is open drain. Load all five payload bytes into FIFO before starting."""
    # The pin trace records each level immediately before sampling. Subtract
    # two sync stages and one observation cycle from the release delay.
    # Hold the first low through the data setup, then equalize the loop paths.
    source = f"""cfg od 1
cfg mode 2
count y 4
get host
wait 4 0 @200
if 4 1 stop
wait 4 1 @{t['lead']-3}
drive 1 0 @{t['ack']}
drive 1 1 @{t['ready']}
byte: drive 1 0 @{t['low']-2}
count x 7
bit: br bit long
msb 1 1 @{t['zero']-3}
br always next
long: msb 1 1 @{t['one']-2}
next: loop x more
loop y byte host
drive 1 0 @{t['tail']}
stop: halt
more: nop
drive 1 0 @{t['low']-2}
br always bit
"""
    assemble(source)
    return source


if __name__ == "__main__":
    import argparse
    import json

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", nargs="?", type=Path,
                     default=Path(__file__).resolve().parents[1] / "examples/field/am2302_1mhz.sr")
    cli.add_argument("--calibrate-on", type=Path, help="learn timing from another capture")
    cli.add_argument("--out", type=Path, help="new directory for programs and payloads")
    args = cli.parse_args()
    frames = list(packets(args.capture))
    if not frames:
        cli.error("no host requests")
    timing = fit([next(packets(args.calibrate_on), [])] if args.calibrate_on else frames[:1])
    data = [decode(f, timing["cut"]).hex() for f in frames]
    source = responder(timing)
    report = dict(timing=timing, frames=len(data), distinct=len(set(data)),
                  first=data[0], engine_b_words=len(assemble(source)), echo=classifier(timing))
    print(json.dumps(report, indent=2))
    if args.out:
        args.out.mkdir()
        (args.out / "responder.loom").write_text(source)
        (args.out / "sensor.json").write_text(json.dumps(dict(**report, payloads=data), indent=2) + "\n")
