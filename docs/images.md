# Image layout — who loads what, and how (P3 interface #2)

One boot of the EDK II main line involves exactly four images. This is the
contract the P3 test farm codes against.

| Image | Producer | Loaded by | Mechanism | Mutability |
|---|---|---|---|---|
| OpenSBI `fw_dynamic.bin` (~300 KB) | `scripts/build-all.sh` (OpenSBI, `PLATFORM=generic`) | QEMU | `-bios fw_dynamic.bin` — QEMU places it at `0x80000000`, M-mode entry | read-only input |
| `RISCV_VIRT_CODE.fd` (8 MiB → padded 32 MiB) | EDK II build (`RiscVVirtQemu`) | QEMU pflash0 | `-M virt,pflash0=…,pflash1=…` + `-blockdev …,read-only=on` | **read-only** |
| `RISCV_VIRT_VARS.fd` (768 KiB → padded 32 MiB) | EDK II build | QEMU pflash1 | `-blockdev` (writable) | **writable — must be copied fresh for every run** (`run-qemu.sh` does this: `RISCV_VIRT_VARS.run.fd`), otherwise UEFI variables leak between runs and boots stop being comparable |
| Linux `Image` + initramfs | W2 kernel build (mainline, pinned tag) | EDK II | Primary plan: QEMU `-kernel/-initrd/-append`, which RiscVVirt picks up through QEMU's fw_cfg load mechanism and offers as a boot entry. Fallback: virtio-blk disk image. *Which path is primary is a W2 verification item and will be marked verified here once booted.* | read-only input |

Rules that keep boots reproducible:

* pflash images are truncated to **exactly 32 MiB** (QEMU `virt` pflash
  device size). A wrong size is a hard QEMU error, not a warning.
* `acpi=off` always (device-tree boot; see `docs/method.md`).
* `-bios default` (QEMU's bundled OpenSBI) is **never** used for measured
  runs — the bundled OpenSBI version is pinned by the QEMU release, not by
  this project. Measured runs always pass our own `fw_dynamic.bin`.

## BOOT_OK sentinel (P3 interface #3)

When Linux reaches the shell, the BusyBox `/init` prints exactly one line
to the serial console **immediately before** exec'ing the shell:

```
BOOT_OK riscv-bootlab
```

* Fixed contract: a line starting with the token `BOOT_OK`. Automation
  (P3) decides "boot succeeded" by `grep -q '^BOOT_OK' serial.log`.
* The token is printed by `/init`, never by kernel code, so its presence
  proves the full chain ran: firmware → kernel → initramfs → init → shell.
* Firmware-only boots (no kernel yet, e.g. the W1 smoke) use the UEFI
  Shell prompt `Shell>` as their success marker instead. The two markers
  are never conflated: `Shell>` means "firmware OK", `BOOT_OK` means
  "Linux OK".
* The sentinel string is frozen. Changing it requires updating this file,
  `scripts/run-qemu.sh`, and notifying P3 — in that order.
