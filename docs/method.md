# Measurement method

## Honesty rules (non-negotiable)

1. All timing is **simulated timing** (QEMU). Absolute milliseconds are
   never presented as hardware numbers.
2. Two data sets, never mixed and never converted into each other:
   * **TCG default mode** — relative A/B percentages only. Same host, same
     QEMU command line, same kernel command line; median of ≥5 runs, with
     IQR reported. An optimization "counts" only if the median shift is
     ≥5% **and** larger than the baseline IQR.
   * **`-icount shift=N` (fixed N)** — deterministic virtual time, used for
     regression comparison. QEMU documents icount as *not cycle-accurate*;
     its absolute values have no hardware meaning. `shift=auto` is banned
     for measurement runs (it is not deterministic).
3. Measurement overhead is real: a boot with `initcall_debug` or a
   bootstage report is slower than one without. Baseline and optimized
   runs always use identical measurement settings.

## One clock, many zero points

The RISC-V `time` CSR (ACLINT `mtime`) is the single counter every stage
can read. On QEMU `virt` it runs at 10 MHz, declared in the device tree
(`/cpus/timebase-frequency`) — verified from a dumped DTB, not just from
documentation.

Each stage's own log starts at a different zero (U-Boot's timer, EDK II's
performance counter, the kernel's `[0.000000]` printk time, which is when
the *kernel* starts, not when the machine powers on). Therefore:

* each stage reports a **duration** in its own clock;
* stages are joined in the budget table by **handoff anchor events**
  (e.g. "OpenSBI jumps", "first SEC marker", "DXE entry", "BDS entry",
  "first kernel printk", "`Run /init`", "shell prompt");
* kernel userspace time uses `/proc/uptime`, which shares the printk
  clock. `uptime` is never described as "time since power-on".

## Per-stage sources

| Stage | Source | Known limitation |
|---|---|---|
| OpenSBI | External difference: host-side serial timestamps between the OpenSBI banner and the first SEC marker | Includes print + emulation overhead; reported as a rough estimate. OpenSBI has no native elapsed-time output. |
| SEC / PrePi | First BootMark serial marker vs. the OpenSBI anchor | EDK II PerformanceLib is a Null library in SEC on this platform, so SEC has no PERF records. |
| DXE | `BootMarkDxe` markers (TimerLib = `time` CSR) + PerformanceLib PERF records / UEFI Shell `dp` | Marker prints themselves cost time; kept minimal and identical across runs. |
| BDS | Anchor difference: last DXE marker → kernel handoff | Includes kernel image load; virtio path (MMIO vs PCI) is fixed for all runs because the two take different driver paths. |
| Linux | `initcall_debug` (`returned … after N usecs`, sorted by duration — the value includes waiting, not pure execution) parsed by `tools/`; `scripts/bootgraph.pl` SVG attached | Early records are lost if the log buffer overflows; `CONFIG_LOG_BUF_SHIFT=18` is set for measurement builds. |

## FPDT note

Upstream `OvmfPkg/RiscVVirt` wires PerformanceLib but does **not** include
`FirmwarePerformanceDxe`, and the documented QEMU configuration boots with
`acpi=off` (device tree). FPDT is therefore *not* a data source for the
main line. A half-day spike in W1 checks whether adding the FPDT driver +
ACPI lets Linux read it on RISC-V; success would be a bonus, failure does
not block anything.

## U-Boot comparison chain

`CONFIG_BOOTSTAGE + BOOTSTAGE_REPORT + SPL_BOOTSTAGE + BOOTSTAGE_STASH +
BOOTSTAGE_FDT`; records are handed to Linux through the FDT `bootstage`
node. Published as its own table — different method, different firmware,
never merged with the EDK II table.

## Reproducibility record (required for every published number)

Kernel tag/commit · `.config` hash · QEMU version · full QEMU command
line · OpenSBI / EDK II commits. See `configs/versions.md`.
