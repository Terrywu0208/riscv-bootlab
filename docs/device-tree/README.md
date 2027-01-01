# Device tree work: a hand-authored node, probed by a real driver

This directory records the project's device tree exercise: take the
device tree QEMU generates for the `virt` machine, add a custom
peripheral node by hand, boot Linux with the modified tree, and prove
— with a purpose-written platform driver and in-guest captures — that
the kernel enumerated the node and bound a driver to it.

Everything here is additive. The main-line (A) and U-Boot (B) boot
budgets are **not** touched by this work: no firmware, kernel config,
or measurement artifact changed. The kernel used is the project's
pinned Linux 6.18.71 with the combined budget-v2 `.config`
(sha256 `17253f2e…b8e2d9`, see `configs/versions.md`).

## Files

| File | What it is |
|---|---|
| `qemu-virt-original.dts` | Decompilation of the DTB QEMU 9.2.4 generates for the project's fixed machine shape, unmodified |
| `qemu-virt-bootlab.dts` | The same tree plus exactly two insertions (below) |
| `../../kernel/dt-regtest/` | The out-of-tree platform driver (`bootlab-regtest.c`) and its Makefile |
| `../../results/logs/b2-dt-serial.log` | Full serial transcript of the verification boot (OpenSBI banner → shell → evidence commands → poweroff) |
| `../../results/logs/b2-dt-guest-capture.txt` | ANSI-stripped extract of the transcript starting at `insmod`, for quick reading |

## How the platform DTB was obtained

QEMU generates the `virt` device tree at machine init; there is no
DTS in any source tree to edit. The generated blob was dumped with
the project's fixed machine shape (`-M virt`, `-smp 2`, `-m 2048`,
`acpi=off`, pflash attached, self-built OpenSBI as `-bios` — the same
shape as `scripts/run-qemu.sh`):

```bash
qemu-system-riscv64 \
  -M virt,pflash0=pflash0,pflash1=pflash1,acpi=off,dumpdtb=qemu-virt.dtb \
  -m 2048 -smp 2 \
  -bios src/opensbi/build/platform/generic/firmware/fw_dynamic.bin \
  -blockdev node-name=pflash0,driver=file,read-only=on,filename=run/RISCV_VIRT_CODE.fd \
  -blockdev node-name=pflash1,driver=file,filename=run/RISCV_VIRT_VARS.run.fd \
  -display none -serial none -monitor none
# -> "qemu-system-riscv64: info: dtb dumped to qemu-virt.dtb. Exiting."

dtc -I dtb -O dts -o qemu-virt-original.dts qemu-virt.dtb   # dtc 1.7.2, from the kernel tree
```

An older `virt.dts` from the W1 work area was *not* reused: it had
been dumped with a different shape (512 MiB RAM), which is exactly the
kind of silent mismatch this step exists to avoid.

## What was changed, and why

`diff qemu-virt-original.dts qemu-virt-bootlab.dts` is two insertions
and nothing else (the modified DTS also round-trips through
`dtc -I dtb -O dts` unchanged):

**1. A reserved-memory carve-out** (new `/reserved-memory` node):

```
reserved-memory {
    #address-cells = <0x02>;
    #size-cells = <0x02>;
    ranges;

    regtest@90000000 {
        reg = <0x00 0x90000000 0x00 0x1000>;
        no-map;
    };
};
```

**2. The peripheral itself**, inside `/soc` (a `simple-bus`, so its
children are turned into platform devices):

```
regtest@90000000 {
    compatible = "bootlab,regtest-1.0";
    reg = <0x00 0x90000000 0x00 0x1000>;
    bootlab,revision = <0x02>;
    bootlab,seed-value = <0xb0071ab5>;
    status = "okay";
};
```

Design choices, stated plainly:

