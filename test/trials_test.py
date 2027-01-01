# SPDX-License-Identifier: MIT
"""Only observe the pads. The periodic device counts its own clocks."""
from bus import Bus
import cocotb

# A replay and 196 low clocks last 656 clocks, a multiple of eight.
WORD = [1, 1, 63, 7, 7, 11]


async def exercise(d, periodic):
    bus = Bus(d)
    await bus.reset()
    for cmd in (0x7b, 8, 0x55):
        await bus.cmd(cmd)
    words, starts, replies = [], [], set()
    high = 0
    last = -300
    delta = 0
    first = restore = failure = None
    fault_phase = None
    client = []
    for width in WORD:
        client.extend([2]*width + [0]*74)
    for t in range(170000):
        if int(d.uio_out.value) & int(d.uio_oe.value) & 8:
            if not high:
                if t-last >= 196:
                    words.append([])
                    starts.append(t)
                else:
                    assert t-last == 74
            high += 1
        elif high:
            words[-1].append(high)
            delay = 11 if high <= 11 else 12
            if words[-1] == WORD:
                if fault_phase is None:
                    fault_phase = t % 8
                if not periodic:
                    delta = 2
            skip = int(periodic and words[-1] == WORD and t % 8 == fault_phase)
            replies.update(range(t+delay+delta+skip, t+delay+delta+5))
            last, high = t, 0
        value = 0
        if first is not None and t-first < len(client):
            value = client[t-first]
        if restore is not None and t-restore < 11:
            value = 2
        d.uio_in.value = value | int(t in replies)
        await bus.tick()
        oe = int(d.uio_oe.value)
        assert oe in (0, 8, 12)
        if oe != 12:
            assert not int(d.uio_out.value) & 4
        if first is None:
            if oe == 12:
                first = t+1
            else:
                assert oe == 8
        elif failure is None:
            if oe == 0:
                failure = t
                assert words[-1] == WORD
                assert t == first + len(client)-74 + 15
            else:
                assert oe == 12
        elif restore is not None:
            assert oe == 12
            assert bool(int(d.uio_out.value) & 4) == (24 <= t-restore < 29)
            if t-restore == 85:
                break
        elif t-failure <= 196:
            assert oe == 0
        elif oe == 12:
            # A3 is sampled from the previous edge. Count both endpoints.
            assert not periodic and t-last+1 >= 196
            restore = t+1
        elif oe == 0:
            assert periodic
            for _ in range(260):
                await bus.tick()
                assert int(d.uio_oe.value) == 0
            break
    else:
        raise AssertionError("no verdict")
    # Exclude the original live word and the post-restore short request.
    trials = [s for s,w in zip(starts,words) if s > failure and w == WORD]
    phases = [s % 8 for s in trials]
    d._log.info("Observed private start phases %s", phases)
    assert all(b-a == 659 for a,b in zip(trials,trials[1:]))
    for period in range(2, 9):
        assert len({s % period for s in trials}) == period
    assert await bus.cmd(3) == (12 if periodic else 1)
    if periodic:
        assert len(trials) == 8
        assert (trials[-1] + 460) % 8 == fault_phase
        assert await bus.cmd(4) == len(trials)-1
    else:
        assert len(trials) == 8
        assert await bus.cmd(4) == 8
        assert await bus.cmd(0) == 75


@cocotb.test()
async def phase_trap(d):
    await exercise(d, True)


@cocotb.test()
async def shifted_teacher(d):
    await exercise(d, False)
