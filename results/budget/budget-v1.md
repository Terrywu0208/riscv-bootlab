# Boot-time budget v1 — EDK II main line (baseline)

> ⚠️ **Simulated timing.** All values below were measured inside QEMU
> (xPack QEMU 9.2.4, TCG unless a table says otherwise). They are *host
> observations of an emulator* and relative A/B material only — never
> hardware numbers. The icount table further down is a **separate data
> set** (deterministic virtual time) and is never mixed with the TCG
> numbers. Method and honesty rules: [`docs/method.md`](../../docs/method.md).

Raw data: [`budget-v1.csv`](budget-v1.csv) (per-run rows, n=5) ·
representative log: [`../logs/budget-v1-tcg-run1.log`](../logs/budget-v1-tcg-run1.log) ·
tools: [`tools/serial_logger.py`](../../tools/serial_logger.py),
[`tools/parse_budget.py`](../../tools/parse_budget.py),
[`tools/parse_initcall.py`](../../tools/parse_initcall.py).

## Versions (the five-piece reproducibility set)

| Piece | Value |
|---|---|
| QEMU | 9.2.4 (xPack prebuilt, `qemu-system-riscv64`) |
| OpenSBI | 1.9, commit `3440c2d6d4f9e97a0c755d39839c88aa41fa2fe7`, self-built `PLATFORM=generic`, passed via `-bios` |
| EDK II | `edk2-stable202611`, commit `556dcfb466e9f05affeaff881d738807f8156d3c`, RiscVVirt RELEASE + BootMarkDxe (this repo, `edk2/BootLabPkg`) |
| Linux | 6.18.71 (LTS), `.config` sha256 `37330acb8ba8c650af826a0ff98874719d2fb89b897d9dcfd022bf121886c3c5` (defconfig + PRINTK_TIME/KALLSYMS/LOG_BUF_SHIFT=18/EFI/DEVTMPFS/built-in BusyBox initramfs) |
| Kernel cmdline | `console=ttyS0 earlycon=sbi initcall_debug printk.time=1 loglevel=8` |
| QEMU shape | `-M virt,pflash0=pflash0,pflash1=pflash1,acpi=off -m 2048 -smp 2`, pflash CODE read-only, **fresh VARS copy per run**, kernel via `-kernel` (fw_cfg) |

## Anchor definitions

* **total** — first OpenSBI banner line → `BOOT_OK` line. Host timestamps.
* **OpenSBI** — first OpenSBI banner line → first EDK II output line.
  External difference method; includes serial print overhead.
* **SEC/PrePi + early DXE** — first EDK II output line → `BOOTMARK,ENTRY`.
  Host timestamps, cross-checked against the BOOTMARK guest counter.
* **DXE (BootMark window)** — `BOOTMARK,ENTRY` → `BOOTMARK,READY` from the
  **guest counters inside the markers** (delta / 10 MHz, the `virt`
  timebase verified from the DTB in W1).
* **BDS + kernel load** — `BOOTMARK,READY` line → first kernel printk line.
  Host timestamps.
* **Kernel → shell** — first kernel printk line → `BOOT_OK` line. Host
  timestamps, cross-checked with the `KERNEL_ALIVE` `/proc/uptime` value
  printed by `/init`.

**Observed anchor-ordering caveat (important):** on RiscVVirt
(edk2-stable202611) the `RISC-V EDK2 firmware version` banner is printed
by BDS *after* DXE driver dispatch, so the BOOTMARK markers precede it in
the stream and the first EDK II-attributable output is the
`BOOTMARK,ENTRY` line itself. Consequences, honestly applied:

* The OpenSBI row ends at `BOOTMARK,ENTRY` (first observable EDK II
  output). The banner-based interval (median 0.98 s in run 1 terms) is a
  diagnostic only — it spans OpenSBI + SEC + most of DXE + part of BDS.
* The **SEC/PrePi + early DXE row has no separate number**. SEC/PrePi
  emits no serial output on this PEI-less platform, and no
  FPDT/PerformanceLib record exists to split it out (W2 spike). Its time
  is inside the OpenSBI row and is bounded in guest time by the ENTRY
  counter (ticks since reset). Reporting an invented split would be
  fabrication; the combined span is what is reported.

## TCG baseline (n=5, host seconds, simulated timing)

