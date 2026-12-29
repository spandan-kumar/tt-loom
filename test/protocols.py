# SPDX-License-Identifier: MIT
"""Protocol peers see only external pins. Shared by RTL and gate simulation."""
from pathlib import Path
import json
import random
import sys
import zlib

import cocotb
from bus import Bus

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from loom import assemble


def capture(name, levels, packet):
    folder = Path("output")
    folder.mkdir(exist_ok=True)
    (folder / (name + ".json")).write_text(json.dumps({
        "pins": "".join(str(v) for v in levels), "bytes": packet.hex(" ")
    }))


def program(name):
    return assemble((ROOT / "examples" / (name + ".loom")).read_text())


async def setup(d, a, b=None):
    bus = Bus(d)
    await bus.reset()
    await bus.load(program(a))
    if b:
        await bus.load(program(b), 1)
    return bus


def outputs(d):
    return int(d.uio_out.value), int(d.uio_oe.value)


def bits(byte):
    return [(byte >> i) & 1 for i in range(8)]


@cocotb.test()
async def ethernet(d):
    """Decode all 2304 clocks, without assuming where the first bit starts."""
    bus = await setup(d, "manchester_a", "arp_b")
    await bus.cmd(20)
    for _ in range(20):
        await bus.tick()
        if outputs(d)[1]:
            break
    levels = []
    frame = bytearray()
    for i in range(72):
        byte = 0
        for j in range(8):
            symbol = []
            for _ in range(4):
                out, oe = outputs(d)
                assert oe == 3
                levels.append(out)
                symbol.append(out)
                await bus.tick()
            assert symbol in ([1, 1, 2, 2], [2, 2, 1, 1]), (i, j, symbol)
            byte |= (symbol[0] == 2) << j
        frame.append(byte)
    assert outputs(d) == (0, 3)
    assert frame[:8] == b"\x55" * 7 + b"\xd5"
    body = bytes.fromhex("ffffffffffff 020000000001 0806 0001 0800 0604 0001 "
                         "020000000001 c0000201 000000000000 c0000202")
    assert frame[8:-4] == body.ljust(60, b"\0")
    assert frame[-4:] == zlib.crc32(frame[8:-4]).to_bytes(4, "little")
    await bus.tick(42)
    assert outputs(d)[1] == 0
    assert await bus.cmd(48) == await bus.cmd(48, 1) == 0
    capture("ethernet", levels, frame)
    d._log.info("Wire capture %s", frame.hex(" "))


@cocotb.test()
async def uart_send(d):
    bus = await setup(d, "uart_tx")
    await bus.write(0x96)
    await bus.cmd(18)
    await bus.tick(4)
    for bit in [0] + bits(0x96) + [1]:
        for _ in range(347):
            assert outputs(d) == (bit, 1)
            await bus.tick()
    assert await bus.cmd(48) == 9  # idle and waiting for more


async def uart_input(bus, byte, period, good=True, extra=0):
    for level in [0] + bits(byte) + [int(good)]:
        bus.d.uio_in.value = extra | level
        await bus.tick(period)
    bus.d.uio_in.value = extra | 1


@cocotb.test()
async def uart_receive(d):
    bus = await setup(d, "uart_rx")
    d.uio_in.value = 1
    await bus.cmd(18)
    await bus.tick(12)
    # False start and invalid stop, followed by back-to-back frames.
    d.uio_in.value = 0
    await bus.tick(40)
    d.uio_in.value = 1
    await bus.tick(540)
    await uart_input(bus, 0x78, 347, False)
    await bus.tick(360)
    for i, period in enumerate([341, 347, 353]):
        await uart_input(bus, 0xa4 + i, period)
    for i in range(3):
        assert await bus.read() == 0xa4 + i
    assert await bus.cmd(48) == 9


