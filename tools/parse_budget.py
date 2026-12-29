#!/usr/bin/env python3
"""parse_budget.py — turn one timestamped serial log into budget rows.

Input: a log produced by tools/serial_logger.py (every line prefixed
with a host monotonic timestamp ``[  12.345]``). Output: CSV rows with
columns ``run,stage,anchor_start,anchor_end,duration_s,method,notes``.

Anchor definitions (the contract for budget v1 — also written into
results/budget/budget-v1.md):

* total — first OpenSBI banner line -> BOOT_OK line. Host timestamps.
* OpenSBI — first OpenSBI banner line -> first EDK II output line.
  External difference method on host timestamps; it necessarily includes
  serial print overhead (labelled as such in every table).
* SEC/PrePi + early DXE — first EDK II output line -> BOOTMARK,ENTRY line.
  Host timestamps; cross-checked against the BOOTMARK guest counter.
* DXE (BootMark driver window) — BOOTMARK,ENTRY -> BOOTMARK,READY using
  the GUEST counters inside the markers themselves (counter delta /
  10 MHz = guest seconds; the `virt` timebase is 10 MHz, verified from
  the DTB in W1). The host-timestamp delta for the same window is
  reported in the notes when it differs materially.
* BDS + kernel load — BOOTMARK,READY line -> first kernel printk line.
  Host timestamps.
* Kernel -> shell — first kernel printk line -> BOOT_OK line. Host
  timestamps, cross-checked with the KERNEL_ALIVE /proc/uptime value
  printed by /init (kernel-clock duration from kernel start to /init;
  BOOT_OK is printed immediately after, so the two must agree closely).

Observed anchor-ordering caveat (RiscVVirt, edk2-stable202611): the
"RISC-V EDK2 firmware version" banner is printed by BDS *after* DXE
driver dispatch, so the BOOTMARK markers precede it in the stream. The
first EDK II-attributable output line is therefore the BOOTMARK,ENTRY
line itself. Consequences, honestly applied below:

* The OpenSBI row's end anchor is the BOOTMARK,ENTRY line (the first
  observable EDK II output). Everything OpenSBI does before its first
  print is included; nothing after ENTRY is.
* The "SEC/PrePi + early DXE" interval (first EDK II output ->
  BOOTMARK,ENTRY) collapses to the same line: SEC/PrePi emits no serial
  output on this PEI-less platform and there is no PerformanceLib/FPDT
  record to split it out with (see W2 FPDT spike). The row is emitted
  with an empty duration and a note, instead of a fabricated number.
  The combined OpenSBI..ENTRY span is bounded in *guest* time by the
  ENTRY counter itself (ticks since reset / 10 MHz), which is reported
  in the OpenSBI row's notes.

Usage:
    tools/parse_budget.py LOG [--run RUN_ID] [--csv OUT.csv]
"""

import argparse
import csv
import io
import re
import sys

TIMEBASE_HZ = 10_000_000  # QEMU virt RISC-V time CSR, verified from DTB (W1)

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-B]|\x1b[=>]")
HOST_TS_RE = re.compile(r"^\[\s*(\d+\.\d+)\]\s?(.*)$")
KERNEL_TS_RE = re.compile(r"\[\s*(\d+\.\d+)\]")
BOOTMARK_RE = re.compile(r"BOOTMARK,(ENTRY|READY),(\d+)")
UPTIME_RE = re.compile(r"KERNEL_ALIVE uptime=(\d+\.\d+)")


def clean(text: str) -> str:
    return ANSI_RE.sub("", text)


