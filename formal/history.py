# SPDX-License-Identifier: MIT
"""SAT checks of the hidden-state planner. One time step per completed probe."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/history.v").read_text()
    witness = (HERE / "history.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    answer = step + "-set-at 1 valid 1 "
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove initial_ok 1",
        "reject": step + "-set-at 1 running 1 -set-at 1 invalid 1 -prove failed 1",
        "sticky fault": step + "-set-at 1 failed 1 -prove failed 1",
        "freeze": step + "-set-at 1 locked 1 -prove stable 1",
        "no early lock": step + "-set-at 1 too_soon 1 -prove locked 0",
        "holdout": answer + "-set-at 1 wrong_word 1 -prove failed 1",
        "prefix": answer + "-set-at 1 wrong_access 1 -prove failed 1",
        "third answer": answer + "-set-at 1 alien 1 -prove failed 1",
        "audit": answer + "-set-at 1 mismatch 1 -prove failed 1",
        "neighbor": answer + "-set-at 1 invalid 0 -set-at 1 different 1 -prove discovered 1",
        "midpoint": "-seq 1 -set splitting 1 -prove interior 1",
    }
    with TemporaryDirectory() as tmp:
        Path(tmp, "dut.v").write_text(source)
        for name, args in checks.items():
            script = ("read_verilog -formal -sv dut.v; prep -top history; opt; "
                      "sat -verify " + args)
            p = subprocess.run(["yosys", "-p", script], cwd=tmp, text=True,
                               capture_output=True, timeout=90)
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(name + " failed\n" + p.stdout[-700:] + p.stderr[-260:])
            print(name, "proved", flush=True)


if __name__ == "__main__":
    prove()
