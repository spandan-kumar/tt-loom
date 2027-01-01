# SPDX-License-Identifier: MIT
"""A synchronous teacher, entirely on the far side of the pads."""
import cocotb
from bus import Bus


class Teacher:
    def __init__(self, d, period=0):
        self.d = d
        self.period = period
        self.cut = 11
        self.bus = Bus(d)
        self.t = self.high = self.n = 0
        self.last = -300
        self.words = []
        self.replies = set()

    async def tick(self, client=0):
        t = self.t
        if int(self.d.uio_out.value) & int(self.d.uio_oe.value) & 8:
            if not self.high:
                if t-self.last >= 128:
                    self.n = 0
                    self.words.append([])
                else:
                    assert t-self.last == 74, (t, self.last)
            self.high += 1
        elif self.high:
            self.words[-1].append(self.high)
            self.n += 1
            delay = 8 if self.high <= self.cut else 12
            slip = int(bool(self.period and self.n % self.period == 0))
            self.replies.update(range(t+delay+slip, t+delay+5))
            self.last, self.high = t, 0
        self.d.uio_in.value = int(t in self.replies) | (client << 1)
        await self.bus.tick()
        self.t += 1
        oe = int(self.d.uio_oe.value)
        assert oe in (0, 8, 12)
        if oe != 12:
            assert not int(self.d.uio_out.value) & 4
        return oe

    async def learn(self):
        await self.bus.reset()
        for cmd in (0x7b, 1, 0x55):
            await self.bus.cmd(cmd)
        for _ in range(65000):
            oe = await self.tick()
            if oe == 12:
                assert await self.bus.cmd(0) == 75
                return
            assert oe == 8
        raise AssertionError("no first lock")

    async def request(self, width, fault=False):
        delay = 8 if width <= self.cut else 12
        for i in range(width+74):
            oe = await self.tick(int(i < width))
            if fault and i == width+8+4:
                assert oe == 0, (width, i, oe)
                return
            assert oe == 12, (width, i, oe)
            if not fault:
                assert bool(int(self.d.uio_out.value) & 4) == (width+delay <= i < width+delay+5)
        assert not fault

    async def trial(self, word, restore):
        first = len(self.words)
        for i in range(196):
            assert await self.tick() == 0
        for _ in range(100000):
            oe = await self.tick()
            if oe != 8:
                assert oe == (12 if restore else 0)
                break
        else:
            raise AssertionError("unbounded retry")
        assert self.words[-1] == word, self.words[-1]
        # The replacement must have scanned all 63 isolated widths, and
        # performed the adaptive holdouts before the private replay.
        retrain = self.words[first:-1]
        assert [w[0] for w in retrain if len(w) == 1][-63:] == list(range(1, 64))
        assert len([w for w in retrain if len(w) >= 14]) == 16
        if restore:
            assert self.t - self.last >= 196
        assert await self.bus.cmd(3) == (1 if restore else 12)

    async def terminal(self, code):
        for i in range(520):
            assert await self.tick(int(230 <= i < 251)) == 0
        assert await self.bus.cmd(0) == code
        assert await self.bus.cmd(3) == code
        await self.bus.cmd(0x7a)


@cocotb.test()
async def changed_cut(d):
    t = Teacher(d)
    await t.learn()
    word = [1, 1, 63, 7, 7, 12]
    for width in word[:-1]:
        await t.request(width)
    t.cut = 23
    await t.request(12, fault=True)
    await t.trial(word, True)
    assert await t.bus.cmd(0) == 87
    for width in (12, 23, 24, 1):
        await t.request(width)
    # A second change may not open a retry loop.
    t.cut = 11
    await t.request(12, fault=True)
    await t.terminal(14)


@cocotb.test()
async def repeat_39(d):
    t = Teacher(d, 39)
    await t.learn()
    for _ in range(38):
        await t.request(1)
    await t.request(1, fault=True)
    await t.trial([1]*39, False)
    await t.terminal(12)
