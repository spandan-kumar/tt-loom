# SPDX-License-Identifier: MIT
"""SAT checks of the eight-trial verification. One time step per clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/recall.v").read_text()
    witness = (HERE / "trials.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove initial_ok 1",
        "word counter": step + "-set-at 1 in_word 1 -prove ticked 1",
        "coprime": "-seq 1 -set legal 1 -prove rule 1",
        "wait": step + "-set-at 1 pending 1 -prove blocked 1",
        "wait clock": step + "-set-at 1 pending 1 -prove ticked 1",
        "phase step": step + "-set-at 1 before_next 1 -prove offset 1",
        "final gap": step + "-set-at 1 before_last 1 -prove plain 1",
        "isolate": step + "-set-at 1 must_stay_off 1 -prove external 0",
        "abort": step + "-set-at 1 disturbed 1 -prove held 1",
        "rotate": "-seq 1 -set recirculate 1 -prove preserved 1",
        "drain": step + "-set-at 1 turning 1 -prove rotated 1",
        "replay": step + "-set-at 1 next_trial 1 -prove advanced 1",
        "authorize": step + "-set-at 1 verdict 1 -prove done 1",
    }
    with TemporaryDirectory() as tmp:
        Path(tmp, "dut.v").write_text(source)
        for name, args in checks.items():
            script = ("read_verilog -formal -sv dut.v; prep -top recall; opt; "
                      "sat -verify " + args)
            p = subprocess.run(["yosys", "-p", script], cwd=tmp, text=True,
                               capture_output=True, timeout=90)
            if p.returncode or "no model found: SUCCESS" not in p.stdout:
                raise SystemExit(name + " failed\n" + p.stdout[-700:] + p.stderr[-260:])
            print(name, "proved", flush=True)


if __name__ == "__main__":
    prove()
