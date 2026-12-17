"""Experimental app-only uploader. Requires verified full 2 MiB backup first."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from bkimage import APP_START, APP_END, SECTOR, sectors
from bkutils.crc32v2 import crc32_ver2

FLASH_SIZE = 2*1024*1024
BOARDS = ("hb6_211115","hb6_211125")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def folder(port, board):
    return Path.home()/".ardubeken"/"backups"/(board+"-"+digest(port.encode())[:12])

def load_backup(path, port, board, require_layout=True):
    meta=json.loads((path/"manifest.json").read_text(encoding="utf-8"))
    data=(path/"factory.bin").read_bytes()
    if (meta.get("port")!=port or meta.get("board")!=board or
        (require_layout and meta.get("layout")!="a9-standard-2m") or meta.get("size")!=FLASH_SIZE or
        len(data)!=FLASH_SIZE or digest(data)!=meta.get("sha256") or
        crc32_ver2(0xffffffff,data)!=meta.get("crc32")):
        raise ValueError("Backup mismatch/corruption; upload refused")
    return data,meta

class Session:
    def __init__(self, port):
        # Import only on hardware use; packaging and tests need no serial driver.
        from bkutils.boot_intf import CBootIntf
        from bkutils import boot_protocol as proto
        self.proto=proto
        self.dev=CBootIntf(port,115200,0.001)
    def __enter__(self):
        print("Reset/power-cycle camera now if requested. Waiting for bootloader...",flush=True)
        try:
            until=time.monotonic()+20
            while time.monotonic()<until:
                if self.dev.LinkCheck():
                    self.dev.Drain()
                    return self
                time.sleep(.01)
            raise RuntimeError("Bootloader link failed. No flash written.")
        except BaseException:
            self.dev.ser.close()
            raise
    def __exit__(self,*args):
        self.dev.ser.close()
    def flash_id(self):
        mid=self.dev.GetFlashMID()
        # JEDEC capacity code 0x15 = 2 MiB. Other sizes/layouts are not supported.
        if not mid or (mid>>16)&0xff != 0x15:
            raise RuntimeError(f"Unsupported/unconfirmed flash ID {mid:#x}; no write")
        return mid
    def read(self, addr):
        p=self.proto
        n=p.CalcRxLength_FlashRead4K()
        b=self.dev.Start_Cmd(p.BuildCmd_FlashRead4K(addr),n,5)
        if len(b or b"")!=n or not p.CheckRespond_FlashRead4K(b,addr)[0] or b[10]!=0 or int.from_bytes(b[11:15],"little")!=addr:
            raise RuntimeError(f"Read rejected at {addr:#x}")
        return bytes(b[15:])
    def verify_crc(self, data, start=0):
        expected=crc32_ver2(0xffffffff,data)
        ok,actual=self.dev.ReadCRC(start,start+len(data)-1,45)
        if not ok or expected!=actual:
            raise RuntimeError("Bootloader CRC32 mismatch")
        return expected
    def write(self, addr, data):
        if addr%SECTOR or not APP_START<=addr<=APP_END-SECTOR or len(data)!=SECTOR:
            raise ValueError("Forbidden write address/size")
        p=self.proto
        # 4K erase only; no chip erase, unlock, or bootloader update.
        if not self.dev.EraseBlock(0x20,addr):
            raise RuntimeError(f"Erase failed at {addr:#x}")
        if self.read(addr)!=b"\xff"*SECTOR:
            raise RuntimeError(f"Erase read-back failed at {addr:#x}")
        n=p.CalcRxLength_FlashWrite4K()
        b=self.dev.Start_Cmd(p.BuildCmd_FlashWrite4K(addr,data),n,5)
        if len(b or b"")!=n or not p.CheckRespond_FlashWrite4K(b,addr)[0] or b[10]!=0 or int.from_bytes(b[11:15],"little")!=addr:
            raise RuntimeError(f"Write failed at {addr:#x}")
        if self.read(addr)!=data:
            raise RuntimeError(f"Write read-back mismatch at {addr:#x}")
    def reboot(self):
        self.dev.SendReboot()

def make_backup(session,path,port,board):
    mid=session.flash_id()
    data=bytearray()
    for addr in range(0,FLASH_SIZE,SECTOR):
        block=session.read(addr)
        if len(block)!=SECTOR:
            raise RuntimeError("Incomplete backup")
        data.extend(block)
        if addr%(128*1024)==0: print(f"Backup {addr:#x}/{FLASH_SIZE:#x}",flush=True)
    crc=session.verify_crc(data)
    if data[:SECTOR] in (b"\xff"*SECTOR,b"\x00"*SECTOR):
        raise RuntimeError("Blank bootloader; refusing backup")
    path.mkdir(parents=True,exist_ok=False)
    (path/"factory.bin").write_bytes(data)
    meta={"port":port,"board":board,"layout":"unverified","size":len(data),
          "flash_id":mid,"sha256":digest(data),"crc32":crc}
    (path/"manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(f"Backup verified: {path}",flush=True)
    session.reboot()

def upload(session,image,backup,meta):
    chunks=list(sectors(image)) # Entire image prevalidated before the first erase.
    if session.flash_id()!=meta["flash_id"]:
        raise RuntimeError("Flash ID differs from factory backup")
    # Confirm untouched bootloader region matches backup. This isn't a unique chip ID.
    for addr in range(0,APP_START,SECTOR):
        if session.read(addr)!=backup[addr:addr+SECTOR]:
            raise RuntimeError("Bootloader differs from backup; no write")
    for index,(addr,data) in enumerate(chunks,1):
        session.write(addr,data)
        print(f"Verified sector {index}/{len(chunks)} @ {addr:#x}",flush=True)
    session.verify_crc(b"".join(data for _,data in chunks),APP_START)
    session.reboot()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for command in ("backup","authorize-upload","upload"):
        p=sub.add_parser(command)
        p.add_argument("--port",required=True)
        p.add_argument("--board",choices=BOARDS,required=True)
        p.add_argument("--backup-dir",type=Path)
        if command=="authorize-upload":
            p.add_argument("--confirm-layout",action="store_true",
                           help="I verified this board uses the standard A9 2MiB partition")
        elif command=="upload":
            p.add_argument("--image",type=Path,required=True)
    a=parser.parse_args()
    path=a.backup_dir or folder(a.port,a.board)
    try:
        if a.command=="backup":
            if path.exists(): raise ValueError("Backup directory already exists; never overwrite factory dump")
            with Session(a.port) as s: make_backup(s,path,a.port,a.board)
        elif a.command=="authorize-upload":
            if not a.confirm_layout: raise ValueError("Verify partition layout before authorizing upload")
            _,meta=load_backup(path,a.port,a.board,require_layout=False)
            meta["layout"]="a9-standard-2m"
            temp=path/"manifest.tmp"
            temp.write_text(json.dumps(meta,indent=2),encoding="utf-8")
            temp.replace(path/"manifest.json")
            print("App-only upload authorized for this backup; connect the same physical board")
        else:
            image=a.image.read_bytes()
            list(sectors(image))
            backup,meta=load_backup(path,a.port,a.board)
            with Session(a.port) as s: upload(s,image,backup,meta)
    except (OSError,ValueError,RuntimeError) as e:
        print(f"STOP: {e}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__": sys.exit(main())
