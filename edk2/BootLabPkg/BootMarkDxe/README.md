# BootMarkDxe (implemented, W2 v1)

A small DXE driver whose only job is to timestamp the boot from inside
EDK II on RISC-V. Status: **built and verified** against
`edk2-stable202611` (RiscVVirt) on 2026-12-29 — see "Verified output".

## What v1 does

* On entry, reads the performance counter via TimerLib
  (`RiscV64CpuTimerDxeLib` on this platform, backed by the RISC-V `time`
  CSR — the same counter OpenSBI, U-Boot and Linux read, which is what
  makes cross-stage alignment possible).
* Writes fixed-format lines **directly to the serial port via
  SerialPortLib** (not DebugLib, so the markers also appear in RELEASE
  builds):

  ```
  BOOTMARK,ENTRY,<counter>
  BOOTMARK,READY,<counter>
  ```

  `ENTRY` is emitted when the driver's entry point starts; `READY` after
  it installs its dummy protocol (`gBootMarkProtocolGuid`, NULL
  interface) — the protocol is a handle-database trace that the driver
  ran, nothing more. The driver marks **its own dispatch only**; it
  claims nothing about other boot phases.
* The counter is rendered by hand (no PrintLib) to keep the driver's
  library surface — and its own footprint on the boot it measures —
  minimal.

Not in v1: recording marks into a UEFI variable for later stages (an
earlier plan sketch). The serial line is the only channel for now.

## Integration (against upstream EDK II, e.g. edk2-stable202611)

Keep this repo as the source of truth — do **not** copy the package into
the EDK II tree. Add this repo's `edk2/` directory to `PACKAGES_PATH`:

```bash
export PACKAGES_PATH=<edk2-tree>:<this-repo>/edk2
```

Then add exactly one line to each RiscVVirt platform file:

`OvmfPkg/RiscVVirt/RiscVVirtQemu.dsc`, in `[Components]`:

```
  BootLabPkg/BootMarkDxe/BootMarkDxe.inf
```

`OvmfPkg/RiscVVirt/RiscVVirtQemu.fdf`, in the DXE firmware volume:

```
INF  BootLabPkg/BootMarkDxe/BootMarkDxe.inf
```

That is the entire upstream diff (plus this package). Build as usual:

```bash
build -a RISCV64 --buildtarget RELEASE \
  -p OvmfPkg/RiscVVirt/RiscVVirtQemu.dsc -t GCC -n 2
```

## Verified output

Firmware-only boot of the integrated build (QEMU `virt`, OpenSBI 1.9,
serial log), 2026-12-29:

```
BOOTMARK,ENTRY,4650312
BOOTMARK,READY,4655884
```

Counter unit: `time` CSR ticks at 10 MHz on QEMU `virt`, so the
ENTRY→READY span above is 5,572 ticks ≈ 0.56 ms (simulated time).

Why not FPDT? Upstream RiscVVirt does not include `FirmwarePerformanceDxe`
and boots with `acpi=off`; see `docs/method.md`. (A time-boxed FPDT spike
was run in W2; outcome recorded in the project's W2 report.)
