# SPDX-License-Identifier: MIT
"""SAT checks of the seeded controller. One time step per clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/recall.v").read_text()
    witness = (HERE / "shuffle.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    rules = {
        "contain": ("exposed", "contained"),
        "refuse": ("refused", "held_off"),
        "finish": ("match_end", "confirmed"),
        "advance": ("positioning", "positioned"),
        "distance": ("valid_step", "valid"),
        "arrival": ("fire", "landed"),
        "wait": ("stay", "waiting"),
        "client": ("interrupted", "busy_stop"),
    }
    checks = {name: step + f"-set-at 1 {a} 1 -prove {b} 1" for name,(a,b) in rules.items()}
    checks.update({
        "release": step + "-set-at 1 no_estimate 1 -prove period 0",
        "origin": step + "-set-at 1 new_word 1 -prove wheel 0",
        "position": "-seq 1 -prove slot_rule 1",
        "draw": "-seq 1 -prove takes_one 1",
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
