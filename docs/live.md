# Program both sides of a wire

[Open the workbench](https://spandan-kumar.github.io/tt-loom/demo/live.html) or save [the single HTML file](../demo/live.html) and open it locally. Assembly, simulation and downloads work offline. Only the documentation links need a network connection.

## Challenge a recorded script

Choose [Echo · catch a recorded script](shuffle.md). Compare the A25 challenge with **Replay A35**, then choose **11-clock fault** and click **Shuffle**. The phase follower shows how a device can match a finite test and change later.

## Separate clock faults from counters

Select [Echo · clock or counter?](period.md) and switch between the two fault sources. Trial 33 is the first difference. Check trial 44 for the return predicted by the chip.

## Catch an intermittent fault

Select [Echo · catch an intermittent fault](trials.md). Compare the single replay with eight timed trials. Select 7 and 8 to see the missing sample. Switch to the stable change to watch a successful recovery.

## Replay a failure before reconnecting

Select [Echo · relearn after a fault](recall.md). The external teacher can change its boundary or skip one sample on every 39th reply. Compare the private replay and the output enable in the two cases. The browser supplies the external teacher and client pulses.

## Keep checking the replica

Choose [Echo · verify live replies](vigil.md). Compare the silent switch with the next reply. OE shows the replica output enable. Click After stop to see the client continue after both outputs are released. Switch to Two banks for a clean control.

## Let the engines teach each other

Choose [Echo · discover hidden state](history.md) to see identical requests get different replies before and after a bank switch. The faulty teacher hides an incorrect transition at width 7. The full scan catches it one question later.

Select [Echo · teach one engine with the other](query.md). Search shows the widths that A chose. Compare shows the sampled teacher response beside the replica. The full scan catches the exception at width 7.

## See what the receiver cannot know

Choose [Echo · when to stay silent](consensus.md). TX shows the intended levels before the fault. A0 is the sampled external input. Only A0 goes into the chip. Change the erased gap and compare modes 5C, 56 and 57.

## A new protocol in a few lines

Select **New program**. Enter this on A to generate a repeating signal.

```text
again: drive 1 1 @8
drive 1 0 @7
br always again
```

Enter this on B to count eight rising edges and report one byte.

```text
count x 7
edge: wait 0 1
sample 0 lsb
wait 0 0
loop x edge
put host rx
halt
```

Run for 160 clocks. B should report FF. The branch takes one clock, so A spends eight clocks in each state. The two programs communicate through pad readback. The chip has no special mode for this example.

## Stretch the receiver

In [the sender](../examples/rails_a.loom) an LSB launch chooses A0 or A1. The [receiver](../examples/rails_b.loom) samples A1 after it finds either rail high. A complete bit takes four transitions.

| Phase | A1 A0 | B0 | Who moves next |
|---|---|---|---|
| Request | 01 for zero, 10 for one | 0 | B samples, waits, acknowledges |
| Accepted | unchanged | 1 | A releases the request by driving both rails low |
| Return | 00 | 1 | B drops its acknowledgement |
| Idle | 00 | 0 | A can present another bit |

Each side waits for the other. Increasing the receiver delay stretches the request. There is no timeout. If you suppress the acknowledgement, the sender stalls. The [pin test](../test/protocols.py) checks the entire event order for four bytes at delays of 1, 4, 8 and 31 clocks. A separate SPI test checks both data bits on every rising edge and both result queues.

## Take the program to a host

**BIN** saves the 24-bit words in big-endian order. For the default handshake download both programs and use [tools/host.py](../tools/host.py) with board-specific callbacks after reset. Leave the bidirectional pins free and allow driven pads to read back.

```python
from host import Loom

chip = Loom(write_ui_byte, read_uo_byte)
for lane, name in enumerate(("loom-A.bin", "loom-B.bin")):
    with open(name, "rb") as f:
        chip.load(f.read(), lane)
assert chip.send(0x96)
chip.start()
for lane, expected in [(1, 0x96), (0, 0x33)]:
    for _ in range(1000):
        value = chip.recv(lane)
        if value is not None:
            assert value == expected
            break
    else:
        raise TimeoutError("missing handshake reply")
```

This is a board bring-up recipe. No physical board has been tested.

## What the scope measures

Each run resets the chip and loads programs and queues through its host pins. Clock zero is the first tick after start acknowledgement. CSV includes external levels, drive values, enables, resolved pins, Echo’s internal sample and damage flag, and the two issuing instruction addresses (−1 means idle). Outputs are sampled after each rising edge. An instruction belongs to the edge on which it issued. The host sends stop commands after the displayed window, then reads results. Those commands take additional clocks, so a result near the boundary can appear after the last displayed edge.

[The generator](../live/build.py) uses Yosys to flatten the Verilog, translates combinational cells to JavaScript, and commits state together on the clock edge. The model uses two logic levels, zero-initialized storage and ideal pad feedback. It does not model contention, unknowns, metastability, analog slew or post-route delays. The MHz labels just convert clock counts to time.

```sh
python3 live/check.py --quick  # published bundle, short set
python3 live/check.py          # all presets and extra cases
python3 live/check.py --fresh  # regenerate in memory with Yosys
python3 live/pack.py           # rebuild demo/live.html after editing
```

The full [check](../live/check.py) compares 25 example images with the Python assembler and 1,390,432 clocks with Icarus. It replays raw host and pad inputs and compares host replies, drive values, output enables and instruction issues. It includes reset, loading, altered payloads and pauses, Echo timing, recovery and synchronization cases, and queue reads. These are finite regression tests. The [cocotb tests](../test/protocols.py) independently check protocol behavior. See [verification](verification.md) for physical results and AI assistance.
