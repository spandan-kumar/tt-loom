# SPDX-License-Identifier: MIT
"""Prove that every supported training order gives a safe decision."""

from fractions import Fraction as F
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def transitions(lo, hi):
    # Exact left endpoints of all intervals with constant rounded highs.
    return {lo, hi} | {
        F(2 * h + 1, 2 * l)
        for l in range(24, 91)
        for h in range(6, 163)
        if lo <= F(2 * h + 1, 2 * l) <= hi
    }


def envelope(r):
    lo, hi = 31, 0
    for l in range(24, 91):
        h = int(r * l + F(1, 2))
        # The count increases with H and never increases with measured L.
        lo = min(lo, 18 * (h - 1) // (l + 3))
        hi = max(hi, min(31, 18 * (h + 1) // max(l - 3, 27)))
    return lo, hi


def maximal():
    # For each short interval, its leftmost point allows the widest
    # choice of long ratios. Include its spacing boundary explicitly.
    shorts = {}
    for x in sorted(transitions(F(3, 10), F(4, 5))):
        shorts.setdefault(envelope(x), x)
    gap = F(3, 5)
    longs = {}
    for y in sorted(
        transitions(F(9, 10), F(9, 5)) | {x + gap for x in shorts.values()}
    ):
        longs[envelope(y)] = y
    pairs = {s + t for s, x in shorts.items() for t, y in longs.items() if x + gap <= y}
    cover = sorted(
        (a, b, c, d)
        for a, b, c, d in pairs
        if not any(
            i <= a and b <= j and k <= c and d <= m and (i, j, k, m) != (a, b, c, d)
            for i, j, k, m in pairs
        )
    )
    if (len(pairs), len(cover)) != (376, 55):
        raise ValueError("unexpected timing partition")
    return cover


def prove():
    table = "\n".join(
        f"{i}: endpoints = {{5'd{a},5'd{b},5'd{c},5'd{d}}};"
        for i, (a, b, c, d) in enumerate(maximal())
    )
    rtl = (HERE.parent / "src/skew.v").read_text()
    harness = (HERE / "skew.vh").read_text().replace("// BANDS", table)
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove invariant 1",
        "step": "-seq 2 -set-at 1 invariant 1 -set-at 1 admissible 1 -prove-skip 1 -prove invariant 1",
        "decision": "-seq 1 -set-at 1 invariant 1 -prove outcome 1",
    }
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "dut.v").write_text(rtl.replace("endmodule", harness + "\nendmodule"))
        for name, args in checks.items():
            script = (
                "read_verilog -formal -sv dut.v; prep -top skew; memory_map; opt; "
                "sat -verify -show-all -set premise 1 " + args
            )
            p = subprocess.run(
                ["yosys", "-p", script],
                cwd=tmp,
                text=True,
                capture_output=True,
                timeout=90,
            )
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(name + " failed\n" + p.stdout[-1800:] + p.stderr)
            print(name, "proved")
    print("376 timing envelopes, 55 maximal pairs, all supported orders")


if __name__ == "__main__":
    prove()