| Stage | Median | IQR | Share of total | Method |
|---|---:|---:|---:|---|
| OpenSBI (→ first EDK II output) | 0.421 | 0.016 | 9.9 % | external difference, host serial timestamps |
| SEC/PrePi + early DXE | — | — | — | not separable on this platform (see caveat); inside the OpenSBI row |
| DXE (BootMark window) | 0.001 (≈1.1 ms) | 0.000 | ~0.0 % | guest time-CSR counters in the markers |
| BDS + kernel load | 0.690 | 0.243 | 16.2 % | host serial timestamps |
| Kernel → shell | 3.151 | 0.266 | 74.1 % | host serial timestamps |
| **Total** | **4.253** | **0.089** | 100 % | host serial timestamps |

Per-run totals: 4.253 / 4.544 / 3.904 / 4.277 / 4.188 s. Stage medians
need not sum exactly to the total median (medians of different runs);
the per-run rows in the CSV do sum exactly.

Cross-checks (guest clocks, TCG):

* BOOTMARK,ENTRY guest counter (time since reset, OpenSBI + SEC/PrePi +
  early DXE combined): per-run 0.581 / 0.453 / 0.467 / 0.499 / 0.455 s,
  median **0.467 s** — consistent with the host OpenSBI row (0.421 s from
  OpenSBI's *first print*; the guest counter also covers OpenSBI's
  pre-print work and QEMU reset).
* `KERNEL_ALIVE` `/proc/uptime` (kernel clock, kernel start → `/init`):
  per-run 2.36 / 2.69 / 2.37 / 2.55 / 2.68 s, median **2.55 s**, vs the
  host kernel→shell row of 3.151 s. The host row is larger because it
  also carries TCG serial-output cost for ~1,500 lines of
  `initcall_debug` output; the kernel-clock value is the guest's own
  view. Both are reported; neither is hidden.
* The DXE BootMark window is ~1 ms — BootMarkDxe measures its own
  dispatch slice only (see `docs/method.md`); it is *not* the whole DXE
  phase, most of which sits inside the OpenSBI row's end anchor and the
  BDS row on this platform.

## icount check (n=3, `-icount shift=7,sleep=off` — separate data set)

Guest/virtual quantities only (host wall time is meaningless here):

| Quantity | Run 1 | Run 2 | Run 3 | Spread |
|---|---:|---:|---:|---:|
| BOOTMARK,ENTRY counter (ticks) | 309,832,679 | 309,832,679 | 309,832,679 | **0** |
| = guest time since reset at ENTRY | 30.983 s | 30.983 s | 30.983 s | **0** |
| BOOTMARK,READY counter (ticks) | 309,854,400 | 309,854,400 | 309,854,400 | **0** |
| DXE BootMark window (guest) | 2.172 ms | 2.172 ms | 2.172 ms | **0** |
| `KERNEL_ALIVE` uptime (kernel virtual clock) | 241.41 s | 223.06 s | 243.75 s | 20.69 s (≈8.6 % of median) |

**Finding:** the firmware phase is *bit-for-bit deterministic* under
icount — identical counters to the tick across three runs, because it is
single-hart work whose virtual clock is pure instruction count. The
kernel phase is **not** perfectly deterministic at `-smp 2`: uptime at
`/init` varies by ~9 %. The likely cause is vCPU interleaving — with
more than one vCPU, QEMU's icount virtual clock advances per-vCPU and
the host still schedules the vCPU threads, so multi-hart timing races
(e.g. the per-CPU unaligned-access speed checks) resolve differently
per run. Practical rule adopted here: icount numbers are used for
*firmware-phase regression comparison* (exact) and only as an
approximate cross-check for the kernel phase. This is reported, not
smoothed over.

## Kernel initcall detail (TCG run 1)

Top 20 in [`initcall-top20-v1.csv`](initcall-top20-v1.csv) (621 distinct
initcalls parsed); boot graph in
[`../graphs/bootgraph.svg`](../graphs/bootgraph.svg)
(`scripts/bootgraph.pl` on run 1's dmesg, ran cleanly). Top 5 by
duration (kernel clock, µs — note these include waiting, see
`docs/method.md`):

| Initcall | Duration |
|---|---:|
| `pty_init` | 180,047 µs |
| `gen_pci_driver_init` | 78,889 µs |
| `chr_dev_init` | 66,744 µs |
| `init_iso9660_fs` | 60,590 µs |
| `inet6_init` | 58,877 µs |

These are the first optimisation candidates for W4/W5 (several are for
subsystems this chain never uses — but any change gets its own A/B
record, per project rules).
