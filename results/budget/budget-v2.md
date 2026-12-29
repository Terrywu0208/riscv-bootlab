# Boot-time budget v2 — EDK II main line (after W4/W5 optimisations)

> ⚠️ **Simulated timing.** All values were measured inside QEMU
> (xPack QEMU 9.2.4, TCG). They are *host observations of an emulator*
> and relative A/B material only — never hardware numbers. Method and
> honesty rules: [`docs/method.md`](../../docs/method.md). Baseline:
> [`budget-v1.md`](budget-v1.md). Per-experiment records:
> [`docs/optimization-log/`](../../docs/optimization-log/).

Raw data: [`budget-v2.csv`](budget-v2.csv) (per-run rows, n=5) ·
representative log: [`../logs/budget-v2-tcg-run1.log`](../logs/budget-v2-tcg-run1.log) ·
tools: `tools/serial_logger.py`, `tools/parse_budget.py` (unchanged from v1).

## What changed vs v1

The combined kernel carries exactly the two changes whose individual
A/B records passed the project's noise rule (median shift ≥ 5 % **and**
greater than the baseline IQR — see `docs/method.md`):

| Exp | Change | Individual result (kernel segment) | In v2? |
|---|---|---|---|
| E1 | `CONFIG_ISO9660_FS=n` | 3.151 → 3.037 s (−3.6 %, < baseline IQR) — **no significant difference** | **No** — stays `=y` |
| E2 | `CONFIG_IPV6=n` | 3.151 → 2.831 s (−10.2 %, > IQR) — **counted** | Yes |
| E3 | `CONFIG_PCI=n` | 3.151 → 2.831 s (−10.2 %, > IQR) — **counted** | Yes |
| E4 | production cmdline | measurement-overhead result, not a kernel change | separate line below |

Final `.config` sha256:
`17253f2e9c1ecf743726a67fbaf8e1881cc998d43fb1d11be40965e542b8e2d9`
(= v1 baseline config + `IPV6=n` + `PCI=n`; kernel Image sha256
`0bc192618380647d7dca759c0f0c40272aacb53814aa5217f15e98cef3584c7c`).
Everything else in the five-piece set is unchanged from v1: QEMU
9.2.4, OpenSBI 1.9 @`3440c2d`, EDK II `edk2-stable202611` @`556dcfb`
+ BootMarkDxe, Linux 6.18.71, same QEMU shape, same measurement
cmdline (`console=ttyS0 earlycon=sbi initcall_debug printk.time=1
loglevel=8`).

## TCG results (n=5, host seconds, simulated timing)

| Stage | v1 median (IQR) | v2 median (IQR) | Δ | Method |
|---|---:|---:|---:|---|
| OpenSBI (→ first EDK II output) | 0.421 (0.016) | 0.448 (0.053) | +0.027 | external difference, host serial timestamps |
| SEC/PrePi + early DXE | — | — | — | not separable on this platform (see v1) |
| DXE (BootMark window) | 0.001 (0.000) | 0.001 (0.001) | ~0 | guest time-CSR counters in the markers |
| BDS + kernel load | 0.690 (0.243) | 0.714 (0.220) | +0.024 | host serial timestamps |
| Kernel → shell | 3.151 (0.266) | **2.808 (0.201)** | **−0.343** | host serial timestamps |
| **Total** | **4.253 (0.089)** | **4.006 (0.214)** | **−0.247** | host serial timestamps |

Per-run totals (v2): 4.006 / 4.040 / 4.211 / 3.826 / 3.616 s.

**Total optimisation, arithmetic shown:**

```
(4.253 − 4.006) / 4.253 = 0.247 / 4.253 = 5.8 % faster (total, median)
(3.151 − 2.808) / 3.151 = 0.343 / 3.151 = 10.9 % faster (kernel segment)
```

The firmware stages did not move (their small positive deltas are
inside their own v1 IQRs — the kernel config cannot affect them, and
none is claimed). The whole win is in the kernel segment, as designed.

Guest cross-check: `KERNEL_ALIVE` `/proc/uptime` median 2.27 s (v2)
vs 2.55 s (v1) — same direction, similar size (−0.28 s).

**Sub-additivity, recorded honestly:** E2 and E3 individually each
measured −0.320 s on the kernel segment, but combined they give
−0.343 s, not −0.640 s. The savings overlap (both subsystems' init
paths share contended/emulated work, and part of each single-change
measurement was shared code). The combined number above is the
measured one; nobody summed the individual claims.

## Measurement-integrity note (why there are two v2 batches)

The first combined-kernel batch (5 runs) came back *slower* than
baseline (total median 4.359 s, kernel 3.224 s) — while the host load
average sat at ~2.9 from other tenants on this shared sandbox. The
batch incriminated itself: even *kernel-clock* quantities were
inflated ~3× (`chr_dev_init` 196,605 µs vs 66,744 µs in v1 run 1),
which a config change cannot do — QEMU's virtual clock advances in
real time while starved vCPU threads execute less guest work per
guest second. That batch was **discarded** (logs kept as
`w45-runs/v2-run*.log` in the W4/W5 run set) and re-measured in a
quiet window (load average ≈1.0 → 0.75) together with a
contemporaneous baseline re-check:

| Re-check (same session) | Total median (IQR) | Kernel median (IQR) | Uptime median |
|---|---:|---:|---:|
| Baseline kernel, re-measured | 4.166 (0.292) | 3.012 (0.125) | 2.46 s |
| Combined kernel (= the v2 table above) | 4.006 (0.214) | 2.808 (0.201) | 2.27 s |

The re-measured baseline agrees with v1 (total −2.0 %, kernel
−4.4 % — inside the cross-session noise these TCG numbers carry),
so the v1 comparison above stands; against the contemporaneous
baseline the combined kernel is −3.8 % total / −6.8 % kernel.
Both comparisons are published; the headline uses v1, as planned.

## Production configuration (separate line — never mixed with the above)

Same combined kernel, production cmdline `console=ttyS0 earlycon=sbi`
(no `initcall_debug`, default loglevel), n=5:

| Stage | Median (IQR) |
|---|---:|
| OpenSBI | 0.422 (0.013) |
| DXE (BootMark window) | 0.000 (0.001) |
| BDS + kernel load | 0.670 (0.131) |
| Kernel → shell | 2.293 (0.053) |
| **Total** | **3.375 (0.204)** |

That is 3.375 s vs the 4.253 s v1 *measured* total (−20.6 %) — but
the figure combines the kernel changes **and** the removal of
measurement instrumentation (E4 priced that overhead at ~0.39 s of
kernel segment on the E2 kernel), so it is reported only as this
separate production line, never as "the optimisation result".
Guest uptime median in this configuration: 1.84 s.
