#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare all browser assembler outputs and simulated pad samples with Loom."""

import argparse, json, sys, subprocess, tempfile
from pathlib import Path
from build import ROOT, HERE, build
from pack import published, library, sources

sys.path.insert(0, str(ROOT / "tools"))
from loom import assemble


def compare(lib, quick):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "check.cjs"
        path.write_text(lib + "\n" + (HERE / "check.js").read_text())
        output = subprocess.check_output(
            ["node", path] + (["--quick"] if quick else []), text=True, timeout=180
        )
        data = json.loads(output)
        if data["images"] != {k: assemble(v) for k, v in sources().items()}:
            raise ValueError("browser image differs from Python")
        vectors = "".join(" ".join(map(str, row)) + "\n" for row in data["log"])
        exe = path.with_suffix(".vvp")
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "tb",
                "-o",
                exe,
                HERE / "bench.sv",
                *sorted((ROOT / "src").glob("*.v")),
            ],
            check=True,
        )
        p = subprocess.run(
            ["vvp", exe], input=vectors, text=True, capture_output=True, timeout=120
        )
        expected = "matched " + str(len(data["log"]))
        if p.returncode or expected not in p.stdout.splitlines() or p.stderr:
            raise ValueError(p.stdout[-512:] + p.stderr[-256:])
        print(
            len(data["images"]),
            "programs,",
            len(data["log"]),
            "clocks matched, results",
            data["results"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    compare(library(build()) if args.fresh else published(), args.quick)
