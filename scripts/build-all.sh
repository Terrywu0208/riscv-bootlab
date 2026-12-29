#!/usr/bin/env bash
# build-all.sh — single entry point that builds the whole firmware stack.
#
#   OpenSBI (PLATFORM=generic)  -> fw_dynamic.bin
#   EDK II  (RiscVVirt, RELEASE)-> RISCV_VIRT_CODE.fd / RISCV_VIRT_VARS.fd
#                                  (includes BootLabPkg/BootMarkDxe from
#                                   this repo via PACKAGES_PATH)
#   Linux kernel + BusyBox      -> arch/riscv/boot/Image (initramfs built in)
#
# Pinned versions and toolchain: see configs/versions.md.
# Verified end-to-end in the W1 smoke and the W2 full-chain boot
# (2026-12-29) with:
#   QEMU 9.2.4 (xPack), GCC riscv64-conda-linux-gnu- 15.3.0,
#   OpenSBI v1.9 @3440c2d, EDK II edk2-stable202611 @556dcfb,
#   Linux 6.18.71 (LTS), BusyBox 1.38.0.
# Host tools beyond the cross compiler: flex, bison, bc (kernel kconfig).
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
# This repo's edk2/ dir is on PACKAGES_PATH so BootLabPkg is used in place
# (the RiscVVirt DSC/FDF in the w1 tree carry the two one-line additions
# documented in edk2/BootLabPkg/BootMarkDxe/README.md).
REPO_EDK2="$(cd "$(dirname "${BASH_SOURCE[0]}")/../edk2" && pwd)"
export PACKAGES_PATH="$WORKDIR/src/edk2:$REPO_EDK2"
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

# --- BusyBox rootfs ----------------------------------------------------------
LINUX_VER=6.18.71        # newest LTS at pin time (kernel.org)
BUSYBOX_VER=1.38.0
mkdir -p "$WORKDIR/dl"
if [ ! -f "$WORKDIR/dl/linux-$LINUX_VER.tar.xz" ]; then
  curl -o "$WORKDIR/dl/linux-$LINUX_VER.tar.xz" \
    "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-$LINUX_VER.tar.xz"
fi
if [ ! -f "$WORKDIR/dl/busybox-$BUSYBOX_VER.tar.bz2" ]; then
  curl -o "$WORKDIR/dl/busybox-$BUSYBOX_VER.tar.bz2" \
    "https://busybox.net/downloads/busybox-$BUSYBOX_VER.tar.bz2"
fi
if [ ! -d src/linux ]; then
  tar -xf "$WORKDIR/dl/linux-$LINUX_VER.tar.xz" -C src && mv "src/linux-$LINUX_VER" src/linux
fi
if [ ! -d src/busybox ]; then
  tar -xf "$WORKDIR/dl/busybox-$BUSYBOX_VER.tar.bz2" -C src && mv "src/busybox-$BUSYBOX_VER" src/busybox
fi

# Static BusyBox. CONFIG_TC must be off: busybox 1.38's tc applet does not
# compile against current kernel headers (CBQ definitions removed).
make -C src/busybox CROSS_COMPILE="$CROSS_COMPILE" defconfig
sed -i 's/^# CONFIG_STATIC is not set/CONFIG_STATIC=y/' src/busybox/.config
sed -i 's/^CONFIG_TC=y/# CONFIG_TC is not set/' src/busybox/.config
make -C src/busybox CROSS_COMPILE="$CROSS_COMPILE" oldconfig </dev/null
make -C src/busybox CROSS_COMPILE="$CROSS_COMPILE" -j"$JOBS"
rm -rf "$WORKDIR/rootfs"
make -C src/busybox CROSS_COMPILE="$CROSS_COMPILE" \
  CONFIG_PREFIX="$WORKDIR/rootfs" install
mkdir -p "$WORKDIR/rootfs"/{proc,sys,dev,etc}
# /init: absolute paths only (PID 1 gets no PATH from the kernel), and the
# BOOT_OK line is the frozen P3 sentinel (see docs/images.md).
cat > "$WORKDIR/rootfs/init" <<'INIT_EOF'
#!/bin/sh
/bin/mount -t proc proc /proc
/bin/mount -t sysfs sysfs /sys
/bin/mount -t devtmpfs devtmpfs /dev
echo "KERNEL_ALIVE uptime=$(cat /proc/uptime)"
echo "BOOT_OK riscv-bootlab"
export PATH=/bin:/usr/bin:/sbin:/usr/sbin
exec /usr/bin/setsid /bin/cttyhack /bin/sh
INIT_EOF
chmod +x "$WORKDIR/rootfs/init"
# Device nodes via gen_init_cpio spec (the build sandbox forbids mknod;
# without /dev/console the kernel cannot give /init a console at all).
cat > src/w2-initramfs.spec <<'SPEC_EOF'
nod /dev/console 0600 0 0 c 5 1
nod /dev/null 0666 0 0 c 1 3
nod /dev/tty 0666 0 0 c 5 0
nod /dev/ttyS0 0666 0 0 c 4 64
SPEC_EOF

# --- Linux kernel --------------------------------------------------------------
cat > src/w2-kernel.fragment <<EOF
CONFIG_PRINTK_TIME=y
CONFIG_KALLSYMS=y
CONFIG_LOG_BUF_SHIFT=18
CONFIG_EFI=y
CONFIG_DEVTMPFS=y
CONFIG_DEVTMPFS_MOUNT=y
CONFIG_INITRAMFS_SOURCE="$WORKDIR/rootfs $WORKDIR/src/w2-initramfs.spec"
CONFIG_CMDLINE="console=ttyS0 earlycon=sbi"
EOF
make -C src/linux ARCH=riscv CROSS_COMPILE="$CROSS_COMPILE" defconfig
./src/linux/scripts/kconfig/merge_config.sh -m src/linux/.config src/w2-kernel.fragment
make -C src/linux ARCH=riscv CROSS_COMPILE="$CROSS_COMPILE" olddefconfig
make -C src/linux ARCH=riscv CROSS_COMPILE="$CROSS_COMPILE" -j"$JOBS" Image
sha256sum src/linux/.config
echo "Kernel: $WORKDIR/src/linux/arch/riscv/boot/Image"

echo "Build complete: OpenSBI + EDK II (with BootMarkDxe) + Linux/BusyBox."
