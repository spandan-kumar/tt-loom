# SPDX-License-Identifier: MIT
"""Closed-loop checks using only the host and Tiny Tapeout pads."""
from pathlib import Path
import sys

import cocotb
from bus import Bus

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from loom import assemble


async def arm(bus):
    bus.d.uio_in.value = 0
    await bus.cmd(0x7b)
    await bus.cmd(0x55)


async def stopped(bus, cause, count):
    d = bus.d
    assert int(d.uio_oe.value) & 15 == 0
    d.uio_in.value = 0
    await bus.tick(220)
    for i in range(48):
        d.uio_in.value = (i >> 1) & 3
        await bus.tick()
        assert int(d.uio_oe.value) & 15 == 0
    d.uio_in.value = 0
    assert await bus.cmd(0) == cause
    assert await bus.cmd(1) == cause
    assert await bus.cmd(2) == count
    await bus.cmd(0x7a)


@cocotb.test()
async def silent_switch(d):
    # The real B program changes state on 7 without changing that answer.
    # A3 stays wired to B1 through both learning and service.
    bus = Bus(d)
    await bus.reset()
    await bus.load(assemble((ROOT / 'examples/banks_exception.loom').read_text()), 1)
    await bus.cmd(18, 1)
    await arm(bus)

    async def tick(client=0):
        prev = int(d.uio_out.value)
        sample = (prev >> 4) & 1
        d.uio_in.value = (client << 1) | ((prev & 8) << 2) | sample
        await bus.tick()
        return sample, int(d.uio_out.value), int(d.uio_oe.value)

    for t in range(95000):
        _, out, oe = await tick()
        if oe == 28:
            break
        assert oe == 24 and not out & 4
    else:
        raise AssertionError("no lock")
    assert await bus.cmd(0) == 75
    for k, n in enumerate((7, 12, 7, 7)):
        for i in range(n + 74):
            sample, out, oe = await tick(int(i < n))
            # On request four B replies at 8, while A expects 14.
            b_delay, b_len = (14, 6) if k == 2 else (8, 3)
            assert sample == int(n+b_delay+2 <= i < n+b_delay+2+b_len)
            if k == 3 and i == n + 12:
                assert oe == 16
                break
            assert oe == 28, (k, i, oe)
            assert bool(out & 8) == (1 <= i <= n)
            assert bool(out & 4) == (n+b_delay <= i < n+b_delay+b_len and k != 3)
    await stopped(bus, 5, 4)


@cocotb.test()
async def delayed_counter(d):
    bus = Bus(d)
    await bus.reset()
    # A synchronous peripheral drops exactly the first high sample of
    # every Nth reply. A long idle is the only way to reset its counter.
    for period in (5, 39):
        await arm(bus)
        high = ordinal = longest = 0
        last = -200
        replies = set()
        deployed = None
        for t in range(60000):
            wire = int(d.uio_out.value) & 8
            if wire:
                if not high and t - last >= 128:
                    ordinal = 0
                high += 1
            elif high:
                last = t
                ordinal += 1
                replies.update(range(t+8+int(ordinal % period == 0), t+13))
                high = 0
            client = deployed is not None and (t-deployed) % 75 == 0
            d.uio_in.value = int(t in replies) | (int(client) << 1)
            await bus.tick()
            oe = int(d.uio_oe.value)
            if deployed is None:
                longest = max(longest, ordinal)
                if not oe:
                    assert period == 5 and longest == 5
                    await stopped(bus, 2, 0)
                    break
                if oe == 12:
                    assert period == 39 and longest == 38
                    deployed = t+1
                    continue
                assert oe == 8
            else:
                i = t-deployed
                # The first four high clocks of the bad pulse are visible.
                if i == 38*75 + 1 + 8 + 4:
                    assert ordinal == 39 and oe == 0
                    await stopped(bus, 4, 39)
                    break
                assert oe == 12, (i, ordinal, oe)
                assert bool(int(d.uio_out.value) & 4) == (9 <= i % 75 < 14)
        else:
            raise AssertionError("no decision")
