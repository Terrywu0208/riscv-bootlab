# Out-of-tree build for the bootlab-bugdemo modules (kgdb exercise).
#
# Builds BOTH variants from this directory:
#   bootlab-bugdemo-buggy.ko   - dereferences NULL on trigger-before-arm
#   bootlab-bugdemo-fixed.ko   - same module with the NULL check added
# They are never loaded at the same time (both register
# /proc/bootlab_bug), so the identical procfs interface is fine.
#
# KDIR must point at the DEBUG-VARIANT kernel tree (the one built with
# CONFIG_DEBUG_INFO=y + CONFIG_KGDB=y for docs/kernel-debugging), NOT
# the pinned budget tree: the modules must match the running kernel's
# config lineage or vermagic will not match.  -g is added so the .ko
# files carry DWARF for gdb source-level debugging.
#
# Usage:
#   make KDIR=<debug tree>     # build both .ko files
#   make clean

KDIR          ?= $(HOME)/workspace/riscv-bootlab-w1/b2kgdb/linux-dbg
ARCH          ?= riscv
CROSS_COMPILE ?= riscv64-conda-linux-gnu-

ccflags-y += -g

obj-m += bootlab-bugdemo-buggy.o
obj-m += bootlab-bugdemo-fixed.o

all:
	$(MAKE) -C $(KDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) M=$(CURDIR) clean
