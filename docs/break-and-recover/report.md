# W6 Break-and-Recover Report — the kernel that was never there

**Exercise:** deliberately break the boot with one firmware-image change,
diagnose it from the DEBUG serial log alone, fix it, and prove recovery.
**Date:** 2026-12-29 (sandbox clock). **Outcome:** fault injected, hang
captured, root cause identified from log evidence, fix applied, boot
recovered to `BOOT_OK`. **Time from first broken boot to recovered
`BOOT_OK`: 189 s** (3 min 9 s wall clock — of which 120 s was the
deliberate observation timeout used to prove the broken boot makes no
progress; the remaining ~69 s was diagnosis, rebuild and the recovered
boot).

All serial logs are real captures by `tools/serial_logger.py` (host
monotonic timestamps in brackets). Full logs:
[`results/logs/w6-broken.log`](../../results/logs/w6-broken.log) ·
[`results/logs/w6-recovered.log`](../../results/logs/w6-recovered.log).

## Setup

Same chain as the verified mainline, but with a **DEBUG** EDK II build —
the RELEASE serial log of this platform is ~76 lines for a firmware-only
boot; the DEBUG log of the full chain is 1,315 lines, and every piece of
evidence below comes from those extra lines.

| Component | Version |
|---|---|
| QEMU | 9.2.4 (xPack), fixed shape: `-M virt,pflash0/pflash1,acpi=off -m 2048 -smp 2` |
| OpenSBI | v1.9 @3440c2d, `fw_dynamic.bin` |
| EDK II | edk2-stable202611 @556dcfb, RiscVVirt, **DEBUG** target, BootMarkDxe integrated |
| Kernel | W4/W5 combined kernel (Linux 6.18.71, `.config` sha256 `17253f2e…b8e2d9`), fw_cfg delivery, `console=ttyS0 earlycon=sbi` |

Baseline first: the unmodified DEBUG firmware booted the full chain to
`BOOT_OK` (host 4.983 s into the boot; 157 `Loading driver` lines;
`QemuKernelLoaderFsDxe.efi` dispatched at log line 605). That log is the
reference every comparison below is made against.

## The injected fault

One line removed from the firmware image description
(`OvmfPkg/RiscVVirt/RiscVVirtQemu.fdf`, BDS section):

```diff
 INF  MdeModulePkg/Application/UiApp/UiApp.inf
-INF  OvmfPkg/QemuKernelLoaderFsDxe/QemuKernelLoaderFsDxe.inf
 INF  BootLabPkg/BootMarkDxe/BootMarkDxe.inf
```

