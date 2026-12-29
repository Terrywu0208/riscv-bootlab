# Boot-time budget — U-Boot comparison chain (SPIKE STATUS: COMPLETED)

> This file is the deliverable for the U-Boot *bootstage* comparison
> spike. It is a **separate table from the EDK II budget**
> ([`budget-v1.md`](budget-v1.md)) — different firmware, different
> measurement method (U-Boot bootstage), and the two are never merged.
> Status for v1: **completed 2026-12-29**, from one real captured boot
> (single run, not a median — this is a comparison cross-check, not a
> baseline). All timing is **simulated timing** (QEMU TCG, host-driven
> clock; see [`docs/method.md`](../../docs/method.md)).
>
> History: this spike was previously recorded here as DEFERRED because
> the cloned upstream tree had tripped the sandbox's execution-risk
> check. The user (Terry) explicitly approved processing and building
> the tree on 2026-12-29, and the plan below was then executed as-is.

## Versions (reproducibility record)

| Component | Version / commit |
|---|---|
| U-Boot | **2027.01-rc5**, tree HEAD `af98660d5964864feb70e7a7b5d963725e11c1fd` |
| U-Boot config | `qemu-riscv64_spl_defconfig` + bootstage fragment (below); all six requested symbols verified present in the final `.config` |
| OpenSBI | this project's self-built **v1.9** `fw_dynamic.bin` (299,904 B), embedded into the SPL FIT via `OPENSBI=` at build time (FIT image 1, load 0x80100000 — confirmed with `dumpimage -l`) |
| Linux | **6.18.71**, the W4/W5 combined kernel (`Image-combined`: IPv6 off + PCI off), `.config` sha256 `17253f2e9c1ecf743726a67fbaf8e1881cc998d43fb1d11be40965e542b8e2d9` |
| QEMU | 9.2.4 (xPack), `-M virt -m 2048 -smp 2`, serial on a unix socket |
| Toolchain | riscv64-conda-linux-gnu- GCC 15.3.0 (micromamba env `w1`); `swig` 4.5.1 was added to the env — the build fails without it (`pylibfdt`) |

Config fragment merged on top of the defconfig (via
`scripts/kconfig/merge_config.sh`, then `make olddefconfig`):

```
CONFIG_BOOTSTAGE=y
CONFIG_BOOTSTAGE_REPORT=y
CONFIG_SPL_BOOTSTAGE=y
CONFIG_BOOTSTAGE_STASH=y
CONFIG_BOOTSTAGE_FDT=y
CONFIG_CMD_BOOTSTAGE=y
CONFIG_BOOTSTAGE_STASH_ADDR=0x8f000000
```

All six requested symbols **stuck** — none were dropped by Kconfig
dependencies. One addition was necessary: upstream gives
`BOOTSTAGE_STASH_ADDR` no default on this platform (it would have been
`0x0`, which is not RAM on QEMU `virt`), so the fragment pins it to
`0x8f000000` (free RAM, clear of every load address used).

## Boot procedure (as executed)

```
qemu-system-riscv64 -M virt -m 2048 -smp 2 \
  -bios spl/u-boot-spl.bin \
  -device loader,file=u-boot.itb,addr=0x80200000 \
  -device loader,file=<kernel Image>,addr=0x90000000 \
  -display none -monitor none -serial <unix socket>
```

The U-Boot prompt was driven by a small Python serial driver
(host-timestamped log): interrupt autoboot → `bootstage report` →
`setenv bootargs console=ttyS0 earlycon=sbi` →
`booti 0x90000000 - ${fdtcontroladdr}` → after the shell prompt, dump
`/proc/device-tree/bootstage/`. Success: the guest printed
`BOOT_OK riscv-bootlab` and reached a BusyBox shell.

**Kernel address note (a real debugging find):** the kernel was first
placed at `0x84000000`, and `booti` rejected it with
`Bad Linux RISCV Image magic!` — yet the file's header is valid.
A memory dump from the prompt showed why: in this chain
`0x84000000` does **not** hold the loader-placed file at prompt time;
it holds OpenSBI `fw_dynamic` data (the `OSBI` magic, next_addr
`0x81200000`). The address is claimed by the SPL/OpenSBI handoff, so
the kernel was moved to `0x90000000`, where the header verified
intact from the prompt before booting.

## Bootstage table (capture path (a): `bootstage report`)

