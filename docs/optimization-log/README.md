# Optimization log

One file per optimization, named `NN-short-name.md`. Every record uses the
same template — no record, no claim:

```markdown
# NN — <what changed>

- Stage affected:
- Change (files / config / DT nodes):
- Why (hypothesis):
- Method: TCG relative A/B, n=5, median + IQR (or icount, stated explicitly)
- Before: <median> (IQR …)
- After:  <median> (IQR …)
- Verdict: counted (≥5% and > IQR) / no significant difference / reverted
- Raw logs: results/logs/…
```

Planned candidates (hypotheses, not promises): DXE driver pruning,
virtio MMIO-vs-PCI path selection, measurement vs. production DEBUG
settings, BDS boot-option pruning, kernel config pruning, initcall
attribution via `initcall_blacklist`, rootfs form (initramfs vs virtio-blk),
device-tree pruning. An honest "no significant difference" is a valid
result and stays in the log.
