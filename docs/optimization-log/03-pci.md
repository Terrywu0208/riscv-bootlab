# 03 — Remove the PCI subsystem from the kernel

- Stage affected: Linux kernel → shell
- Change (files / config / DT nodes): kernel `.config` only —
  `CONFIG_PCI` `y` → not set (single change against the budget-v1
  baseline config; everything else identical). `.config` sha256
  `681577ac7e3672aea9dbe65534557004e0f8d02ec8b4f9b3b80743f89eb77b57`.
  The QEMU device tree still describes the `virt` PCI host bridge; a
  PCI-less kernel simply never probes it.
- Why (hypothesis): `gen_pci_driver_init` cost 78,889 µs of
  kernel-clock time in the v1 initcall Top-20, and PCI core brings its
  own bus scan and driver registration with it. This boot uses **no**
  PCI device: the kernel arrives via EDK II fw_cfg, the rootfs is the
  built-in initramfs, the console is the platform 16550 serial port,
  and the pflash devices are firmware-side. PCI is dead weight here.
- Method: TCG relative A/B, n=5, median + IQR, identical measurement
  cmdline (`console=ttyS0 earlycon=sbi initcall_debug printk.time=1
  loglevel=8`), `tools/serial_logger.py` + `tools/parse_budget.py`.
  (Time-boxed per plan: the kernel booted to `BOOT_OK` on the first
  two attempts, 5/5 in the full set, so no failure path was needed.)
- Before: kernel → shell **3.151 s** (IQR 0.266); total **4.253 s**
  (IQR 0.089) — budget v1.
- After: kernel → shell **2.831 s** (IQR 0.083); total **3.997 s**
  (IQR 0.165).
- Verdict: **counted.** Kernel segment −0.320 s (−10.2 %) — more than
  5 % *and* more than the baseline IQR (0.266 s). Total −0.256 s
  (−6.0 %), also beyond its baseline IQR (0.089 s). The guest clock
  corroborates: `KERNEL_ALIVE` `/proc/uptime` median 2.30 s vs 2.55 s
  at baseline (−0.25 s), and `gen_pci_driver_init` is absent from the
  E3 log. As with IPv6, the saving is several times the single
  initcall's 79 µs because the subsystem's whole init path (core,
  bus enumeration, quirks, driver registrations) disappears.
  Carried into the combined kernel for budget v2.
- Raw logs: `~/workspace/riscv-bootlab-w1/w45-runs/e3-run{1..5}.log`
  (per-run CSVs alongside), build log `w45-runs/build-e3.log`.
