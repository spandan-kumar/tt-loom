# SPDX-License-Identifier: MIT
import cocotb
from bus import Bus


@cocotb.test()
async def boot(dut):
    """Literal opcodes exercise the loader independently of the assembler."""
    bus = Bus(dut)
    await bus.reset()
    await bus.load([0x800000, 0x900100, 0x00fff0, 0xd00000])
    await bus.write(0xb6)
    await bus.cmd(0x12)
    await bus.tick(3)
    assert dut.uio_out.value == 15 and dut.uio_oe.value == 15
    assert await bus.read() == 0xb6
    await bus.tick(8)
    assert dut.uio_oe.value == 0 and await bus.cmd(48) == 0
    await bus.cmd(0x10)
    await bus.cmd(0x12)
    assert await bus.cmd(48) == 32
