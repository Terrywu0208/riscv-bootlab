# Scripts

* `build-all.sh` — **the single build entry point** (P3 interface #5):
  OpenSBI → EDK II → (kernel from W2). Idempotent, `-j2` by default.
* `run-qemu.sh` — **the single QEMU launch command** (P3 interface #1):
  headless, serial to file, fresh VARS copy per run; `--icount` selects the
  shared deterministic mode (`configs/icount.md`); prints whether the
  `BOOT_OK` sentinel was found (`docs/images.md`).
* `measure` (W3) — runs a boot N times and reports median + IQR; raw runs
  land in `results/logs/raw/` (gitignored), only representative logs are
  committed.
