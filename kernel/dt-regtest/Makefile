# Out-of-tree build for the bootlab-regtest module.
#
# Defaults target this project's pinned kernel tree in the W1 workdir
# (Linux 6.18.71, combined budget-v2 .config, sha256 17253f2e...b8e2d9);
# the module must be built against the tree/config lineage of the
# kernel it is loaded into, or vermagic will not match. Override KDIR,
# ARCH and CROSS_COMPILE to build against another tree.
#
# Usage:
#   make            # build bootlab-regtest.ko
#   make clean

KDIR          ?= $(HOME)/workspace/riscv-bootlab-w1/src/linux
ARCH          ?= riscv
CROSS_COMPILE ?= riscv64-conda-linux-gnu-

obj-m += bootlab-regtest.o

all:
	$(MAKE) -C $(KDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KDIR) ARCH=$(ARCH) CROSS_COMPILE=$(CROSS_COMPILE) M=$(CURDIR) clean
