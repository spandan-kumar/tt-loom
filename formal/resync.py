# SPDX-License-Identifier: MIT
"""Check unbounded sample repair and frame recovery transitions."""

from pathlib import Path
import subprocess, tempfile

HERE = Path(__file__).resolve().parent
checks = {
    "repair": {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove invariant 1 -prove clean 0",
        "induction": "-seq 2 -set-at 1 invariant 1 -set-at 1 legal 1 -prove-skip 1 -prove invariant 1",
        "exact": "-seq 1 -set invariant 1 -set legal 1 -prove restored 1",
        "minimum high": "-seq 6 -set clear 0 -set-at 1 rise 1 -prove clean 1",
        "minimum low": "-seq 16 -set clear 0 -set-at 1 fall 1 -prove clean 0",
    },
    "framer": {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove locked_out 1",
        "bounded": "-seq 2 -set-at 1 bound 1 -prove-skip 1 -prove bound 1",
        "qualified wake": "-seq 1 -prove no_false 1",
        "interrupt": "-seq 2 -set-at 1 clear 0 -set-at 1 level 0 -set-at 1 low_run 159 -prove-skip 1 -prove waiting 1 -prove quiet 1",
        "accept first": "-seq 2 -set-at 1 clear 0 -set-at 1 low_run 0 -set-at 1 waiting 1 -set-at 1 release_ok 1 -prove-skip 1 -prove pending 1",
        "confirm": "-seq 2 -set-at 1 clear 0 -set-at 1 low_run 0 -set-at 1 pending 1 -set-at 1 confirm 1 -prove-skip 1 -prove aligned 1",
        "reject": "-seq 2 -set-at 1 low_run 0 -set-at 1 pending 1 -set-at 1 fall 1 -set-at 1 confirm 0 -prove-skip 1 -prove locked_out 1",
        "stay silent": "-seq 2 -set-at 1 idle 1 -prove-skip 1 -prove locked_out 1",
        "erasure": "-seq 2 -set-at 1 clear 0 -set-at 1 low_run 0 -set-at 1 detected 1 -prove-skip 1 -prove skipped 1",
    },
}


def prove():
    for module, tests in checks.items():
        rtl = (HERE.parent / "src" / (module + ".v")).read_text()
        harness = (HERE / (module + ".vh")).read_text()
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "dut.v").write_text(
                rtl.replace("endmodule", harness + "\nendmodule")
            )
            for name, args in tests.items():
                opts = "-set heal 1 -set cautious 0 " if module == "framer" else ""
                script = f"read_verilog -formal -sv dut.v; prep -top {module}; opt; sat -verify {opts}{args}"
                p = subprocess.run(
                    ["yosys", "-p", script],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                if p.returncode or "no model found: SUCCESS" not in p.stdout:
                    raise SystemExit(
                        module
                        + " "
                        + name
                        + " failed\n"
                        + p.stdout[-740:]
                        + p.stderr[-240:]
                    )
                print(module, name, "proved")


if __name__ == "__main__":
    prove()
