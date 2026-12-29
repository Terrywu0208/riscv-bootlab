# Break-and-recover week (W6)

Deliberately induce a **silent boot hang** (candidate causes: remove a
critical DXE driver, corrupt the FDF driver order, or break a device-tree
node), then diagnose and recover using only DEBUG serial output and
source-level reasoning — no guessing, no bisect-by-luck.

The report written here must contain: the injected fault, the exact serial
evidence trail, the hypothesis sequence (including the wrong ones), the
fix, and the time from hang to recovered boot. This exercise backs resume
bullet 3; it is complete only when the full trail is documented.

**Done (2026-12-29):** the full report is in
[`report.md`](report.md) — one FDF line removed
(`QemuKernelLoaderFsDxe`), a boot that silently lands in the UEFI shell
instead of Linux, a diagnosis made from the DEBUG serial log's
*absences* (one dispatch line, one boot option, one file system), and a
verified recovery 189 s after the first broken boot. Raw logs:
[`results/logs/w6-broken.log`](../../results/logs/w6-broken.log) ·
[`results/logs/w6-recovered.log`](../../results/logs/w6-recovered.log).
