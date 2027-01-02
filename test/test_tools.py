# SPDX-License-Identifier: MIT
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from loom import assemble
from paths import certify
from spi import controller
from frame import ARP, generate
from host import Loom


def example(name):
    return (ROOT / "examples" / f"{name}.loom").read_text()


class Tools(unittest.TestCase):
    def test_generated(self):
        self.assertEqual(example("arp_b"), generate(ARP) + "\n")
        for mode in range(4):
            self.assertEqual(example(f"spi{mode}"), controller(mode))
        self.assertEqual(example("bridge_b"), controller(0, 1, "link"))
        for f in (ROOT / "examples").glob("*.loom"):
            self.assertLessEqual(len(assemble(f.read_text())), 64)

    def test_reject(self):
        for bad in ["", "halt\n"*65, "loop x missing", "wait 8 0", "a:nop\na:halt",
                    "drive 16 0", "drive 1 2 3 4", "nop @257", "br always end\nend:",
                    "cfg mode 4", "alu load -1", "halt @2", "put host", "wait 0 2"]:
            with self.subTest(source=bad), self.assertRaises(ValueError):
                assemble(bad)

    def test_paths(self):
        words = assemble(example("usb_a"))
        pcs = [6, 9, 13, 16, 19, 22]
        count = certify(words, pcs, 24, True)
        print(f"USB launch intervals checked: {count}")
        with self.assertRaisesRegex(ValueError, "possible stall"):
            certify(words, pcs, 24)
        # Corrupt a stuff path by one clock, preserving legal opcodes.
        words[15] += 1 << 12
        with self.assertRaisesRegex(ValueError, "saw 25"):
            certify(words, pcs, 24, True)
        with self.assertRaisesRegex(ValueError, "unbounded"):
            certify(assemble("drive 1 1\nhere:br always here"), [0], 1)
        with self.assertRaisesRegex(ValueError, "stall"):
            certify(assemble("drive 1 1\nwait 1 1\nhalt"), [0], 2, True)

    def test_challenge(self):
        writes = []
        host = Loom(lambda _: None, lambda: 0)
        host.cmd = lambda cmd, lane: writes.append(cmd | lane << 6)
        for bad in (-1, 4096, True, 0.5):
            with self.assertRaises(ValueError):
                host.challenge(bad)
        self.assertEqual(writes, [])
        for seed in (0, 1, 0xa25, 4095, None):
            actual = host.challenge(seed)
            self.assertIn(actual, range(4096))
            if seed is not None:
                self.assertEqual(actual, seed)
            self.assertEqual(writes, [123, 32, actual >> 6, actual & 63, 85])
            writes.clear()

    def test_host(self):
        writes = []
        def read():
            return (writes[-1] & 128) | {52:1, 48:2, 50:10, 51:5}.get(writes[-1] & 63, 0)
        h = Loom(writes.append, read)
        h.load(bytes.fromhex("123456"), 1)
        self.assertEqual([v & 127 for v in writes[2::2]],
                         [64 + c for c in [16, 1, 2, 3, 4, 5, 6, 17, 52]])
        self.assertTrue(h.send(0xaf))
        self.assertEqual(h.recv(), 0xa5)
        with self.assertRaises(OSError):
            Loom(writes.append, lambda: 0, polls=2).start()


class Preflight(unittest.TestCase):
    def test_preflight(self):
        from teach import teach, demo
        from echo import commands
        from learn import learn_pins
        self.assertEqual(learn_pins(demo(2)), learn_pins(demo(4)))
        good = teach(demo(2))
        self.assertEqual(good["status"], "finite-pass")
        self.assertEqual(good["commands"], commands(learn_pins(demo(2))))
        bad = teach(demo(4))
        self.assertEqual(bad["status"], "contradiction")
        self.assertEqual(len(bad["failure"]["events"]), 2)
        self.assertNotIn("commands", bad)
        workload = teach(demo(4), [[(1,2),(2,64)]])
        self.assertEqual(workload["workload"], 0)
        self.assertNotIn("commands", workload)
        for res in (teach(demo(2), max_calls=2), teach(lambda bits: bytes([8])*len(bits))):
            self.assertIn(res["status"], ("inconclusive", "rejected"))
            self.assertNotIn("commands", res)


