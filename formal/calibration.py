# SPDX-License-Identifier: MIT
"""Check reset, inductive closure and threshold margin against the actual RTL."""

from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
core = HERE.parent / "src/calibration.v"
# No modification to the DUT logic. The harness needs its internal intervals.
source = core.read_text()
if source.count("endmodule") != 1:
    raise ValueError("unexpected fitter layout")
source = source.replace(
    "endmodule", (HERE / "calibration.vh").read_text() + "\nendmodule"
)
checks = {
    "coverage-reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove coverage 1",
    "coverage-step": "-seq 2 -set-at 1 coverage 1 -prove-skip 1 -prove coverage 1",
    "soundness": "-seq 1 -set-at 1 coverage 1 -prove sound 1",
    "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove invariant 1",
    "closure": "-seq 2 -set-at 1 invariant 1 -set-at 1 admissible 1 -prove-skip 1 -prove invariant 1",
    "decision": "-seq 1 -set-at 1 invariant 1 -prove outcome 1",
}
with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, "dut.v").write_text(source)
    for name, args in checks.items():
        script = (
            "read_verilog -formal -sv dut.v; prep -top calibration; "
            "sat -verify -show-all "
            + ("-set premise 1 " if name in ("reset", "closure", "decision") else "")
            + args
        )
        run = subprocess.run(
            ["yosys", "-p", script], cwd=tmp, text=True, capture_output=True, timeout=60
        )
        if run.returncode or "no model found: SUCCESS" not in run.stdout:
            raise SystemExit(f"{name} failed\n" + run.stdout[-2400:] + run.stderr)
        print(name, "proved")
print("All orders, both populations of 4..36, training jitter ±2, future margin ±3")
