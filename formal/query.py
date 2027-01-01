# SPDX-License-Identifier: MIT
"""SAT checks of the real question planner. One time step per completed probe."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/query.v").read_text()
    witness = (HERE / "query.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove initial_ok 1",
        "reject": "-seq 2 -set-at 1 clear 0 -set-at 1 running 1 -set-at 1 invalid 1 -prove-skip 1 -prove failed 1",
        "no third": "-seq 2 -set-at 1 clear 0 -set-at 1 alien 1 -set-at 1 valid 1 -prove-skip 1 -prove failed 1",
        "no early audit": "-seq 2 -set-at 1 clear 0 -set-at 1 thorough 1 -set-at 1 before_end 1 -prove-skip 1 -prove locked 0",
        "audit mismatch": "-seq 2 -set-at 1 clear 0 -set-at 1 valid 1 -set-at 1 mismatch 1 -prove-skip 1 -prove failed 1",
        "audit advance": "-seq 2 -set-at 1 clear 0 -set-at 1 valid 1 -set-at 1 invalid 0 -set-at 1 walking 1 -prove-skip 1 -prove advanced 1",
        "freeze": "-seq 2 -set-at 1 clear 0 -set-at 1 locked 1 -prove-skip 1 -prove stable 1",
        "sticky fault": "-seq 2 -set-at 1 clear 0 -set-at 1 failed 1 -prove-skip 1 -prove failed 1",
        "search": "-seq 12 -set clear 0 -set-at 1 clear 1 -set valid 1 -set invalid 0 -set thorough 0 -set teacher_ok 1 -prove-skip 11 -prove learned 1",
    }
    with TemporaryDirectory() as tmp:
        Path(tmp, "dut.v").write_text(source)
        for name, args in checks.items():
            script = ("read_verilog -formal -sv dut.v; prep -top query_plan; opt; "
                      "sat -verify " + args)
            p = subprocess.run(["yosys", "-p", script], cwd=tmp, text=True,
                               capture_output=True, timeout=90)
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(name + " failed\n" + p.stdout[-700:] + p.stderr[-260:])
            print(name, "proved", flush=True)


if __name__ == "__main__":
    prove()