async def spi_peer(bus, mode, byte, shift=0):
    d = bus.d
    idle = mode >> 1
    cs = 4 << shift
    for _ in range(50):
        await bus.tick()
        out, oe = outputs(d)
        if oe & cs and not out & cs:
            break
    else:
        raise AssertionError("CS never fell")
    assert (out >> (shift+1)) & 1 == idle
    received = 0
    previous = idle
    edges = []
    for t in range(200):
        out, oe = outputs(d)
        assert oe == 7 << shift
        if out & cs:
            break
        clk = out >> (shift+1) & 1
        if clk != previous:
            edges.append(t)
            previous = clk
            if (clk != idle) ^ bool(mode & 1):
                received = received * 2 + (out >> shift & 1)
        index = (t-10)//20
        if 0 <= index <= 7:
            d.uio_in.value = ((byte >> (7-index) & 1) << (shift+3)) | bool(shift)
        await bus.tick()
    assert edges == list(range(10 if mode & 1 else 20, 170 if mode & 1 else 180, 10))
    assert t == 180
    return received


@cocotb.test()
async def spi_modes(d):
    bus = Bus(d)
    await bus.reset()
    rng = random.Random(9001)
    for mode in range(4):
        await bus.load(program(f"spi{mode}"))
        await bus.cmd(18)
        for _ in range(4):
            send, reply = rng.randrange(256), rng.randrange(256)
            await bus.write(send)
            assert await spi_peer(bus, mode, reply) == send
            await bus.tick(15)
            assert await bus.read() == reply


@cocotb.test()
async def bridge(d):
    bus = await setup(d, "bridge_a", "bridge_b")
    d.uio_in.value = 1
    await bus.cmd(20)
    await bus.tick(12)
    # B asserts CS half a bit before the stop bit finishes.
    for level in [0] + bits(0x65):
        d.uio_in.value = level
        await bus.tick(347)
    d.uio_in.value = 1
    await bus.tick(155)
    assert await spi_peer(bus, 0, 0xab, 4) == 0x65
    await bus.tick(20)
    assert await bus.read(1) == 0xab
    assert await bus.cmd(48) == 9


@cocotb.test()
async def i2c(d):
    bus = Bus(d)
    await bus.reset()
    for nack_at, stretch in [(None, 0), (None, 37), (8, 0), (17, 0)]:
        await bus.load(program("i2c"))
        for b in [0xa0, 0x5b]:
            await bus.write(b)
        d.uio_in.value = 3
        await bus.cmd(18)
        old, old_oe, remaining = 3, 0, 0
        ack, started = False, False
        data, edges = [], []
        for cycle in range(2400):
            await bus.tick()
            out, oe = outputs(d)
            assert out == 0 and oe <= 3, "never drive a high"
            if old_oe & 2 and not oe & 2 and len(data) == 3:
                remaining = stretch
            if oe & 2:
                ack = len(data) in (8, 17) and len(data) != nack_at
            level = 3 & ~(oe | int(ack) | (2 if remaining else 0))
            if remaining:
                remaining -= 1
            d.uio_in.value = level
            if old == 3 and level == 2:
                started = True
            if started and old == 2 and level == 3:
                break
            if started and level & 2 and not old & 2:
                data.append(level & 1)
                edges.append(cycle)
            old, old_oe = level, oe
        else:
            raise AssertionError("STOP missing")
        expected = bits(0xa0)[::-1] + [0] + bits(0x5b)[::-1] + [0]
        if nack_at:
            expected = expected[:nack_at] + [1]
        assert data == expected + [0]  # SCL rising during STOP
        assert [b-a for a, b in zip(edges, edges[1:8])] == [100,100,100+stretch,100,100,100,100]
        await bus.tick(70)
        assert await bus.read() == int(bool(nack_at))
        assert await bus.cmd(48) == 0
    await bus.load(program("i2c"))
    d.uio_in.value = 1  # SCL held low permanently
    await bus.cmd(18)
    await bus.tick(40100)
    assert await bus.read() == 2
    assert await bus.cmd(48) == 16 and outputs(d)[1] == 0


