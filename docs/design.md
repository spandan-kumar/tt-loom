# Where does the next byte come from?

At 40 MHz an Ethernet bit lasts just four clocks. A Manchester transmitter needs two half-bit patterns. Draw one, draw its inverse, shift a register, branch, fetch the next byte, update a checksum. Even that short shopping list misses the deadline.

We split the problem in two places. First, combine work that must happen at the same instant. A launch instruction writes four output values and enables, can consume one data bit, and can fold that bit into a programmable polynomial register. A loop instruction can acquire the next byte on the edge that takes the branch. Second, give the producer its own clock-by-clock schedule. A slow consumer can fill a queue and stop the producer without borrowing any of its instruction slots.

```text
               nibble host bus with toggle acknowledgment
                     │                      │
             input / result FIFOs    input / result FIFOs
                     │                      │
              ┌──────┴──────┐   8 bytes   ┌─┴───────────┐
              │ A   64 × 24 ├────────────►│ B   64 × 24 │
              │ X Y TX RX   │◄────────────┤ X Y TX RX   │
              │ timer + CRC │   8 bytes   │ timer + CRC │
              └──────┬──────┘             └──────┬──────┘
                    A0–3                       B0–3
               both engines sample all eight pins
```

Each arrow is a separate queue. They are single-clock, single-reader and single-writer. The host cannot steal a byte from a link. Both engines see pin samples after two stages of synchronization. A dedicated 24-bit-wide instruction bank per engine avoids arbitration. The price is the flip-flop area and read multiplexers. Only the valid program length and FIFO pointers need resetting. Leaving 3,072 program bits out of the reset tree also makes reset independent of the host's loading speed.

## Four clocks per bit

In [manchester_a](../examples/manchester_a.loom), the first launch uses 01 XOR a mask of 11 when the bit is one. The second uses 10 with the same mask. They are always complementary. On the last bit of each byte the schedule changes.

| Clocks in byte | Work |
|---|---|
| 0–27 | Seven repetitions of a two-clock DRIVE and a two-clock LSB |
| 28–29 | DRIVE for bit seven |
| 30 | LSB consumes bit seven and folds it into CRC |
| 31 | LOOP either takes the next queued byte or falls through to FCS |
| 32 | The next data bit or the first complemented CRC bit begins |

[Engine B](../examples/arp_b.loom) writes a padded 60-byte ARP request. [The compiler](../tools/frame.py) converts long repeated sequences into counted loops. B needs at most three issue slots to supply the next byte when there is room. A starts with a blocking fetch and spends 256 clocks sending preamble and delimiter. B can fill the link well before A needs byte two. The test samples both pins on all 2,304 frame clocks and compares the recovered FCS with an independent CRC calculation.

The 60-byte body is a firmware choice. The frame is a digital line-code example. There is no receive clock recovery, analog driver, link-pulse generator or complete Ethernet MAC. Do not connect these pins directly to twisted pair.

## A different deadline for a different program

[USB A](../examples/usb_a.loom) gets 24 clocks per bit at 36 MHz. A zero changes polarity, a one leaves it unchanged. After six ones it must insert a zero **without consuming TX**, even across a byte boundary or immediately before EOP. X counts remaining bits, Y counts consecutive ones down from five. Reading back A0 supplies the current polarity without an extra register. The pad must reflect the driven level before the next decision.

[USB B](../examples/usb_b.loom) pushes SYNC, DATA0 and four host bytes, then two CRC bytes. For this program the same 32-bit register uses reflected polynomial 0xA001 with a 16-bit initial value. A waits 192 clocks before setup, giving B time to prepare all eight bytes when the payload is preloaded. The queue being empty at a byte boundary now means end of packet.

We can check the decisions without guessing which payload exercises every branch.

```sh
python3 tools/paths.py examples/usb_a.loom 24 6 9 13 16 19 22 --assume-ready
```

The checker explores 56 paths from those six launch sites to the next launch, including the transition to EOP. It tracks zero predicates across X and Y branches. Otherwise it conservatively explores both outcomes. It rejects repeated PCs, invalid fetches and waits. Removing the readiness assumption also makes GET a possible stall. Adding one clock to the first stuff path gives a concrete 25-clock counterexample. The check establishes local intervals under its stated assumptions. It cannot establish signal integrity, data correctness or the validity of the readiness assumption.

The demo emits one DATA0 packet. A physical device would also need a compliant transceiver, reset and token handling, turnaround timing, endpoints and enumeration. See the [USB 2.0 specification](https://www.usb.org/document-library/usb-20-specification), sections 7.1.8–10 and 8.3, and the [CRC-16/USB check vector](https://reveng.sourceforge.io/crc-catalogue/16.htm#crc.cat.crc-16-usb).

## What happens when a peer stops?

The [bridge](../examples/bridge_a.loom) samples UART at the middle of each bit. Valid bytes travel to B, which initiates mode-0 SPI and returns MISO bytes to the host. If the host stops reading, B eventually blocks after deasserting chip select. A can keep accepting bytes until the link and working registers fill. UART has no inherent backpressure, so later traffic will be lost. This is why the examples put blocking reads before asserting chip select or beginning a timed frame.

An input that may never change is a different problem. Timed WAIT makes an I²C stretch failure explicit and transfers control to firmware that releases both lines. The controller examples assume one controller on the bus. They do not implement arbitration. The SPI target expects a complete byte with adequate setup and hold around chip select. An aborted transaction may require a host restart.
