# Installation and firmware preparation

## Before starting

This project targets **native UEFI Windows** (not Boot Camp legacy BIOS/CSM) on 2011 15-inch `820-2915` and 17-inch `820-2914` MacBook Pro boards **with a reprogrammed gMux that still implements brightness control**. It does not support physically removed or bypassed gMux hardware. Both 15-inch and 17-inch display/brightness configurations have been hardware-tested by the project author; the distributed permanent image construction is separately verified offline, not guaranteed on every board.

**Risk:** Incorrect SPI programming can leave the Mac unbootable. A verified external programmer and known-good full original backup are strongly recommended. No raw firmware or serial-number-bearing full SPI dump is distributed. The SPI unlock weakens firmware write protections.

## Supported firmware revision and panel configurations

- **EFI firmware:** `MBP81` / `87.0.0.0.0`, build date **2019-06-13** (as embedded in the tested firmware dumps).
- **15-inch:** `820-2915`, standard internal LCD **1440 × 900**.
- **17-inch:** `820-2914`, standard internal LCD **1920 × 1200**.
- **Boot mode:** Windows native UEFI only; not legacy BIOS/CSM.
- **gMux:** Reprogrammed and operational, including brightness control; **not** hardware gMux removal/bypass.

The version string and board number are only human-readable identifiers. The utility enforces an **exact firmware-volume SHA-256 fingerprint**. A different firmware revision, including one with the same printed version but different contents, will be rejected. Replacement panels and 15-inch 1680 × 1050 high-resolution displays are outside the validated configurations.

## Requirements

- Linux, macOS, or Windows with Python 3.9+ (no third-party Python dependencies for this utility).
- An 8 MiB **full SPI backup of your own computer**, preferably read twice and compared.
- A board that you have physically identified as `820-2915` or `820-2914`.
- An **exactly matching firmware-volume revision**. This script checks the SHA-256 hash of bytes `0x181000` through `0x48ffff` and refuses unknown revisions. Your NVRAM/serial regions outside that volume remain unchanged.

## Backup and verify your source

For example, if you already have two dumps, compare them on Linux:

```bash
sha256sum original-read1.bin original-read2.bin
cmp original-read1.bin original-read2.bin
```

If the reads differ, do not continue. Store originals off-device. Do not share full dumps publicly; they may contain identifying data.

## Patch offline

From the repository root, run a validation-only dry run:

```bash
python3 tools/patch_stock.py --board 820-2915 --input original-read1.bin --dry-run
```

Then create the output:

```bash
python3 tools/patch_stock.py --board 820-2915 --input original-read1.bin --output patched.bin
```

For the 17-inch board, change `--board 820-2915` to `--board 820-2914`.

A successful run displays source/output hashes, confirms preservation of regions outside the main firmware volume and refuses to overwrite an existing output. It **does not** program or unlock SPI. `--board` is an explicit safety acknowledgement; the shared firmware volume cannot tell the program which board you physically own.

### Expected firmware volume hashes

| Stage | SHA-256 (firmware volume only) |
|---|---|
| Supported original | `c80b52dec506cde3fbf054315c4eed09f81085d9e159fc9c9eb0fc5f5034d61a` |
| Expected output | `68916463d6ebef0a846de9689ac851e8ed34d1dc916c0bf50447c0f8a886f115` |

Different original firmware revision? **Stop.** Do not strip the hash check or force a patch. This is a precise binary-delta tool, not a universal firmware reconstruction or compatibility detector.

## Flashing and recovery

This repository deliberately does **not** automate flashing. Use only a flashing procedure and programmer you have validated for your particular board. Keep the untouched backup and a recovery plan. The output is a complete 8 MiB image preserving the original dump outside the targeted firmware volume; a `firmware.layout` is supplied for experienced flashrom users, but should not be used without independent verification of the chip map and hardware.

After rebooting, verify graphics driver loading, native panel resolution, audio, and physical brightness adjustment, and verify Windows does not require a `BrightnessControl` registry value. The brightness behavior assumes a reprogrammed, functional Apple gMux.

## Implementation note

`tools/patch_stock.py` combines a strictly hash-gated XOR delta with the user's own original SPI image. The patch data includes **differences only**, not full Apple firmware. Source scripts for analyzing the previously staged firmware and RAM-only EFI brightness testing remain in `tools/` and `efi/`, respectively. The patch refuses unknown firmware revisions because compressed firmware layout and EFI offsets can differ between releases.
