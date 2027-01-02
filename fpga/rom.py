# SPDX-License-Identifier: MIT
"""Encode host writes and the external controller's schedule. No reply ROM."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PEER = ROOT / "verification/blind/peer"
sys.path[:0] = [str(ROOT / "tools"), str(PEER)]
from loom import assemble
from oracle import vector


def commands(src):
    words = assemble(src)
    if len(words) != 16:
        raise ValueError("expected 16 words")
    yield 16  # clear
    for word in words:
        for shift in range(20, -1, -4):
            yield (word >> shift) & 15
        yield 17  # commit
    yield 52  # check program length
    yield from [0] * 14  # reserved for data and launch, then padding


def schedule(index):
    pins = vector((index + 0xa6) & 255, index >> 8)[0]
    rises = [i for i, p in enumerate(pins) if p and not pins[i - 1]]
    if len(rises) != 8 or rises[0] not in range(32, 45, 4):
        raise ValueError("bad request schedule")
    turns = sum((pins[t] >> 1) << i for i, t in enumerate(rises))
    gaps = 0
    for i, (x, y) in enumerate(zip(rises, rises[1:])):
        if y - x not in range(84, 97, 4):
            raise ValueError("bad gap")
        gaps |= ((y - x - 84) // 4) << (2 * i)
    return turns << 16 | gaps << 2 | ((rises[0] - 32) // 4)


if __name__ == "__main__":
    dest = ROOT / "build/fpga"
    dest.mkdir(parents=True, exist_ok=True)
    src = (PEER / "program.loom").read_text()
    good = list(commands(src))
    late = list(commands(src.replace("@28", "@29")))
    if sum(x != y for x, y in zip(good, late)) != 1:
        raise ValueError("expected one changed host write")
    (dest / "commands.hex").write_text("".join(f"{c:02x}\n" for c in good + late))
    (dest / "schedule.hex").write_text("".join(f"{schedule(i):06x}\n" for i in range(1024)))
