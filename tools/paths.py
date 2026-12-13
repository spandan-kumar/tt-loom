#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Enumerate all next-drive paths directly on the assembled image."""
import argparse
from pathlib import Path
from loom import assemble


def paths(words, start, assume_ready=False):
    """Yield (cycles, ordered PCs through next drive). Fail closed on loops."""
    def walk(pc, elapsed, path, zeros=(None, None)):
        if pc >= len(words):
            raise ValueError(f"invalid fetch at {pc} via {path}")
        w = words[pc]
        op, dest, after = w >> 20, w & 63, (pc + 1) & 63
        if path and op in (0, 1, 2, 13, 14, 15):
            yield elapsed, path + [pc]
            return
        if pc in path:
            raise ValueError(f"unbounded control path {path + [pc]}")
        if op == 4 or (not assume_ready and (op in (8, 9) or (op == 7 and w & 1024))):
            raise ValueError(f"possible stall at {pc} via {path}")
        # Track the facts X==0 and Y==0 across tests and loop decrements.
        def update(index, value):
            facts = list(zeros)
            facts[index] = value
            return tuple(facts)

        choices = [(after, zeros)]
        counter = (w >> 11) & 1
        if op == 5:
            choices.append((dest, zeros))
        if op == 6:
            choices = [(after, update(counter, (w & 255) == 0))]
        if op == 7:
            choices = []
            if zeros[counter] is not False:
                choices.append((after, update(counter, True)))
            if zeros[counter] is not True:
                choices.append((dest, update(counter, None)))
        if op == 12:
            cond, invert = (w >> 8) & 15, bool(w & 128)
            if cond in (10, 11):
                i = cond - 10
                choices = [(dest if zero != invert else after, update(i, zero))
                           for zero in (True, False) if zeros[i] in (None, zero)]
            elif 1 <= cond <= 9:
                choices.append((dest, zeros))
            elif (cond == 0) != invert:
                choices = [(dest, zeros)]
        for nxt, facts in dict.fromkeys(choices):
            yield from walk(nxt, elapsed + ((w >> 12) & 255) + 1, path + [pc], facts)

    if not 0 <= start < len(words) or words[start] >> 20 not in (0, 1, 2, 14, 15):
        raise ValueError(f"PC {start} is not a launch")
    yield from walk(start, 0, [])


def certify(words, starts, period, assume_ready=False):
    count = 0
    for start in starts:
        for elapsed, path in paths(words, start, assume_ready):
            count += 1
            if elapsed != period:
                raise ValueError(f"expected {period} clocks, saw {elapsed} along {path}")
    if not count:
        raise ValueError("no launch sites selected")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("period", type=int)
    parser.add_argument("starts", type=int, nargs="+", help="decimal launch PCs")
    parser.add_argument("--assume-ready", action="store_true", help="assume FIFO operations never stall")
    a = parser.parse_args()
    try:
        count = certify(assemble(a.file.read_text()), a.starts, a.period, a.assume_ready)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{count} paths, each {a.period} clocks. FIFO readiness assumed: {a.assume_ready}")
