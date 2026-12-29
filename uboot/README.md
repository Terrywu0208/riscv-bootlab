# U-Boot comparison chain

Separate measurement line: U-Boot SPL -> OpenSBI -> U-Boot proper -> Linux, timed with U-Boot bootstage (`CONFIG_BOOTSTAGE`, stash + FDT handoff). Its numbers live in their own budget table and are never merged with the EDK II main line (different firmware, different method).

Status: **spike completed 2026-12-29.** The full chain booted the same
Linux 6.18.71 kernel to a shell (`BOOT_OK`), and bootstage was captured
both ways — `bootstage report` at the prompt / before kernel start,
and `/proc/device-tree/bootstage/` in Linux — with all values in
exact agreement. Table, method notes, and the caveats that come with
the SPL-stash records (interactive wait inside the table, wrapped
`dm_*` accumulated times) are in
[`results/budget/budget-uboot-v1.md`](../results/budget/budget-uboot-v1.md).
