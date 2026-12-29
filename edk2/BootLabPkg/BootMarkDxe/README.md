# BootMarkDxe (planned, W2)

A small DXE driver whose only job is to timestamp the boot from inside
EDK II on RISC-V:

* reads the performance counter via TimerLib (`BaseRiscV64CpuTimerLib`,
  backed by the RISC-V `time` CSR — the same counter OpenSBI, U-Boot and
  Linux read, which is what makes cross-stage alignment possible);
* emits fixed-format serial markers at its entry point and driver-binding
  start (primary channel — trivially parsed on the host);
* also records `(mark_id, counter, timebase-frequency)` into a UEFI
  variable for later stages (secondary channel).

It is added to `RiscVVirtQemu.dsc/.fdf` as part of this standalone package
so the diff against upstream EDK II stays minimal and rebase-friendly.

Why not FPDT? Upstream RiscVVirt does not include `FirmwarePerformanceDxe`
and boots with `acpi=off`; see `docs/method.md`.
