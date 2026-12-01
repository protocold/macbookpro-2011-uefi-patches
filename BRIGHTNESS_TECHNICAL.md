# Native Windows brightness via a retained Apple gMux

This document explains the project's **protocold-developed brightness changes**. The EDID / dual-link LVDS display-initialization research credited to LogON, and PCIe/audio and SPI modifications credited to m0bil, are separate and are not re-explained here.

## Goal and hardware scope

On a 2011 15-inch or 17-inch MacBook Pro running Windows in **native UEFI mode**, with a disabled AMD GPU and a **reprogrammed but physically present and working gMux**, the Intel HD 3000 driver can drive the internal LCD after the VBT display fix. However, Windows brightness changes originally did not drive the actual backlight without a Windows-specific `BrightnessControl=2` monitor-class registry override.

The brightness work makes Windows' normal brightness UI use the retained Apple gMux backlight interface, with **no `BrightnessControl` override**. It does **not** work for machines where the gMux has been physically removed or bypassed, and is not intended for legacy BIOS/CSM boot.

## 1. DSDT/ACPI: make brightness requests reach the gMux

Source: [`tools/brightness_aml.py`](tools/brightness_aml.py), incorporated in the patched firmware by [`tools/patch_rom.py`](tools/patch_rom.py).

The patch modifies the original DSDT brightness-control methods and appends AML helper methods named `GBST` (set) and `GBGT` (get). It also defines an ACPI System I/O operation region called `GBRG`, based at **I/O port `0x770`**, length **8 bytes**, with two 32-bit fields:

- `GBMX` at `0x770`: read the gMux backlight maximum.
- `GBLV` at `0x774`: read or write the gMux backlight level.

The source intentionally declares byte access for these fields to follow the classic gMux's low-byte-first write behavior.

For Windows, the set method accepts a requested percentage, constrains it to an expected range, scales it to the hardware maximum, and writes the result to `GBLV`. The implementation clamps requests below 7% up to 7% as a precaution against an accidentally black display and records the requested percentage in the existing `BRTL` ACPI variable. The get method reads `GBLV`, scales it back to an approximate percentage and returns it. The implementation uses the hardware maximum and a rounding term in its arithmetic.

The original AML path is retained behind an `_OSI("Windows 2009")` conditional: the new gMux path is selected for Windows, while other OSes continue down the original method paths. This is **an OSI-based branch**, not a claim that all other operating systems or Windows versions have been tested. Likewise, the helper is specific to the classic reprogrammed gMux addressed by the original testing.

Why this matters: it provides an ACPI path from Windows' brightness operations to the *actual Apple backlight hardware* rather than assuming that the Intel graphics engine can directly control the panel's PWM.

## 2. VBT: discourage the Intel native-brightness path

Source: [`tools/patch_rom.py`](tools/patch_rom.py).

In the validated Sandy Bridge VBT, one bit in the brightness-related flags of **BDB block 12** is cleared: the relevant two-byte value changes from `FF 81` to `F7 81` (little-endian value `0x81FF` to `0x81F7`). This is the project's earlier driver-brightness feature adjustment.

That change alone did **not** eliminate the need for the `BrightnessControl=2` registry override in the tested Windows setup. Therefore the final patch also updates **BDB block 43** (panel backlight configuration). For each of the 16 entries in the validated table, the backlight type byte changes from **`0x4A` to `0x48`**, leaving the remaining five entry bytes unchanged. In the tested configuration this changes the Intel panel-backlight type from PWM to NONE.

Why this matters: the Intel driver had continued advertising/using a native backlight path despite the new ACPI methods. With the block 43 adjustment, Windows was observed to use the gMux/ACPI path **without** the monitor-class registry workaround. This is an observed driver-selection result for the tested Intel HD 3000/Windows configuration, not a guarantee about every future graphics-driver release.

## 3. Integrity handling and firmware packaging

The firmware patching code validates the expected DSDT and VBT contents before modifying them. It regenerates the DSDT length and checksum and updates both VBT checksums used in this image. Repacked firmware files and the enclosing firmware-volume CRC and header checksum are also recalculated and validated.

These patch operations are **revision-specific**. The public [`tools/patch_stock.py`](tools/patch_stock.py) utility applies a verified binary delta to a user-supplied, matching original SPI dump; it checks the original firmware-volume SHA-256 and output SHA-256 and preserves bytes outside the targeted firmware volume. It does not independently recompile every modification from a generic Apple ROM and does not perform flashing. The source-level code in `tools/` documents how the brightness-specific changes were constructed for this verified revision.

## Evidence from hardware testing

The final RAM-stage test applied the revised VBT backlight configuration at boot, while retaining the patched ACPI. The Windows brightness slider physically changed the LCD backlight after the `BrightnessControl` registry value had been deleted. A recursive registry search showed **zero matches** for that override. The project author reports successful testing on both the 15-inch and 17-inch models.

This establishes the **brightness behavior**, not universal firmware compatibility. The patcher is limited to the specific accepted firmware-volume fingerprint and the supported standard panel configurations; a new ROM revision or panel needs separate validation.

## Independent verification after installation

With Windows booted natively in UEFI mode and the Intel HD 3000 driver installed, move the built-in Windows brightness slider and confirm that the actual LCD backlight changes. Then use an elevated PowerShell or Command Prompt:

```cmd
reg query "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e96e-e325-11ce-bfc1-08002be10318}" /s /v BrightnessControl
```

The expected result for the tested registry-free configuration is `End of search: 0 match(es) found.`. A zero-match result alone does **not** prove brightness works; physical backlight response is the key test.

## Credit boundaries

- **LogON**: display VBT/EDID/LVDS findings and the original Intel HD 3000 black-screen fix foundation.
- **m0bil**: PCIe address-space changes associated with UEFI audio and SPI protection bypass.
- **protocold**: gMux-aware ACPI brightness implementation, VBT native/backlight configuration modifications, firmware integration and validation.
