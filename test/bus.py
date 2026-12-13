# SPDX-License-Identifier: MIT
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, Timer


class Bus:
    def __init__(self, dut):
        self.d = dut
        self.phase = 0

    async def reset(self):
        d = self.d
        d.ui_in.value = d.uio_in.value = d.rst_n.value = 0
        d.ena.value = 1
        self.clock = Clock(d.clk, 25, unit="ns")
        self.clock.start()
        await ClockCycles(d.clk, 6)
        await Timer(1, unit="ns")
        assert d.uio_oe.value == 0 and d.uo_out.value == 0
        d.rst_n.value = 1

    async def tick(self, n=1):
        await ClockCycles(self.d.clk, n)
        await Timer(1, unit="ns")

    async def cmd(self, code, lane=0):
        self.phase ^= 128
        self.d.ui_in.value = self.phase | (lane << 6) | code
        for _ in range(8):
            await self.tick()
            reply = int(self.d.uo_out.value)
            if reply & 128 == self.phase:
                return reply & 127
        raise AssertionError("No host acknowledgment")

    async def load(self, words, lane=0):
        await self.cmd(0x10, lane)
        for word in words:
            for i in reversed(range(6)):
                await self.cmd((word >> (4*i)) & 15, lane)
            await self.cmd(0x11, lane)
        assert await self.cmd(0x34, lane) == len(words)

    async def write(self, byte, lane=0):
        await self.cmd(byte >> 4, lane)
        assert not (await self.cmd(32 | (byte & 15), lane)) & 4

    async def read(self, lane=0):
        assert await self.cmd(48, lane) & 2, "empty output"
        hi = await self.cmd(50, lane)
        return hi * 16 + await self.cmd(51, lane)
