# SPDX-License-Identifier: MIT
"""SAT checks of the single-retry controller. One time step per clock."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

HERE = Path(__file__).resolve().parent


def prove():
    source = (HERE.parent / "src/recall.v").read_text()
    witness = (HERE / "recall.vh").read_text()
    source = source.replace("endmodule", witness + "\nendmodule", 1)
    step = "-seq 2 -set-at 1 clear 0 -prove-skip 1 "
    checks = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove reset_ok 1",
        "sticky": step + "-set-at 1 stop 1 -prove stop 1",
        "single attempt": step + "-set-at 1 spent 1 -prove next_live 0",
        "isolation": step + "-set-at 1 unsafe_exit 1 -prove external 0",
        "fault": step + "-set-at 1 seeing_fault 1 -prove stop 1",
        "busy": step + "-set-at 1 busy 1 -prove stop 1",
        "relapse": step + "-set-at 1 repeated 1 -prove stop 1",
        "no evidence": step + "-set-at 1 unrecorded 1 -prove stop 1",
        "restore": step + "-set-at 1 complete 1 -prove restored 1",
        "overflow": step + "-set-at 1 corrupt 1 -prove no_space 1",
        "await verification": step + "-set-at 1 waiting 1 -prove training 1",
        "progress": step + "-set-at 1 clean_tick 1 -prove progress 1",
        "padding": "-seq 1 -set padding_ok 1 -set append_count 0 -prove zero_fill 1",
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
