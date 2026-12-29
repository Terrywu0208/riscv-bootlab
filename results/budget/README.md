# Five-stage boot-time budget

The project's main deliverable lives here: `budget-v1.csv` / `budget-v1.md`
(baseline, W3) and `budget-v2.*` (after optimizations, W5).

Columns: stage · anchor start · anchor end · duration (median, n=5) ·
share % · measurement method · source log.

Two tables, always separate: the EDK II main line and the U-Boot bootstage
comparison chain. All values are simulated timing — see the README's
honesty notice and `docs/method.md`.

Status: **budget v2 published** (W5, 2026-12-29) — EDK II main line
after the W4/W5 optimisations, in `budget-v2.md` / `budget-v2.csv`:
total median **4.006 s** vs v1's 4.253 s (**−5.8 %**, simulated
timing, TCG, n=5; kernel segment −10.9 %), from the two kernel config
changes that passed the noise rule (`IPV6=n`, `PCI=n` — records in
`docs/optimization-log/`), plus a separately-reported production
cmdline line (3.375 s). Budget v2 also documents a discarded,
host-load-contaminated first batch and the contemporaneous baseline
re-check that replaced it.

Budget v1 (W3, 2026-12-29): n=5 TCG baseline (total median 4.253 s
host, simulated timing) + n=3 icount determinism check, in
`budget-v1.md` / `budget-v1.csv`, with `initcall-top20-v1.csv`
alongside. The U-Boot comparison spike is **deferred** — see
`budget-uboot-v1.md` for the exact blocker; it contains no numbers
yet and must not be cited as if it did.
