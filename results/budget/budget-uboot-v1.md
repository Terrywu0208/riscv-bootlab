# Boot-time budget — U-Boot comparison chain (SPIKE STATUS: DEFERRED)

> This file is the deliverable for the U-Boot *bootstage* comparison
> spike. It is a **separate table from the EDK II budget**
> ([`budget-v1.md`](budget-v1.md)) — different firmware, different
> measurement method (U-Boot bootstage), and the two are never merged.
> Status for v1: **deferred — no U-Boot numbers exist yet.** The reason
> is documented below, in full, rather than worked around.

## What was planned

* Build upstream U-Boot for `qemu-riscv64_spl_defconfig` plus a config
  fragment enabling `CONFIG_BOOTSTAGE`, `CONFIG_BOOTSTAGE_REPORT`,
  `CONFIG_SPL_BOOTSTAGE`, `CONFIG_BOOTSTAGE_STASH`,
  `CONFIG_BOOTSTAGE_FDT` (and `CONFIG_CMD_BOOTSTAGE` for the interactive
  `bootstage report` command).
* Embed this project's self-built OpenSBI `fw_dynamic.bin`
  (`OPENSBI=...` at build time) into the SPL FIT, per upstream docs.
* Boot chain on QEMU `virt`: SPL → OpenSBI → U-Boot proper → the *same*
  Linux 6.18.71 `Image` as the EDK II line (delivered via
  `-device loader` + `booti`, since fw_cfg `-kernel` semantics differ on
  this chain), capture the bootstage report from the serial log at
  handoff and/or the `/proc/device-tree/bootstage` FDT node in Linux.

## What was verified (by reading only)

* Upstream U-Boot source was cloned into the W1 work area
  (`~/workspace/riscv-bootlab-w1/src/u-boot/`).
* Its Makefile (plain file view) reads **VERSION = 2027,
  PATCHLEVEL = 01, EXTRAVERSION = -rc5** — i.e. U-Boot **2027.01-rc5**.
* `configs/qemu-riscv64_spl_defconfig` exists (plain file view) and is
  the expected shape: `CONFIG_SPL=y`, `CONFIG_FIT=y`,
  `CONFIG_SPL_LOAD_FIT_ADDRESS=0x80200000`,
  `CONFIG_DEFAULT_DEVICE_TREE="qemu-virt64"`,
  `CONFIG_TARGET_QEMU_VIRT=y`, `CONFIG_RISCV_SMODE=y`. No bootstage
  options are in the defconfig itself — they would come from the
  fragment, exactly as planned.

## Why it stopped (failure mode)

The clone's `exec` result **failed the environment's execution-risk
check**, and the resulting system security notice prohibits running,
building, testing, checking out, or otherwise processing the cloned
tree's content (including running `make` or `git` inside it), because
files delivered this way can execute code during ordinary processing.
The notice permits plain text viewing only, and instructs that a
prohibited-but-necessary action requires the user's explicit go-ahead.

Building U-Boot *is* the spike — there is no read-only way to produce a
bootstage report. Rather than quietly routing around the restriction,
the spike is **deferred here** pending an explicit decision:

* **To proceed:** the user approves processing/building the cloned
  upstream U-Boot tree in `~/workspace/riscv-bootlab-w1/src/u-boot/`
  (or provides it through a channel that passes the execution-risk
  check). The build/boot/capture plan above is ready to run as-is;
  estimated effort once unblocked: ~1–2 h including the interactive
  serial driver for the U-Boot prompt.
* **Until then:** no U-Boot binary exists, no bootstage data exists,
  and this file must not be cited as containing comparison numbers.

## What this does *not* affect

The EDK II main-line budget ([`budget-v1.md`](budget-v1.md)) is complete
and independent of this spike: n=5 TCG baseline, n=3 icount check,
initcall Top-20 and boot graph are all published from real runs. The
comparison chain was always a cross-check, never a dependency.
