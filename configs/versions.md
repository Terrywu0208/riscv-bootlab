# Pinned versions

Every published number in `results/` must be traceable to a row of this
table. A version bump invalidates the baseline: re-run the baseline before
comparing anything.

| Component | Version / commit | Source | Notes |
|---|---|---|---|
| QEMU | 9.2.4 (xPack `qemu-riscv-xpack` v9.2.4-1) | xPack prebuilt tarball | ≥ 8.1 required for RiscVVirt split pflash. conda-forge has no linux-64 system-emulator package (verified W1) |
| OpenSBI | v1.9, commit `3440c2d6d4f9e97a0c755d39839c88aa41fa2fe7` | riscv-software-src/opensbi | self-built, `PLATFORM=generic`, `fw_dynamic.bin` (299,904 B); QEMU's bundled OpenSBI is **not** used for measurement |
| EDK II | tag `edk2-stable202611`, commit `556dcfb466e9f05affeaff881d738807f8156d3c` | tianocore/edk2 | `OvmfPkg/RiscVVirt/RiscVVirtQemu.dsc`, RELEASE, `-t GCC`; full submodule init required (partial fetch fails in CryptoPkg/MbedTlsLib) |
| Linux | 6.18.71 (LTS, tarball sha256 `d11c8114…4896536`) + BusyBox 1.38.0 | kernel.org / busybox.net tarballs | `arch/riscv/configs/defconfig` + project fragment (PRINTK_TIME, KALLSYMS, LOG_BUF_SHIFT=18, EFI, DEVTMPFS, built-in initramfs). Baseline `.config` sha256 `37330acb…86c3c5` (budget v1). **Current (budget v2) `.config` sha256 `17253f2e…b8e2d9`** = baseline + `CONFIG_IPV6=n` + `CONFIG_PCI=n` (the two W4/W5 changes that passed the noise rule; ISO9660 stays `=y` — its A/B was not significant) |
| U-Boot (comparison chain) | TBD (W3) | u-boot/u-boot | `qemu-riscv64_spl_defconfig` |
| Cross toolchain | GCC 15.3.0, prefix `riscv64-conda-linux-gnu-` | conda-forge `gcc_linux-riscv64=15` (micromamba env) | binutils 2.46.1; prefix adapted from the README's `riscv64-linux-gnu-` to the installed toolchain |
| Host | W1 smoke: Muse sandbox (Linux, 2 vCPU used) | — | Terry's laptop re-verification is part of the Feb W1 checklist; host CPU/OS recorded with every measurement batch |

**W1 smoke result (2026-12-29):** self-built OpenSBI → self-built EDK II
RiscVVirt → **UEFI Interactive Shell v2.2 reached** on QEMU `virt`
(CODE.fd 8,388,608 B / VARS.fd 786,432 B, truncated to 32 MiB pflash).
DTB `/cpus/timebase-frequency` = `0x989680` = **10 MHz**, matching the
OpenSBI `aclint-mtimer @ 10000000Hz` banner. Full log set kept with the
project's working files (`W1-SMOKE-REPORT.md`).

## Fixed QEMU shape (measurement runs)

```
qemu-system-riscv64 -M virt,pflash0=pflash0,pflash1=pflash1,acpi=off \
  -m 2048 -smp 2 \
  -blockdev node-name=pflash0,driver=file,read-only=on,filename=RISCV_VIRT_CODE.fd \
  -blockdev node-name=pflash1,driver=file,filename=RISCV_VIRT_VARS.fd \
  ... (kernel / rootfs devices fixed per experiment and recorded)
```

CODE/VARS images are truncated to exactly 32 MiB before use (QEMU pflash
requirement). Changing `-smp`, `-m`, the virtio device style (MMIO vs PCI)
or `acpi` creates a **new baseline**.