(The full patch is preserved with the exercise artifacts as
`fault.patch`; the DSC still lists the component — it is simply no
longer placed into the flash image, the classic "driver dropped from
the FDF" firmware bug.)

**Why this fault is a silent hang and not a clean error:**
`QemuKernelLoaderFsDxe` is the only component that exposes QEMU's
fw_cfg blobs (`kernel`, `initrd`, `cmdline`) as a UEFI file system.
Without it, BDS has no kernel boot option and no error path names the
missing driver — BDS just falls through to the next boot option, the
UEFI Internal Shell, and stays there. From the operator's seat the
machine powers on, prints firmware logs, and *never starts the OS*,
with no message saying why.

## Symptom (broken boot)

Serial log: 1,160 lines, then nothing. Firmware completes DXE, BDS runs,
the machine lands in the UEFI shell and sits at `Shell>` until the
120 s observation timeout kills QEMU. No kernel banner, no `BOOT_OK`,
no panic, no error that names a cause. Last meaningful lines
(host timestamps):

```
[    7.513] UEFI Interactive Shell v2.2
[    7.519] UEFI v2.70 (EDK II, 0x00010000)
[    7.529] map: No mapping found.
[   12.559] Press ESC in 5 seconds to skip startup.nsh …
[  120.186] Shell>
```

## Evidence trail

Working only from the broken log, plus a diff of its driver-dispatch
lines against the good reference log:

1. **Everything up to boot selection works.** OpenSBI hands off, DXE
   dispatches 155 drivers, and our own markers fire on time:
   `BOOTMARK,ENTRY,8219001` / `BOOTMARK,READY,8228927` (log lines
   376/378). BDS runs and dumps its load options. The failure is at or
   after boot-device selection, not before it.
2. **The platform's kernel-load attempt fails, in one quiet line.**
   Immediately after the firmware banner (log line 1111):
   ```
   Press ESCAPE within 5 seconds for boot options QemuLoadKernelImage: LoadImage(): Not Found
   ```
   Something tried to load the kernel image from a file system that
   does not exist.
3. **There is no kernel boot option.** The BDS dump in the broken log
   lists exactly two boot options — `Boot0000: UiApp` and
   `Boot0001: EFI Internal Shell`. The good boot never needs this list
   because the kernel is loaded before BDS has to choose.
4. **There are no file systems at all.** The shell's mapping table is
   empty (`map: No mapping found`) — not "the kernel file is missing
   from an existing FS", but "no FS was ever created".
5. **The dispatch diff is exactly one driver.** Comparing the
   `Loading driver` sets of the two logs: the GUID-named sets differ by
   exactly one GUID, `806040CA-DAD9-4978-A3B4-2D2AB0C8A48F`, and the
   named set differs by exactly one entry, `QemuKernelLoaderFsDxe.efi`
   (both present in good, absent in broken). The only other delta is
   `Shell.efi`, loaded in the broken boot because BDS fell back to it.
   The missing GUID resolves in the source tree to
   `OvmfPkg/QemuKernelLoaderFsDxe/QemuKernelLoaderFsDxe.inf`
   (`FILE_GUID = 806040ca-dad9-4978-a3b4-2d2ab0c8a48f`).
6. **What the good log shows that driver doing:** its entrypoint
   prints its blob scan (`igvm blobs` / `named blobs (etc/boot/*)` /
   `traditional blobs`), and BDS then reads the kernel through it —
   `QemuKernelStubFileRead: file read: "kernel", 25721344 bytes`,
   exactly the size of the combined kernel image. In the broken log
   there are zero `QemuKernel*` lines.

## Hypothesis sequence

- **H1 — the kernel image is corrupt, or QEMU's fw_cfg delivery
  broke.** *Rejected.* The identical kernel file and an identical QEMU
  command line booted minutes earlier in the baseline run; and the
  broken log contains no kernel-side output at all and no attempt to
  read the blob — the failure happens before a single kernel byte is
  consumed, inside the firmware. (The one per-run input, the VARS
  image, is a fresh copy of the same file for every run.)
- **H2 — BootMarkDxe (our new driver) broke the boot.** *Rejected.*
  Both BOOTMARK markers print at the expected point, DXE dispatch
  continues well past it (155 drivers, BDS reached), and the baseline
  build containing the identical driver boots fine.
- **H3 — NVRAM/BootOrder corruption hid the kernel option.**
  *Rejected.* VARS is a fresh copy of the pristine image for every run
  (good and broken alike), and the BDS dump shows a sane option list —
  the kernel option was not reordered or hidden; it was never created.
- **H4 — OpenSBI or SEC/early-DXE failure.** *Rejected.* Handoff,
  markers, full dispatch and BDS all present (evidence 1).
- **H5 — the fw_cfg kernel file-system driver never ran, so no kernel
  file and no kernel boot option existed.** *Confirmed* by evidence
  2–6: the failed `QemuLoadKernelImage`, the empty FS map, and a
  dispatch diff of exactly that one driver. Inspecting the firmware
  image definition then shows the mechanism: the driver's `INF` line
  is missing from the FDF — the injected fault.

## Fix and recovery

Restore the one FDF line (revert of the fault patch), rebuild the
DEBUG firmware (incremental, ~21 s), boot the same chain:

```
[    1.530] Loading driver at 0x000FF81F000 EntryPoint=0x000FF81F27E QemuKernelLoaderFsDxe.efi
[    4.961] BOOT_OK riscv-bootlab
```

`QemuKernelLoaderFsDxe.efi` dispatches again at the same log position
(line 605) as the baseline, and the boot reaches `BOOT_OK` — recovery
verified end-to-end, full log in
[`results/logs/w6-recovered.log`](../../results/logs/w6-recovered.log).
The EDK II tree was left in this restored (good mainline) state.

## Timeline (wall clock, UTC, sandbox clock)

| Time | Event |
|---|---|
| 07:41 | Baseline DEBUG boot: `BOOT_OK` confirmed |
| 07:42:35 | **First broken boot launched** |
| 07:44:35 | Broken boot timeout expires (120 s, no progress — the hang is proven, not assumed) |
| ~07:44–07:45 | Log diagnosis (dispatch diff, BDS dump, GUID resolution) |
| 07:45 | FDF line restored, DEBUG firmware rebuilt |
| 07:45:44 | **Recovered boot completes: `BOOT_OK`** |

**Hang → recovered: 189 s.** Two honest footnotes: most of that time
is the deliberate 120 s observation window (a shorter timeout would
have "recovered" faster and proven less), and the diagnosis was fast
precisely because a same-config good reference log existed to diff
against — the method lesson of the week is to *keep* such a reference.

## What this exercise actually demonstrates

- A firmware image can lose a driver without any build error, any
  runtime error, or any change in behaviour — until the one boot path
  that needed the driver silently stops existing. The serial log's
  *absences* (one dispatch line, one boot option, one file system)
  were the diagnosis; nothing in the log ever said "error".
- The DEBUG build earned its keep: every load-bearing line above
  (driver dispatch, the BDS option dump, `QemuLoadKernelImage`) is a
  DEBUG-only print on this platform. Diagnosing this fault from the
  RELEASE log (~76 lines, none of the above) would have been guesswork.
- Simulated environment throughout (QEMU): the *method* — keep a good
  reference log, diff dispatches, follow the missing file system —
  transfers to real boards unchanged; the timings do not.
