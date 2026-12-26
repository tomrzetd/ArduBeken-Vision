# BK7252N A9 bench plan (RT-Thread capture + Arduino Verify)

This is a **research** profile, not verified firmware support or a recovery guarantee.
A9 is a product family, not a PCB or SoC identifier. The BK7252U core and standard
2 MiB HB6 image layout in this repository are a build candidate only for BK7252N.
No N startup, linker layout, clock tree, UART mux, GPIO, camera or flash writer has
been verified. Do not try the existing BK7252U uploader on this board.

## Bench observations

One owner-operated BK7252N A9 returned RT-Thread 3.1.0, Beken SDK 3.0.76,
PAS6175 sensor, `beken_onchip` and `beken_onchip_crc` FAL devices with a software
reported length of 0x400000. `fal read 0 64` and `fal read 0 256` succeeded on the
stock serial shell at 115200 baud. A prototype dumper captured 4 KiB using 1024-byte
blocks with retries. Video/audio logs were observed splitting hex bytes; malformed
rows must be rejected, not reconstructed. A larger capture was still in progress
when this update was prepared. This is not confirmation of a 4 MiB physical flash.
Do not assume this exact PCB is the previously profiled HB6 revision.

## 1. Read-only capture and independent comparison

Use your own board, appropriate power, confirmed compatible TTL voltage and
only TX/RX/GND. Close other serial programs. The camera must already be awake
at the RT-Thread `msh />` prompt. Do not connect a vendor bootloader flasher
while the shell dumper is active. No log-suppression, reset, erase, write,
or configuration commands are sent by this tool.

From the repository root (Windows MSYS2 UCRT64; use python3 on Linux):

```bash
py -3 -m pip install -r hardware/tomrzetd/bk7252/tools/requirements.txt
py -3 hardware/tomrzetd/bk7252/tools/fal_dump.py COM8 A9-fal-test.bin --size 0x1000 --chunk 1024
py -3 hardware/tomrzetd/bk7252/tools/fal_dump.py COM8 A9-fal-pass1.bin --size 0x200000 --chunk 1024
py -3 hardware/tomrzetd/bk7252/tools/fal_dump.py COM8 A9-fal-pass2.bin --size 0x200000 --chunk 1024
sha256sum A9-fal-pass1.bin A9-fal-pass2.bin
cmp A9-fal-pass1.bin A9-fal-pass2.bin
```

The example captures the first 2 MiB, **not necessarily the full physical
device**. A 4 MiB FAL-reported length may be a generic configuration; an
independent physical flash ID/capacity check, non-mirrored readback and recovery
path are required. If 4 MiB is confirmed appropriate, use a fresh output with
`--size 0x400000` and verify independently. Preserve raw FAL bytes, including
CRC fields if present. Don't use `beken_onchip_crc` as a substitute for the
raw device.

The tool writes only fully validated blocks into an `.part` file and creates an
associated `.fal.json` manifest. Restart with exactly the same parameters to
resume; it re-probes FAL and compares the first and last saved blocks. A previous
standalone prototype's partial file lacks this manifest; finish with that
prototype or start a fresh output with this tool. Never run both against COM8
simultaneously. Optional `--double-read` compares each block, at extra cost.
Repeated malformed output triggers smaller reads; timeout triggers a new prompt
and FAL device check. If shell recovery fails, stop and wake the board manually.

Matching hashes/bytes between two captures give confidence in the captured range,
not proof of a restorable entire physical flash. Live configuration sectors may
change between reads; investigate differences rather than masking them. Keep
binary and manifests private/offline (may contain credentials, MAC and calibration).
The manifest is intentionally **not** the ROM uploader's `manifest.json` and
cannot authorize an upload. No FAL flash writer is provided.

## 2. Arduino build only (no connection or upload required)

Use the ARM GNU bare-metal toolchain, not a Cortex-only compiler. In UCRT64:

```bash
arm-none-eabi-gcc --version
arm-none-eabi-gcc -mcpu=arm968e-s -marm -print-multi-directory
arm-none-eabi-gcc -print-file-name=nano.specs
arm-none-eabi-gcc -print-file-name=nosys.specs
SKETCHBOOK="$(cygpath -u "$USERPROFILE")/Documents/Arduino"
py -3 tools/install.py --sketchbook "$(cygpath -w "$SKETCHBOOK")"
```

Replace the sketchbook with the actual Arduino IDE Preferences path. If the
platform was already installed, close IDE and rename the old platform folder
before reinstalling, or use a separate sketchbook directory. If ARM tools are
not on PATH, use `--toolchain "C:/actual/path/bin"`.

Restart Arduino IDE. Select **ArduBeken Vision > A9 BK7252N (research - VERIFY
ONLY)**. Open `File > Examples > ArduBekenBasics > SerialEcho`; click **Verify**
(checkmark), not Upload. CLI alternative:

```bash
arduino-cli board listall
arduino-cli compile --fqbn tomrzetd:bk7252:a9_bk7252n_compile --build-path build-n-serial hardware/tomrzetd/bk7252/libraries/ArduBekenBasics/examples/SerialEcho
py -3 hardware/tomrzetd/bk7252/tools/bkimage.py verify build-n-serial/SerialEcho.ino.bin
arm-none-eabi-readelf -h build-n-serial/SerialEcho.ino.elf
arm-none-eabi-objdump -h build-n-serial/SerialEcho.ino.elf
```

Expected: an ARM ELF and a CRC-XIP candidate image using the **existing U** linker
assumptions; the CRC verifier only confirms the package format. A successful
build is NOT evidence that the N hardware can boot this image. The profile
disables sketch GPIO and uses a dedicated refusing upload command; the existing
`bktool.py` also rejects its board ID. Never pass the image to another flash tool.
The Blink example can compile, but must not be flashed or treated as an identified
LED pin.

## 3. Gates for a real first firmware run

| Gate | Evidence required | Next experiment |
|---|---|---|
| Capture | Two consistent reads, physical capacity, all required ranges archived | Inspect raw image and partition map offline |
| Recovery | Confirm exact download UART/pads/voltage, real reset, read-only vendor handshake, independent JEDEC + ROM CRC read, matching full ROM backup and a documented recovery procedure for this board | No erase yet; do not rely on a shell after replacing the app |
| N hardware port | Confirm vector and CRC-XIP layout, flash mapping, RAM/stack, clocks, watchdog, UART register/pinmux on BK7252N | Implement N-specific core/startup and validate build; use a proven RAM-load mechanism only if available |
| First execution | Independently verified rollback and safe compatible load method (prefer temporary RAM execution if actually supported) | UART hello + echo at 115200, 1-second millis ticks, no sketch GPIO |
| GPIO | Measure actual LED connection and I/O voltage, verify mux and active polarity | Blink on confirmed pin only, 500 ms on/off; never sweep unknown pins |
| Camera | Identify sensor, safe I2C/SCCB mapping and power sequencing | Read sensor ID then JPEG still capture, bounded buffer |
| Runtime | Stable timing/peripherals | Blockly/BN1, then local networking and optional Telegram |

Do not use generic OTA, FAL erase/write/bench, or the current app-only ROM writer
to try an unverified BK7252N image. A verified backup alone is not a verified
restore path. Keep the original bootloader, RF and device configuration intact.
