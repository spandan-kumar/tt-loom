# SPDX-License-Identifier: MIT
"""Learn a restricted Echo profile from repeated, unsynchronized recordings."""

from hashlib import sha256
from itertools import product
from statistics import median_low

import echo

WIDTHS = (6, 18, 30, 42)


def stimulus(word):
    """A 64-clock idle interval before and after each request."""
    if not 1 <= len(word) <= 24 or any(type(w) is not int or w not in WIDTHS for w in word):
        raise ValueError("outside field alphabet")
    return bytes(64) + b"".join(bytes([1]) * w + bytes(64) for w in word)


class Dispute(ValueError):
    pass


class Exhausted(Exception):
    pass


def edges(samples):
    """Find an isolated pulse on each lane, bridging a one-sample dropout."""
    found = []
    for bit in (2, 4):
        points = [i for i, value in enumerate(samples) if value & bit]
        groups = []
        for i in points:
            if not groups or i - groups[-1][-1] > 2:
                groups.append([])
            groups[-1].append(i)
        runs = [g for g in groups if len(g) >= 3]
        if len(runs) > 1:
            raise Dispute("multiple replies")
        if runs:
            found.append((bit >> 1, runs[0][0], runs[0][-1] + 1))
    if not found:
        return None
    if len(found) == 2 and any(abs(found[0][i] - found[1][i]) > 2 for i in (1, 2)):
        raise Dispute("incoherent lanes")
    return (sum(p[0] for p in found), min(p[1] for p in found), max(p[2] for p in found))


def close(a, b, tolerance=2):
    return a and b and a[0] == b[0] and all(abs(a[i] - b[i]) <= tolerance for i in (1, 2))


def consensus(values):
    good = [p for p in values if p]
    if not good:
        raise Dispute("no reply")
    # A second coherent lane is evidence against determinism even if rare.
    # An erased pulse carries no vote. Require at least 60% positive support.
    mask = good[0][0]
    if any(p[0] != mask for p in good):
        raise Dispute("conflicting lane")
    votes = good
    lo, hi = (median_low([p[i] for p in votes]) for i in (1, 2))
    answer = (mask, lo, hi)
    support = sum(bool(close(p, answer, 3)) for p in values)
    if support * 5 < 3 * len(values) or support != len(good):
        raise Dispute("inconsistent replies")
    if not (4 <= lo <= 31 and 1 <= hi - lo <= 31):
        raise Dispute("unrepresentable edges")
    return answer, support


class Session:
    def __init__(self, record, budget):
        self.record, self.budget = record, budget
        self.calls = self.ticks = self.rejected = 0
        self.digest = sha256()
        self.stage = "synchronize"
        self.word = ()
        self.checked = self.votes = self.support = 0

    def measure(self, word, skip, repeats):
        self.word = word
        size = len(stimulus(word))
        heads, t = [], 64
        for w in word:
            heads.append(t + w)
            t += w + 64
        values = [[] for _ in heads[skip:]]
        for _ in range(repeats):
            if self.calls >= self.budget or self.ticks + size > 5000000:
                raise Exhausted
            pins = self.record(self.calls, word)
            self.calls += 1
            self.ticks += size
            if not isinstance(pins, bytes) or len(pins) != size or not set(pins) <= {0, 2, 4, 6}:
                raise ValueError("invalid recording")
            self.digest.update(bytes([len(word)]) + bytes(word) + pins)
            # Isolated glitches do not constitute a reply. A sustained pulse
            # before a falling edge lies outside the deployed interval model.
            left = 0
            for start in heads:
                if edges(pins[left:start]):
                    raise Dispute("activity outside reply slot")
                left = start + 64
            for samples, start in zip(values, heads[skip:]):
                samples.append(edges(pins[start:start + 64]))
        result = []
        for column in values:
            pulse, support = consensus(column)
            self.support += support
            self.votes += repeats
            result.append(pulse)
        return result

    def signature(self, path):
        return [self.measure(path + (w,), len(path), 15)[0] for w in WIDTHS]

    def sync(self):
        # Test each candidate after distinct histories as well as fresh attachment.
        for key in WIDTHS:
            try:
                base = self.signature((key,))
                for lead in WIDTHS:
                    path = (lead, key)
                    for x, ref in zip(WIDTHS, base):
                        obs = self.measure(path + (x,), 2, 9)[0]
                        if not close(obs, ref):
                            raise Dispute("history survived prefix")
                return key, base
            except Dispute:
                self.rejected += 1
        raise Dispute("no stable synchronizing command")

    def fit(self):
        key, base = self.sync()
        self.stage = "classify"
        paths, states, rules = [(key,)], [base], []
        for path, signature in zip(paths, states):
            for w, (mask, lo, hi) in zip(WIDTHS, signature):
                new = self.signature(path + (w,))
                matches = [i for i, old in enumerate(states)
                           if all(close(a, b) for a, b in zip(old, new))]
                if not matches:
                    if len(states) == 2:
                        raise Dispute("third state or unstable timing")
                    matches = [len(states)]
                    states.append(new)
                    paths.append(path + (w,))
                if len(matches) != 1 or (w == key and matches[0] != 0):
                    raise Dispute("ambiguous successor or failed synchronization")
                rules.append([matches[0], mask, lo, hi - lo])
        if len(rules) == 4:
            rules *= 2
        profile = dict(cuts=[12, 24, 36], rules=rules)
        self.stage = "challenge"
        for word in challenges():
            actual = self.measure((key,) + word, 1, 11)
            state = 0
            for w, pulse in zip(word, actual):
                state, m, d, n = rules[4 * state + WIDTHS.index(w)]
                if not close(pulse, (m, d, d + n)):
                    raise Dispute("unexplained history or timing")
                self.checked += 1
        return dict(status="qualified", prefix=[key], widths=list(WIDTHS), idle=64,
                    profile=profile, commands=echo.commands(profile))


def challenges():
    yield from product(WIDTHS, repeat=3)
    for a in WIDTHS:
        for b in WIDTHS:
            yield (a,) * 15 + (b,)
            yield (a, b) * 10
    # Reproducible mixed histories, no dependence on the recorded outputs.
    for i in range(12):
        yield tuple(WIDTHS[b % 4] for b in sha256(bytes([i])).digest()[:23])


def learn(record, *, budget=3000):
    """record(take, word) returns sampled bytes. No physical I/O is performed."""
    run = Session(record, min(budget, 3000))
    try:
        report = run.fit()
    except Exhausted:
        report = dict(status="inconclusive", reason="capture budget")
    except ValueError as exc:
        report = dict(status="refused", reason=str(exc), word=run.word)
    return dict(**report, stage=run.stage, rejected_prefixes=run.rejected,
                checked=run.checked, support=run.support, votes=run.votes,
                calls=run.calls, ticks=run.ticks, sha256=run.digest.hexdigest())
