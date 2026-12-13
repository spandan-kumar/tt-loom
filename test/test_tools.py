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
