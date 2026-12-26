# First real board — HB6_V1_0D211125

**BK7252U/HB6 candidate only.** For BK7252N, use the [read-only FAL and Verify-only bench plan](BK7252N_BENCH.md). Do not treat a FAL capture as ROM-upload authorization.

1. Photograph both PCB sides, read exact SoC, inspect camera flex and flash identification. Verify GND, UART1 TX/RX pads and voltage with a meter/logic probe; do not assume test pads or USB D+/D- are UART. Note the upstream 211115 profile describes UART1 P10/P11 and LED P4 active-low; physical connection and LED assignment of 211125 remain unverified.
2. Connect 3.3 V TTL RX↔TX, GND↔GND. Use suitable board power; do not feed 5 V to GPIO or externally power a connected battery. Keep camera sensor wiring untouched.
3. Record stock boot log at 115200 8N1. Close terminal before invoking uploader. Later verify stock bootloader/partition map using the backup and upstream [partitions.md](https://github.com/Apache02/bk7252-cam/blob/d38ec6b517f0293a8eb7f3042817a7e586266b51/docs/partitions.md). If not proven, stop after read-only investigation; do not flash.
4. Full backup (read only; allowed before confirming partition layout): from repo root, with Python and pyserial installed:

```bat
py -3 hardware\tomrzetd\bk7252\tools\bktool.py backup --port COM7 --board hb6_211125
```

Replace COM7 with actual port. Reset/power-cycle manually while link waits. Backup reads exactly 2 MiB, checks ROM CRC32, records SHA256 and flash ID. Keep `factory.bin` + `manifest.json` under `%USERPROFILE%\.ardubeken\backups\` (Linux: ~/.ardubeken/backups/) and copy to offline storage. They may contain credentials: do not commit or share. No automatic restore yet; recovery via a compatible external tool may be necessary. If the bootloader does not respond, **stop**; do not erase, unlock, or replace it. The backup and writer only support JEDEC capacity 0x15 and the documented 2 MiB layout; a flash ID is not proof of partition layout.

5. Verify the stock layout from its dump/bootlog before authorizing the write. If uncertain, stop and ask for help. Authorization does not write to the board:

```bat
py -3 hardware\tomrzetd\bk7252\tools\bktool.py authorize-upload --port COM7 --board hb6_211125 --confirm-layout
```

Then build SerialEcho. Only after successful backup and authorization, Arduino IDE Upload or:

```bat
py -3 hardware\tomrzetd\bk7252\tools\bktool.py upload --port COM7 --board hb6_211125 --image build\SerialEcho.ino.bin
```

Writer requires matching backup path, board, port, flash ID, untouched bootloader bytes and valid image. It erases/writes/read-verifies 4 KiB sectors only in the physical app range 0x11000..0x131fff; verifies ROM CRC and reboots. It cannot prove individual board identity. Use the same actual PCB and port. No chip erase or protection-register modification. Interrupting power during app upload can still leave an unbootable app.

6. Open Serial Monitor 115200. Expect banner and once-per-second `millis=` updates, and echoed characters. Compare real elapsed time (e.g. 60 s). If no UART or timer stops, do not try higher-level features.
7. Only after verifying P4 LED wiring, select LED GPIO permission P4 verified and build/upload Blink. On 211125 default configuration Blink leaves LED untouched.
8. Record exact board revision, flash ID, boot output, compiler version, tests and observed timing. Report diagnostics before camera development.

## Address map

- Logical app start 0x10000, length 0x110000 (=1088 KiB).
- Physical app start 0x11000, end exclusive 0x132000. CRC-XIP 32+2 bytes.
- RAM 0x00400020 through 0x0043ffff; first 32 bytes reserved for vector hooks. Five mode stacks reserve 0x3be0; heap ends before stacks.
- Timer bank 0 from 26 MHz clock, period 26000; IRQ tick counts can be lost if interrupts are blocked for more than one tick. Timing is a bench test, not a guarantee. UART is polling, with no RX ring.
- Explicit GPIO allowlist prevents poking unknown camera/mux/SD pins. No watchdog service in v0.1; the app disables ARM WDT.

