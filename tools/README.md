# Tools

Python tools that run boots and turn serial logs into the budget tables
in `results/budget/`. All stdlib-only, Python 3.

* `serial_logger.py` — runs one boot in the project's fixed QEMU shape
  (OpenSBI `-bios`, pflash CODE read-only, **fresh VARS copy per run**,
  `acpi=off`, `-m 2048 -smp 2`, kernel via `-kernel`) with the serial
  console on a unix socket, and writes every line prefixed with a host
  monotonic timestamp. `--icount` adds the shared deterministic mode
  (`-icount shift=7,sleep=off`, see `configs/icount.md`). Ends the run
  when the `BOOT_OK` sentinel appears or `--timeout` expires.
* `parse_budget.py` — one timestamped log → budget CSV rows
  (`run,stage,anchor_start,anchor_end,duration_s,method,notes`). The
  anchor contract — including the RiscVVirt banner-ordering caveat and
  why SEC/PrePi gets no separate number — is in its docstring and in
  `results/budget/budget-v1.md`.
* `parse_initcall.py` — extracts `initcall … returned 0 after N usecs`
  lines into a Top-N CSV (`function,duration_us`), and can emit the
  cleaned kernel-only dmesg (`--dmesg`) that
  `scripts/bootgraph.pl` (kernel tree) consumes.
