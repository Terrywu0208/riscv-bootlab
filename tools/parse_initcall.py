#!/usr/bin/env python3
"""parse_initcall.py — extract initcall durations from a boot log.

Input: a serial log (ideally produced by tools/serial_logger.py, i.e.
host-timestamp prefixed; a plain dmesg capture also works). The guest
must have been booted with `initcall_debug printk.time=1 loglevel=8` so
the kernel prints one

    [    1.234567] initcall foo_init+0x0/0x120 returned 0 after 1234 usecs

line per initcall. This tool strips host prefixes and ANSI escapes,
sums duplicate function names, and writes the Top-N (default 20) as
CSV with columns ``function,duration_us``, sorted by duration
descending.

It can also emit the cleaned kernel-only dmesg (host prefixes stripped)
with --dmesg, which is the input scripts/bootgraph.pl expects.

Usage:
    tools/parse_initcall.py LOG [--top 20] [--csv OUT.csv] [--dmesg OUT.txt]
"""

import argparse
import csv
import io
import re
import sys
from collections import defaultdict

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-B]|\x1b[=>]")
HOST_TS_RE = re.compile(r"^\[\s*\d+\.\d+\]\s?(.*)$")
KERNEL_LINE_RE = re.compile(r"\[\s*\d+\.\d+\]")
INITCALL_RE = re.compile(
    r"initcall\s+([A-Za-z0-9_.]+)(?:\+0x[0-9a-fA-F]+/0x[0-9a-fA-F]+)?"
    r"\s+returned\s+0\s+after\s+(\d+)\s+usecs")


def iter_contents(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            m = HOST_TS_RE.match(raw)
            content = m.group(1) if m else raw
            yield ANSI_RE.sub("", content)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--csv", default=None, help="output CSV (default: stdout)")
    ap.add_argument("--dmesg", default=None,
                    help="also write cleaned kernel-only dmesg here")
    args = ap.parse_args()

    totals = defaultdict(int)
    counts = defaultdict(int)
    dmesg_lines = []
    for content in iter_contents(args.log):
        if KERNEL_LINE_RE.search(content):
            dmesg_lines.append(content)
        m = INITCALL_RE.search(content)
        if m:
            totals[m.group(1)] += int(m.group(2))
            counts[m.group(1)] += 1

    if args.dmesg:
        with open(args.dmesg, "w", encoding="utf-8") as f:
            f.write("\n".join(dmesg_lines) + "\n")

    if not totals:
        print("parse_initcall: no initcall lines found "
              "(was the guest booted with initcall_debug?)", file=sys.stderr)
        return 2

    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:args.top]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["function", "duration_us"])
    for fn, dur in top:
        w.writerow([fn, dur])
    if args.csv:
        with open(args.csv, "w", encoding="utf-8") as f:
            f.write(buf.getvalue())
    else:
        sys.stdout.write(buf.getvalue())
    print(f"parse_initcall: {len(totals)} distinct initcalls, "
          f"{sum(counts.values())} lines", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
