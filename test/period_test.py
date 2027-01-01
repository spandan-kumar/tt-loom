# SPDX-License-Identifier: MIT
"""A free-running eleven-clock device and a replay-count impostor."""
import cocotb
from bus import Bus

WORD = [1, 1, 63, 7, 7, 11]


async def exercise(d, wall):
    bus = Bus(d)
    await bus.reset()
    for cmd in (0x7b, 16, 0x55):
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
            delay = 8 if high <= 11 else 18
            skip = False
            if widths == WORD:
                calls.append(t)
                k = len(calls)-1
                skip = (t-calls[0]) % 11 == 0 if wall else k % 11 == 0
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
    d._log.info("Faults at word indices %s over %d trials", misses, len(calls)-1)
    a = misses[1]
    assert 1 <= a <= 11 and misses == [0, a, a+11, a+(33 if wall else 22)]
    assert len(calls)-1 == misses[-1]
    for i in range(2, len(calls)):
        # The predicted third hit gets one extra clock. Restore phase
        # with ten more on the following interval.
        extra = {a+22: 1, a+23: 10}.get(i, 0)
        assert calls[i]-calls[i-1] == 659+extra
    assert await bus.cmd(3) == 12
    assert await bus.cmd(5) == (11 if wall else 0)
    for _ in range(220):
        await bus.tick()
        assert int(d.uio_oe.value) == 0


@cocotb.test()
async def clock_period(d):
    await exercise(d, True)


@cocotb.test()
async def word_counter(d):
    await exercise(d, False)
