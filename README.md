# riscv-bootlab

**End-to-End Boot Chain Profiling & Optimization on RISC-V (QEMU + EDK II)**

> ⚠️ **Simulated timing — read this first.** Every number in this repository is
> measured inside QEMU. QEMU is an emulator, not real hardware: its clock is
> driven by the host machine, so absolute milliseconds here are **not**
> comparable to any physical board. Results are reported as relative A/B
> percentages (same host, same command line, median of repeated runs) or as
> deterministic virtual time under QEMU `-icount`. Hardware validation on a
> real board (e.g. VisionFive 2) is a planned future step, not a claim made
> by this project.

## What this project does, in plain words

When a computer powers on, it does not jump straight into Linux. A chain of
small programs runs one after another, each waking up more of the machine and
handing control to the next, until finally the Linux kernel starts and gives
you a shell. This project measures **where every millisecond of that chain
goes** on a RISC-V machine, explains *why* each stage spends it, and then
cuts the waste — one change at a time, with before/after measurements for
every change.

Think of it as a relay race where we put a stopwatch on every runner, find
the slowest one, and make that runner faster — instead of guessing.

## The boot chain (main line: EDK II)

```
 power-on
    │
    ▼
┌─────────────┐   M-mode. The first code that runs. Sets up protection,
│ 1. OpenSBI  │   timers and trap handling, then jumps to the next stage
└─────────────┘   in supervisor mode.
    │
    ▼
┌─────────────┐   The very first EDK II code. On this platform there is no
│ 2. SEC /    │   separate PEI phase (the platform is "PEI-less"), and this
│    PrePi    │   project says so instead of inventing one.
└─────────────┘
    │
    ▼
┌─────────────┐   Loads and runs the drivers (storage, console, virtio…).
│ 3. DXE      │   Our custom BootMarkDxe driver lives here and timestamps
└─────────────┘   this stage from the inside.
    │
    ▼
┌─────────────┐   Picks the boot device, loads the Linux kernel image and
│ 4. BDS      │   hands over control.
└─────────────┘
    │
    ▼
┌─────────────┐   Kernel initialisation (initcalls), then a BusyBox init,
│ 5. Linux →  │   then a shell prompt. Boot is "done" when the shell is
│    shell    │   usable, not when the kernel merely starts.
└─────────────┘
```

A second, separate chain — U-Boot SPL → OpenSBI → U-Boot proper → Linux —
is measured with U-Boot *bootstage* as a comparison. The two chains use
different measurement methods, so their firmware numbers are published in
**separate tables and never mixed**.

## Why these five stages

Each stage has a different owner, a different clock zero point, and a
different way of wasting time:

| Stage | What it does | Typical waste |
|---|---|---|
| OpenSBI | M-mode firmware: platform init, trap delegation | (small; measured by external difference — see method doc) |
| SEC / PrePi | First EDK II code, builds the HOB list for DXE | serial debug output |
| DXE | Driver dispatch | drivers for hardware you don't have |
| BDS | Boot device selection | enumerating boot options you never use |
| Linux | Kernel initcalls → init → shell | unused subsystems compiled into the kernel |

## How time is measured (summary)

* All stages read the same hardware counter: the RISC-V `time` CSR
  (ACLINT `mtime`, 10 MHz on QEMU `virt`, verified from the device tree).
* Stages are joined by **handoff anchor events**, never by naively adding
  timestamps from different logs — each log's zero point is different.
* EDK II stage detail comes from a custom DXE driver (`BootMarkDxe`) plus
  EDK II's built-in PerformanceLib records. Upstream `RiscVVirt` does **not**
  ship an FPDT exporter, so this project does not pretend to use one.
* Full method, error sources and honesty rules: [`docs/method.md`](docs/method.md).

## Suggested reading order

1. This README — the whole story on one page.
2. [`docs/method.md`](docs/method.md) — how the numbers are produced and why you can trust the *relative* ones.
   See also [`docs/images.md`](docs/images.md) (which image is loaded by whom, and the `BOOT_OK` sentinel) and [`docs/virt-vs-hardware.md`](docs/virt-vs-hardware.md) (what QEMU cannot tell you about a real board).
3. [`results/budget/`](results/budget/) — the five-stage boot-time budget table.
4. [`docs/optimization-log/`](docs/optimization-log/) — one short record per optimization: what changed → why → before/after numbers.
5. [`docs/break-and-recover/`](docs/break-and-recover/) — an intentionally broken boot (silent hang) and how it was diagnosed with DEBUG serial output only.
6. [`configs/versions.md`](configs/versions.md) — the exact pinned versions every number was produced with.

## Repository layout

```
configs/     pinned versions, kernel .config, QEMU command lines
edk2/        BootLabPkg — the BootMarkDxe driver + minimal RiscVVirt patches
patches/     the BootMarkDxe change as a single upstream-format patch
uboot/       comparison chain: defconfig fragments, bootstage notes
scripts/     build / run / measure (median-of-N) scripts
tools/       Python parsers: serial log + dmesg → budget table
results/     budget tables, boot graphs, representative raw logs
docs/        method, optimization log, break-and-recover report
```

## Status

**Project complete (W1–W7) 2026-12-29; B2 expansion added 2027-01-01.** Plan approved 2026-12-28;
every milestone below was executed and is documented in this repo.
All timing is simulated (QEMU) — see the notice at the top.

