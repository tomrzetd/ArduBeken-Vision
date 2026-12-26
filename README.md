# ArduBeken Vision

Arduino-compatible **experimental** platform for low-cost BK7252U A9 camera boards. Bring discarded hardware back to life, one verified peripheral at a time.

## v0.1.1 — foundations and BK7252N read-only research

| Board marking | Profile | GPIO |
|---|---|---|
| HB6 V1.0D211115 | `tomrzetd:bk7252:hb6_211115` | P4 active-low LED according to upstream; not physically tested here |
| HB6_V1_0D211125 | `tomrzetd:bk7252:hb6_211125` | P4 disabled by default; user must verify before opting in |
| A9 BK7252N (research) | `tomrzetd:bk7252:a9_bk7252n_compile` | Verify only; GPIO and upload disabled; candidate U core, not an N port |

The second revision is **not assumed identical** to the first. A9 cameras may use unrelated chips or PCB revisions. Confirm chip marking, UART pads, flash and board layout before flashing. Stock BK7252N RT-Thread shell reads and a 4 KiB capture by the prototype have been demonstrated; firmware execution, physical flash capacity and full recovery remain unverified.

- ARM968E-S / ARMv5TE bare-metal C/C++ (not Cortex-M, not ESP32).
- Real hardware 1 ms timer interrupt, `millis()`, `delay()`, `setup()`, `loop()`.
- UART1 polling console: `Serial.begin/available/read/write/print/println/flush`.
- `pinMode/digitalRead/digitalWrite` on the explicit LED allowlist only.
- CRC-XIP application builder, full factory-flash backup, app-only UART writer with read-back and CRC checks.
- No Wi-Fi, video, camera sensor, JPEG, microSD, EEPROM, PWM, ADC, `micros()`, interrupts API, Arduino networking libraries, or full Print/Stream compatibility yet.
- Original Arduino-compatible core, selective MIT/BSD upstream components; no proprietary Wi-Fi archive or bootloader binary.

## BK7252N: read-only stock firmware capture

The RT-Thread FAL tool adds validated block parsing, retries, prompt recovery, adaptive chunk splitting, SHA-256 and resumable captures. It never sends flash write/erase commands and is independent of the guarded BK7252U ROM uploader. See [the BK7252N bench plan](docs/BK7252N_BENCH.md) for Windows UCRT64 commands and Arduino **Verify only**. Do not upgrade/interrupt a running prototype capture. FAL capacity is reported by firmware, not a JEDEC measurement; a 2 MiB capture is not necessarily a complete physical backup.

## Installation (Windows 10 x64 / Linux)

Read [docs/INSTALL.md](docs/INSTALL.md) and [docs/FIRST_BOARD.md](docs/FIRST_BOARD.md). Build the SerialEcho sketch first. The hardware platform uses the official ARM GNU compiler and Arduino IDE/CLI; no SDK download or CMake is required for v0.1.

No publicly hosted Boards Manager URL or prebuilt toolchain is published. CI tests run on every push/PR; artifact upload is manual via Actions > Run workflow (requires available GitHub storage quota). Manual sketchbook installation is the initial route. Windows host tests and Linux ARM Arduino cross-build are defined in Actions; physical operation and native Windows Arduino builds are still to be demonstrated.

## Roadmap

1. **v0.1** — prove reset, 115200 UART, timer and LED on real HB6.
2. Probe camera I2C/SCCB, identify sensor, validate power sequencing without guessing pins.
3. Capture JPEG and expose a bounded frame API, then test microSD.
4. Wi-Fi only after license review and a working SDK/HAL path; no unlicensed vendor binary in releases.
5. Arduino-style camera library and optional BudakAlit BN1 / visual-perception integration.

## Attribution

Hardware reverse engineering and selected startup/register code: [Apache02/bk7252-cam](https://github.com/Apache02/bk7252-cam/tree/d38ec6b517f0293a8eb7f3042817a7e586266b51), pinned commit `d38ec6b517f0293a8eb7f3042817a7e586266b51`. See [LICENSES](LICENSES/). UART protocol subset originated with BekenCorp and retains original BSD notices. Original ArduBeken Vision code is not assigned a public license by this PR; maintainer decides distribution terms. Preserve upstream notices in any distributions.