def load_lines(path):
    """Return list of (host_ts, cleaned_content)."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            m = HOST_TS_RE.match(raw)
            if not m:
                continue
            out.append((float(m.group(1)), clean(m.group(2))))
    return out


def first_idx(lines, pred):
    for i, (_, content) in enumerate(lines):
        if pred(content):
            return i
    return None


def parse(path):
    lines = load_lines(path)
    if not lines:
        raise SystemExit(f"parse_budget: no timestamped lines in {path}")

    i_opensbi = first_idx(lines, lambda c: "OpenSBI v" in c)
    i_banner = first_idx(lines, lambda c: "RISC-V EDK2 firmware version" in c)
    i_entry = first_idx(lines, lambda c: "BOOTMARK,ENTRY" in c)
    i_ready = first_idx(lines, lambda c: "BOOTMARK,READY" in c)
    i_kernel = first_idx(lines, lambda c: KERNEL_TS_RE.search(c) is not None)
    i_bootok = first_idx(lines, lambda c: "BOOT_OK" in c)

    missing = [name for name, i in (
        ("OpenSBI banner", i_opensbi), ("BOOTMARK,ENTRY", i_entry),
        ("BOOTMARK,READY", i_ready), ("first kernel printk", i_kernel),
        ("BOOT_OK", i_bootok)) if i is None]
    if missing:
        raise SystemExit(f"parse_budget: anchors missing in {path}: {missing}")

    ts = [t for t, _ in lines]

    def bootmark_counter(i):
        m = BOOTMARK_RE.search(lines[i][1])
        return int(m.group(2)) if m else None

    entry_counter = bootmark_counter(i_entry)
    ready_counter = bootmark_counter(i_ready)

    uptime = None
    i_alive = first_idx(lines, lambda c: "KERNEL_ALIVE" in c)
    if i_alive is not None:
        m = UPTIME_RE.search(lines[i_alive][1])
        if m:
            uptime = float(m.group(1))

    rows = []

    def row(stage, a, b, dur, method, notes=""):
        rows.append({
            "stage": stage, "anchor_start": a, "anchor_end": b,
            "duration_s": "" if dur is None else f"{dur:.3f}",
            "method": method, "notes": notes,
        })

    total = ts[i_bootok] - ts[i_opensbi]
    row("total", "first OpenSBI banner line", "BOOT_OK line", total,
        "host serial timestamps (serial_logger)")

    opensbi = ts[i_entry] - ts[i_opensbi]
    notes = ("end anchor = BOOTMARK,ENTRY, the first observable EDK II "
             "output (the EDK2 version banner is printed later, by BDS); "
             "includes serial print overhead")
    if entry_counter is not None:
        notes += (f"; guest bound: ENTRY counter = {entry_counter} ticks "
                  f"= {entry_counter / TIMEBASE_HZ:.3f} s since reset "
                  f"(OpenSBI+SEC/PrePi+early DXE combined, guest clock)")
    if i_banner is not None:
        notes += (f"; banner-based interval (diagnostic only): "
                  f"{ts[i_banner] - ts[i_opensbi]:.3f} s")
    row("opensbi", "first OpenSBI banner line",
        "BOOTMARK,ENTRY line (first EDK II output)", opensbi,
        "external difference, host serial timestamps", notes)

    row("sec_prepi_early_dxe", "first EDK II output line",
        "BOOTMARK,ENTRY line", None,
        "not separable on this platform",
        "first EDK II output IS the BOOTMARK,ENTRY line: SEC/PrePi emits "
        "no serial output on PEI-less RiscVVirt and no FPDT/PerformanceLib "
        "record exists to split it (W2 spike); its time is inside the "
        "opensbi row and bounded by the ENTRY guest counter")

    dxe_guest = None
    dxe_host = ts[i_ready] - ts[i_entry]
    if entry_counter is not None and ready_counter is not None:
        dxe_guest = (ready_counter - entry_counter) / TIMEBASE_HZ
    notes = f"host-timestamp delta for the same window: {dxe_host:.3f} s"
    if dxe_guest is not None and abs(dxe_guest - dxe_host) > 0.05 * max(dxe_host, 1e-9):
        notes += " (differs materially from guest value — guest value is authoritative here)"
    row("dxe_bootmark_window", "BOOTMARK,ENTRY", "BOOTMARK,READY",
        dxe_guest if dxe_guest is not None else dxe_host,
        "guest time-CSR counters inside the markers (delta / 10 MHz)"
        if dxe_guest is not None else "host serial timestamps", notes)

    bds = ts[i_kernel] - ts[i_ready]
    row("bds_kernel_load", "BOOTMARK,READY line", "first kernel printk line",
        bds, "host serial timestamps",
        "includes the EDK2 version banner, the boot-options countdown "
        "window and the fw_cfg kernel handoff")

    kernel = ts[i_bootok] - ts[i_kernel]
    notes = ""
    if uptime is not None:
        notes = (f"cross-check: KERNEL_ALIVE /proc/uptime = {uptime:.2f} s "
                 f"(kernel clock, kernel start -> /init; BOOT_OK follows "
                 f"immediately)")
    row("kernel_to_shell", "first kernel printk line", "BOOT_OK line",
        kernel, "host serial timestamps", notes)

    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log")
    ap.add_argument("--run", default="run1", help="run id written to the CSV")
    ap.add_argument("--csv", default=None, help="output CSV (default: stdout)")
    args = ap.parse_args()

    rows = parse(args.log)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["run", "stage", "anchor_start",
                                        "anchor_end", "duration_s",
                                        "method", "notes"])
    w.writeheader()
    for r in rows:
        w.writerow({"run": args.run, **r})
    if args.csv:
        with open(args.csv, "w", encoding="utf-8") as f:
            f.write(buf.getvalue())
    else:
        sys.stdout.write(buf.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
