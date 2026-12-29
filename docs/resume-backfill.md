# Resume backfill — DRAFT (for Terry / main-chat decision)

> ⚠️ **This is a draft, not a resume edit.** Nothing here has been put
> into any resume or career-log file. It takes the three Project 2
> bullets from the approved plan
> (`embedded-sim-plan-and-resume-2026-12-28.md`, Project 2 section) and
> fills the `[X]` placeholders with the numbers this project actually
> measured. Every number is **simulated timing** (QEMU) and is labelled
> as such, per the project's honesty rule.

## Project 2 — End-to-End Boot Chain Profiling & Optimization (RISC-V, QEMU / EDK II)

- Profiled the full RISC-V boot chain (OpenSBI → EDK II → Linux) on QEMU (simulated timing); wrote a custom DXE driver (BootMarkDxe) exporting per-stage serial timestamps and built a five-stage boot-time budget — total boot 4.253 s (TCG, median of 5 runs), with the kernel-to-shell stage dominant at 74.1% (3.151 s).
- Reduced total simulated boot time by 5.8% (4.253 s → 4.006 s, TCG median of 5; kernel segment −10.9%) by pruning unused kernel subsystems (IPv6, PCI) selected from initcall profiling, with per-change A/B measurements under a noise rule (≥5% shift and greater than baseline IQR); a third candidate (ISO 9660 filesystem) showed no significant difference and was not counted.
- Diagnosed and recovered an intentionally induced silent boot hang — a firmware image silently missing one DXE driver — using DEBUG serial output alone (driver-dispatch diff against a kept reference log), returning the chain to a successful boot 189 s after the broken boot started, including a deliberate 120 s observation window used to prove the hang.

## Drafter's notes (not part of the bullets)

**Sources.** Bullet 1: `results/budget/budget-v1.md` (n=5 TCG baseline,
n=3 icount cross-check). Bullet 2: `results/budget/budget-v2.md` and
`docs/optimization-log/01–04` (per-change records E1–E4). Bullet 3:
`docs/break-and-recover/report.md` (full evidence trail, hypothesis
sequence, timeline). All runs: QEMU 9.2.4, OpenSBI 1.9, EDK II
`edk2-stable202611` + BootMarkDxe, Linux 6.18.71 — pinned in
`configs/versions.md`.

**The 5.8% has a more conservative sibling.** The headline compares
budget v2 against the published v1 baseline. Because the first v2
batch was caught being host-load-contaminated and discarded, v2 was
re-measured in a quiet window together with a contemporaneous
baseline re-check (4.166 s total). Against *that* same-session
baseline the combined kernel is **−3.8% total / −6.8% kernel
segment**. Both comparisons are published in `budget-v2.md`; if one
number must survive an interviewer's cross-examination with the least
explaining, it is 3.8%. (A production command line without
`initcall_debug` measures 3.375 s total, but that mixes in removed
measurement overhead and is deliberately *not* used in the bullets.)

**SEC is honestly not separable.** The "five-stage" budget reports
the SEC/PrePi + early-DXE stage as *not separable*: RiscVVirt is
PEI-less, SEC emits no serial output, and no FPDT/PerformanceLib
record exists to split it (the W2 FPDT spike below). Its time is
bounded by the BootMark ENTRY guest counter (median 0.467 s since
reset) and sits inside the OpenSBI row. The interview answer is
"measured as a combined span, and here is why" — not an invented
split.

**Two wording deviations from the plan's placeholder bullets —
deliberate.** (1) The plan's bullet 1 named the chain
"BootROM → U-Boot SPL → OpenSBI → EDK II → Linux"; the chain actually
measured end-to-end is the redefined main line
OpenSBI → EDK II → Linux, so the bullet says that. (2) The plan's
bullet 2 guessed the methods in advance (driver pruning, device-tree
changes, boot-order optimization); the changes that actually passed
the noise rule were kernel subsystem pruning (IPv6, PCI). The
bullets describe what was done, not what was guessed.

**FPDT spike (honest negative, good interview material).** Adding
`FirmwarePerformanceDxe` to RiscVVirt (plus a LockBoxLib override the
platform does not map) and booting Linux with ACPI produced **no
FPDT table** in the guest; root cause unproven within the time box.
This is *why* BootMarkDxe exists, and the spike was fully reverted.

**Still-open items.**
- **U-Boot bootstage comparison spike: completed 2026-12-29** (after
  Terry's explicit approval to process the cloned tree). U-Boot
  2027.01-rc5, SPL → OpenSBI → U-Boot proper → the same kernel →
  BOOT_OK; bootstage reset → start_kernel 2,222,128 µs in its own
  table (`results/budget/budget-uboot-v1.md`). It is a cross-check by
  a different method on a different firmware chain, so it is **not**
  used in these bullets and its numbers are never merged with the
  EDK II budget — it strengthens the bullet 1 story in an interview,
  it does not change the bullet text.
- **VisionFive 2 hardware validation: future work.** Every number
  above is simulated timing from QEMU. Real-board validation remains
  a planned upgrade, exactly as the plan's honesty rule requires —
  the interview framing is "simulation complete, hardware validation
  planned", never a hardware claim.
