# 04 — Production kernel command line (drop the measurement instrumentation)

- Stage affected: Linux kernel → shell (and total)
- Change (files / config / DT nodes): **no rebuild** — QEMU `-append`
  only. From the measurement cmdline
  `console=ttyS0 earlycon=sbi initcall_debug printk.time=1 loglevel=8`
  to the production cmdline `console=ttyS0 earlycon=sbi`, on the best
  kernel from E1–E3 (the E2 kernel, `CONFIG_IPV6=n`, total median
  3.877 s under the measurement cmdline).
- Why (hypothesis): `docs/method.md` warns that measurement overhead is
  real: `initcall_debug` makes the kernel print two lines for each of
  ~620 initcalls, and every line is emulated serial output under TCG.
  This experiment prices that overhead instead of guessing it — and
  measures the configuration anyone would actually ship.
- Method: TCG, n=5, median + IQR, `tools/serial_logger.py` +
  `tools/parse_budget.py`. Reported as its own "production
  configuration" line — **never** mixed into the measurement-cmdline
  A/B comparisons, per the task rules.
- Before (same E2 kernel, measurement cmdline): kernel → shell
  **2.831 s** (IQR 0.092); total **3.877 s** (IQR 0.107).
- After (production cmdline): kernel → shell **2.446 s** (IQR 0.024);
  total **3.565 s** (IQR 0.049).
- Verdict: **counted as a measurement-overhead result, not as a kernel
  optimisation.** Removing the instrumentation saves 0.385 s of
  kernel-segment host time (−13.6 % of the measured segment) and
  0.312 s of total (−8.0 %) on identical kernel code. Two consequences,
  both recorded rather than smoothed over: (1) every kernel-segment
  number in budgets v1/v2 is inflated by roughly this overhead — the
  guest's own view is the `KERNEL_ALIVE` uptime; (2) the production
  runs are visibly *less noisy* (IQR 0.024–0.049 s vs 0.09–0.6 s),
  because ~1,500 fewer serial lines means ~1,500 fewer chances for
  host scheduling to leak into the measurement. The production
  configuration is re-measured on the final combined kernel in
  budget v2 and reported there as a separate line.
- Raw logs: `~/workspace/riscv-bootlab-w1/w45-runs/e4-run{1..5}.log`
  (per-run CSVs alongside).