class Relearning(unittest.TestCase):
    def test_revision(self):
        from selftest import demonstrate, compile_test, peripheral
        from relearn import encode, predict
        from guard import expand
        from echo import commands
        initial, result = demonstrate()
        self.assertEqual(result["status"], "finite-pass")
        self.assertEqual(result["commands"], commands(result["profile"], True))
        rounds = result["rounds"]
        self.assertEqual(len(rounds), 3)
        self.assertEqual(len({r["image"] for r in rounds}), 3)
        self.assertGreater(rounds[2]["retained"], rounds[1]["retained"])
        self.assertEqual(rounds[1]["split"]["suffix"], (1,))
        for step in rounds[:-1]:
            word = step["failure"]["word"]
            want = peripheral(encode(word), "toggle")
            self.assertEqual(predict(expand(result["profile"]), word), want)
        word = rounds[0]["failure"]["word"]
        want = peripheral(encode(word), "toggle")
        self.assertNotEqual(predict(expand(initial), word), want)
        src, levels = compile_test(word, want)
        self.assertEqual(src, example("repair"))
        self.assertEqual(bytes(x & 1 for x in levels), encode(word))
        self.assertEqual(bytes(x & 6 for x in levels), bytes(1) + want[:-1])
        with self.assertRaises(ValueError):
            compile_test(word, want[:-1])
        with self.assertRaises(ValueError):
            compile_test([(2, 1)] * 33, bytes(291))

    def test_bounded_refusal(self):
        from selftest import demonstrate, peripheral
        from relearn import relearn
        from learn import learn_pins
        before, failed = demonstrate("counter")
        self.assertEqual(failed["reason"], "state budget exceeded")
        self.assertNotIn("commands", failed)
        probe = lambda bits: peripheral(bits, "toggle")
        seed = [[(5, 47), (5, 47), (5, 1)]]
        for limits in (dict(max_rounds=1), dict(max_ticks=5), dict(max_calls=1)):
            report = relearn(probe, before, seed, **limits)
            self.assertEqual(report["status"], "inconclusive")
            self.assertNotIn("commands", report)
        for bad in [lambda b: bytes([8]) * len(b), lambda b: bytes()]:
            result = relearn(bad, before)
            self.assertEqual(result["status"], "rejected")
            self.assertNotIn("commands", result)
        seen = set()
        def unstable(bits):
            out = probe(bits)
            if bytes(bits) in seen:
                return bytes(len(bits))
            seen.add(bytes(bits))
            return out
        self.assertIn("unstable", relearn(unstable, before, seed)["reason"])

    def test_no_repeat(self):
        from unittest.mock import patch
        import relearn
        from selftest import peripheral
        from learn import learn_pins
        from guard import expand
        initial = learn_pins(lambda b: peripheral(b, "sticky"))
        with patch.object(relearn.Experiment, "close", return_value=(expand(initial), [])):
            result = relearn.relearn(lambda b: peripheral(b, "toggle"), initial,
                                      [[(5, 47), (5, 47), (9, 1)]])
        self.assertEqual(result["reason"], "repeated hypothesis")
        self.assertNotIn("commands", result)

    def test_change_with_no_usage_examples(self):
        from selftest import peripheral
        from learn import learn_pins
        from relearn import relearn, spaced, state_checks
        from guard import expand
        old = learn_pins(lambda b: peripheral(b, "sticky"))
        changed = lambda b: peripheral(b, "toggle")
        checks = list(state_checks(expand(old)))
        self.assertEqual(checks, [spaced((47, w, 1)) for w in range(1, 64)])
        result = relearn(changed, old)
        self.assertEqual(result["rounds"][0]["failure"]["word"], spaced((47, 47, 1)))
        self.assertEqual(result["status"], "finite-pass")
        self.assertEqual(expand(result["profile"]), expand(learn_pins(changed)))

        counter = relearn(lambda b: peripheral(b, "counter"), old)
        self.assertNotIn("commands", counter)
        self.assertEqual(counter["reason"], "state budget exceeded")

    def test_two_symbol_state_checks(self):
        """All 256 binary-input, binary-output machines with two states."""
        from itertools import product
        from relearn import state_checks

        def reply(machine, word):
            state, outputs = 0, []
            for w in word:
                state, value = machine[state][w - 1]
                outputs.append(value)
            return outputs

        def equivalent(a, b):
            reachable = [(0, 0)]
            for left, right in reachable:
                for (l, x), (r, y) in zip(a[left], b[right]):
                    if x != y:
                        return False
                    if (l, r) not in reachable:
                        reachable.append((l, r))
            return True

        machines = [(m[:2], m[2:]) for m in product(list(product(range(2), repeat=2)), repeat=4)]
        pairs = list(product((1, 2), repeat=2))
        misses = 0
        for a in machines:
            # Map all remaining widths to symbol 2, then keep one of each check.
            padded = [row + (row[-1],) * 61 for row in a]
            extra = [tuple(w for _, w in word) for word in state_checks(padded)
                     if word[1][1] <= 2]
            for b in machines:
                passes = all(reply(a, p) == reply(b, p) for p in pairs)
                same = equivalent(a, b)
                misses += int(passes and not same)
                self.assertEqual(passes and all(reply(a, p) == reply(b, p) for p in extra),
                                 same, (a, b))
        self.assertEqual(misses, 432)


