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
        assert d.uio_oe.value == 6 and d.uio_out.value == x, (
            f"sample {i}: oe={d.uio_oe.value} out={d.uio_out.value} expected={x:08b}"
        )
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


@cocotb.test()
async def calibration(d):
    """No host access between the first training sample and the last answer."""
    from sensor import packets
    from itertools import groupby

    bus = Bus(d)
    await bus.reset()

    async def enter(code):
        d.uio_in.value = 0
        await bus.cmd(code)
        await bus.tick(5)
        assert int(d.uio_oe.value) == 0

    async def stream(data, training=False):
        out, enables = [], []
        for level in data:
            d.uio_in.value = level
            await bus.tick()
            out.append(int(d.uio_out.value))
            enables.append(int(d.uio_oe.value))
        if training:
            assert not any(out)
        return out, enables

    def pulses(ws, gap=2):
        return [v for w in ws for v in [1]*w+[0]*gap]

    for word, decision in [
        ([7, 15]*20, 1), ([12]*40, 1), ([18]*37+[49]*3, 1),
        ([18, 31, 46]*13+[18], 1), ([11, 19]*20, 79),
        ([63, 4]*20, 97),
    ]:
        await enter(0x7c)
        _, oe = await stream(pulses(word[:-1]), True)
        assert not any(oe) and await bus.cmd(0) == 0
        _, oe = await stream(pulses(word[-1:], 9), True)
        assert not any(oe[:word[-1]+3])
        assert oe[-1] == (0 if decision == 1 else 6)
        assert await bus.cmd(0) == decision
        if decision == 1:
            _, oe = await stream(pulses([10, 50]*20), True)
            assert not any(oe) and await bus.cmd(0) == 1

    # Exercise exact equality and the very first post-training event.
    await enter(0x7c)
    training = pulses([12, 40]*20, 1)
    test = pulses([26, 27, 63, 80, 1], 9)
    out, oe = await stream(training + test)
    want = [0]*len(out)
    pos = len(training)
    for w in [26, 27, 63, 80, 1]:
        pos += w
        want[pos+4:pos+7] = [2 if w <= 26 else 4]*3
        pos += 9
    assert out == want
    assert all(x == 6 for x in oe[-len(test)+5:])
    assert await bus.cmd(0) == 64+26

    # Custom actions use the first two columns of each state. The threshold
    # in the image deliberately conflicts with the threshold on the wire.
    await enter(0x78)
    assert await bus.cmd(0x7e) == 64
    profile = dict(cuts=[1, 2, 3], rules=[
        [1, 1, 6, 4], [0, 3, 8, 3], [0, 3, 6, 4], [0, 3, 6, 4],
        [0, 2, 7, 5], [0, 2, 4, 3], [0, 3, 6, 4], [0, 3, 6, 4]])
    for c in commands(profile)[1:-1]:
        await bus.cmd(c)
    await bus.cmd(0x7e)
    training = pulses([10, 36]*20, 4)
    seq = [23, 24, 24, 12, 12]
    out, _ = await stream(training + pulses(seq, 16))
    want = [0]*len(out)
    pos, state = len(training), 0
    for width in seq:
        state, mask, delay, span = profile["rules"][4*state + (width > 23)]
        pos += width
        want[pos+delay:pos+delay+span] = [mask*2]*span
        pos += 16
    assert out == want and await bus.cmd(0) == 64+23

    # A real capture includes wake, turnaround, acknowledgement, and stop.
    # The first frame trains. The next frame changes the payload.
    captures = ROOT / "examples/field"
    def wire(frame):
        return [v for i, n in enumerate(frame[:-1]) for v in [i & 1]*n] + [1]*96

    f = next(packets(captures / "am2302_1mhz.sr"))
    g = next(packets(captures / "dht11_1mhz.sr"))
    await enter(0x7d)
    interrupted = wire(f)[:1500] + [1]*64
    first = interrupted + wire(f)
    second = wire(g)
    out, oe = await stream(first + second)
    assert not any(out[:len(first)])
    assert not any(oe[:len(first)-150]) and oe[-1] == 6
    # Widths above 63 saturate in hardware.
    mark = f[5:84:2]
    cut = (max(n for n in mark if n < 50) + 63)//2
    assert await bus.cmd(0) == 64+cut
    levels = out[len(first):]
    symbols = [k for k, group in groupby(levels) if k]
    assert symbols == [4 if n > cut else 2 for n in g[5:84:2]]
    assert len(symbols) == 40 and sum(x != 0 for x in levels) == 120
    await bus.cmd(0x7a)
    assert int(d.uio_oe.value) == 0


