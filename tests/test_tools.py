import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"hardware/tomrzetd/bk7252/tools"))
import bkimage as image
import bktool as tool

def app(n=65):
    # ARM branch from 0 to 8 + 0*4.
    return b"\0\0\0\xea"+bytes(n-4)

class ImageTests(unittest.TestCase):
    def test_crc(self):
        self.assertEqual(image.crc16(b"123456789"),0xaee7)
    def test_roundtrip(self):
        raw=app()
        packed=image.pack(raw)
        self.assertEqual(len(packed),102)
        self.assertEqual(image.validate(packed),raw.ljust(96,b"\xff"))
        self.assertEqual(list(image.sectors(packed)),[(image.APP_START,packed.ljust(4096,b"\xff"))])
    def test_corrupt(self):
        p=bytearray(image.pack(app()))
        p[12]^=1
        for invalid in (p,b"",b"raw",b"\xff"*34):
            with self.assertRaises(ValueError): list(image.sectors(invalid))
    def test_partition_exact(self):
        p=image.pack(app(image.LOGICAL_MAX))
        self.assertEqual(len(p),image.APP_END-image.APP_START)
        self.assertEqual(list(image.sectors(p))[-1][0]+image.SECTOR,image.APP_END)
        with self.assertRaises(ValueError): image.pack(app(image.LOGICAL_MAX+1))
        with self.assertRaises(ValueError): image.pack(b"\xff"*64)
    def test_missing_backup(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(OSError): tool.load_backup(Path(d),"COM7","hb6_211125")

    def test_authorization_gate(self):
        data=b"\x17"*tool.FLASH_SIZE
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            (path/"factory.bin").write_bytes(data)
            meta={"port":"COM7","board":"hb6_211125","layout":"unverified","size":len(data),
                  "sha256":tool.digest(data),"crc32":tool.crc32_ver2(0xffffffff,data)}
            (path/"manifest.json").write_text(json.dumps(meta),encoding="utf-8")
            with self.assertRaises(ValueError): tool.load_backup(path,"COM7","hb6_211125")
            self.assertEqual(tool.load_backup(path,"COM7","hb6_211125",require_layout=False)[0],data)
            meta["layout"]="a9-standard-2m"
            (path/"manifest.json").write_text(json.dumps(meta),encoding="utf-8")
            self.assertEqual(tool.load_backup(path,"COM7","hb6_211125")[0],data)

class FakeSession:
    def __init__(self,data,mid):
        self.data=bytearray(data); self.mid=mid; self.writes=[]; self.rebooted=False
    def flash_id(self): return self.mid
    def read(self,addr): return bytes(self.data[addr:addr+image.SECTOR])
    def write(self,addr,data):
        self.writes.append(addr); self.data[addr:addr+len(data)]=data
    def verify_crc(self,data,start=0):
        assert bytes(self.data[start:start+len(data)])==data
    def reboot(self): self.rebooted=True

class UploadTests(unittest.TestCase):
    def setUp(self):
        self.backup=b"\x17"*tool.FLASH_SIZE
        self.meta={"flash_id":0x15701c}
        self.packed=image.pack(app(8000))
    def test_only_app(self):
        s=FakeSession(self.backup,self.meta["flash_id"])
        tool.upload(s,self.packed,self.backup,self.meta)
        self.assertTrue(s.rebooted)
        self.assertTrue(all(image.APP_START<=a<image.APP_END for a in s.writes))
        self.assertEqual(s.data[:image.APP_START],self.backup[:image.APP_START])
        self.assertEqual(s.data[image.APP_END:],self.backup[image.APP_END:])
    def test_wrong_flash(self):
        s=FakeSession(self.backup,0x153021)
        with self.assertRaises(RuntimeError): tool.upload(s,self.packed,self.backup,self.meta)
        self.assertEqual(s.writes,[])
    def test_wrong_bootloader(self):
        s=FakeSession(self.backup,self.meta["flash_id"]); s.data[0]=1
        with self.assertRaises(RuntimeError): tool.upload(s,self.packed,self.backup,self.meta)
        self.assertEqual(s.writes,[])
    def test_invalid_payload(self):
        s=FakeSession(self.backup,self.meta["flash_id"])
        with self.assertRaises(ValueError): tool.upload(s,b"\0",self.backup,self.meta)
        self.assertEqual(s.writes,[])
if __name__=="__main__": unittest.main()