@cocotb.test()
async def ps2(d):
    bus = await setup(d, "ps2")
    d.uio_in.value = 3
    await bus.cmd(18)
    for b, bad, stop in [(33, 1, 1), (78, 0, 0), (0x1c, 0, 1), (0x7f, 0, 1)]:
        for v in [0] + bits(b) + [1 ^ (sum(bits(b)) & 1) ^ bad, stop]:
            d.uio_in.value = v | 2
            await bus.tick(12)
            d.uio_in.value = v
            await bus.tick(13)
    assert await bus.read() == 0x1c and await bus.read() == 0x7f
    assert await bus.cmd(48) == 9


@cocotb.test()
async def pulse(d):
    bus = await setup(d, "pulse")
    await bus.cmd(18)
    for n in [1, 2, 255, 256, 257, 1003]:
        d.uio_in.value = 1
        await bus.tick(n)
        d.uio_in.value = 0
        await bus.tick(8)
        assert (await bus.read()) + 256 * (await bus.read()) + 1 == n


def usb_crc(body):
    # Independent MSB-first polynomial division with reflected input/output.
    value = 0xffff
    for byte in body:
        for bit in bits(byte):
            top = (value >> 15) ^ bit
            value = (value << 1) & 0xffff
            if top:
                value ^= 0x8005
    return (int(f"{value:016b}"[::-1], 2) ^ 65535).to_bytes(2, "little")


@cocotb.test()
async def usb(d):
    bus = Bus(d)
    await bus.reset()
    assert usb_crc(b"123456789") == bytes.fromhex("c8b4")
    # Include a packet with a mandatory stuff bit immediately before EOP.
    tail_case = next(i.to_bytes(4, "little") for i in range(65536)
                     if usb_crc(i.to_bytes(4, "little"))[-1] & 254 == 252)
    for body in [bytes(4), bytes([255]*4), bytes.fromhex("7ef8ff0f"), tail_case]:
        await bus.load(program("usb_a"))
        await bus.load(program("usb_b"), 1)
        for byte in body:
            await bus.write(byte, 1)
        await bus.cmd(20)
        for _ in range(220):
            await bus.tick()
            out, oe = outputs(d)
            d.uio_in.value = out
            if out == 2:
                break
            assert oe == 3 and out == 1
        else:
            raise AssertionError("no USB SYNC")
        levels = []
        nrzi, prev, ones = [], 1, 0
        for _ in range(80):
            out, oe = outputs(d)
            if out == 0:
                break
            assert out in (1, 2)
            bit = int(out == prev)
            prev = out
            if ones == 6:
                assert bit == 0
                ones = 0
            else:
                nrzi.append(bit)
                ones = ones + 1 if bit else 0
            d.uio_in.value = out
            for _ in range(24):
                levels.append(outputs(d)[0])
                assert outputs(d) == (out, 3)
                await bus.tick()
        assert ones < 6
        expected = bytes([0x80, 0xc3]) + body + usb_crc(body)
        assert nrzi == [v for byte in expected for v in bits(byte)]
        for level in [0]*48 + [1]*24:
            levels.append(outputs(d)[0])
            assert outputs(d) == (level, 3)
            await bus.tick()
        assert outputs(d)[1] == 0
        if body == bytes([255]*4):
            capture("usb", levels, expected)
        assert await bus.cmd(48) == await bus.cmd(48, 1) == 0


@cocotb.test()
async def spi_target(d):
    bus = await setup(d, "spi_target")
    d.uio_in.value = 4
    await bus.write(0xd2)
    await bus.cmd(18)
    await bus.tick(10)
    assert outputs(d)[1] == 0
    response = 0
    for mosi in bits(0x57)[::-1]:
        d.uio_in.value = mosi
        await bus.tick(10)
        assert outputs(d)[1] == 8
        response = response * 2 + (outputs(d)[0] >> 3)
        d.uio_in.value = 2 | mosi
        await bus.tick(10)
    d.uio_in.value = 0
    await bus.tick(10)
    d.uio_in.value = 4
    await bus.tick(10)
    assert outputs(d)[1] == 0 and response == 0xd2
    assert await bus.read() == 0x57