@cocotb.test()
async def tracking(d):
    """The same pulse can mean opposite things by reference or by training."""
    bus = Bus(d)
    await bus.reset()
    profile = dict(cuts=[1, 2, 3], rules=[
        [1, 1, 6, 4], [0, 3, 8, 3], [0, 3, 6, 4], [0, 3, 6, 4],
        [0, 2, 7, 5], [0, 2, 4, 3], [0, 3, 6, 4], [0, 3, 6, 4]])

    for custom, short, long, cut in [(False, 15, 45, 18), (True, 40, 70, 27)]:
        d.uio_in.value = 0
        if custom:
            await bus.cmd(0x78)
            assert await bus.cmd(0x5f) == 64
            for c in commands(profile)[1:-1]:
                await bus.cmd(c)
            await bus.cmd(0x5f)
        else:
            await bus.cmd(0x5d)
        levels, replies = [], []
        state = 0

        def frame(cells):
            nonlocal state
            levels.extend([0]*240 + [1]*20 + [0]*50 + [1]*55)
            for low, high, bit in cells:
                levels.extend([0]*low + [1]*high)
                if bit is not None:
                    if custom:
                        state, mask, delay, span = profile["rules"][4*state+bit]
                    else:
                        mask, delay, span = 1 << bit, 4, 3
                    replies.append((len(levels)+delay, mask*2, span))
            end = len(levels)
            levels.extend([0]*54 + [1]*32)
            return end

        training = [(50, short, None), (50, long, None)]*20
        # A bad reference must leave the first frame incomplete. A fresh
        # wake discards the other 39 pulses, without a host command.
        frame([(15, short, None)] + training[1:])
        activate = frame(training) + 3
        probes = [(50, 43, int(not custom)), (64, 32, 0), (24, 32, 1),
                  (15, 15, None), (121, 40, None), (40, 5, None),
                  (90, 181, None), (120, 180, 1), (16, 6, 0), (16, 24, 1)]
        frame(probes*4)
        frame([(120, 36, 0), (20, 30, 1)]*20)
        expected = [0]*len(levels)
        for start, value, span in replies:
            expected[start:start+span] = [value]*span
        for i, level in enumerate(levels):
            d.uio_in.value = level
            await bus.tick()
            assert int(d.uio_oe.value) == (6 if i >= activate else 0), i
            assert int(d.uio_out.value) == expected[i], i
        assert await bus.cmd(0) == 64+cut
        await bus.cmd(0x7a)
        assert int(d.uio_oe.value) == 0

    # Original countdown compressed the last two populations into one.
    d.uio_in.value = 0
    await bus.cmd(0x5d)
    levels = []
    frame([(24, high, None) for high in [9, 24, 36]*13 + [9]])
    for level in levels:
        d.uio_in.value = level
        await bus.tick()
        assert int(d.uio_oe.value) == int(d.uio_out.value) == 0
    assert await bus.cmd(0) == 1
    await bus.cmd(0x7a)