* **The register window is RAM, not an MMIO hole.** `0x90000000` is
  inside the `virt` DRAM (`0x80000000` + 2 GiB). The matching
  `/reserved-memory` entry with `no-map` keeps the kernel's buddy
  allocator and linear map away from the page, so the driver's
  `ioremap` + `readl`/`writel` exercise a real mapping with zero risk
  of an access fault — pointing `reg` at an undecoded MMIO address
  could have faulted or silently aliased another device. The
  trade-off is also stated: this device has no real hardware
  registers; it is a DT-enumeration and driver-binding exercise, and
  the register file is a page of reserved DRAM.
* **Two custom properties** (`bootlab,revision`,
  `bootlab,seed-value`) exist so the probe has something to *read
  from the tree*, not just an address to touch: the driver fails
  probe if either property is missing, writes the seed value into
  register offset 0, and verifies the read-back.
* **Everything else is byte-faithful** to QEMU's generated tree,
  including its quirks (e.g. the `clock-frequency = "", "8@"`
  decompilation artefact on the serial node was left alone).

The modified tree was compiled with padding so QEMU has room for
its run-time fixups (`/chosen` bootargs, initrd start/end, rng-seed):

```bash
dtc -I dts -O dtb -p 0x1000 -o qemu-virt-bootlab.dtb qemu-virt-bootlab.dts
```

(The `interrupts_extended_property` warnings dtc prints are about
phandle references lost in the *original* decompilation; they are
present with or without our insertions and the compile succeeds.)

## The driver

`kernel/dt-regtest/bootlab-regtest.c` is a minimal platform driver
with an `of_match_table` for `bootlab,regtest-1.0`. On probe it:

1. takes the `reg` resource and `devm_ioremap_resource()`s it,
2. reads `bootlab,revision` and `bootlab,seed-value` via
   `of_property_read_u32()` (probe fails if either is absent),
3. writes the seed to offset 0 and a fixed magic (`0x600d1ab5`) to
   offset 4, reads both back, and fails with `-EIO` on mismatch,
4. prints one unambiguous line:
   `BOOTLAB_DT_PROBE_OK reg=… size=… revision=… seed=… seed_readback=… magic_readback=…`.

Build (defaults in the Makefile point at the project's kernel tree;
the tree must match the running kernel's config lineage or vermagic
will not match — here `6.18.71 SMP mod_unload riscv`):

```bash
make -C kernel/dt-regtest        # produces bootlab-regtest.ko
                                 # (build from a scratch copy of the
                                 #  directory to keep artefacts out of
                                 #  the repo — see Reproduce, step 3)
```

Two tree-state repairs were needed before the out-of-tree build
would go through, both recorded here because they are the sort of
thing that actually eats an afternoon: the kernel tree had only ever
been built with `make Image`, so it had **no top-level
`Module.symvers`** (restored from the tree's own `vmlinux.symvers`,
which its modpost had produced during the vmlinux link) and **no
`scripts/module.lds`** (produced by `make modules_prepare`). Without
the first, modpost reports every vmlinux symbol as undefined; without
the second, the final link stage fails with the misleading
`No rule to make target 'bootlab-regtest.ko'`.

## How the modified tree reaches the kernel (and why not via EDK II)

This exercise boots the kernel **directly**:

```bash
qemu-system-riscv64 -M virt,acpi=off -m 2048 -smp 2 \
  -bios src/opensbi/build/platform/generic/firmware/fw_dynamic.bin \
  -kernel src/linux/arch/riscv/boot/Image \
  -dtb qemu-virt-bootlab.dtb \
  -initrd b2dt-initrd.cpio \
  -append "console=ttyS0 earlycon=sbi" \
  -display none -serial pty -monitor none
```

Reason: in the main-line chain, the device tree the kernel sees is
the one QEMU generates and hands through OpenSBI/EDK II — there is no
supported injection point for a hand-authored DTB in that chain.
QEMU's `-dtb` only takes effect on the direct kernel-boot path,
where QEMU loads our blob, applies its `/chosen` fixups, and passes
it to OpenSBI → kernel. Same OpenSBI binary, same kernel image, same
cmdline as the main line; only the delivery path and the DT differ.

