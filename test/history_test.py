# SPDX-License-Identifier: MIT
"""No private chip signals. Engine B and a separate reactive peripheral."""
from pathlib import Path
import sys
import cocotb
from bus import Bus

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from loom import assemble


async def arm(bus, audit=False):
    bus.d.uio_in.value = 2 if audit else 0
    await bus.cmd(0x78)
    await bus.cmd(0x55)
    bus.d.uio_in.value = 0


@cocotb.test()
async def hidden_banks(d):
    bus = Bus(d)
    await bus.reset()
    await bus.load(assemble((ROOT/'examples/banks.loom').read_text()), 1)
    await bus.cmd(18, 1)
    await arm(bus)
    for _ in range(28000):
        prev = int(d.uio_out.value)
        d.uio_in.value = ((prev & 8) << 2) | ((prev & 16) >> 4)
        await bus.tick()
        if int(d.uio_oe.value) == 28:
            break
        assert int(d.uio_oe.value) == 24 and not int(d.uio_out.value) & 4
    else:
        raise AssertionError("B never taught A")
    d.uio_in.value = 0
    await bus.tick(180)
    assert await bus.cmd(1) == 2
    assert await bus.cmd(0) == 75
    state = 0
    for width in (7, 11, 12, 7, 17, 18, 7, 63, 1, 1, 32):
        delay, duration = ((14, 6) if width <= 17 else (5, 8)) if state else (8, 3)
        for i in range(width+42):
            sample = (int(d.uio_out.value) >> 4) & 1
            d.uio_in.value = sample | (34 if i < width else 0)
            await bus.tick()
            want = int(width+delay <= i < width+delay+duration)
            assert int(d.uio_oe.value) == 28
            assert sample == want and int(d.uio_out.value) & 4 == want*4, (state,width,i)
        state ^= width > (17 if state else 11)
        assert await bus.cmd(1) == 2+state
        assert await bus.cmd(0) == 64+(17 if state else 11)
    await bus.cmd(0x7a)
    await bus.cmd(19, 1)


@cocotb.test()
async def active_history(d):
    bus = Bus(d)
    await bus.reset()
    # Independent of B. Both classes in state one have identical behavior.
    # A short request is the access word and a long distinguishes the states.
    for case in ("clean", "near", "missing", "audit"):
        await arm(bus, case == "audit")
        state = high = 0
        last = -300
        replies = set()
        probes = 0
        for t in range(90000):
            d.uio_in.value = int(t in replies)
            await bus.tick()
            oe = int(d.uio_oe.value)
            assert oe in (0, 8, 12)
            if oe != 8:
                break
            if int(d.uio_out.value) == 8:
                if not high and t-last >= 128:
                    state = 0
                high += 1
            elif high:
                last = t
                probes += 1
                faulty = case == "audit" and state == 1 and high == 29
                alt = (not state and high > 23) or faulty
                if case == "near":
                    alt = high > (17 if state else 11)
                    state = int(not state and high > 11)
                else:
                    state = int(not state and high <= 23)
                delay, duration = (4, 1) if alt else (31, 31)
                if case != "missing" or probes != 4:
                    replies.update(range(t+1+delay, t+1+delay+duration))
                high = 0
        else:
            raise AssertionError("unbounded training")
        status = await bus.cmd(0)
        if case == "near":
            # Both endpoints match across states. Only interior widths expose memory.
            assert oe == 12 and status == 75
            assert await bus.cmd(1) == 2
            for delay, duration in ((4, 1), (31, 31), (4, 1)):
                for i in range(12 + 70):
                    d.uio_in.value = 2 if i < 12 else 0
                    await bus.tick()
                    want = 12 + delay <= i < 12 + delay + duration
                    assert int(d.uio_out.value) == 4 * want, i
        elif case == "clean":
            assert oe == 12 and status == 87, (oe, status, probes)
            assert await bus.cmd(1) == 2
            # Even overlapping requests advance the state in arrival order.
            wave, wanted, state = [], set(), 0
            for n in (23, 24, 24, 23, 1, 2, 4, 1, 23, 24, 1):
                wave.extend([2]*n)
                delay, length = (4, 1) if not state and n > 23 else (31, 31)
                state = int(not state and n <= 23)
                wanted.update(range(len(wave)+delay, len(wave)+delay+length))
                wave.extend([0]*2)
            for i, x in enumerate(wave+[0]*70):
                d.uio_in.value = x
                await bus.tick()
                assert int(d.uio_out.value) == 4*(i in wanted), i
            assert state and await bus.cmd(1) == 3
            await bus.tick(130)
            assert await bus.cmd(1) == 2
        else:
            assert oe == 0 and status == 2 + int(case == "audit"), (case, probes, status)
            if case == "audit":
                assert probes > 200
        await bus.cmd(0x7a)
