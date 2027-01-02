# SPDX-License-Identifier: MIT
"""Synchronous MicroPython/CPython adapter. Keep request low during reset."""


class Loom:
    def __init__(self, drive_ui, read_uo, polls=10000):
        self.drive, self.read, self.polls = drive_ui, read_uo, polls
        self.phase = 0
        self.drive(0)

    def cmd(self, c, lane=0):
        if lane not in (0, 1) or not 0 <= c < 64:
            raise ValueError("bad command or lane")
        payload = c | lane << 6
        self.drive(self.phase | payload)
        self.phase ^= 128
        self.drive(self.phase | payload)
        for _ in range(self.polls):
            v = self.read()
            if v & 128 == self.phase:
                return self.read() & 127
        raise OSError("host timeout, reset before retry")

    def challenge(self, seed=None):
        """Arm Echo with 12 host choices. Save the returned value for replay."""
        if seed is None:
            import os
            raw = os.urandom(2)
            seed = (raw[0] << 8 | raw[1]) & 4095
        if type(seed) is not int or not 0 <= seed < 4096:
            raise ValueError("expected a 12-bit challenge")
        for payload in (0x7b, 0x20, seed >> 6, seed & 63, 0x55):
            self.cmd(payload & 63, payload >> 6)
        return seed

    def load(self, image, lane=0):
        if len(image) % 3 or not 3 <= len(image) <= 192:
            raise ValueError("expected 1..64 whole words")
        self.cmd(16, lane)
        for i, b in enumerate(image):
            self.cmd(b >> 4, lane)
            self.cmd(b & 15, lane)
            if i % 3 == 2:
                self.cmd(17, lane)
        if self.cmd(52, lane) != len(image) // 3:
            raise OSError("loader rejected image")

    def send(self, b, lane=0):
        if not 0 <= b < 256:
            raise ValueError("expected byte")
        if self.cmd(48, lane) & 4:
            return False
        self.cmd(b >> 4, lane)
        self.cmd(32 | b & 15, lane)
        return True

    def recv(self, lane=0):
        if self.cmd(48, lane) & 2:
            return self.cmd(50, lane) << 4 | self.cmd(51, lane)
        return None

    def start(self, lane=None):
        return self.cmd(20) if lane is None else self.cmd(18, lane)

    def stop(self, lane):
        return self.cmd(19, lane)
