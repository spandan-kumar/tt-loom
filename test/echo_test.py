# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import random
import sys

import cocotb
from bus import Bus
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from echo import commands
from learn import learn_pins
from loom import assemble


def inferred():
    probes=iter(json.loads((ROOT/'examples/specimen.json').read_text()))

    def probe(samples):
        record=next(probes)
        assert record['input']==bytes(samples).hex()
        return bytes.fromhex(record['output'])

    profile=learn_pins(probe)
    assert next(probes,None) is None
    return profile


async def configure(bus,profile,loopback=False):
    for c in commands(profile,loopback):
        status=await bus.cmd(c)
    assert status==64+22
    assert await bus.cmd(0x79)==64+32+22


def reference(widths,gaps):
    # Separately derived from the banked peripheral, independent of learned cuts.
    bank=0
    data=[]
    events=[]
    for width,gap in zip(widths,gaps):
        data+=[1]*width
        op=sum(width>=cut for cut in (6,13,48))
        start=len(data)+4+7*(3-op)+bank
        events.append((start,start+1+3*op+9*bank,2*(1+(op+bank)%3)))
        if op==1:
            bank^=1
        if op==3:
            bank=0
        data+=[0]*gap
    data+=[0]*65
    expected=[0]*len(data)
    for start,end,mask in events:
        for i in range(start,end):
            expected[i]|=mask
    return data,expected


@cocotb.test()
async def echo_external(d):
    bus=Bus(d)
    await bus.reset()
    await bus.cmd(0x78)
    await bus.cmd(0x79)  # partial image
    assert d.uio_oe.value==0
    await configure(bus,inferred())
    widths=list(range(1,64))+[1,6,5,12,13,2,1,1,1,1,1,47,48]*4
    random.Random(74).shuffle(widths)
    pins,expected=reference(widths,[2]*len(widths))
    for i,(v,x) in enumerate(zip(pins,expected)):
        d.uio_in.value=v
        await bus.tick()
        assert int(d.uio_oe.value)==6 and int(d.uio_out.value)==x, i
    await bus.cmd(0x7a)
    assert int(d.uio_oe.value)==0
    # Exiting the overlay restores A's normal loader.
    await bus.load(assemble("drive 1 1 @20\nhalt"))
    await bus.cmd(18)
    await bus.tick(2)
    assert int(d.uio_oe.value)==1 and int(d.uio_out.value)==1


@cocotb.test()
async def echo_loopback(d):
    bus=Bus(d)
    await bus.reset()
    widths=[1,6,3,12,13,47,48,5,1,1,1]
    program=''.join(f"drive 1 1 @{n}\ndrive 1 0 @2\n" for n in widths)
    await bus.load(assemble(program+'drive 1 0 @100\nhalt'),1)
    await configure(bus,inferred(),True)
    await bus.cmd(18,1)
    pins,expected=reference(widths,[2]*len(widths))
    # B launches after a rising edge, so Echo first samples it one tick later.
    for i,(v,x) in enumerate(zip(pins,[0]+expected)):
        await bus.tick()
        assert int(d.uio_out.value)==(v<<4)|x,i
        assert int(d.uio_oe.value)==22
    await bus.cmd(0x78)
    assert int(d.uio_oe.value)&6==0


@cocotb.test()
async def counterexample_loopback(d):
    """No host interaction while B plays the question and expected reply."""
    from selftest import demonstrate, compile_test, peripheral
    from relearn import encode
    before, result = demonstrate()
    failure = result["rounds"][0]["failure"]
    bits = encode(failure["word"])
    source, levels = compile_test(failure["word"], peripheral(bits, "toggle"))
    assert source == (ROOT / "examples/repair.loom").read_text()
    bus = Bus(d)
    await bus.reset()
    captures = []
    for profile in (before, result["profile"]):
        await bus.load(assemble(source), 1)
        await configure(bus, profile, True)
        await bus.cmd(18, 1)
        pins = []
        for expected in levels:
            await bus.tick()
            raw = int(d.uio_out.value)
            assert int(d.uio_oe.value) == 0x76
            assert raw >> 4 == expected
            pins.append(raw & 6)
        await bus.tick()
        assert int(d.uio_oe.value) == 6
        captures.append(pins)
    bad = [i for i, (p, b) in enumerate(zip(captures[0], levels)) if p != (b & 6)]
    assert bad and bad[0] == failure["tick"] + 1
    assert captures[1] == [b & 6 for b in levels]
    output = ROOT / "test/output"
    output.mkdir(exist_ok=True)
    (output / "repair.json").write_text(json.dumps(dict(
        levels=list(levels), before=captures[0], after=captures[1], bad=bad,
        word=failure["word"], source=source, rounds=result["rounds"], cost=result["cost"]
    ), sort_keys=True))


@cocotb.test()
async def field_sensor(d):
    """Emulate a recorded sensor on B and classify its physical pin with Echo."""
    from sensor import classifier, decode, fit, packets, responder

    bus = Bus(d)
    await bus.reset()
    records = {}
    for name, known in (("am2302", "02d100eec1"), ("dht11", "24001b003f")):
        frame = next(packets(ROOT / "examples/field" / (name + "_1mhz.sr")))
        timing = fit([frame])
        payload = decode(frame, timing["cut"])
        assert payload.hex() == known
        await bus.load(assemble(responder(timing)), 1)
        for v in payload:
            await bus.write(v, 1)
        for v in classifier(timing):
            status = await bus.cmd(v)
        assert status == 86
        d.uio_in.value = 0x11
        await bus.tick(12)
        await bus.cmd(18, 1)
        await bus.tick(10)
        d.uio_in.value = 0
        await bus.tick(frame[0])
        # External pull-up and connection between B0 and Echo's input.
        # Host issues no command during the response.
        from itertools import groupby
        levels, lanes = [], []
        for _ in range(5000):
            oe, out = int(d.uio_oe.value), int(d.uio_out.value)
            assert oe in (6, 22) and out & ~6 == 0
            high = int(oe == 6)
            levels.append(high)
            d.uio_in.value = 17 * high
            await bus.tick()
            lanes.append(int(d.uio_out.value) & 6)
        runs = [(k, len(list(g))) for k, g in groupby(levels)]
        assert len(runs) == 85 and runs[0][0] == 1, runs[:5]
        assert [n for _, n in runs[:3]] == [timing[k] for k in ("lead", "ack", "ready")], runs[:3]
        assert runs[-2][1] == timing["tail"]
        bits = "".join(format(b, "08b") for b in payload)
        for i, b in enumerate(bits):
            assert runs[3 + 2*i][1] == timing["low"]
            assert runs[4 + 2*i][1] == timing["one" if b == "1" else "zero"]
        expected = [0] * len(lanes)
        for i in range(1, len(levels)):
            if levels[i-1] and not levels[i]:
                width = i - 1
                while width and levels[width-1]:
                    width -= 1
                expected[i+4:i+7] = [4 if i-width > timing["cut"] else 2] * 3
        assert lanes == expected
        symbols = [v for v, g in groupby(lanes) if v]
        assert symbols[2:] == [4 if b == "1" else 2 for b in bits]
        assert await bus.cmd(48, 1) == 0
        await bus.cmd(0x7a)
        records[name] = dict(frame=frame[1:85], timing=timing, payload=payload.hex(),
                             replay=[n for _, n in runs[:-1]], symbols=symbols[2:])
    output = ROOT / "test/output"
    output.mkdir(exist_ok=True)
    (output / "field.json").write_text(json.dumps(records, sort_keys=True))
