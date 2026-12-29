#!/usr/bin/env bash
# run-qemu.sh — THE single QEMU launch command for this project (P3 interface #1).
#
# Headless by construction: no display, serial console to a file (or stdio),
# monitor disabled. Safe to call from CI / a test farm.
#
# Usage:
#   scripts/run-qemu.sh [--log FILE] [--timeout SEC] [--icount] \
#                       [--kernel Image --initrd rootfs.cpio --append "cmdline"] \
#                       [--extra "additional qemu args"]
#
# Modes:
#   default          QEMU TCG, host-driven clock. Timing = relative A/B only.
#   --icount         deterministic virtual time, -icount shift=7,sleep=off
#                    (shared with the P3 test farm — see configs/icount.md;
#                    do not change one side without the other).
#
# Success test (for automation): the serial log contains the BOOT_OK sentinel
# once Linux reaches the shell (see docs/images.md). For a firmware-only boot
# (no kernel), the UEFI Shell prompt "Shell>" is the success marker.
set -euo pipefail

WORKDIR="${WORKDIR:-$HOME/workspace/riscv-bootlab-w1}"
QEMU="${QEMU:-$WORKDIR/xpack-qemu/bin/qemu-system-riscv64}"
OPENSBI_BIN="${OPENSBI_BIN:-$WORKDIR/src/opensbi/build/platform/generic/firmware/fw_dynamic.bin}"
RUN="$WORKDIR/run"
LOG="boot-serial.log"; TIMEOUT=120; ICOUNT=""; KERNEL=""; INITRD=""; APPEND=""; EXTRA=""

while [ $# -gt 0 ]; do
  case "$1" in
    --log) LOG="$2"; shift 2;;
    --timeout) TIMEOUT="$2"; shift 2;;
    --icount) ICOUNT="-icount shift=7,sleep=off"; shift;;
    --kernel) KERNEL="$2"; shift 2;;
    --initrd) INITRD="$2"; shift 2;;
    --append) APPEND="$2"; shift 2;;
    --extra) EXTRA="$2"; shift 2;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done

# VARS is writable firmware state: every run starts from a FRESH copy of the
# pristine VARS image so runs cannot pollute each other.
cp "$RUN/RISCV_VIRT_VARS.fd" "$RUN/RISCV_VIRT_VARS.run.fd"

ARGS=(
  -M virt,pflash0=pflash0,pflash1=pflash1,acpi=off
  -m 2048 -smp 2
  -bios "$OPENSBI_BIN"
  -blockdev node-name=pflash0,driver=file,read-only=on,filename="$RUN/RISCV_VIRT_CODE.fd"
  -blockdev node-name=pflash1,driver=file,filename="$RUN/RISCV_VIRT_VARS.run.fd"
  -display none -serial "file:$LOG" -monitor none
)
[ -n "$ICOUNT" ]  && ARGS+=($ICOUNT)
[ -n "$KERNEL" ]  && ARGS+=(-kernel "$KERNEL")
[ -n "$INITRD" ]  && ARGS+=(-initrd "$INITRD")
[ -n "$APPEND" ]  && ARGS+=(-append "$APPEND")
[ -n "$EXTRA" ]   && ARGS+=($EXTRA)

echo "qemu: $QEMU ${ARGS[*]}"
set +e
timeout "$TIMEOUT" "$QEMU" "${ARGS[@]}"
rc=$?
set -e
# timeout(1) returns 124 when it had to kill QEMU — that is the NORMAL end of
# a headless boot test (the guest sits at a prompt). Anything else is an error.
if [ "$rc" -ne 0 ] && [ "$rc" -ne 124 ]; then
  echo "QEMU exited with $rc" >&2; exit "$rc"
fi
echo "serial log: $LOG"
grep -q "BOOT_OK" "$LOG" && echo "BOOT_OK sentinel: FOUND" || echo "BOOT_OK sentinel: not present (firmware-only boot or boot failure — check the log)"
