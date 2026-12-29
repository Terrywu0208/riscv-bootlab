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
uboot/       comparison chain: defconfig fragments, bootstage notes
scripts/     build / run / measure (median-of-N) scripts
tools/       Python parsers: serial log + dmesg → budget table
results/     budget tables, boot graphs, representative raw logs
docs/        method, optimization log, break-and-recover report
```

## Status

Project plan approved 2026-12-28. W1 environment smoke **passed**
2026-12-29: self-built OpenSBI v1.9 → self-built EDK II
(`edk2-stable202611`, RiscVVirt) → UEFI Interactive Shell on QEMU 9.2.4,
with all versions pinned in `configs/versions.md`.

W2 **passed** 2026-12-29: Linux 6.18.71 (LTS) + BusyBox 1.38.0 boots
through the EDK II chain to a shell (fw_cfg kernel path, `BOOT_OK`
sentinel live), and `BootMarkDxe` timestamps DXE from inside
(`BOOTMARK,ENTRY/READY` markers in the serial log). An FPDT spike was run
and produced a documented negative result — upstream RiscVVirt publishes
no FPDT even with the driver added — which is why BootMarkDxe exists.
W3 **done** 2026-12-29: the five-stage budget table is published in
[`results/budget/budget-v1.md`](results/budget/budget-v1.md) — n=5 TCG
baseline (total median 4.253 s host time, simulated timing; kernel →
shell is 74 % of it) plus an n=3 icount determinism check (firmware
phase identical to the tick; kernel phase spreads ~9 % at `-smp 2`,
reported as found). First optimisation targets are named from the
initcall Top-20. The U-Boot bootstage comparison spike is deferred —
see `results/budget/budget-uboot-v1.md` for the blocker. Next: W4/W5
optimisations, each with its own A/B record.

## License

MIT (code written for this project). Upstream components (QEMU, OpenSBI,
EDK II, Linux, U-Boot) keep their own licenses and are not vendored here.