W1 environment smoke **passed**: self-built OpenSBI v1.9 → self-built
EDK II (`edk2-stable202611`, RiscVVirt) → UEFI Interactive Shell on
QEMU 9.2.4, with all versions pinned in `configs/versions.md`.

W2 **passed**: Linux 6.18.71 (LTS) + BusyBox 1.38.0 boots through the
EDK II chain to a shell (fw_cfg kernel path, `BOOT_OK` sentinel live),
and `BootMarkDxe` timestamps DXE from inside (`BOOTMARK,ENTRY/READY`
markers in the serial log). An FPDT spike produced a documented
negative result — upstream RiscVVirt publishes no FPDT even with the
driver added — which is why BootMarkDxe exists.

W3 **done**: the five-stage budget table is published in
[`results/budget/budget-v1.md`](results/budget/budget-v1.md) — n=5
TCG baseline (total median 4.253 s host time, simulated timing;
kernel → shell is 74.1 % of it) plus an n=3 icount determinism check
(firmware phase identical to the tick; kernel phase spreads ~9 % at
`-smp 2`, reported as found). One stage is honestly reported as not
separable (SEC/PrePi — PEI-less platform, no serial output, no FPDT
record), not assigned an invented number.

W4/W5 **done**: four A/B experiments, each with its own record in
[`docs/optimization-log/`](docs/optimization-log/). Two counted under
the project's noise rule — removing IPv6 and removing PCI from the
kernel (−10.2 % kernel segment each); removing the ISO 9660
filesystem did not (honest "no significant difference", kept in the
log). The combined kernel is published as
[`results/budget/budget-v2.md`](results/budget/budget-v2.md):
**total boot 4.253 s → 4.006 s, −5.8 %** (simulated timing, TCG,
median of 5; the savings overlap, so the combined win is *not* the
sum of the individual ones — v2 says so, and also publishes the
−3.8 % figure against a contemporaneous baseline re-check). A
production command line (no `initcall_debug`) on the same kernel
measures 3.375 s total, reported as a separate line because it mixes
in the removal of measurement overhead. Budget v2 also documents a
discarded host-load-contaminated batch and its re-measurement — the
numbers that are published are the ones that survived that check.

W6 **done**: the break-and-recover exercise is documented in
[`docs/break-and-recover/report.md`](docs/break-and-recover/report.md).
One FDF line (`QemuKernelLoaderFsDxe`) was removed from the firmware
image; the boot then silently fell through to the UEFI shell instead
of Linux — no error anywhere, the OS simply never started. The cause
was identified from the DEBUG serial log alone (a dispatch diff of
exactly one driver against a kept good reference log, an empty BDS
boot-option list, a failed `QemuLoadKernelImage`), the line was
restored, and the boot recovered to `BOOT_OK` 189 s after the first
broken boot — most of it the deliberate 120 s window spent proving
the hang was real.

B2 expansion (2027-01-01, resume-gap repair): two additions aimed at
gaps named by hiring-manager review — device tree implementation and
kernel debugging. (1) Device tree:
[`docs/device-tree/`](docs/device-tree/) — QEMU's generated virt DTB
was dumped and decompiled, a custom peripheral node
(`bootlab,regtest-1.0`, backed by a reserved-memory register window)
was authored into the DTS, and a purpose-written platform driver
probed it in the guest (OF enumeration → platform device → driver
bind → DT property reads and register write/read-back verified, full
evidence in the serial log). (2) Kernel debugging:
[`docs/kernel-debugging/`](docs/kernel-debugging/) — an out-of-tree
module with a deliberate NULL-pointer dereference was reproduced as
an oops (badaddr 0x4), then root-caused in a **live kgdb session**
over serial: breakpoints in the module's write handler proved the
state pointer NULL before the faulting line executed; the fix
(missing NULL check) was verified clean. The full gdb transcript is
in the repo. Both additions are documented with their honest limits;
neither changes any budget number above.

W7 wrap-up: the BootMarkDxe change is packaged as a single
upstream-format patch,
[`patches/bootmarkdxe-riscvvirt.patch`](patches/bootmarkdxe-riscvvirt.patch)
(verified to apply cleanly against a pristine `edk2-stable202611`
extraction), ready for Terry's review before any edk2-devel posting —
it has **not** been submitted anywhere. A resume backfill draft with
the measured numbers filled in is at
[`docs/resume-backfill.md`](docs/resume-backfill.md) — a draft for
review only; no resume file has been touched.

**U-Boot comparison spike: completed** (2026-12-29, after Terry
approved building the upstream tree). The SPL → OpenSBI → U-Boot
proper chain booted the same kernel to a shell, and U-Boot
bootstage was captured both at the prompt and from
`/proc/device-tree/bootstage/` in Linux, in exact agreement. Its
table lives in
[`results/budget/budget-uboot-v1.md`](results/budget/budget-uboot-v1.md)
— a separate method on a separate chain, never merged with the
EDK II budget above. VisionFive 2 hardware validation remains
future work, as the honesty notice at the top requires.

## License

MIT (code written for this project). Upstream components (QEMU, OpenSBI,
EDK II, Linux, U-Boot) keep their own licenses and are not vendored here.