@cocotb.test()
async def adversarial_loader(d):
    bus = Bus(d)
    await bus.reset()
    await bus.load(assemble("drive 15 15\n" + "nop\n"*63))
    await bus.cmd(17)  # word 65
    assert await bus.cmd(52) == 64 and await bus.cmd(48) == 64
    await bus.cmd(18)
    await bus.tick(66)
    assert await bus.cmd(48) == 72  # explicit wrap at 64
    assert outputs(d) == (15, 15)
    d.ena.value = 0
    await bus.tick(2)
    assert outputs(d)[1] == 0
    d.ui_in.value = 0
    bus.phase = 0
    d.ena.value = 1
    await bus.tick(6)
    assert await bus.cmd(52) == 0
    await bus.load(assemble("drive 1 1 @32"))
    await bus.cmd(18)
    await bus.cmd(17)  # write during execution
    assert await bus.cmd(52) == 1 and outputs(d) == (1, 1)
    await bus.tick(32)
    assert outputs(d)[1] == 0 and await bus.cmd(48) == 96
    await bus.cmd(16)
    await bus.cmd(51)  # empty dequeue
    assert await bus.cmd(48) == 64


@cocotb.test()
async def backpressure(d):
    """Fill every stage of a two-engine pipeline, then drain in order."""
    bus = Bus(d)
    await bus.reset()
    await bus.load(assemble("s: get host\nalu xor 0x53\nput link tx\nbr always s"))
    await bus.load(assemble("s: get link\nalu add 6\nput host tx\nbr always s"), 1)
    await bus.cmd(20)
    rng = random.Random(0xf1f0)
    values = [rng.randrange(256) for _ in range(80)]
    sent = received = 0
    for _ in range(500):
        full = (await bus.cmd(48)) & 4
        if sent < len(values) and not full and (received == 0 or rng.random() < 0.66):
            await bus.write(values[sent])
            sent += 1
        elif (await bus.cmd(48, 1)) & 2:
            if received == 0:
                # Two bytes reside in stalled TX registers, plus 3 x 8 queued.
                assert sent == 26
                assert (await bus.cmd(55)) & 32
                assert (await bus.cmd(55, 1)) & 8
            assert await bus.read(1) == ((values[received] ^ 0x53) + 6) & 255
            received += 1
            if received == len(values):
                break
    assert received == len(values)
    assert await bus.cmd(48) == await bus.cmd(48, 1) == 9


@cocotb.test()
async def random_waveforms(d):
    """Generate assembly and expected drive levels independently of encoding."""
    rng = random.Random(0x40_24)
    bus = Bus(d)
    await bus.reset()
    for _ in range(8):
        od = rng.randrange(16)
        code, expected = [f"cfg od {od}"], [(0, 0)]
        for _ in range(10):
            tx = rng.randrange(256)
            code.append(f"alu load {tx}")
            expected.append(expected[-1])
            for _ in range(5):
                op = rng.choice(["drive", "lsb", "msb"])
                ticks = rng.randrange(1, 7)
                oe, base, mask = [rng.randrange(16) for _ in range(3)]
                code.append(f"{op} {oe} {base} {mask} @{ticks}")
                v = base ^ (mask if tx & (128 if op == "msb" else 1) else 0)
                expected.extend([(v & ~od, oe & ~(od & v))]*ticks)
                if op == "msb":
                    tx = (tx << 1) & 255
                elif op == "lsb":
                    tx >>= 1
        await bus.load(assemble("\n".join(code + ["halt"])))
        await bus.cmd(18)
        for value in expected:
            await bus.tick()
            assert outputs(d) == value
        await bus.tick()
        assert outputs(d)[1] == 0


