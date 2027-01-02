#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Score the locked firmware on public pins. One load per role, no in-frame host traffic."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLES = ("tx", "rx", "peer")
FREEZE = "d50b3184bbcf96cb3d6fedbefc7c41fdc60b9351"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def boundary(role, byte):
    # Independent of author code. Each odd multiplier permutes 0..255.
    mask = (197 * byte + 43) % 256
    if role == "rx":
        pins = [0] * (55 if byte & 1 else 40)
        previous = 1
        for i in range(8):
            fresh = byte >> (7-i) & 1
            echo = previous ^ (mask >> (7-i) & 1)
            a, b = (fresh, echo) if i % 2 == 0 else (echo, fresh)
            pins += [4 + a + b * 2] * 48
            if i < 7:
                pins += [0] * (52 if (byte >> i) & 1 else 32)
            previous = fresh
        pins += [0] * 64
        return pins, [0]*len(pins), [0]*len(pins), [byte, mask]
    pins = [0] * (44 if byte & 1 else 32)
    levels = [0] * len(pins)
    for i in range(8):
        turn = mask >> i & 1
        lane = byte >> i & 1
        width = 112 if i == 7 else (96 if byte >> i & 1 else 84)
        pins += [1 + 2*turn] * 60 + [0] * (width-60)
        delay, one, two = ((32,4,4),(40,4,8),(40,8,8),(32,8,4))[2*lane+turn]
        levels += [0]*delay + [one]*8 + [two]*8 + [0]*(width-delay-16)
    return pins, [12 if x else 0 for x in levels], levels, []


def vectors(role, sample):
    oracle = runpy.run_path(str(HERE / role / "oracle.py"))["vector"]
    for byte in ([0, 0xa6, 0x59, 255] if sample else range(256)):
        variants = [0] if role == "tx" else ([4 if byte==255 else byte % 4] if sample else range(5))
        for variant in variants:
            data = boundary(role, byte) if variant == 4 else oracle(byte, variant)
            pins, oe, out, queue = data
            if not (len(pins) == len(oe) == len(out) and 0 < len(pins) <= 900
                    and pins[0] == oe[0] == out[0] == 0
                    and len(queue) == (2 if role == "rx" else 0)
                    and all(type(x) is int and 0 <= x < 256 for v in data for x in v)):
                raise ValueError(f"invalid oracle {role} {byte} {variant}")
            yield byte, variant, data


def write_vectors(path, role, words, sample):
    count = clocks = 0
    frames = 4 if sample else (256 if role == "tx" else 1280)
    with path.open("w") as f:
        print(ROLES.index(role), len(words), frames, file=f)
        print(*(f"{w:06x}" for w in words), file=f)
        for byte, v, (pins, oe, out, queue) in vectors(role, sample):
            print(byte, v, len(pins), len(queue), f"{int.from_bytes(bytes(queue),'little'):04x}", file=f)
            print(" ".join(f"{a:02x}{b:02x}{c:02x}" for a,b,c in zip(pins,oe,out)), file=f)
            count += 1
            clocks += len(pins)
    if count != frames:
        raise ValueError("incomplete vector set")
    return frames, clocks


def check(tmp, role, words, sample, negative):
    path = tmp / "vectors.txt"
    frames, clocks = write_vectors(path, role, words, sample)
    r = subprocess.run(["vvp", "sim"], cwd=tmp, capture_output=True, text=True, timeout=600)
    log = r.stdout + r.stderr
    if negative:
        failure = re.search(r"^FAIL role=.*", log, re.M)
        if not r.returncode or not failure or "first counterexample" not in log:
            raise RuntimeError(f"control failed for {role}: {log[-500:]}")
        return dict(control=role, witness=failure[0])
    expect = f"PASS role={ROLES.index(role)} words={len(words)} frames={frames} clocks={clocks}"
    if r.returncode or expect not in log.splitlines():
        raise RuntimeError(log[-1000:] or "missing simulator result")
    return dict(role=role, words=len(words), frames=frames, clocks=clocks,
                trace_sha256=digest(path),
                image_sha256=hashlib.sha256(b"".join(w.to_bytes(3,"big") for w in words)).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="four frames per role")
    parser.add_argument("--controls", action="store_true", help="also run three deliberately wrong images")
    parser.add_argument("--submission", type=Path, help="trusted extracted tt_submission directory")
    parser.add_argument("--cells", type=Path, default=ROOT/"build", help="IHP udp.v and stdcell.v")
    args = parser.parse_args()
    lock = json.loads((HERE / "freeze.json").read_text())
    files = sorted((ROOT / "src").glob("*.v"))
    hashes = {str(p.relative_to(ROOT)):digest(p) for p in files + [ROOT/"tools/loom.py", ROOT/"docs/isa.md"]}
    if lock["design"] != FREEZE or lock["files"] != hashes:
        raise ValueError("changed RTL, assembler or ISA")
    sys.path.insert(0, str(ROOT/"tools"))
    from loom import assemble
    mode = dict(design=FREEZE, model="RTL")
    if args.submission:
        sub = args.submission.resolve()
        for rtl in files:
            if digest(sub.parent / "src" / rtl.name) != digest(rtl):
                raise ValueError("routed RTL differs: " + rtl.name)
        net, = sub.glob("*.v")
        if json.loads((sub/"pdk.json").read_text())["PDK_VERSION"] != lock["pdk"]:
            raise ValueError("different PDK revision")
        files = [(args.cells / name).resolve() for name in ("udp.v","stdcell.v")]
        if {p.name:digest(p) for p in files} != lock["cells"]:
            raise ValueError("incorrect cell models")
        files.append(net)
        mode.update(model="routed", route=json.loads((sub/"commit_id.json").read_text())["commit"],
                    netlist_sha256=digest(net))
    print(json.dumps(mode),flush=True)
    with TemporaryDirectory() as work:
        tmp = Path(work)
        subprocess.run(["iverilog","-g2012","-s","blind","-o","sim","-DFUNCTIONAL","-DSIM",
                        *files,HERE/"bench.sv"], cwd=tmp, check=True)
        for role in ROLES:
            words = assemble((HERE/role/"program.loom").read_text())
            print(json.dumps(check(tmp, role, words, args.sample, False)),flush=True)
            if args.controls:
                # Delay start, corrupt fault result, or reply one clock late.
                op = {"tx":"get host @10","rx":"put host tx","peer":"wait 0 1 @28"}[role]
                index = words.index(assemble(op)[0])
                words[index] = assemble("put host rx")[0] if role=="rx" else words[index]+4096
                print(json.dumps(check(tmp, role, words, True, True)),flush=True)


if __name__ == "__main__":
    main()
