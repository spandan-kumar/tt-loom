"""Compile a two-state width classifier to a Ribbon interval image."""
# SPDX-License-Identifier: MIT


def commands(profile, loopback=False):
    cuts, rules = profile["cuts"], profile["rules"]
    if len(cuts) != 3 or len(rules) != 8:
        raise ValueError("expected three thresholds and eight transitions")
    if not all(type(t) is int for t in cuts) or not 0 < cuts[0] < cuts[1] < cuts[2] < 63:
        raise ValueError("thresholds must strictly increase from 1 through 62")
    image = sum(t << (112 + 6*i) for i, t in enumerate(cuts))
    for i, row in enumerate(rules):
        state, mask, delay, duration = row
        if not all(type(n) is int for n in row) or not (
            0 <= state < 2 and 1 <= mask <= 3 and 4 <= delay <= 31 and 1 <= duration <= 31
        ):
            raise ValueError(f"invalid transition {i}")
        # Convert external deadlines to relative bitmap coordinates.
        lo = delay - 4
        code = state << 13 | mask << 11 | lo << 6 | (lo + duration)
        image |= code << (14*i)
    return [0x7b if loopback else 0x78] + [(image >> bit) & 63 for bit in range(126, -1, -6)] + [0x79]


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path
    from learn import learn_pins
    parser = argparse.ArgumentParser(description="Infer a profile from a saved pin-query transcript")
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--loopback", action="store_true")
    args = parser.parse_args()
    records = iter(json.loads(args.transcript.read_text()))
    def replay(samples):
        record = next(records)
        if bytes(samples).hex() != record["input"]:
            raise ValueError("wrong probe sequence")
        return bytes.fromhex(record["output"])
    profile = learn_pins(replay)
    if next(records, None) is not None:
        raise ValueError("unused responses")
    print(json.dumps(dict(profile=profile, commands=commands(profile, args.loopback))))
