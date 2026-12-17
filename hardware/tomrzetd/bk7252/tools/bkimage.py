"""BK7252U CRC-XIP image (32 data + 2 CRC bytes; no encryption)."""
import argparse
from pathlib import Path
import subprocess
import tempfile

APP_START = 0x11000
APP_END = 0x132000
LOGICAL_MAX = 0x110000
SECTOR = 4096

def crc16(data):
    crc = 0xffff
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x8005 if crc & 0x8000 else 0)) & 0xffff
    return crc

def validate_entry(raw):
    # The first ARM vector must branch into this application, not into bootloader.
    if len(raw) < 64 or raw[3] != 0xea:
        raise ValueError("Missing ARM application entry vector")
    imm = int.from_bytes(raw[:3], "little")
    if imm & 0x800000:
        imm -= 1 << 24
    if not 0 <= 8 + imm * 4 < len(raw):
        raise ValueError("Application entry outside image")

def pack(raw):
    if not raw or len(raw) > LOGICAL_MAX:
        raise ValueError("Empty image or logical app partition overflow")
    validate_entry(raw)
    out = bytearray()
    for pos in range(0, len(raw), 32):
        block = raw[pos:pos+32].ljust(32, b"\xff")
        out.extend(block)
        out.extend(crc16(block).to_bytes(2, "big"))
    return bytes(out)

def validate(image):
    if not image or len(image) % 34 or len(image) > APP_END-APP_START:
        raise ValueError("Invalid CRC-XIP size / application partition overflow")
    raw = bytearray()
    for pos in range(0, len(image), 34):
        block = image[pos:pos+32]
        if crc16(block) != int.from_bytes(image[pos+32:pos+34], "big"):
            raise ValueError(f"CRC16 mismatch at physical offset {pos:#x}")
        raw.extend(block)
    validate_entry(raw)
    return bytes(raw)

def sectors(image):
    validate(image)
    end = APP_START + ((len(image)+SECTOR-1)//SECTOR)*SECTOR
    if end > APP_END:
        raise ValueError("Erase range outside app")
    for offset in range(0, len(image), SECTOR):
        yield APP_START+offset, image[offset:offset+SECTOR].ljust(SECTOR,b"\xff")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    p = sub.add_parser("pack")
    p.add_argument("--objcopy",required=True)
    p.add_argument("--elf",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    v = sub.add_parser("verify")
    v.add_argument("image",type=Path)
    args=parser.parse_args()
    if args.command=="pack":
        args.output.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as d:
            raw=Path(d)/"app.raw"
            subprocess.run([args.objcopy,"-O","binary",str(args.elf),str(raw)],check=True)
            image=pack(raw.read_bytes())
        args.output.write_bytes(image)
        print(f"CRC-XIP app: {len(image)} physical bytes; upload starts at {APP_START:#x}")
    else:
        raw=validate(args.image.read_bytes())
        print(f"Valid CRC-XIP image, {len(raw)} logical bytes with padding")

if __name__=="__main__":
    main()
