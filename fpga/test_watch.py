# SPDX-License-Identifier: MIT
import io
import unittest

from watch import observe


def clean(i):
    return f"{(i + 166) % 256:02X}/{i // 256} + ---\r\n".encode()


class Watch(unittest.TestCase):
    def setUp(self):
        self.sweep = b"partial\r\n" + b"".join(map(clean, range(1024)))

    def test_rotated(self):
        observe(io.BytesIO(self.sweep[23:] + self.sweep[9:33]), False, lambda _: None)

    def test_challenge(self):
        msgs = []
        replies = clean(0) + b"A7/0 ! 04C\r\n" + b"".join(map(clean, range(2, 34)))
        observe(io.BytesIO(self.sweep + replies), True, msgs.append)
        self.assertIn("tick 76", msgs[-2])

    def test_corruption(self):
        for stream in (b"", self.sweep[:-1], self.sweep.replace(clean(63), clean(62)),
                       self.sweep.replace(clean(0), b"A6/0 ! 050\r\n"),
                       self.sweep.replace(clean(1), b""), self.sweep.replace(b"---", b"000")):
            with self.assertRaises(ValueError):
                observe(io.BytesIO(stream), False, lambda _: None)
        for error in (b"3FF", b"04F", b"050"):
            with self.assertRaises(ValueError):
                observe(io.BytesIO(self.sweep + b"A6/0 ! " + error + b"\r\n"), True, lambda _: None)