@cocotb.test()
async def skew(d):
    """Identical old counter transcripts can require opposite answers."""
    bus = Bus(d)
    await bus.reset()
    profile = dict(cuts=[1, 2, 3], rules=[
        [1, 1, 5, 3], [0, 3, 7, 2], [0, 3, 4, 1], [0, 3, 4, 1],
        [0, 2, 6, 4], [0, 2, 4, 3], [0, 3, 4, 1], [0, 3, 4, 1]])

    def frame(pairs):
        samples = [0]*240 + [1]*20 + [0]*50 + [1]*55
        ends = []
        for low, high in pairs:
            samples.extend([0]*low + [1]*high)
            ends.append(len(samples))
        return samples + [0]*54 + [1]*48, ends

    async def check(samples, expected, activate):
        for i, level in enumerate(samples):
            d.uio_in.value = level
            await bus.tick()
            assert int(d.uio_oe.value) == (6 if i >= activate else 0), i
            assert int(d.uio_out.value) == expected[i], i

    # First two teachers both used to yield ticks 8 and 17, followed
    # by tick 13. The third reproduces the original two-clock failure.
    for a, b, probe, bit, cut, custom in [
        ((22, 11), (21, 23), (27, 23), 1, 12, False),
        ((27, 15), (26, 29), (22, 18), 0, 15, False),
        ((25, 17), (25, 31), (24, 21), 0, 16, True),
        ((27, 14), (27, 28), (27, 21), 0, 14, True),
    ]:
        d.uio_in.value = 0
        if custom:
            await bus.cmd(0x78)
            assert await bus.cmd(0x5b) == 64
            for c in commands(profile)[1:-1]:
                await bus.cmd(c)
            await bus.cmd(0x5b)
        else:
            await bus.cmd(0x59)
        # Keep the line low through the next wake. A trailing idle
        # high before a new falling edge would itself be pulse 40.
        partial = frame([b]*39)[0][:-48]
        training, end = frame([b]*36+[a]*4)
        test, marks = frame([probe, a, b, probe]*10)
        samples = partial + training + test
        expected = [0]*len(samples)
        state = 0
        for pos, symbol in zip(marks, [bit, 0, 1, bit]*10):
            if custom:
                state, mask, delay, width = profile["rules"][4*state+symbol]
            else:
                mask, delay, width = 1 << symbol, 4, 3
            i = len(partial)+len(training)+pos+delay
            expected[i:i+width] = [mask*2]*width
        await check(samples, expected, len(partial)+end[-1]+3)
        assert await bus.cmd(0) == 64+cut
        await bus.cmd(0x7a)

    for bad in [[(27, 9)]*37+[(27, 30)]*3, [(27, 9), (27, 27), (27, 44), (27, 9)]*10]:
        d.uio_in.value = 0
        await bus.cmd(0x59)
        samples = frame(bad)[0] + frame([(27, 9), (27, 30)]*20)[0]
        await check(samples, [0]*len(samples), len(samples))
        assert await bus.cmd(0) == 1
        await bus.cmd(0x7a)


