# SPDX-License-Identifier: MIT
"""Prove current-frame safety, service and restart for the synthesized policy RTL."""

from pathlib import Path
import subprocess
import tempfile
from skew import maximal

HERE = Path(__file__).resolve().parent


def prove():
    bands = "\n".join(
        f"{i}: endpoints = {{5'd{a},5'd{b},5'd{c},5'd{d}}};"
        for i, (a, b, c, d) in enumerate(maximal())
    )
    harness = (HERE / "recover.vh").read_text().replace("// BANDS", bands)
    rtl = (HERE.parent / "src/recover.v").read_text()
    rtl = rtl.replace("genvar i;", "wire [15:0] counts; genvar i;").replace(
        "reg [1:0] n;", "reg [1:0] n; assign counts[i*2 +: 2] = n;"
    )
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove invariant 1 -prove locked 0",
        "new frame": "-seq 2 -set-at 1 wake 1 -prove-skip 1 -prove invariant 1",
        "arbitrary symbol": "-seq 2 -set-at 1 invariant 1 -prove-skip 1 -prove invariant 1",
        "safe and live": "-seq 1 -set invariant 1 -prove outcome 1",
        "reacquire": "-seq 2 -set-at 1 wake 1 -set-at 1 clear 0 -set-at 1 fit 1 -prove-skip 1 -prove locked 1",
        "cold refusal": "-seq 2 -set-at 1 locked 0 -set-at 1 wake 1 -set-at 1 fit 0 -prove-skip 1 -prove locked 0",
        "expire": "-seq 3 -set wake 1 -set renew 0 -prove-skip 2 -prove locked 0",
    }
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "d.v").write_text(rtl.replace("endmodule", harness + "\nendmodule"))
        for name, args in checks.items():
            command = (
                "read_verilog -formal -sv d.v; prep -top recover; memory_map; opt; sat -verify -set premise 1 "
                + args
            )
            p = subprocess.run(
                ["yosys", "-p", command],
                cwd=tmp,
                text=True,
                capture_output=True,
                timeout=90,
            )
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(
                    name + " failed\n" + p.stdout[-1100:] + p.stderr[-400:]
                )
            print(name, "proved")


if __name__ == "__main__":
    prove()
