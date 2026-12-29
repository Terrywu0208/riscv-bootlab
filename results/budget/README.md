# Five-stage boot-time budget

The project's main deliverable lives here: `budget-v1.csv` / `budget-v1.md`
(baseline, W3) and `budget-v2.*` (after optimizations, W5).

Columns: stage · anchor start · anchor end · duration (median, n=5) ·
share % · measurement method · source log.

Two tables, always separate: the EDK II main line and the U-Boot bootstage
comparison chain. All values are simulated timing — see the README's
honesty notice and `docs/method.md`.

Status: no measurements yet (W1 bring-up in progress).
