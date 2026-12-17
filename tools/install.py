"""Install experimental Arduino hardware platform into a sketchbook."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"hardware"/"tomrzetd"/"bk7252"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sketchbook",required=True,type=Path)
    p.add_argument("--toolchain",type=Path,help="Directory containing arm-none-eabi-gcc")
    a=p.parse_args()
    exe=".exe" if sys.platform=="win32" else ""
    gcc=(a.toolchain/("arm-none-eabi-gcc"+exe)) if a.toolchain else shutil.which("arm-none-eabi-gcc")
    if not gcc: p.error("Install ARM GNU Toolchain or provide --toolchain PATH_TO_BIN")
    gcc=Path(gcc).resolve()
    for program in ("gcc","g++","ar","objcopy","size"):
        if not (gcc.parent/("arm-none-eabi-"+program+exe)).is_file():
            p.error("Missing ARM tool: "+program)
    subprocess.run([str(gcc),"--version"],check=True)
    dst=a.sketchbook.resolve()/"hardware"/"tomrzetd"/"bk7252"
    if dst.exists(): p.error(f"Existing platform: {dst} (rename it before reinstall)")
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(SOURCE,dst,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    (dst/"platform.local.txt").write_text(
        "compiler.path="+gcc.parent.as_posix()+"/\npython.cmd="+Path(sys.executable).as_posix()+
        "\npython.cmd.windows="+Path(sys.executable).as_posix()+"\n",encoding="utf-8")
    print("Installed:",dst)
    print("Restart Arduino IDE or run arduino-cli board listall")
if __name__=="__main__": main()
