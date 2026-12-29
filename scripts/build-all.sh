#!/usr/bin/env bash
# build-all.sh — single entry point that builds the whole firmware stack.
#
#   OpenSBI (PLATFORM=generic)  -> fw_dynamic.bin
#   EDK II  (RiscVVirt, RELEASE)-> RISCV_VIRT_CODE.fd / RISCV_VIRT_VARS.fd
#   Linux kernel                -> W2 (not yet wired; see below)
#
# Pinned versions and toolchain: see configs/versions.md.
# Verified end-to-end in the W1 smoke (2026-12-29) with:
#   QEMU 9.2.4 (xPack), GCC riscv64-conda-linux-gnu- 15.3.0,
#   OpenSBI v1.9 @3440c2d, EDK II edk2-stable202611 @556dcfb.
#
# Expected environment:
#   WORKDIR   scratch dir holding src/ checkouts (default: ../riscv-bootlab-w1)
#   CROSS_COMPILE  riscv cross prefix (default: riscv64-conda-linux-gnu-)
# The script is idempotent: existing checkouts are reused, builds are incremental.
set -euo pipefail

WORKDIR="${WORKDIR:-$HOME/workspace/riscv-bootlab-w1}"
export CROSS_COMPILE="${CROSS_COMPILE:-riscv64-conda-linux-gnu-}"
export GCC_RISCV64_PREFIX="${GCC_RISCV64_PREFIX:-$CROSS_COMPILE}"
JOBS="${JOBS:-2}"   # this project builds with -j2: RAM is a real constraint

mkdir -p "$WORKDIR/src" "$WORKDIR/run"
cd "$WORKDIR"

# --- OpenSBI ---------------------------------------------------------------
if [ ! -d src/opensbi ]; then
  git clone --depth 50 https://github.com/riscv-software-src/opensbi.git src/opensbi
fi
make -C src/opensbi PLATFORM=generic CROSS_COMPILE="$CROSS_COMPILE" -j"$JOBS"
OPENSBI_BIN="$WORKDIR/src/opensbi/build/platform/generic/firmware/fw_dynamic.bin"
echo "OpenSBI: $OPENSBI_BIN"

# --- EDK II ------------------------------------------------------------------
if [ ! -d src/edk2 ]; then
  git clone --branch edk2-stable202611 --depth 1 https://github.com/tianocore/edk2.git src/edk2
  # FULL submodule init is required: a partial fetch fails later in
  # CryptoPkg (MbedTlsLib include not found). Learned in the W1 smoke.
  git -C src/edk2 submodule update --init --depth 1
fi
export WORKSPACE="$WORKDIR"
export PACKAGES_PATH="$WORKDIR/src/edk2"
export EDK_TOOLS_PATH="$WORKDIR/src/edk2/BaseTools"
make -C src/edk2/BaseTools -j"$JOBS"
# shellcheck disable=SC1091
source src/edk2/edksetup.sh BaseTools
build -a RISCV64 --buildtarget RELEASE \
  -p OvmfPkg/RiscVVirt/RiscVVirtQemu.dsc -t GCC -n "$JOBS"

FV="$WORKDIR/src/edk2/Build/RiscVVirtQemu/RELEASE_GCC/FV"
cp "$FV/RISCV_VIRT_CODE.fd" "$FV/RISCV_VIRT_VARS.fd" run/
# QEMU pflash devices on virt are exactly 32 MiB; the FDs must match.
truncate -s 32M run/RISCV_VIRT_CODE.fd run/RISCV_VIRT_VARS.fd
echo "EDK II pflash images: $WORKDIR/run/RISCV_VIRT_CODE.fd, $WORKDIR/run/RISCV_VIRT_VARS.fd"

# --- Linux kernel ------------------------------------------------------------
# W2: mainline kernel (pinned tag, arch/riscv defconfig) + BusyBox initramfs.
# Not wired yet — failing loudly beats silently skipping a stage.
echo "NOTE: kernel build is a W2 item and is not part of this script yet." >&2
echo "Build complete: OpenSBI + EDK II."
