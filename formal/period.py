# SPDX-License-Identifier: MIT
"""SAT checks of the phase diagnosis. One time step per clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/recall.v").read_text()
    witness = (HERE / "period.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    rules = {
        "mark": ("observed", "marked"),
        "isolate": ("prior_fault", "sealed"),
        "search": ("begin_measure", "measuring"),
        "distance": ("begin_test", "stored"),
        "one clock": ("nudge", "extra_tick"),
        "compensate": ("compensate", "extra_span"),
        "recheck": ("release_shift", "recheck"),
        "counter": ("impostor", "unresolved"),
        "timeout": ("timed_out", "unresolved"),
        "report": ("exact", "report"),
        "abort": ("aborting", "stopped_busy"),
        "restore": ("good", "reconnected"),
        "counters": ("walking", "step_ok"),
    }
    checks = {name: step + f"-set-at 1 {a} 1 -prove {b} 1" for name,(a,b) in rules.items()}
    checks.update({
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove safe_reset 1",
        "no guess": step + "-set-at 1 no_match 1 -prove period 0",
        "no early exit": step + "-set-at 1 waiting_first 1 -prove external 0",
        "slot": "-seq 1 -prove slot_ok 1",
    })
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
