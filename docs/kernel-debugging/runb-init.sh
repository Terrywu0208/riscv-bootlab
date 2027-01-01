#!/bin/sh
# riscv-bootlab B2 Run B guest driver: self-driving sequence for the
# kgdb session.  gdb owns the serial line exclusively in this run, so
# every guest-side step happens here, on a fixed script.
/bin/mount -t proc proc /proc
/bin/mount -t sysfs sysfs /sys
/bin/mount -t devtmpfs devtmpfs /dev
echo "BOOT_OK riscv-bootlab"
export PATH=/bin:/usr/bin:/sbin:/usr/sbin
insmod /bootlab-bugdemo-buggy.ko; echo INSMOD_RC=$?
for f in .text .data .bss .rodata .rodata.str1.8 .text.unlikely .init.text .exit.text .exit.data .init.data .modinfo .sbss .gnu.linkonce.this_module; do echo "SECT $f $(cat /sys/module/bootlab_bugdemo_buggy/sections/$f)"; done
echo 1 > /proc/sys/kernel/sysrq
sleep 2
echo FIRING_SYSRQ_G
echo g > /proc/sysrq-trigger
echo BACK_FROM_SYSRQ_G
sleep 2
echo FIRING_TRIGGER
(echo 1 > /proc/bootlab_bug/trigger); echo TRIGGER_RC=$?
sleep 3
echo RUN_B_GUEST_DONE
exec /usr/bin/setsid /bin/cttyhack /bin/sh
