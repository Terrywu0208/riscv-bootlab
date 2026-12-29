# Image layout — who loads what, and how (P3 interface #2)

One boot of the EDK II main line involves exactly four images. This is the
contract the P3 test farm codes against.

| Image | Producer | Loaded by | Mechanism | Mutability |
|---|---|---|---|---|
| OpenSBI `fw_dynamic.bin` (~300 KB) | `scripts/build-all.sh` (OpenSBI, `PLATFORM=generic`) | QEMU | `-bios fw_dynamic.bin` — QEMU places it at `0x80000000`, M-mode entry | read-only input |
| `RISCV_VIRT_CODE.fd` (8 MiB → padded 32 MiB) | EDK II build (`RiscVVirtQemu`) | QEMU pflash0 | `-M virt,pflash0=…,pflash1=…` + `-blockdev …,read-only=on` | **read-only** |
| `RISCV_VIRT_VARS.fd` (768 KiB → padded 32 MiB) | EDK II build | QEMU pflash1 | `-blockdev` (writable) | **writable — must be copied fresh for every run** (`run-qemu.sh` does this: `RISCV_VIRT_VARS.run.fd`), otherwise UEFI variables leak between runs and boots stop being comparable |
| Linux `Image` (initramfs built-in) | W2 kernel build (Linux 6.18.71 LTS + BusyBox 1.38.0 rootfs, compiled into the kernel via `CONFIG_INITRAMFS_SOURCE`) | EDK II | **Verified (W2, 2026-12-29): the fw_cfg path is the primary path.** QEMU `-kernel Image -append "console=ttyS0 earlycon=sbi"` — RiscVVirt's `QemuKernelLoaderFsDxe` exposes the fw_cfg kernel and BDS boots it automatically; no `-initrd` is passed because the initramfs is built into the kernel. The ESP / virtio-blk fallback was **not needed and not tried**. | read-only input |

Since W2, the EDK II build also carries this project's `BootMarkDxe`
driver (see `edk2/BootLabPkg/`): the repo's `edk2/` directory is added to
`PACKAGES_PATH` and one line is added to each of `RiscVVirtQemu.dsc` /
`.fdf`. The CODE image therefore emits `BOOTMARK,ENTRY,<counter>` and
`BOOTMARK,READY,<counter>` serial lines during DXE.

Rules that keep boots reproducible:

* pflash images are truncated to **exactly 32 MiB** (QEMU `virt` pflash
  device size). A wrong size is a hard QEMU error, not a warning.
* `acpi=off` always (device-tree boot; see `docs/method.md`).
* `-bios default` (QEMU's bundled OpenSBI) is **never** used for measured
  runs — the bundled OpenSBI version is pinned by the QEMU release, not by
  this project. Measured runs always pass our own `fw_dynamic.bin`.

## BOOT_OK sentinel (P3 interface #3)

**Live since W2 (2026-12-29).** When Linux reaches the shell, the BusyBox
`/init` prints exactly one line to the serial console **immediately
before** exec'ing the shell:

```
BOOT_OK riscv-bootlab
```

Verified in the W2 full-chain serial log, in order: kernel banner →
`KERNEL_ALIVE uptime=…` → `BOOT_OK riscv-bootlab` → `~ #` shell prompt.
(Two `/init` details turned out to matter: the initramfs must contain a
real `/dev/console` node — supplied via a `gen_init_cpio` spec file
because the build sandbox forbids `mknod` — and `/init` must use absolute
paths, because the kernel hands PID 1 no `PATH` and applet-to-applet
exec such as `setsid` → `cttyhack` does a PATH lookup.)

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
