import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "hardware/tomrzetd/bk7252/tools"
sys.path.insert(0, str(TOOLS))
import fal_dump as fal
import bktool


def response(addr=0, size=64, relative=False):
    data = bytes((addr+i) % 251 for i in range(size))
    base = 0 if relative else addr
    raw = f"Read data success. Start from 0x{addr:08X}, size is {size}. The data is:\r\n".encode()
    raw += b"Offset (h) 00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F\r\n"
    for i in range(0, size, 16):
        raw += f"[{base+i:08X}] {data[i:i+16].hex(' ').upper()} ................\r\n".encode()
    return raw, data


class ParserTests(unittest.TestCase):
    def test_absolute_relative(self):
        for relative in (True, False):
            raw, data = response(1024, 256, relative)
            self.assertEqual(fal.parse_block(raw, 1024, 256), data)

    def test_reject_interleaved_and_missing(self):
        raw, _ = response()
        marker = b"30 31 32"
        self.assertIn(marker, raw)
        split = raw.replace(marker, b"30 3[I/2026] video\r\n1 32", 1)
        duplicate = raw.replace(b"[00000030]", b"[00000020]")
        truncated = raw[:raw.index(b"[00000030]")]
        for broken in (split, duplicate, truncated, raw+raw):
            with self.assertRaises(ValueError):
                fal.parse_block(broken, 0, 64)
        with self.assertRaises(ValueError):
            fal.parse_block(raw, 64, 64)

    def test_accept_noise_between_rows(self):
        raw, data = response()
        noisy = raw.replace(b"[00000020]", b"jpeg fps 5\r\n[00000020]")
        self.assertEqual(fal.parse_block(noisy, 0, 64), data)


class WireTests(unittest.TestCase):
    def test_completed_damaged_header_detected(self):
        port = Mock()
        port.in_waiting = 128
        port.read.return_value = b"fal read 0 64\r\ngarbled\r\nmsh />"
        shell = fal.Shell(port)
        with self.assertRaises(ValueError):
            shell._collect("fal read 0 64", fal.HEADER)
        port.write.assert_called_once_with(b"fal read 0 64\r")

    def test_complete_response(self):
        raw, expected = response()
        port = Mock()
        port.in_waiting = len(raw)
        port.read.return_value = b"msh />fal read 0 64\r\n" + raw + b"msh />"
        shell = fal.Shell(port)
        shell.reported = 4096
        self.assertEqual(shell.read(0, 64), expected)
        port.write.assert_called_once_with(b"fal read 0 64\r")


class RetryTests(unittest.TestCase):
    def test_bad_header_and_timeout(self):
        raw, expected = response()
        shell = fal.Shell(None, retries=3)
        shell.reported = 4096
        shell._collect = Mock(side_effect=[b"garbled", TimeoutError(), raw])
        shell.connect = Mock(return_value=4096)
        self.assertEqual(shell.read(0, 64), expected)
        self.assertEqual(shell.retry_count, 2)
        shell.connect.assert_called_once()

    def test_split(self):
        left, a = response(0, 64)
        right, b = response(64, 64)
        shell = fal.Shell(None, retries=1)
        shell.reported = 4096
        shell._collect = Mock(side_effect=[b"bad", left, right])
        self.assertEqual(shell.read(0, 128), a+b)

    def test_bad_resync_aborts(self):
        shell = fal.Shell(None, retries=8)
        shell.reported = 4096
        shell._collect = Mock(side_effect=TimeoutError)
        shell.connect = Mock(side_effect=RuntimeError("no prompt"))
        with self.assertRaises(RuntimeError):
            shell.read(0, 64)
        self.assertEqual(shell._collect.call_count, 1)


class FakeShell:
    retry_count = recovery_count = 0
    def __init__(self, fail_at=None):
        self.data = bytes(i % 251 for i in range(4096))
        self.fail_at = fail_at
    def connect(self):
        return len(self.data)
    def read(self, addr, size):
        if addr == self.fail_at:
            raise RuntimeError("simulated disconnect")
        return self.data[addr:addr+size]


class CaptureTests(unittest.TestCase):
    def test_resume_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"capture.bin"
            shell = FakeShell(fail_at=128)
            with self.assertRaises(RuntimeError):
                fal.capture(shell, path, "COM8", 115200, 256, 64)
            part = path.with_name(path.name+".part")
            self.assertEqual(part.stat().st_size, 128)
            meta = path.with_name(path.name+".fal.json")
            self.assertFalse(json.loads(meta.read_text())["upload_authorized"])
            with self.assertRaises(ValueError):
                fal.capture(FakeShell(), path, "COM9", 115200, 256, 64)
            self.assertEqual(fal.capture(FakeShell(), path, "COM8", 115200, 256, 64),
                             fal.digest(shell.data[:256]))
            self.assertEqual(path.read_bytes(), shell.data[:256])
            self.assertFalse(part.exists())
            self.assertEqual(json.loads(meta.read_text())["state"], "complete")
            with self.assertRaises(ValueError):
                fal.capture(FakeShell(), path, "COM8", 115200, 256, 64)

    def test_double_read_mismatch(self):
        class Changing(FakeShell):
            def __init__(self):
                super().__init__()
                self.n = 0
            def read(self, addr, size):
                data = super().read(addr, size)
                if addr == 64:
                    self.n += 1
                    if self.n == 2:
                        return b"X"+data[1:]
                return data
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"capture.bin"
            with self.assertRaises(RuntimeError):
                fal.capture(Changing(), p, "COM8", 115200, 128, 64, True)
            self.assertEqual((Path(d)/"capture.bin.part").stat().st_size, 64)
            self.assertFalse(p.exists())

    def test_compile_only_guard(self):
        self.assertNotIn("a9_bk7252n_compile", bktool.BOARDS)
        boards = (TOOLS.parent/"boards.txt").read_text()
        platform = (TOOLS.parent/"platform.txt").read_text()
        self.assertIn("a9_bk7252n_compile.upload.tool=compile_only", boards)
        self.assertIn("tools.compile_only.upload.pattern=", platform)
        r = subprocess.run([sys.executable, str(TOOLS/"refuse_upload.py")],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Upload disabled", r.stderr)


if __name__ == "__main__":
    unittest.main()
