# A chip that asks its own questions

[Open the workbench](../demo/live.html#query) and choose **Echo · teach one engine with the other**. Engine B runs a program. Engine A has no copy of that program. It can only send a pulse and watch the timing of B's reply.

![The original peripheral on A0 and the learned replica on A2 answering the same four requests](../demo/query.png)

## Try three experiments

1. Click **Search**. Both teachers give the same answers to widths 1 and 63. Echo asks about 32. Choose the other teacher and click Search again. After the reply to 32 the next question changes from 16 to 47. No host traffic directs the search.
2. Click **Compare**. The workbench fans each new request out to the original and the replica. Compare A0 and A2. The teacher's reply time and pulse length change at the learned boundary. Click a width to inspect its trace.
3. Select **Exception at 7**. The fast search agrees on both sides of the boundary and still makes a bad prediction at 7. Choose **Search + full scan**. Echo now detects the contradiction before driving A2. Select **Disconnected** to try a missing answer.

The programs are [teacher.loom](../examples/teacher.loom) and [exception.loom](../examples/exception.loom). The JavaScript connects pins and supplies client requests. The compiled Verilog generates both the questions and the responses. It also decides when to stop and whether to answer.

## Hardware contract

Use a synchronous peripheral that accepts isolated high pulses of 1–63 clocks. Put its request input on A3 and its reply on A0. The teacher must be idle low. Its reply is a single high beginning D clocks after the first low sample ending the request. D is 4–31 clocks and the high lasts 1–31 clocks. Each device has two distinct (delay, duration) pairs, one for widths 1 through K and one for K+1 through 63. K, both delays and both durations are unknown. Either class can have the earlier reply. Both classes can have the same duration.

| Pin | During training | After lock |
|---|---|---|
| A3 | Probe output | Driven low |
| A0 | Teacher response input | Ignored |
| A1 | Sampled at arm to choose verification depth | New request input |
| A2 | Released | Learned reply output |

1. Keep A3 and A2 free of other drivers. Bring A1 low for fast search or high for the full scan. Hold it stable for at least three clocks before the host command and through acknowledgment. Use [host command](isa.md#host-bus) **55 hex**. Return A1 low immediately after acknowledgment.
2. Keep the teacher connected throughout training. The chip requires no further host command. A **00** status read returns 0 or 1 during training, 2 or 3 on rejection, and 64 + K on success. The low bit before lock distinguishes fast from full. On rejection both outputs are released. Re-arm to retry. **7A** exits.
3. Once locked, apply requests to A1 with at least two low clocks between them. Echo measures the high and drives A2 according to the learned pair. A longer request saturates at 63. Overlapping contributions combine by OR in the [Ribbon scheduler](echo.md). A teacher only tested on isolated probes might have different behavior under overlapped requests.

To use engine B as the teacher, load and start its program first. Connect B0 to A0 and A3 to B1. To compare both sides after training, disconnect A3 from B1 **before** connecting the client to B1 and A1. The workbench and pin test simulate this switch. A0 samples the registered B0 one clock later. The comparison uses that sampled signal.

## The inference step

The [question planner](../src/query.v) stores two timing templates, the largest known width for the first and the smallest known width for the second. It probes the integer midpoint and narrows the interval according to which reply arrives. Any third timing template fails the search. When the endpoints are adjacent it asks about the upper endpoint and then the lower, requiring the predicted replies in reverse order. This gives two endpoint observations, five or six midpoint probes and two confirmations.

The optional audit next requests every width from 1 to 63. The response templates stay fixed. A missed deadline, early reply, second pulse in the observation window, illegal duration or contradiction releases the outputs. No unbounded retry loop is possible. A valid transaction takes the request width plus 74 clocks including quiet time and the response window. A full scan adds 6,678 clocks. A single extra pulse outside the window might look like a reply to a later question.

The teacher must remain stationary during training, and its response timing must be repeatable to a sampled clock. A full scan checks every isolated width once more. A device can still change later, react to its history, or vary with spacing. This is a separate mode from [passive consensus](consensus.md). Probing an external teacher can identify a response rule. It cannot recover an arbitrary missing bit from a past packet.

## When is fast search enough?

Use the full scan if a single exceptional width matters. The lab changed the answer at one width in every possible position for each of the 62 cuts. Of the 3,906 resulting tables, 122 simply moved the boundary and remained legal. Both modes learned those exactly.

| Decision on the remaining 3,784 tables | Fast search | Search + full scan |
|---|---:|---:|
| Rejected | 124 | 3,784 |
| Enabled an incorrect replica | 3,660 | 0 |

This adversarial sweep exercises the RTL planner directly with decoded responses. It is exhaustive for one flipped answer in a stationary two-template table. The counts characterize this constructed test set only. The full scan checks the model against the complete width domain before exposing a replica.

## Evidence

* An independent reactive pin bench chose a pair of templates at each of the 62 boundaries. Fast search took 9–10 probes and 795–1,245 clocks from command acknowledgment. The replica matched all 3,906 isolated width tests plus bursts with overlapping deadlines. The sweep covers every cut and request width, with one template pair per cut.
* [Two chip tests](../test/query_test.py) exercise independent teachers, both engines together, extreme delays, missing and malformed replies, a flipped decision, release and the optional full scan. A separate short pin replay matches RTL and local IHP functional cells byte for byte.
* [Nine SAT checks](../formal/query.py) cover the actual decision logic. The bounded search check assumes a stationary two-template teacher with an arbitrary legal cut and two arbitrary distinct encoded responses. The planner must recover all three by the tenth valid answer. Separate properties cover audit progress, rejection and frozen state. These proofs start at decoded exchanges. Clock alignment and the decoder are checked separately at the pins.

```sh
python3 formal/query.py
tools/test.sh COCOTB_TEST_FILTER=query_test
tools/mapped.sh COCOTB_TEST_FILTER=query_test
python3 live/check.py
```

The local CMOS5L mapping estimate is 391,161 µm² for the full design, about 2.0% above consensus. The figures exclude physical routing. These are digital tests with simulated devices.
