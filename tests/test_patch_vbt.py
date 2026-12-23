#!/usr/bin/python3
"""Checks lib/patch-vbt.py with a small made-up VBT. Needs no special hardware and changes nothing.
Run: python3 tests/test_patch_vbt.py"""
import importlib.util
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "lib" / "patch-vbt.py"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("patch_vbt", SCRIPT)
pv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pv)


def gpio(number, value):
    return bytes([3, 3, 0, number, value])


SEQUENCES = [
    (10, gpio(1, 1) + pv.delay(10) + b"\0"),
    (1, gpio(0, 1) + pv.delay(1) + gpio(0, 0) + pv.delay(15) + gpio(0, 1) + pv.delay(25) + b"\0"),
    (2, bytes([1, 6, 0, 0x15, 2, 0, 0xE0, 0]) + b"\0"),
    (4, bytes([1, 5, 0, 5, 1, 0, 0x28]) + b"\0"),
    (5, gpio(0, 0) + b"\0"),
    (11, gpio(1, 0) + b"\0"),
]


def make_vbt(sequences=SEQUENCES, panel=0, version=3):
    u32 = lambda n: struct.pack("<I", n)
    data = b"".join(bytes([k]) + u32(len(v)) + v for k, v in sequences) + b"\0"
    body = bytes([0]) + u32(len(data)) + data
    block53 = bytes([version]) + u32(5 + len(body)) + body
    blocks = b"".join(bytes([i]) + struct.pack("<H", len(b)) + b
                      for i, b in ((40, bytes([panel, 0])), (42, b"\x11" * 8), (53, block53), (58, b"\x22" * 8)))
    bdb = b"BIOS_DATA_BLOCK " + struct.pack("<HHH", 249, 22, 22 + len(blocks)) + blocks
    head = b"$VBT TEST".ljust(20) + struct.pack("<HHHBBI", 100, 48, 48 + len(bdb), 0, 0, 48)
    return head.ljust(48, b"\0") + bdb + b"\xff" * 16


class PatchVbt(unittest.TestCase):
    def sequences(self, vbt):
        return dict(pv.read_panel(vbt)[4])

    def test_rebuild_without_changes_is_identical(self):
        vbt = make_vbt()
        self.assertEqual(pv.rebuild(vbt, lambda k, v: v), vbt)

    def test_keep_alive(self):
        new = self.sequences(pv.rebuild(make_vbt(), pv.keep_panel_alive))
        old = dict(SEQUENCES)
        self.assertEqual(new[1], gpio(0, 1) + b"\0")
        for kind in (4, 5, 11):
            self.assertEqual(new[kind], b"\0")
        for kind in (10, 2):
            self.assertEqual(new[kind], old[kind])

    def test_every_variant_keeps_a_valid_structure(self):
        vbt = make_vbt()
        for name, change in pv.VARIANTS.items():
            with self.subTest(name):
                new = pv.rebuild(vbt, change)
                delta = len(new) - len(vbt)
                self.assertNotEqual(new, vbt)
                self.assertEqual(pv.u16(new, 24), pv.u16(vbt, 24) + delta)
                offset = pv.find_blocks(new)[1][58]
                self.assertEqual(new[offset + 3:offset + 11], b"\x22" * 8)

    def test_unsupported_tables_are_refused(self):
        for vbt in (b"nothing" * 10, make_vbt(panel=1), make_vbt(version=2), make_vbt()[:120]):
            with self.assertRaises((pv.Unsupported, struct.error, IndexError)):
                pv.read_panel(vbt)

    def test_unknown_panel_needs_the_flag(self):
        with tempfile.TemporaryDirectory() as d:
            source, out = pathlib.Path(d, "in.bin"), pathlib.Path(d, "out.bin")
            source.write_bytes(make_vbt())
            run = lambda *a: subprocess.run([sys.executable, SCRIPT, source, out, *a], capture_output=True).returncode
            self.assertNotEqual(run(), 0)
            self.assertFalse(out.exists())
            self.assertEqual(run("--untested-panel"), 0)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
