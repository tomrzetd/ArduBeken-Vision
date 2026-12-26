# Install / Build v0.1.1

For BK7252N, use the [separate research/Verify-only procedure](BK7252N_BENCH.md). The HB6 upload workflow below is not an N recovery or flash procedure.

## Prerequisites

- Arduino IDE 2.x or Arduino CLI; Arduino IDE already includes a CLI instance.
- Python 3.9+ (Windows: enable PATH, or use `py -3`); install pyserial for hardware operations.
- ARM GNU Toolchain **arm-none-eabi** (bare-metal), including gcc, g++, ar, objcopy, size, newlib, nano.specs and nosys.specs. Do not use arm-linux-gnueabi or a Cortex-M-only SDK. Choose an ARM GNU release that supports ARM968E-S (ARMv5TE).
- 3.3 V UART adapter; not a 5 V TTL adapter. The camera has its own suitable power source.

## Windows Command Prompt

```bat
cd C:\Emod
git clone https://github.com/tomrzetd/ArduBeken-Vision.git
cd ArduBeken-Vision
py -3 -m pip install -r hardware\tomrzetd\bk7252\tools\requirements.txt
arm-none-eabi-gcc --version
py -3 tools\install.py --sketchbook "%USERPROFILE%\Documents\Arduino" --toolchain "C:\path\to\arm-gnu-toolchain\bin"
```

Replace sketchbook with Arduino IDE Preferences > Sketchbook location, and the compiler path with the actual installed folder. Omit `--toolchain` if ARM tools are on PATH. Restart IDE. Select ArduBeken Vision > HB6 V1.0D211125 (experimental); keep LED GPIO permission Disabled.

## Linux

```sh
sudo apt-get install gcc-arm-none-eabi libnewlib-arm-none-eabi
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r hardware/tomrzetd/bk7252/tools/requirements.txt
python tools/install.py --sketchbook "$HOME/Arduino"
```

For Arduino CLI, configure the same sketchbook (e.g. `arduino-cli config set directories.user "$HOME/Arduino"`). IDE/CLI must use the same sketchbook. Installer refuses to overwrite an existing platform; rename/delete the old installed version deliberately, then rerun.

## Build only (no connected board required)

```sh
arduino-cli board listall
arduino-cli compile --fqbn tomrzetd:bk7252:hb6_211125:led=off --build-path build hardware/tomrzetd/bk7252/libraries/ArduBekenBasics/examples/SerialEcho
python hardware/tomrzetd/bk7252/tools/bkimage.py verify build/SerialEcho.ino.bin
```

The .elf and map are diagnostics; .bin is CRC-XIP **application only**, never at physical address zero. Do not use other flashers or upload until the first-board procedure is complete. Host package: `python tools/package.py` creates a ZIP of the manual platform installer, not a Boards Manager release.

