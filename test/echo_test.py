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
