#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Draw the first transaction from two locked reference vectors, schedule A."""
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
vector = runpy.run_path(str(HERE / '../blind/peer/oracle.py'))['vector']
x = lambda t: 148 + (t - 32) * 11
parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="404" viewBox="0 0 1100 404">',
         '<title>Needle Pass, first request and reply on schedule A</title>',
         '<desc>Request starts at clock 40 for A6 and 44 for A7. The first reply begins at clock 80 for A6 and 76 for A7.</desc>',
         '<rect width="1100" height="404" rx="14" fill="#102b30"/>',
         '<g font-family="ui-monospace, Consolas, monospace" font-size="16" fill="#eaf6f4">']


def text(left, top, label, color="#eaf6f4", anchor="start", size=16):
    parts.append(f'<text x="{left}" y="{top}" fill="{color}" text-anchor="{anchor}" font-size="{size}">{label}</text>')


text(30, 34, "NEEDLE PASS   /   FIRST REPLY", "#a5dedc")
text(1068, 34, "SCHEDULE A    ·    40 MHz", "#a5dedc", "end")
for tick in range(32, 113, 8):
    parts.append(f'<path d="M{x(tick)} 56V352" stroke="#315057" stroke-dasharray="4 5"/>')
    text(x(tick), 382, tick, "#accacb", "middle")
text(30, 382, "Clock", "#accacb")
for byte, top in ((0xa6, 85), (0xa7, 235)):
    pins, oe, data, _ = vector(byte, 0)
    start = next(i for i, v in enumerate(pins) if v & 1)
    first = oe.index(12)
    stop = oe.index(0, first)
    assert pins[start:stop] == [3]*(stop-start)
    text(30, top-4, f"0x{byte:02X}", size=23)
    text(30, top+29, "REQ + TURN", "#6adee5")
    text(30, top+81, "Reply")
    parts.append(f'<path d="M{x(32)} {top+32}H{x(start)}v-22H{x(start+60)}v22H{x(112)}" fill="none" stroke="#6adee5" stroke-width="3"/>')
    parts.append(f'<path d="M{x(start)} {top+4}v-16H{x(first)}v16" stroke="#88a7ab" fill="none"/>')
    text((x(start)+x(first))//2, top-19, f"{first-start} clocks", anchor="middle")
    text(x(start), top+56, start, "#6adee5", "middle")
    for t in range(first, stop, 8):
        lane = {4: 0, 8: 1}[data[t]]
        assert oe[t:t+8] == [12]*8 and data[t:t+8] == [data[t]]*8
        color = "#c4f399" if lane == 0 else "#f4c677"
        parts.append(f'<rect x="{x(t)}" y="{top+53}" width="88" height="39" rx="3" fill="{color}"/>')
        text(x(t+4), top+78, f"Lane {lane}", "#102b30", "middle")
    for t in range(first, stop+1, 8):
        text(x(t), top+113, t, anchor="middle")
    for left, right in [(32, first), (stop, 112)]:
        parts.append(f'<path d="M{x(left)} {top+73}H{x(right)}" stroke="#88a7ab" stroke-width="2"/>')
    text(x(stop)+15, top+65, "released", "#accacb", size=14)
parts += ['</g>', '</svg>']
(HERE/'first-reply.svg').write_text('\n'.join(parts)+'\n')
