#!/usr/bin/env python3
"""serial_logger.py — run one QEMU boot and timestamp every serial line.

Runs the project's fixed QEMU shape (see docs/method.md) with the serial
console on a unix-socket chardev, and writes the guest's serial output to
a log file with every line prefixed by a *host* monotonic timestamp:

    [   12.345] OpenSBI v1.9
    [   13.001] BOOTMARK,ENTRY,5135047
    ...

The timestamp is the host time (seconds since just before QEMU launch,
3 decimals) at which the line's terminating newline arrived. These are
host observations of a TCG-emulated guest — they are *not* guest time.
Guest-time values come from the BOOTMARK counters / kernel printk clock
and are extracted by parse_budget.py.

Fixed QEMU shape (do not improvise — changing it creates a new baseline):

    qemu-system-riscv64 -M virt,pflash0=pflash0,pflash1=pflash1,acpi=off
      -m 2048 -smp 2
      -bios <OpenSBI fw_dynamic.bin>
      -blockdev node-name=pflash0,driver=file,read-only=on,filename=<CODE.fd>
      -blockdev node-name=pflash1,driver=file,filename=<fresh VARS copy>
      -kernel <Image> -append <cmdline>
      -display none -monitor none
      -chardev socket,id=ser0,path=<sock>,server=on,wait=off
      -serial chardev:ser0

The VARS image is copied fresh for every run (UEFI variables must not
leak between runs). With --icount, `-icount shift=7,sleep=off` is added
(the shared deterministic mode, configs/icount.md).

The run ends when the BOOT_OK sentinel is seen in the stream (plus a
short grace period so the shell prompt lands in the log) or when
--timeout expires; QEMU is then terminated.

Exit status: 0 if BOOT_OK was seen, 2 on timeout, 1 on launch errors.

Usage:
    tools/serial_logger.py --log boot.log [--timeout 300] [--icount]
        [--qemu PATH] [--opensbi PATH] [--code PATH] [--vars PATH]
        [--kernel PATH] [--append CMDLINE] [--rundir DIR]
"""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

W1 = os.path.expanduser("~/workspace/riscv-bootlab-w1")
DEFAULTS = {
    "qemu": os.path.join(W1, "xpack-qemu/bin/qemu-system-riscv64"),
    "opensbi": os.path.join(
        W1, "src/opensbi/build/platform/generic/firmware/fw_dynamic.bin"
    ),
    "code": os.path.join(W1, "run-w2/RISCV_VIRT_CODE.fd"),
    "vars": os.path.join(W1, "run-w2/RISCV_VIRT_VARS.fd"),
    "kernel": os.path.join(W1, "run-w2/Image-w2-good"),
    "append": "console=ttyS0 earlycon=sbi",
}

GRACE_AFTER_BOOT_OK = 3.0  # seconds of extra capture after the sentinel


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", required=True, help="output log file")
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--icount", action="store_true",
                    help="add -icount shift=7,sleep=off (deterministic mode)")
    ap.add_argument("--rundir", default=None,
                    help="scratch dir for VARS copy + socket (default: mkdtemp)")
    for key in ("qemu", "opensbi", "code", "vars", "kernel", "append"):
        ap.add_argument(f"--{key}", default=DEFAULTS[key])
    args = ap.parse_args()

    for path, what in ((args.qemu, "qemu"), (args.opensbi, "opensbi"),
                       (args.code, "pflash CODE"), (args.vars, "pflash VARS"),
                       (args.kernel, "kernel")):
        if not os.path.isfile(path):
            print(f"serial_logger: missing {what}: {path}", file=sys.stderr)
            return 1

    rundir = args.rundir or tempfile.mkdtemp(prefix="riscv-bootlab-run-")
    os.makedirs(rundir, exist_ok=True)
    vars_copy = os.path.join(rundir, "VARS.fd")
    shutil.copyfile(args.vars, vars_copy)
    sock_path = os.path.join(rundir, "ser.sock")
    if os.path.exists(sock_path):
        os.unlink(sock_path)

    cmd = [
        args.qemu,
        "-M", "virt,pflash0=pflash0,pflash1=pflash1,acpi=off",
        "-m", "2048", "-smp", "2",
        "-bios", args.opensbi,
        "-blockdev",
        f"node-name=pflash0,driver=file,read-only=on,filename={args.code}",
        "-blockdev",
        f"node-name=pflash1,driver=file,filename={vars_copy}",
        "-kernel", args.kernel,
        "-append", args.append,
        "-display", "none", "-monitor", "none",
        "-chardev", f"socket,id=ser0,path={sock_path},server=on,wait=off",
        "-serial", "chardev:ser0",
    ]
    if args.icount:
        cmd += ["-icount", "shift=7,sleep=off"]

    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)

    # Connect to the serial socket (QEMU creates it at startup).
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    deadline = t0 + 30.0
    while True:
        try:
            sock.connect(sock_path)
            break
        except OSError:
            if time.monotonic() > deadline or proc.poll() is not None:
                print("serial_logger: could not connect to serial socket",
                      file=sys.stderr)
                proc.kill()
                return 1
            time.sleep(0.05)
    sock.settimeout(0.2)

    seen_boot_ok = False
    boot_ok_at = None
    buf = b""
    timed_out = False
    with open(args.log, "w", encoding="utf-8", errors="replace") as logf:
        logf.write(f"# serial_logger run: {' '.join(cmd)}\n")
        logf.write(f"# mode: {'icount shift=7,sleep=off' if args.icount else 'TCG'}\n")
        logf.flush()
        while True:
            now = time.monotonic()
            if seen_boot_ok and now - boot_ok_at > GRACE_AFTER_BOOT_OK:
                break
            if now - t0 > args.timeout:
                timed_out = True
                break
            if proc.poll() is not None and not buf:
                break
            try:
                data = sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            buf += data
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                ts = time.monotonic() - t0
                line = raw.decode("utf-8", errors="replace").rstrip("\r")
                logf.write(f"[{ts:9.3f}] {line}\n")
                logf.flush()
                if "BOOT_OK" in line and not seen_boot_ok:
                    seen_boot_ok = True
                    boot_ok_at = time.monotonic()
        if buf:  # trailing partial line
            ts = time.monotonic() - t0
            line = buf.decode("utf-8", errors="replace").rstrip("\r")
            logf.write(f"[{ts:9.3f}] {line}\n")
            if "BOOT_OK" in line:
                seen_boot_ok = True

    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    sock.close()

    elapsed = time.monotonic() - t0
    print(f"serial_logger: log={args.log} elapsed={elapsed:.1f}s "
          f"boot_ok={seen_boot_ok} timeout={timed_out}")
    return 0 if seen_boot_ok else 2


if __name__ == "__main__":
    sys.exit(main())
