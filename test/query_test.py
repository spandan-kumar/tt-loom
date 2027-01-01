# SPDX-License-Identifier: MIT
"""Reactive teacher. Never inspect the question until it has left the pad."""
import cocotb
from bus import Bus


async def trial(bus, cut, pair, audit=False, fault="", exception=None):
    d = bus.d
    d.uio_in.value = int(audit) << 1
    await bus.cmd(0x55)
    d.uio_in.value = 0
    probes, feedback = [], set()
    high = 0
    for t in range(11000):
        d.uio_in.value = int(t in feedback)
        await bus.tick()
        oe = int(d.uio_oe.value)
        data = int(d.uio_out.value)
        assert oe in (0, 8, 12) and not (data & 7)
        if oe != 8:
            break
        if data & 8:
            high += 1
        elif high:
            assert 1 <= high <= 63
            probes.append(high)
            alt = (high > cut) ^ (high == exception) ^ (fault == "flip" and len(probes) == 3)
            delay, duration = pair[alt]
            high = 0
            if fault == "mute":
                continue
            if fault == "third" and len(probes) == 3:
                delay, duration = 9, 3
            if fault == "double":
                feedback.add(t+60)
            # First low sampled by the teacher is t+1.
            feedback.update(range(t+1+delay, t+1+delay+duration))
    else:
        raise AssertionError("unbounded interrogation")
    assert probes and not high
    status = await bus.cmd(0)
    if fault or (exception and audit):
        assert oe == 0 and status == 2 + int(audit), (probes, oe, status)
        await bus.tick(75)
        assert int(d.uio_oe.value) == 0 and int(d.uio_out.value) == 0
    else:
        assert oe == 12 and status == cut+64, (probes, oe, status)
        quick = probes[:-63] if audit else probes
        assert quick[:2] == [1, 63] and quick[-2:] == [cut+1, cut]
        assert 9 <= len(quick) <= 10
        if audit:
            assert probes[-63:] == list(range(1, 64))
        # Drain the input synchronizer. The teacher pin now carries distractions.
        wave, times = [], []
        for n in [cut+1, cut, 1, 4, 3, 63, 1, 1, 2, 1, 1, 1]:
            wave += [2]*n
            delay, duration = pair[n > cut]
            times.append((len(wave) + delay, duration))
            wave += [0]*2
        wave += [0]*65
        for t, x in enumerate(wave):
            d.uio_in.value = x | int(t % 11 < 3)
            await bus.tick()
            want = 4 if any(p <= t < p+w for p, w in times) else 0
            assert int(d.uio_oe.value) == 12 and int(d.uio_out.value) == want, (t, want)
    d.uio_in.value = 0
    await bus.cmd(0x7a)
    await bus.tick()
    assert int(d.uio_oe.value) == 0
    return probes


@cocotb.test()
async def interrogation(d):
    bus = Bus(d)
    await bus.reset()
    pair = ((17, 7), (6, 4))
    a = await trial(bus, 11, pair)
    b = await trial(bus, 41, pair)
    assert a[:3] == b[:3] == [1, 63, 32] and a[3] != b[3]
    await trial(bus, 1, ((31, 31), (4, 1)))
    await trial(bus, 62, ((4, 3), (31, 3)))
    await trial(bus, 11, pair, audit=True)
    await trial(bus, 11, pair, audit=True, exception=7)
    for fault in ("mute", "third", "double", "flip"):
        await trial(bus, 11, pair, fault=fault)
    for timing in ((3, 3), (32, 2), (6, 32), pair[1]):
        await trial(bus, 11, (timing, pair[1]), fault="invalid")
    await bus.cmd(0x55)
    await bus.tick(6)
    assert int(d.uio_out.value) == 8
    d.ena.value = 0
    await bus.tick()
    assert int(d.uio_oe.value) == 0


@cocotb.test()
async def teach_peer(d):
    """B executes real instructions. Only two simulated jumpers connect the peers."""
    from pathlib import Path
    import sys
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tools"))
    from loom import assemble
    bus = Bus(d)
    await bus.reset()
    source = (root / "examples/teacher.loom").read_text()
    for cut in (11, 41):
        await bus.load(assemble(source.replace("limit_lo 11", f"limit_lo {cut}")), 1)
        await bus.cmd(18, 1)
        await bus.cmd(0x55)
        for t in range(1500):
            prev = int(d.uio_out.value)
            d.uio_in.value = ((prev & 8) << 2) | ((prev & 16) >> 4)
            await bus.tick()
            if int(d.uio_oe.value) == 28:
                break
            assert int(d.uio_oe.value) == 24
        else:
            raise AssertionError("B never taught A")
        d.uio_in.value = 0
        assert await bus.cmd(0) == 64 + cut
        # Fan out the same held-out request to the original and the clone.
        # B0 is sampled one clock after its output register changes.
        for n in (1, 10, 11, 12, 31, 41, 42, 63):
            count = 0
            for i in range(n+40):
                sample = (int(d.uio_out.value) >> 4) & 1
                d.uio_in.value = sample | (34 if i < n else 0)
                await bus.tick()
                assert int(d.uio_oe.value) == 28
                assert int(d.uio_out.value) & 4 == sample * 4, (cut, n, i)
                count += sample
            assert count == (7 if n <= cut else 4)
        await bus.cmd(0x7a)
        await bus.cmd(19, 1)