class Field(unittest.TestCase):
    def test_unknown_history(self):
        import field
        from guard import expand
        from relearn import predict

        def probe(take, word):
            state = take % 2
            out = bytearray(len(field.stimulus(word)))
            pos = 64
            for i, w in enumerate(word):
                pos += w
                if (take + i) % 13:
                    start = pos + 8 + take % 3
                    out[start:start + 8] = bytes([2 << state]) * 8
                state = 0 if w == 30 else state ^ int(w == 18)
                pos += 64
            return bytes(out)

        result = field.learn(probe)
        self.assertEqual(result["prefix"], [30])
        self.assertEqual(result["status"], "qualified")
        self.assertLessEqual(result["calls"], 3000)
        self.assertEqual(len(result["commands"]), 24)
        rows = expand(result["profile"])
        # One take with no dropouts, starting after the state-clearing prefix.
        word = (6, 18, 42, 18, 6)
        predicted = predict(rows, [(64, w) for w in word])
        self.assertEqual(predicted[64:len(field.stimulus(word))],
                         probe(4, (30,) + word)[158:])

    def test_field_refusal(self):
        import field
        for record in (lambda t, w: b"", lambda t, w: bytes([8]) * len(field.stimulus(w)),
                       lambda t, w: bytes(len(field.stimulus(w)))):
            result = field.learn(record)
            self.assertNotIn("commands", result)
            self.assertEqual(result["status"], "refused")
        limited = field.learn(lambda t, w: bytes(len(field.stimulus(w))), budget=1)
        self.assertEqual(limited["status"], "inconclusive")
        self.assertNotIn("commands", limited)
        self.assertRaises(field.Dispute, field.consensus, [(1, 6, 15)] * 99 + [(2, 6, 15)])
        self.assertRaises(field.Dispute, field.consensus, [None] * 5 + [(1, 6, 15)] * 5)
        self.assertRaises(ValueError, field.stimulus, (7,))

    def test_sensor(self):
        import sensor
        files = ROOT / "examples/field"
        f = next(sensor.packets(files / "am2302_1mhz.sr"))
        clock = sensor.fit([f])
        self.assertEqual(clock["cut"], 50)
        self.assertEqual(sensor.decode(f, 50).hex(), "02d100eec1")
        self.assertEqual(len(assemble(sensor.responder(clock))), 22)
        for other in sensor.packets(files / "dht11_1mhz.sr"):
            self.assertEqual(sensor.decode(other, 50).hex(), "24001b003f")
        altered = f.copy()
        altered[5] = 75
        self.assertRaises(ValueError, sensor.decode, altered, 50)
        self.assertRaises(ValueError, sensor.fit, [f[:-2]])
        self.assertRaises(ValueError, sensor.fit, [[40] * 86])
