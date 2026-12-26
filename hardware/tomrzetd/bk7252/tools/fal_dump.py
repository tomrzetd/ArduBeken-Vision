#!/usr/bin/env python3
"""Read-only RT-Thread FAL capture via an already-running local serial shell."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

PROMPT = re.compile(rb"msh [^\r\n>]*>")
PROBE = re.compile(rb"Probed a flash device\s*\|\s*beken_onchip\s*\|\s*addr:\s*(\d+)\s*\|\s*len:\s*(\d+)")
HEADER = re.compile(rb"Read data success\. Start from 0x([0-9a-f]+), size is (\d+)\.", re.I)
ROW = re.compile(rb"\[([0-9A-Fa-f]{8})\][ \t]+((?:[0-9A-Fa-f]{2}[ \t]+){16})")
CHUNKS = (64, 128, 256, 512, 1024, 2048, 4096)
MAX_RESPONSE = 512 * 1024


def parse_block(raw, addr, size):
    """Require one matching header, complete ordered rows, and exact length."""
    headers = list(HEADER.finditer(raw))
    if len(headers) != 1 or (int(headers[0][1], 16), int(headers[0][2])) != (addr, size):
        raise ValueError("missing, duplicate, or mismatched read header")
    rows = list(ROW.finditer(raw, headers[0].end()))
    if len(rows) != size // 16:
        raise ValueError(f"expected {size//16} rows, received {len(rows)}")
    base = int(rows[0][1], 16)
    if base not in (0, addr):
        raise ValueError("unexpected first row address")
    out = bytearray()
    for i, row in enumerate(rows):
        if int(row[1], 16) != base + i * 16:
            raise ValueError("missing, repeated, or out-of-order row")
        out.extend(bytes.fromhex(row[2].decode("ascii")))
    if len(out) != size:
        raise ValueError("wrong response byte count")
    return bytes(out)


class Shell:
    def __init__(self, port, timeout=15, retries=8):
        self.port = port
        self.timeout = timeout
        self.retries = retries
        self.reported = None
        self.retry_count = 0
        self.recovery_count = 0

    def _collect(self, command, marker):
        wire = command.encode("ascii")
        self.port.write(wire + b"\r")
        raw = bytearray()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            raw.extend(self.port.read(self.port.in_waiting or 1))
            found = marker.search(raw)
            # An echoed command followed by a prompt without a usable response
            # is a completed but damaged transaction, not a 15-second timeout.
            echo = raw.find(wire)
            after = found.end() if found else echo + len(wire) if echo >= 0 else None
            if after is not None:
                prompt = PROMPT.search(raw, after)
                if prompt:
                    if not found:
                        raise ValueError("shell returned without a valid response header")
                    return bytes(raw[:prompt.start()])
            if len(raw) > MAX_RESPONSE:
                raise RuntimeError("serial response exceeds safety limit")
        raise TimeoutError(f"no complete response: {command}")

    def _sync(self):
        self.port.reset_input_buffer()
        self.port.write(b"\r")
        raw = bytearray()
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            raw.extend(self.port.read(self.port.in_waiting or 1))
            if PROMPT.search(raw):
                return
            if len(raw) > MAX_RESPONSE:
                break
        raise RuntimeError("No msh prompt. Wake board and close other terminals; no write attempted.")

    def connect(self):
        self._sync()
        raw = self._collect("fal probe beken_onchip", PROBE)
        m = PROBE.search(raw)
        if not m or int(m[1]) != 0 or int(m[2]) <= 0:
            raise RuntimeError("unexpected FAL device/base/size")
        reported = int(m[2])
        if self.reported is not None and self.reported != reported:
            raise RuntimeError("FAL reported capacity changed after reconnect")
        self.reported = reported
        return reported

    def read(self, addr, size):
        if size not in CHUNKS or addr < 0 or self.reported is None or addr + size > self.reported:
            raise ValueError("read outside requested FAL device / invalid block")
        for attempt in range(self.retries):
            try:
                raw = self._collect(f"fal read {addr} {size}", HEADER)
                return parse_block(raw, addr, size)
            except ValueError as exc:
                self.retry_count += 1
                print(f"Retry {attempt+1}/{self.retries} @ 0x{addr:08X}: {exc}", flush=True)
            except TimeoutError:
                self.retry_count += 1
                self.recovery_count += 1
                print(f"Timeout @ 0x{addr:08X}; re-probe shell", flush=True)
                # Do not send another read unless prompt and device are verified.
                self.connect()
            time.sleep(0.05)
        if size > CHUNKS[0]:
            half = size // 2
            print(f"Split @ 0x{addr:08X}: {size} -> {half}+{half}", flush=True)
            return self.read(addr, half) + self.read(addr + half, half)
        raise RuntimeError(f"Read failed @ 0x{addr:08X}; partial intact")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_meta(path, meta):
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def capture(shell, output, port, baud, size, chunk, double_read=False):
    # FAL's reported capacity is a software limit, not JEDEC identification.
    reported = shell.connect()
    if size <= 0 or size > reported or chunk not in CHUNKS or size % chunk:
        raise ValueError("size must be a positive multiple of chunk within FAL capacity")
    part = output.with_name(output.name + ".part")
    metadata = output.with_name(output.name + ".fal.json")
    if output.exists():
        raise ValueError("output exists; choose another filename (never overwrite backup)")
    if part.exists() != metadata.exists():
        raise ValueError("partial/manifest mismatch; preserve old files and choose another name")
    print(f"FAL reports {reported:,} bytes; requested {size:,} bytes", flush=True)

    first = shell.read(0, chunk)
    if shell.read(0, chunk) != first:
        raise RuntimeError("first block is not repeatable")
    expected = {"format": "ardubeken-fal-v1", "device": "beken_onchip",
                "port": port, "baud": baud, "reported_size": reported,
                "size": size, "chunk": chunk, "double_read": double_read,
                "first_block_sha256": digest(first), "upload_authorized": False}
    offset = 0
    if part.exists():
        old = json.loads(metadata.read_text(encoding="utf-8"))
        if any(old.get(k) != v for k, v in expected.items()) or old.get("state") != "partial":
            raise ValueError("resume settings/first block differ; use new output")
        offset = part.stat().st_size
        if offset > size or offset % chunk:
            raise ValueError("partial length invalid; preserve and investigate")
        if offset:
            with part.open("rb") as f:
                if f.read(chunk) != first:
                    raise ValueError("resume first block mismatch")
                f.seek(offset - chunk)
                if f.read(chunk) != shell.read(offset - chunk, chunk):
                    raise ValueError("resume last block mismatch")
        print(f"Resuming at 0x{offset:08X}", flush=True)
    else:
        # Exclusive new output; no legacy .part adoption or implicit replacement.
        with part.open("xb"):
            pass
        write_meta(metadata, dict(expected, state="partial"))

    start = time.monotonic()
    initial = offset
    with part.open("ab") as f:
        while offset < size:
            data = shell.read(offset, chunk)
            if double_read and shell.read(offset, chunk) != data:
                raise RuntimeError(f"independent reads differ @ 0x{offset:08X}; partial intact")
            f.write(data)
            f.flush()
            offset += len(data)
            if offset % (16 * 1024) == 0 or offset == size:
                os.fsync(f.fileno())
                rate = (offset-initial)/max(time.monotonic()-start, 0.001)
                print(f"{offset:,}/{size:,} ({offset/size:.1%}) {rate:.0f} B/s", flush=True)
        os.fsync(f.fileno())
    if part.stat().st_size != size or shell.read(0, chunk) != first:
        raise RuntimeError("final size/first block mismatch; partial intact")
    checksum = file_digest(part)
    if output.exists():
        raise ValueError("output appeared during capture; no replacement")
    part.rename(output)
    write_meta(metadata, dict(expected, state="complete", sha256=checksum,
                              retries_this_session=shell.retry_count,
                              recoveries_this_session=shell.recovery_count))
    print(f"Saved: {output}\nSHA256: {checksum}\nFAL capture only; not an authorized ROM backup.")
    return checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("output", type=Path)
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--size", type=lambda x: int(x, 0), required=True)
    parser.add_argument("--chunk", type=int, default=1024, choices=CHUNKS)
    parser.add_argument("--retries", type=int, default=8, choices=range(1, 21), metavar="1..20")
    parser.add_argument("--double-read", action="store_true", help="compare two reads per block before saving")
    a = parser.parse_args()
    if a.size <= 0 or a.size % a.chunk:
        parser.error("size must be positive and a multiple of chunk")
    if a.output.exists():
        parser.error("output already exists")
    try:
        import serial
        with serial.Serial(a.port, a.baud, timeout=.2, write_timeout=3,
                           xonxoff=False, rtscts=False, dsrdtr=False) as serial_port:
            capture(Shell(serial_port, retries=a.retries), a.output, a.port,
                    a.baud, a.size, a.chunk, a.double_read)
    except (Exception, KeyboardInterrupt) as exc:
        print(f"STOP: {exc}\nCompleted blocks remain in .part if capture started.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