@cocotb.test()
async def recover(d):
    """One arm, failed startup, in-service timing swap, noise, loss, reacquisition."""
    bus = Bus(d)
    await bus.reset()
    profile = dict(cuts=[1, 2, 3], rules=[
        [1, 1, 5, 3], [0, 3, 7, 2], [0, 3, 4, 1], [0, 3, 4, 1],
        [0, 2, 6, 4], [0, 2, 4, 3], [0, 3, 4, 1], [0, 3, 4, 1]])
    # q7 short, q15 disputed, q27 long. The same physical mark switches meaning.
    low, mark, high = (40, 16), (27, 23), (40, 60)
    a = [low]*4 + [mark]*36
    b = [high]*4 + [mark]*36
    bad = [low]*40
    wave = [
        (bad, None),                   # rejected first lesson
        (a[:9], None),                 # interrupted lesson
        (a, None),                     # learn without a retry command
        (a, [0]*4 + [1]*36),
        (b, [1]*4 + [0]*36),          # swap device at frame boundary
        ([mark]*4 + [high]*4 + [mark]*32, [None]*4 + [1]*4 + [0]*32),
        # Two spurious q17 marks get replies but cannot teach the wrong class.
        ([(27, 26)]*2 + [mark]*34 + [high]*4, [1]*2 + [None]*34 + [1]*4),
        (b, [1]*4 + [0]*36),
        (bad, [0]*40),                # first rejection keeps service alive
        (bad, [0]*40),                # second expires at next wake
        (b, None),
        (b, [1]*4 + [0]*36),
    ]
    for custom in (False, True):
        d.uio_in.value = 0
        if custom:
            await bus.cmd(0x78)
            assert await bus.cmd(0x5a) == 64
            for c in commands(profile)[1:-1]:
                await bus.cmd(c)
            await bus.cmd(0x5a)
        else:
            await bus.cmd(0x58)
        previous = False
        for number, (pairs, bits) in enumerate(wave):
            levels = [0]*240 + [1]*20 + [0]*50 + [1]*55
            ends = []
            for l, h in pairs:
                levels.extend([0]*l + [1]*h)
                ends.append(len(levels))
            # Leave the first partial frame low until the following wake.
            tail = 64 if len(pairs)==40 else 0
            levels.extend([0]*tail)
            expected = [0]*len(levels)
            state = 0
            if bits is not None:
                for end, symbol in zip(ends, bits):
                    if symbol is None:
                        continue
                    if custom:
                        state, mask, delay, width = profile["rules"][4*state + symbol]
                    else:
                        mask, delay, width = 1 << symbol, 4, 3
                    expected[end+delay:end+delay+width] = [mask*2]*width
            for i, level in enumerate(levels):
                d.uio_in.value = level
                await bus.tick()
                # Wake at the 192nd low plus two synchronizer clocks.
                live = previous if i < 193 - (64 if number else 0) else bits is not None
                assert int(d.uio_oe.value) == (6 if live else 0), (custom, number, i)
                assert int(d.uio_out.value) == expected[i], (custom, number, i)
            previous = bits is not None
        assert await bus.cmd(0) == 80
        await bus.cmd(0x7a)
        await bus.tick()
        assert int(d.uio_oe.value) == 0


@cocotb.test()
async def resync(d):
    """One arm. Rescue a noisy packet, two erasures and a truncated frame."""
    bus = Bus(d)
    await bus.reset()
    profile = dict(cuts=[1, 2, 3], rules=[
        [1, 1, 5, 3], [0, 3, 7, 2], [0, 3, 4, 1], [0, 3, 4, 1],
        [0, 2, 6, 4], [0, 2, 4, 3], [0, 3, 4, 1], [0, 3, 4, 1]])
    for custom in (False, True):
        d.uio_in.value = 0
        if custom:
            await bus.cmd(0x78)
            assert await bus.cmd(0x5e) == 64
            for c in commands(profile)[1:-1]:
                await bus.cmd(c)
            await bus.cmd(0x5e)
        else:
            await bus.cmd(0x5c)

        sequence = ("train", "noisy", "erase_high", "clean", "erase_low",
                    "clean", "partial", "bad_header", "rejoin")
        for kind in sequence:
            # Previous trailing low is 22. Later frames use exactly 160.
            gap = 210 if kind == "train" else 138
            release = 76 if kind == "bad_header" else 20
            wave = [0]*gap + [1]*release + [0]*50 + [1]*55
            if kind in ("train", "noisy", "rejoin"):
                # Noise inside the gap and the second header high.
                wave[64:67] = [1]*3
                wave[-25:-23] = [0]*2
            bits = [0, 1]*20
            if kind == "partial":
                bits = bits[:11]
            starts, ends = [], []
            for bit in bits:
                wave += [0]*40
                starts.append(len(wave))
                wave += [1]*(60 if bit else 16)
                ends.append(len(wave))
            if kind == "noisy":
                for i, pos in enumerate(starts):
                    n = i % 3 + 1
                    wave[pos-15:pos-15+n] = [1]*n
                    wave[pos+7:pos+7+n] = [0]*n
            if kind == "erase_high":
                # Remove a short mark. The two lows now measure 96.
                wave[starts[10]:ends[10]] = [0]*16
            if kind == "erase_low":
                # A fused 16 + 40 + 60 is too long for a 40-clock reference.
                wave[ends[10]:starts[11]] = [1]*40
            # The extra high tests the slot limit. A truncated packet has
            # no trailer, so the long low interrupts the current frame.
            wave += ([0]*40 + [1]*40 if kind != "partial" else []) + [0]*22
            expected = [0]*len(wave)
            state = 0
            for i, (pos, bit) in enumerate(zip(ends, bits)):
                if kind in ("train", "bad_header"):
                    continue
                if kind.startswith("erase") and (i in (10, 11) or (custom and i >= 10)):
                    continue
                if custom:
                    state, mask, delay, width = profile["rules"][4*state+bit]
                else:
                    mask, delay, width = 1 << bit, 4, 3
                at = pos + 4 + delay
                expected[at:at+width] = [mask*2]*width
            for i, value in enumerate(wave):
                d.uio_in.value = value
                await bus.tick()
                assert int(d.uio_out.value) == expected[i], (custom,kind,i)
                oe = int(d.uio_oe.value)
                assert oe in (0, 6) and (oe or not expected[i])
                if kind == "train":
                    assert oe == 0
        status = await bus.cmd(0)
        assert status & 0x60 == 0x40
        await bus.cmd(0x7a)
        await bus.tick()
        assert not int(d.uio_oe.value)