@cocotb.test()
async def i2c_read(d):
    bus = await setup(d, "i2c_read")
    await bus.write(0xa1)
    d.uio_in.value = 3
    await bus.cmd(18)
    data, edges = [], []
    old, pull = 3, False
    # Target drives address ACK, releases for the controller's ACK and NACK.
    target = [1]*8 + [0] + bits(0x83)[::-1] + [1] + bits(0x4c)[::-1] + [1, 1]
    for cycle in range(12500):
        await bus.tick()
        out, oe = outputs(d)
        assert out == 0 and oe <= 3
        if oe & 2:
            pull = not target[len(data)]
        level = 3 & ~(oe | int(pull))
        d.uio_in.value = level
        if old == 2 and level == 3:
            break
        if level & 2 and not old & 2:
            data.append(level & 1)
            edges.append(cycle)
        old = level
    else:
        raise AssertionError("missing STOP")
    assert data == bits(0xa1)[::-1] + [0] + bits(0x83)[::-1] + [0] + bits(0x4c)[::-1] + [1, 0]
    for offset in (0, 9, 18):
        assert [n-edges[offset] for n in edges[offset:offset+8]] == list(range(0,3200,400))
    await bus.tick(210)
    assert [await bus.read() for _ in range(3)] == [0x83, 0x4c, 0]


@cocotb.test()
async def rails(d):
    """Two firmware peers complete a four-phase handshake at different delays."""
    bus = Bus(d)
    await bus.reset()
    source = (ROOT / "examples/rails_b.loom").read_text()
    for delay in (1, 4, 8, 31):
        await bus.load(program("rails_a"))
        await bus.load(assemble(source.replace("nop @4", f"nop @{delay}")), 1)
        data = [0x96, 0, 255, 0x35]
        for byte in data:
            await bus.write(byte)
        await bus.cmd(20)
        # The only legal changes are idle -> one rail -> add ACK ->
        # ACK alone -> idle. No timeout is built into these programs.
        events = []
        last = 0
        for _ in range(32*(delay+24)):
            pins, enables = outputs(d)
            d.uio_in.value = pins & enables
            await bus.tick()
            pins, enables = outputs(d)
            assert enables == 0x13 and not pins & ~0x13
            if pins != last:
                events.append(pins)
                last = pins
        expected = [v for x in data for bit in bits(x)
                    for v in [1 << bit, 16 | (1 << bit), 16, 0]]
        assert events == expected
        for byte in data:
            assert await bus.read(1) == byte
            assert await bus.read(0) == (byte ^ 0xa5)
        assert not (await bus.cmd(48)) & 0x62
        assert not (await bus.cmd(48, 1)) & 0x62
        await bus.cmd(19)
        await bus.cmd(19, 1)


@cocotb.test()
async def spi_pair(d):
    """A samples B3, B samples A0. No external SPI model supplies the reply."""
    bus = await setup(d, "spi_pair", "spi_target")
    values = [(0xd2, 0x69), (0x35, 0xfe), (0, 255), (255, 0)]
    for a, b in values:
        await bus.write(a)
        await bus.write(b, 1)
    await bus.cmd(20)
    samples = []
    for _ in range(len(values)*210):
        prev, enable = outputs(d)
        d.uio_in.value = prev & enable
        await bus.tick()
        pins, enable = outputs(d)
        assert enable in (7, 0x87)
        if pins & 2 and not prev & 2:
            assert enable == 0x87 and not pins & 4
            samples.append((pins & 1, pins >> 7))
    assert samples == [(a >> i & 1, b >> i & 1)
                       for a, b in values for i in reversed(range(8))]
    for a, b in values:
        assert await bus.read(0) == b
        assert await bus.read(1) == a
