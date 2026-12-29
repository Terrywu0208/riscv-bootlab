# icount deterministic mode — shared setting with P3 (interface #4)

Both projects (P2 riscv-bootlab, P3 hil-ci-farm) use **one** icount
configuration for regression comparison. If it ever changes, it changes in
both repos in the same week, and old icount numbers are never compared
against new-setting numbers.

```
-icount shift=7,sleep=off
```

* `shift=7`: each executed guest instruction advances virtual time by
  2^7 ns = 128 ns. The value is arbitrary by design — what matters is that
  it is fixed and shared, not that it is "realistic".
* `sleep=off`: virtual time does not jump forward while a vCPU sleeps.
  (`sleep=on` and `shift=auto` are banned for measurement: both break
  determinism/comparability.)
* QEMU version is part of the setting: numbers are only comparable under
  the pinned QEMU in `configs/versions.md` (currently 9.2.4). A QEMU bump
  rebaselines both projects.
* icount time is **not cycle-accurate** (QEMU's own documentation) and its
  absolute values have no hardware meaning. Its only job here: the same
  image + same inputs ⇒ the same virtual-time numbers, run after run, so a
  regression stands out immediately.
* TCG (non-icount) runs remain the source for relative A/B percentages.
  The two data sets are never mixed or converted into each other
  (`docs/method.md`).

Status: proposed by P2 with the W1 report (2026-12-29) and **confirmed by
P3 the same day** after P3 inspected this file, `run-qemu.sh` and
`configs/versions.md`. In effect. `scripts/run-qemu.sh --icount`
implements exactly this string.

P3's operating notes (no file changes required on the P2 side): P3 calls
`run-qemu.sh` with the fixed `-smp 2` / `-m 2048` shape, adds
`--extra "-nic none"` for network-less runs, and judges boot success
**only** by the serial-log sentinel (`BOOT_OK` / `Shell>`) — never by the
script's exit code, which its own wrapper normalises.
