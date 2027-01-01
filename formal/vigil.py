# SPDX-License-Identifier: MIT
"""SAT checks of the continuous verifier. One time step per clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/vigil.v").read_text()
    witness = (HERE / "vigil.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove initial_ok 1",
        "quiet": step + "-set-at 1 settling 1 -prove ready 0",
        "progress": step + "-set-at 1 clean_idle 1 -prove progress 1",
        "entry": step + "-set-at 1 finish 1 -prove ready 1",
        "early": step + "-set-at 1 early 1 -prove premature 1",
        "missing": step + "-set-at 1 no_reply 1 -prove missing_ok 1",
        "unexpected": step + "-set-at 1 extra 1 -prove extra_ok 1",
        "agreement": step + "-set-at 1 match 1 -prove ready 1",
        "freeze": step + "-set-at 1 fault 1 -prove frozen 1",
        "saturate": step + "-set-at 1 saturated 1 -prove saturated 1",
        "alignment": "-seq 4 -set clear 0 -set ready 1 -prove-skip 3 -prove aligned 1",
    }
    with TemporaryDirectory() as tmp:
        Path(tmp, "dut.v").write_text(source)
        for name, args in checks.items():
            script = ("read_verilog -formal -sv dut.v; prep -top vigil_monitor; opt; "
                      "sat -verify " + args)
            p = subprocess.run(["yosys", "-p", script], cwd=tmp, text=True,
                               capture_output=True, timeout=90)
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(name + " failed\n" + p.stdout[-700:] + p.stderr[-260:])
            print(name, "proved", flush=True)


if __name__ == "__main__":
    prove()
