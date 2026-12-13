# SPDX-License-Identifier: MIT
"""Host preflight for resettable Echo peripherals. No writes to the chip."""
import echo
import guard
from learn import learn_pins
from probe_meter import ProbeMeter, BudgetExceeded


def teach(probe, workloads=(), *, loopback=False, max_calls=30000, max_ticks=20000000):
    """Return commands only on a finite pass. Each probe resets the target."""
    capture = ProbeMeter(probe, max_calls=max_calls, max_ticks=max_ticks, allowed={0,2,4,6})
    try:
        profile = learn_pins(capture)
        rows = guard.expand(profile)
        for index, events in enumerate(workloads):
            events = list(events)
            if any(type(w) is not int or type(g) is not int or not 1 <= w <= 63 or g < 2
                   for w, g in events):
                raise ValueError("invalid pulse or gap")
            if 78 + sum(w+g for w,g in events) > max_ticks - capture.ticks:
                raise BudgetExceeded("workload exceeds remaining clock budget")
            failure = guard.diff(capture, rows, events)
            if failure:
                return dict(status="contradiction", workload=index, failure=failure, cost=capture.report())
        failure = guard.check(capture, rows)
        if failure:
            return dict(status="contradiction", failure=failure, cost=capture.report())
        return dict(status="finite-pass", profile=profile, commands=echo.commands(profile, loopback),
                    cost=capture.report())
    except BudgetExceeded as exc:
        return dict(status="inconclusive", error=str(exc), cost=capture.report())
    except ValueError as exc:
        return dict(status="rejected", error=str(exc), cost=capture.report())


def demo(minimum_gap):
    """Device acknowledges a pulse only when it had enough time to rearm."""
    def probe(bits):
        high = idle = pending = 0
        out = bytearray()
        for bit in bits:
            if bit:
                high += 1
            else:
                if high:
                    if idle >= minimum_gap:
                        pending |= 7 << 6
                    high = idle = 0
                idle += 1
            out.append((pending & 1) << 1)
            pending >>= 1
        return bytes(out)
    return probe


if __name__ == "__main__":
    import json
    for gap in (2, 4):
        print(json.dumps(dict(minimum_gap=gap, **teach(demo(gap))), indent=2))
