# SPDX-License-Identifier: MIT
"""The same challenge for an eleven-clock fault and a prerecorded script."""
import cocotb
from bus import Bus

WORD = [1, 1, 63, 7, 7, 11]


async def exercise(d, wall):
    bus = Bus(d)
    await bus.reset()
    seed = 0xa25
    for cmd in (0x7b, 0x20, seed >> 6, seed & 63, 0x55):
        await bus.cmd(cmd)
    calls, misses, replies = [], [], set()
    high, last = 0, -300
    first = stop = retry = None
    levels = [v for n in WORD for v in [2]*n + [0]*74]
    for t in range(170000):
        if int(d.uio_out.value) & int(d.uio_oe.value) & 8:
            if not high:
                if t-last >= 196:
                    widths = []
                else:
                    assert t-last == 74
            high += 1
        elif high:
            widths.append(high)
            delay = 10 if high <= 11 else 18
            skip = False
            if widths == WORD:
                calls.append(t)
                k = len(calls)-1
                # The recorded response pattern comes from a different
                # arming value. The device only counts matching words.
                script = k in (0, 11, 22) or (k > 22 and (0xca35 >> (k-23)) & 1)
                skip = (t-calls[0]) % 11 == 0 if wall else bool(script)
                if skip:
                    misses.append(k)
            replies.update(range(t+delay+int(skip), t+delay+5))
            last, high = t, 0
        client = levels[t-first] if first is not None and t-first < len(levels) else 0
        d.uio_in.value = client | int(t in replies)
        await bus.tick()
        oe = int(d.uio_oe.value)
        if first is None:
            assert oe in (8, 12)
            if oe == 12:
                first = t+1
        elif stop is None:
            assert oe in (0, 12)
            if oe == 0:
                assert misses == [0]
                stop = t
        else:
            assert oe in (0, 8)
            assert not int(d.uio_out.value) & 4
            if oe == 8:
                retry = True
            elif retry:
                break
    else:
        raise AssertionError("no terminal verdict")
    d._log.info("Observed omissions %s over %d trials", misses, len(calls)-1)
    assert misses[:3] == [0, 11, 22]
    assert len(calls)-1 == (38 if wall else 27)
    assert all(calls[i]-calls[i-1] == 659 for i in range(2,23))
    for i in range(23,len(calls)):
        # Earliest legal placement, relative to the second private fault.
        fault = (0xca25 >> (i-23)) & 1
        t0 = calls[i-1] + 460 + 196
        phase = 0 if fault else 1 + (i-23)%2
        assert calls[i] == t0 + (calls[22] + phase - t0) % 11
        assert (i in misses) == (bool(fault) if wall or i != 27 else True)
    assert await bus.cmd(3) == 12
    assert await bus.cmd(5) == (11 if wall else 0)
    for _ in range(220):
        await bus.tick()
        assert int(d.uio_oe.value) == 0


@cocotb.test()
async def seeded_clock(d):
    await exercise(d, True)


@cocotb.test()
async def wrong_script(d):
    await exercise(d, False)
