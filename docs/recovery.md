# When a new device uses the same pulse differently

Send one command. The chip hears a broken lesson, learns device A, then hears B without a reset or a message from the host. A mark 27 clocks low and 23 high means **long** to A and **short** to B. What evidence could justify switching replies?

Open [demo/live.html](../demo/live.html) locally and choose **Echo · autonomous recovery**. The page runs the RTL compiled to JavaScript. Click the frame buttons to compare the first repeated mark on each side of the swap. Scores count only those repeated marks. The other pulses provide context.

![A previously long mark now drives the short lane](../demo/recover.png)

| Stream | Frozen 59 | Recovery 58 |
|---|---|---|
| Bad start + swap | 72 silent | 72 correct |
| Clean swap | 36 correct, 36 wrong | 72 correct |
| Two outliers | 36 correct, 74 wrong | 72 correct, 38 silent |
| Three outliers | 36 correct, 73 wrong | 72 correct, 37 wrong |

Three misleading observations can still fool this policy. The last experiment shows both the error and its containment. The next frame's 36 scored marks are correct. If the only input is the disputed mark, two devices can produce identical evidence forever. Recovery deliberately withholds those replies.

## How to run it on the pins

Start with A0 low. Command 58 hex selects the built-in strobes. For a programmable response, enter with 78 or 7b, load all 22 chunks of the [response table](echo.md), then arm with 5a. Leave the host idle. B remains programmable. Command 7a exits. The original 59 and 5b modes retain their fixed fit.

A low of at least 192 clocks wakes the receiver. Two header pulses precede 40 symbols. Each symbol comprises its preceding low and a high. Use the [skew timing model](skew.md#what-the-guarantee-covers). Invalid lengths consume a slot without contributing a vote. Engine A releases its pins while listening. In service, built-in replies start four clocks after the first low ending a high and last three clocks. A1 is short and A2 long. An abstention drives both low. In table mode, only answered symbols advance the machine. Each wake restarts the table at state zero, so use it for independent packets and design the table to tolerate omissions.

Command 00 returns zero while waiting, one for a rejected complete fit while waiting, or 64 plus the current short boundary while in service. A high count above this boundary may still be withheld. The boundary alone does not indicate sufficient evidence for a long reply.

## Separate permission to respond from the decision itself

The [existing fitter](../src/skew.v) starts again at each wake. A qualified frame starts service at the next wake. No host retry is needed. A rejected complete frame can renew existing service if it contains at least three clear short counts and three clear long counts. This catches broad spreads that fail a stationary fit. Two consecutive frames without renewal cause the next frame to run silently. The next qualified frame restores service. The timeout counts frame boundaries, so a disconnected device cannot advance it by elapsed time alone.

Every wake clears the evidence used for the actual reply. The [new circuit](../src/recover.v) reasons about the four disputed normalized counts, 13 through 16. Counts 4–12 are always short and 17–31 always long under the model. For each disputed count, some observations rule out one meaning. For example, a 7 is inconsistent with a short 15, while a 27 is inconsistent with a long 15. The observation 19 supplies partial evidence, ruling out long 13 and short 15 or 16.

Eight two-bit counters record how often each meaning has been ruled out. A disputed mark gets a reply when one side alone reaches three witnesses. Agreement on an exact numerical threshold is unnecessary. The circuit abstains on insufficient or conflicting evidence. No trace RAM, training labels or division hardware are added.

## Evidence and limits

Run after [setup](../README.md#reproduce-the-results).

```sh
python3 formal/recover.py
tools/test.sh COCOTB_TEST_FILTER=recover
tools/mapped.sh COCOTB_TEST_FILTER=recover
python3 live/check.py
```

The [proof](../formal/recover.vh) chooses any of the 55 maximal timing envelopes from the skew proof and any genuine probe in it. Within a frame, a wrong vote for that probe can only come from a count outside the envelope. The induction bounds wrong votes by outlier count and correct votes by the number of decisive observations, both saturating at three. With at most two earlier outliers, every answered genuine probe is correctly classified. In service, genuine probes outside 13–16 are always answered. Three prior genuine observations in 4–12, 17 or 23–31 guarantee service on the disputed counts too, under the same error limit.

These properties start at normalized counts. They do not guarantee the answer to a corrupt symbol, correct frame alignment after an inserted edge, a particular table state after missing data, or compatibility with every device. The [pin test](../test/echo_test.py) checks reset, retries, swaps, abstention, expiry, return to service, both response modes and exact output timing.

In separate AI Silicon Lab simulations, a single-class startup frame preceded a recorded lesson and 94 resampled sensor frames with changing speed and independent edge errors. The frozen policy stayed silent. An early recovery design missed 1,280 requests because wide timing spreads repeatedly revoked service. With renewal enabled, both RTL and locally mapped cells answered all 3,760 correctly with identical traces across 410,982 clocks. This simulation uses modified [recordings](field.md). No board has been tested.

Three Codex agents implemented competing policies and wrote challenges for one another. The integrated design combines a fresh fit with stronger current-frame evidence. The 18 peer challenges deliberately include training, truncation and ambiguous inputs. The two incorrect replies from the integrated policy were on injected false marks. Its conservatism costs service, especially when disputed counts arrive first.

| Policy | Correct | Wrong or unwanted | Missing |
|---|---:|---:|---:|
| Previous frame | 3,059 | 729 | 1,240 |
| Two of three frames | 2,184 | 948 | 1,896 |
| Previous fit with current observations | 2,268 | 91 | 2,669 |
| Three current witnesses | 2,441 | 2 | 2,585 |