U-Boot printed the report twice: interactively at the prompt
(11 records) and automatically just before `Starting kernel ...`
(`CONFIG_BOOTSTAGE_REPORT`, 14 records). The full 14-record report is
the table of record (µs, U-Boot's own timer):

| Mark (µs) | Elapsed (µs) | Stage |
|---:|---:|---|
| 0 | 0 | reset |
| 28,082 | 28,082 | SPL |
| 79,652 | 51,570 | end phase |
| 3,229,442 | 3,149,790 | board_init_f |
| 438,034 | 438,034 | board_init_r |
| 666,589 | 228,555 | eth_common_init |
| 670,365 | 3,776 | main_loop |
| 675,227 | 4,862 | cli_loop |
| 2,003,795 | 1,328,568 | bootm_start |
| 2,221,857 | 218,062 | boot_jump_linux |
| 2,222,128 | 271 | start_kernel |

Read this table with three caveats, all visible in the raw numbers:

1. **Interactive time is inside the table.** The gap
   `cli_loop → bootm_start` (1,328,568 µs) is mostly the serial
   driver's deliberate pauses before sending `booti`, not firmware
   work. The firmware-only portion of U-Boot proper is
   `reset → cli_loop` = 675,227 µs.
2. **SPL-stash records and proper records are not one clean
   timeline.** `board_init_f`'s mark (3,229,442) is *larger* than
   `board_init_r`'s (438,034) even though init_f precedes init_r;
   the stashed SPL-era record and the proper-era records evidently
   sit on different timer epochs, so cross-boundary *Elapsed* values
   (e.g. `board_init_f` elapsed, computed against `end phase`) must
   not be over-interpreted. Within-phase sequences are consistent.
3. **The `dm_*` accumulated times are wrapped artifacts, in both
   captures.** `dm_spl` accum = 4,294,950,893 µs ≈ −16,403 µs
   (mod 2³²); `dm_f` ≈ −2,893,285 µs; `dm_r` ≈ −3,921,461 µs.
   These are negative durations wrapped at 2³² — the accumulate
   start/stop pairs straddle the SPL→proper stash boundary (caveat
   2). They are published here as observed, not "corrected".

## Capture path (b): `/proc/device-tree/bootstage/` in Linux

`CONFIG_BOOTSTAGE_FDT` worked: after boot, the guest's
`/proc/device-tree/bootstage/` contained 14 child nodes (ids 0–13),
one per record. Names read back exactly (`reset`, `SPL`, `end phase`,
`board_init_f`, …, `start_kernel`, plus the three `dm_*` accum
nodes). The `mark`/`accum` properties are big-endian cells; decoded
as such, **every value agrees exactly with the console report
above** — all 11 marks and all 3 wrapped accum values match digit
for digit. (A little-endian `od -tu4` read makes them look
scrambled; that is a reading artifact, not a data discrepancy.)
Path (b) therefore fully cross-validates path (a).

Stash behaviour note: with `BOOTSTAGE_STASH` + `SPL_BOOTSTAGE`, the
SPL records reached U-Boot proper without any manual
`bootstage stash`/`unstash` command — the handoff is automatic in
the SPL flow, and the prompt-time report already contained the SPL
records.

## Totals for this chain (host timestamps, simulated timing)

| Segment | Time |
|---|---:|
| SPL banner (first guest output) → `BOOT_OK` (shell) | **8.770 s** host (0.297 s → 9.067 s) |
| of which: U-Boot bootstage clock, reset → start_kernel | 2.222 s (guest µs table above; includes the interactive wait of caveat 1) |
| of which: kernel start → `/init` alive (`/proc/uptime` at `KERNEL_ALIVE`) | 5.26 s (kernel clock) |

The host total is a single interactive run and includes the
driver's prompt-driving pauses; it is **not** comparable to the
EDK II budget's unattended median, and per this project's rules the
two budgets are never merged or converted into each other. What
this spike establishes is narrower and sufficient for a comparison
chain: the same kernel reaches a shell through SPL → OpenSBI →
U-Boot proper, and U-Boot bootstage accounts for the firmware phase
with two independent captures that agree exactly.

## What this does *not* affect

The EDK II main-line budget ([`budget-v1.md`](budget-v1.md)) stands
as published. This file's numbers are a cross-check produced by a
different method on a different firmware chain — nothing here
revises, replaces, or averages into the main-line budget.
