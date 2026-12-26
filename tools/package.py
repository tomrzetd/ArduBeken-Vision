"""Create a manual-install platform archive. No unverified Boards Manager index."""
from pathlib import Path
import zipfile
import hashlib
import argparse
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--output",type=Path,default=root/"dist"/"ardubeken-vision-0.1.1.zip")
a=p.parse_args()
a.output.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(a.output,"w",zipfile.ZIP_DEFLATED) as z:
    for base in ("hardware","tools","LICENSES","docs"):
        for path in sorted((root/base).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix!=".pyc" and path.name!="platform.local.txt":
                z.write(path,path.relative_to(root))
    z.write(root/"README.md","README.md")
print(a.output,hashlib.sha256(a.output.read_bytes()).hexdigest())
