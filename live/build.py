#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile the flattened Loom design to a two-state synchronous JS function."""

from pathlib import Path
import json, subprocess, hashlib, tempfile

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "live"
FF = {"$sdff", "$dff", "$sdffe", "$dffe"}
MASK = lambda w: (1 << w) - 1


def require(ok, what):
    if not ok:
        raise ValueError(what)


def chunks(bits):
    for pos in range(0, len(bits), 32):
        yield pos, bits[pos : pos + 32]


def compile_js(j):
    signals = {}
    init = []
    comb = []
    state = []
    commits = []
    pending = []

    def bind(bits, name):
        for i, b in enumerate(bits):
            require(
                isinstance(b, int) and b not in signals, ("multiple drivers", name, b)
            )
            signals[b] = (name, i)

    def expr(bits):
        require(len(bits) <= 32, "oversize signal")
        parts = []
        const = 0
        i = 0
        while i < len(bits):
            b = bits[i]
            if isinstance(b, str):
                require(b in "01x", b)
                const |= (b == "1") << i
                i += 1
                continue
            name, offset = signals[b]
            size = 1
            while i + size < len(bits) and signals.get(bits[i + size]) == (
                name,
                offset + size,
            ):
                size += 1
            val = f"({name}>>>{offset})" if offset else name
            val = f"({val}&{MASK(size)})" if size < 32 else f"({val}>>>0)"
            parts.append(f"({val}<<{i})" if i else val)
            i += size
        if const:
            parts.append(str(const))
        return "(" + "|".join(parts) + ")" if parts else "0"

    for k, p in j["ports"].items():
        if p["direction"] == "input":
            bind(p["bits"], k)
    clock = j["ports"]["clk"]["bits"]
    for i, c in enumerate(j["cells"].values()):
        t, w, p = c["type"], c["connections"], c["parameters"]

        def flag(k):
            return int(p[k], 2)

        if t == "$scopeinfo":
            continue
        require(not any(flag(k) for k in p if k.endswith("_SIGNED")), t)
        if t in FF:
            require(w["CLK"] == clock and flag("CLK_POLARITY"), t)
            for pos, bits in chunks(w["Q"]):
                dest = f"r{i}_{pos}"
                bind(bits, dest)
                init.append(f"let {dest}=0;")
                state.append((dest, pos, bits, c))
        else:
            if t == "$mem_v2":
                require(
                    flag("RD_PORTS") == flag("WR_PORTS") == 1
                    and not flag("RD_CLK_ENABLE")
                    and flag("WR_CLK_ENABLE")
                    and flag("WR_CLK_POLARITY")
                    and not flag("OFFSET")
                    and w["RD_EN"] == ["1"]
                    and w["WR_CLK"] == clock
                    and len(set(w["WR_EN"])) == 1
                    and set(p["INIT"]) == {"x"}
                    and flag("WIDTH") <= 32
                    and flag("SIZE") == 1 << flag("ABITS"),
                    t,
                )
                init.append(f"const m{i}=new Uint32Array({flag('SIZE')});")
                state.append((f"m{i}", 0, [], c))
            pending.append((i, t, w))

    def node(i, t, w, pos, width):
        def val(k):
            return expr(w[k])

        def part(k):
            return expr(w[k][pos : pos + width])

        if t == "$mem_v2":
            return f"m{i}[{val('RD_ADDR')}]"
        if t == "$mux":
            return f"{val('S')}?{part('B')}:{part('A')}"
        if t == "$pmux":
            n = len(w["Y"])
            return "".join(
                f"{expr([b])}?{expr(w['B'][k*n+pos:k*n+pos+width])}:"
                for k, b in enumerate(w["S"])
            ) + part("A")
        if t in ("$and", "$or", "$xor"):
            op = {"$and": "&", "$or": "|", "$xor": "^"}[t]
            return part("A") + op + part("B")
        # A decoded case can combine more than 32 equality results.
        # Reduce chunks individually before JS can truncate the high bits.
        if t in ("$reduce_bool", "$reduce_or"):
            return "!!(" + "|".join(expr(bits) for _, bits in chunks(w["A"])) + ")"
        a = val("A")
        if t == "$not":
            return "~" + a
        if t == "$logic_not":
            return "!" + a
        if t == "$reduce_and":
            return f'({a}>>>0)==={MASK(len(w["A"]))}'
        if t == "$reduce_xor":
            return "^".join(expr([b]) for b in w["A"])
        b = val("B")
        if t in ("$shl", "$shiftx"):
            op = "<<" if t == "$shl" else ">>>"
            return f"{b}<32?{a}{op}{b}:0"
        op = {
            "$add": "+",
            "$sub": "-",
            "$eq": "===",
            "$ne": "!==",
            "$lt": "<",
            "$gt": ">",
            "$le": "<=",
            "$ge": ">=",
            "$logic_and": "&&",
            "$logic_or": "||",
        }[t]
        pre = "!!" if t.startswith("$logic") else ""
        return f"{pre}(({a}>>>0){op}({b}>>>0))"

    while pending:
        more = []
        for i, t, w in pending:
            try:
                outputs = [
                    (f"v{i}_{pos}", bits, node(i, t, w, pos, len(bits)))
                    for pos, bits in chunks(w["RD_DATA" if t == "$mem_v2" else "Y"])
                ]
            except KeyError as err:
                if not isinstance(err.args[0], int):
                    raise
                more.append((i, t, w))
                continue
            for dest, bits, body in outputs:
                bind(bits, dest)
                comb.append(f"const {dest}=({body})&{MASK(len(bits))};")
        require(len(more) < len(pending), f"unresolved logic {len(more)}")
        pending = more
    for dest, pos, bits, c in state:
        w, p = c["connections"], c["parameters"]
        if c["type"] == "$mem_v2":
            commits.insert(
                0,
                f"if({expr(w['WR_EN'][:1])}) {dest}[{expr(w['WR_ADDR'])}]={expr(w['WR_DATA'])};",
            )
            continue
        value = expr(w["D"][pos : pos + len(bits)])
        for key in ("EN", "SRST"):
            if key not in w:
                continue
            test = ("" if int(p[key + "_POLARITY"], 2) else "!") + expr(w[key])
            if key == "EN":
                value = f"{test}?{value}:{dest}"
            else:
                reset = (int(p["SRST_VALUE"], 2) >> pos) & MASK(len(bits))
                value = f"{test}?{reset}:({value})"
        comb.append(f"const n{dest}={value};")
        commits.append(f"{dest}=n{dest};")

    def net(name):
        return expr(j["netnames"][name]["bits"])

    fields = {
        "uo": "uo_out",
        "oe": "uio_oe",
        "out": "uio_out",
        "lock": "echo.locked",
        "cut": "echo.learned_cut",
        "bank": "echo.state",
        "sample": "echo.pin_sync",
        "damage": "echo.damaged",
    }
    for lane in "ab":
        for k in ("pc", "fire", "running", "fault", "tx", "rx"):
            fields[lane + k] = f"{lane}.{k}"
    # Evaluate to the edge, commit all state, then resettle for observation.
    outputs = ",".join(k + ":" + net(v) for k, v in fields.items())
    return "\n".join(
        [
            "function makeChip(){",
            *init,
            "function settle(ui_in,uio_in,rst_n,ena,edge){",
            *comb,
            f"const pins={{{outputs}}};",
            "if(edge){",
            *commits,
            "}",
            "return pins;}",
            "return (ui,pins,rst=1,ena=1)=>{const pre=settle(ui,pins,rst,ena,true);",
            "const post=settle(ui,pins,rst,ena,false);",
            "post.issue=[pre.afire?pre.apc:-1,pre.bfire?pre.bpc:-1];return post;};}",
        ]
    )


def fingerprint():
    return hashlib.sha256(
        b"".join(p.read_bytes() for p in sorted((ROOT / "src").glob("*.v")))
    ).hexdigest()


def build():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "chip.json"
        cmd = (
            'read_verilog src/*.v; hierarchy -check -top tt_um_spandan_loom; proc; flatten; opt; memory_collect; opt; write_json "'
            + str(path)
            + '"'
        )
        subprocess.run(["yosys", "-q", "-p", cmd], cwd=ROOT, check=True)
        model = compile_js(
            json.loads(path.read_text())["modules"]["tt_um_spandan_loom"]
        )
    return (
        f"// Generated by live/build.py from RTL SHA256 {fingerprint()}\n"
        + model
        + "\n"
    )