@cocotb.test()
async def consensus(d):
    """One pin, no timing labels. Compare broad and lesson-bounded abstention."""
    bus = Bus(d)
    await bus.reset()
    for mode in (0x56, 0x57):
        steady = mode == 0x57
        d.uio_in.value = 0
        await bus.cmd(mode)
        for fault in ("reject", "learn", "clean", "mark", "gap", "hidden",
                      "fast", "breach", "again"):
            wave = [0]*352 + [1]*20 + [0]*50 + [1]*55
            expected = []
            for i in range(40):
                bit = 0 if fault == "reject" else i % 2
                low, high = 40, 60 if bit else 16
                if fault == "hidden" and i in (10, 11):
                    low, high = 24, 36 if bit else 10
                if fault == "fast" and i == 11:
                    low, high, bit = 30, 14, 0
                if fault == "breach" and i == 10:
                    low, high = 24, 10
                gap = fault in ("gap", "fast") and i == 11
                mark = fault in ("mark", "hidden") and i == 10
                wave.extend([int(gap)]*low + [int(not mark)]*high)
                if fault in ("reject", "learn") or gap or mark or (fault in ("gap", "fast") and i == 10):
                    continue
                if fault in ("mark", "gap", "hidden") and i == 11:
                    continue
                if fault == "breach" and steady and i >= 10:
                    continue
                if bit and not steady:
                    continue
                expected.append((len(wave)+8, 2 << bit))
            if fault == "fast" and steady:
                # An out-of-contract 44-clock second symbol can turn two
                # shorts into the exact trained long. Keep this falsifier.
                expected.append((352+20+50+55 + 5*156 + 100 + 8, 4))
                expected.append((len(wave) + 82 + 8, 4))
            wave.extend([0]*40 + [1]*42 + [0]*32)
            want = [0]*len(wave)
            for pos, lane in expected:
                want[pos:pos+3] = [lane]*3
            for t, level in enumerate(wave):
                d.uio_in.value = level
                await bus.tick()
                assert int(d.uio_out.value) == want[t], (mode, fault, t, want[t])
                if want[t]:
                    assert int(d.uio_oe.value) == 6
            flags = await bus.cmd(0)
            assert bool(flags & 64) == (fault not in ("reject", "learn"))
            assert bool(flags & 1) == steady
            if steady and fault == "breach":
                assert flags & 16
            if fault == "again":
                assert flags == (65 if steady else 74), flags
        await bus.cmd(0x7a)
        await bus.tick()
        assert not int(d.uio_oe.value)
