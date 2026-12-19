# SPDX-License-Identifier: MIT
"""Revise a previously taught Echo program from resettable pin experiments.

Words contain (low ticks before this request, high ticks) pairs. One probe
is a fresh reset followed by one input bit and one observed byte per tick.
The host never writes to the chip. Only relearn() returns a loadable image.
"""

from hashlib import sha256
from itertools import combinations, product
import json

import echo
import guard
from probe_meter import BudgetExceeded, ProbeMeter
from shrink_trace import minimize

WIDTHS = range(1, 64)


def encode(word):
    bits = bytearray()
    for g, w in word:
        if type(g) != int or type(w) != int or not 2 <= g <= 127 or not 1 <= w <= 63:
            raise ValueError("unsupported pulse")
        bits.extend(bytes(g))
        bits.extend([1] * w)
    return bytes(bits) + bytes(192)


def predict(rows, word):
    t = state = 0
    out = bytearray(sum(g + w for g, w in word) + 192)
    for g, w in word:
        t += g + w
        state, m, d, n = rows[state][w - 1]
        for i in range(t + d, t + d + n):
            out[i] |= m << 1
    return bytes(out)


def spaced(widths):
    return tuple((64, w) for w in widths)


def perturb(word, fields):
    for signs in product((-1, 1), repeat=len(fields)):
        copy = list(word)
        for field, sign in zip(fields, signs):
            gap, width = copy[field // 2]
            if field % 2:
                width += sign
            else:
                gap += sign
            if not (2 <= gap <= 127 and 1 <= width <= 63):
                break
            copy[field // 2] = (gap, width)
        else:
            yield tuple(copy)


def interactions(seeds):
    """Perturb two fields or combine a history change with one field edit.

    Every distinct word gets a fresh reset. A match in a longer stream
    would leave exceptions tied to the first request untested.
    """
    shapes = {}
    for word in seeds:
        for pair in combinations(range(2 * len(word)), 2):
            yield from perturb(word, pair)
        for i, j in combinations(range(len(word) + 1), 2):
            shapes[word[:i] + word[j:]] = None
            shapes[word[:j] + word[i:]] = None
        for other in seeds:
            for i in range(len(word) + 1):
                for j in range(len(other) + 1):
                    shapes[word[:i] + other[j:]] = None
    for word in shapes:
        for i in range(2 * len(word)):
            yield from perturb(word, [i])


def tests(seeds):
    yield ()
    yield from seeds
    for w in seeds:
        for i in range(len(w)):
            yield w[i:]
            for j in range(i + 1, len(w) + 1):
                yield w[:i] + w[j:]
                yield w[:j] + w[i:]
        for other in seeds:
            for i in range(len(w) + 1):
                for j in range(len(other)):
                    yield w[:i] + other[j:]
    for g in (2, 3, 8, 31, 64, 127):
        for w in WIDTHS:
            yield ((g, w),) * 12
    for word in seeds:
        for i, (g, w) in enumerate(word):
            for pair in [(g, x) for x in WIDTHS] + [(x, w) for x in range(2, 128)]:
                yield word[:i] + (pair,) + word[i + 1 :]
    yield from interactions(seeds)
    # A one-state fit can conceal a transition followed by a rare read.
    for x, y in product(WIDTHS, repeat=2):
        yield spaced((x, y))


def identity(rows):
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def state_checks(rows, *, stress=False):
    """Complete the reset-pair sweep for deterministic two-state teachers.

    A reaches state 1 and R distinguishes it from reset by its reply.
    The pairs (x,R) already check every successor from reset.  Check
    (A,x,R) to observe every successor from the other state as well.
    Without A or R the prediction has just one observable state.
    """
    if len(rows) != 2:
        return
    access = next((w for w in WIDTHS if rows[0][w - 1][0] == 1), None)
    read = next(
        (w for w in WIDTHS if tuple(rows[0][w - 1][1:]) != tuple(rows[1][w - 1][1:])),
        None,
    )
    if access and read:
        for w in WIDTHS:
            yield spaced((access, w, read))
        # Outside the two-state guarantee, a hidden counter can agree on
        # every triple. Stress repeated entry and check its visible state.
        if stress:
            for count in range(3, 17):
                yield spaced((access,) * count + (read,))


class Experiment:
    def __init__(self, probe, max_calls, max_ticks):
        self.meter = ProbeMeter(
            probe, max_calls=max_calls, max_ticks=max_ticks, allowed={0, 2, 4, 6}
        )
        self.pins = {}
        self.settled = {}
        self.suffixes = []
        self.log = []

    def observe(self, word, *, repeat=False):
        if repeat or word not in self.pins:
            pins = self.meter(encode(word))
            if self.pins.setdefault(word, pins) != pins:
                raise ValueError("unstable observation on fresh reset")
        return self.pins[word]

    def query(self, widths):
        if widths not in self.settled:
            pins = self.observe(spaced(widths))
            t = 0
            outputs = []
            for w in widths:
                t += 64 + w
                reply = pins[t : t + 64]
                active = [i for i, x in enumerate(reply) if x]
                if not active:
                    raise ValueError("missing isolated response")
                delay = active[0]
                outputs.append((reply[delay] >> 1, delay, len(active)))
            # Check the entire trace, including holes, stray levels and tail.
            expected = bytearray(len(pins))
            t = 0
            for w, (mask, d, n) in zip(widths, outputs):
                t += 64 + w
                if not 4 <= d <= 31 or n > 31:
                    raise ValueError("response outside interval limits")
                expected[t + d : t + d + n] = bytes([mask << 1]) * n
            if pins != expected:
                raise ValueError("non-interval response")
            self.settled[widths] = tuple(outputs)
        return self.settled[widths]

    def signature(self, prefix):
        return tuple(self.query(prefix + s)[-len(s) :] for s in self.suffixes)

    def close(self, limit):
        # Each access word is the shortest discovered path to a distinct
        # observable state. Complete all widths, including unobserved bins.
        reps = [()]
        states = {self.signature(()): 0}
        rows = []
        for access in reps:
            row = []
            for w in WIDTHS:
                dest = access + (w,)
                sig = self.signature(dest)
                if sig not in states:
                    if len(reps) >= limit:
                        raise ValueError("state budget exceeded")
                    states[sig] = len(reps)
                    reps.append(dest)
                row.append([states[sig], *self.query(dest)[-1]])
            rows.append(row)
        return rows, reps

    def split(self, rows, reps, word):
        # Locate the first wrong settled reply. Substitute representative
        # prefixes one symbol at a time. An adjacent change of reply gives
        # two histories the table merged and a suffix that separates them.
        xs = tuple(w for g, w in word)
        observed = self.query(xs)
        path = [0]
        for i, (w, out) in enumerate(zip(xs, observed)):
            state, *expected = rows[path[-1]][w - 1]
            if tuple(expected) != out:
                break
            path.append(state)
        else:
            raise ValueError("spacing or overlap changes behavior")
        prior = observed[i]
        for j in range(1, i + 1):
            suffix = xs[j : i + 1]
            reply = self.query(reps[path[j]] + suffix)[-1]
            if reply != prior:
                if suffix in self.suffixes:
                    raise ValueError("inconsistent state signatures")
                self.suffixes.append(suffix)
                return dict(
                    left=reps[path[j - 1]] + (xs[j - 1],),
                    right=reps[path[j]],
                    suffix=suffix,
                )
            prior = reply
        raise ValueError("no consistent state split")

    def contradiction(self, rows, seeds):
        seen = set()
        for stream in (list(self.pins), tests(seeds), state_checks(rows, stress=True)):
            for word in stream:
                if word in seen:
                    continue
                seen.add(word)

                def wrong(seq):
                    return predict(rows, seq) != self.observe(tuple(seq))

                if not wrong(word):
                    continue
                self.observe(word, repeat=True)
                reduced = tuple(minimize(word, wrong)) if word else word
                pins = self.observe(reduced, repeat=True)
                want = predict(rows, reduced)
                i = next(i for i, x in enumerate(want) if x != pins[i])
                return dict(word=reduced, tick=i, predicted=want[i], observed=pins[i])
        return None

    def run(self, initial, seeds, limit, rounds):
        seeds = tuple(tuple(map(tuple, w)) for w in seeds)
        if len(seeds) > 5 or any(not 1 <= len(w) <= 8 for w in seeds):
            raise ValueError(
                "expected up to five usage words of at most eight requests"
            )
        for w in seeds:
            encode(w)
        echo.commands(initial)
        rows = guard.expand(initial)
        tried = set()
        for index in range(rounds):
            if index:
                rows, reps = self.close(limit)
            key = identity(rows)
            if key in tried:
                raise ValueError("repeated hypothesis")
            tried.add(key)
            entry = dict(image=key, states=len(rows), retained=len(self.pins))
            self.log.append(entry)
            bad = self.contradiction(rows, seeds)
            entry.update(failure=bad, calls=self.meter.calls)
            if not bad:
                # Check every recorded input, including all probes added
                # during fitting and reduction, against this exact table.
                if any(predict(rows, w) != p for w, p in self.pins.items()):
                    raise ValueError("forgot a previous observation")
                for seed in seeds:
                    self.observe(seed, repeat=True)
                for trial in self.log[:-1]:
                    self.observe(trial["failure"]["word"], repeat=True)
                return rows
            if index:
                entry["split"] = self.split(rows, reps, bad["word"])
        raise BudgetExceeded("round limit")


def infer(
    probe,
    initial,
    seeds=(),
    *,
    max_states=2,
    max_calls=30000,
    max_ticks=20000000,
    max_rounds=12,
):
    """Diagnostic rows only. A separate compiler checks target capacity."""
    session = Experiment(probe, max_calls, max_ticks)
    try:
        rows = session.run(initial, seeds, max_states, max_rounds)
        result = dict(status="finite-pass", rows=rows)
    except BudgetExceeded as exc:
        result = dict(status="inconclusive", reason=str(exc))
    except ValueError as exc:
        result = dict(status="rejected", reason=str(exc))
    return dict(
        **result,
        rounds=session.log,
        cost=session.meter.report(),
        unique=len(session.pins),
    )


def relearn(
    probe,
    initial,
    seeds=(),
    *,
    loopback=False,
    max_calls=30000,
    max_ticks=20000000,
    max_rounds=12,
):
    result = infer(
        probe,
        initial,
        seeds,
        max_calls=max_calls,
        max_ticks=max_ticks,
        max_rounds=max_rounds,
    )
    if result["status"] == "finite-pass":
        try:
            profile = guard.compress(result.pop("rows"))
            image = echo.commands(profile, loopback)
            result.update(profile=profile, commands=image)
        except ValueError as exc:
            result.update(status="rejected", reason=str(exc))
    return result