The module reaches the guest through the `-initrd` cpio (built with
the kernel tree's `gen_init_cpio`; it contains only
`/bootlab-regtest.ko`). The kernel's built-in initramfs is untouched:
the kernel unpacks the built-in initramfs first and the external
initrd on top of it, so `/init` still runs and the `.ko` simply
appears in the rootfs, ready for `insmod` from the shell.

## Driving the guest shell (sandbox notes)

Getting an interactive serial session in this sandbox took three
attempts; the failure modes are environment facts worth keeping:

* `-serial unix:…,server,nowait` **delivered no guest output at all**
  (client connected, 180 s, zero bytes) — while the identical guest
  booted fine with `-serial file:`. Not used again here.
* `-serial pty` works, but output produced **before the pty's slave
  side is first opened is discarded**: a late attach sees a silent,
  already-booted guest (verified by probing the pty — the shell
  answered a carriage return with a fresh `~ #` prompt).
* What works: a small expect-style driver
  (`serial_expect.py`, kept with the project's working files) that
  spawns QEMU itself, discovers the new pty by diffing `/dev/pts`
  across the spawn, attaches immediately, puts the pty in raw mode,
  and sends each command followed by a unique echo marker. The
  transcript's `[expect]` lines are that driver's annotations.

## Evidence trail (from `results/logs/b2-dt-serial.log`)

Boot reaches the shell (`BOOT_OK riscv-bootlab`), then:

```
~ # insmod /bootlab-regtest.ko; echo INSMOD_RC=$?
[    4.964240] bootlab-regtest 90000000.regtest: BOOTLAB_DT_PROBE_OK reg=0x0000000090000000 size=0x0000000000001000 revision=2 seed=0xb0071ab5 seed_readback=0xb0071ab5 magic_readback=0x600d1ab5
INSMOD_RC=0
```

* The kernel created a platform device named **`90000000.regtest`**
  from our node: it appears in `ls /sys/bus/platform/devices/`.
* The driver is **bound** to it: `ls
  /sys/bus/platform/drivers/bootlab-regtest/` lists
  `90000000.regtest` (alongside `bind`, `unbind`, `module`,
  `uevent`).
* The live tree in the guest matches the authored DTS —
  `/proc/device-tree/soc/regtest@90000000/` contains `compatible`,
  `reg`, `bootlab,revision`, `bootlab,seed-value`, `name`, `status`,
  and `xxd` reads back (DT cells are big-endian):
  * `compatible` → `bootlab,regtest-1.0\0`
  * `reg` → `00000000 90000000 00000000 00001000`
    (= address `0x90000000`, size `0x1000`)
  * `bootlab,revision` → `00000002`
  * `bootlab,seed-value` → `b0071ab5`
* The carve-out is live too: `/proc/device-tree/reserved-memory/
  regtest@90000000/` contains `name`, `no-map`, `reg`, with the same
  `reg` value.

## Reproduce

Paths below are relative to the W1 workdir (kernel tree in `src/`,
repo checked out beside it); run from there.

```bash
# 1. dump + decompile the platform DT (command above) -> qemu-virt-original.dts
# 2. add the two insertions                          -> qemu-virt-bootlab.dts
dtc -I dts -O dtb -p 0x1000 -o qemu-virt-bootlab.dtb qemu-virt-bootlab.dts
# 3. build the module — from a scratch copy of the source dir, so the
#    kbuild artefacts stay out of the repo:
cp -r ../riscv-bootlab/kernel/dt-regtest ./modbuild
make -C modbuild
# 4. pack it as the external initrd
printf 'file /bootlab-regtest.ko %s 0644 0 0\n' "$PWD/modbuild/bootlab-regtest.ko" > b2dt-initrd.spec
src/linux/usr/gen_init_cpio b2dt-initrd.spec > b2dt-initrd.cpio
# 5. boot directly with the custom DTB (command above) and, at the shell:
insmod /bootlab-regtest.ko
dmesg | grep BOOTLAB
```

Expected: `INSMOD_RC=0` and the `BOOTLAB_DT_PROBE_OK` line exactly
as captured in the evidence log.
