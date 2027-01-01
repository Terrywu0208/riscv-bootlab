# Kernel debugging with kgdb — B2 Task 2

Root-causing a deliberate NULL-pointer bug in an out-of-tree kernel
module with a live kgdb session: breakpoints inside the module, the
faulting pointer inspected *before* the dereference executes, the
faulting PC mapped to the exact source line, then the fix and its
verification. Everything below was measured in QEMU (simulated
environment, QEMU 9.2.4, Linux 6.18.71); no hardware is involved.

Artifacts in this directory / repo:

| File | What it is |
|---|---|
| `docs/kernel-debugging/README.md` | this document |
| `docs/kernel-debugging/config-delta.txt` | debug-variant kernel config delta + sha256s |
| `docs/kernel-debugging/gdb-session.cmds` | the exact gdb batch script used for Run B |
| `docs/kernel-debugging/runb-init.sh` | the self-driving guest `/init` used for Run B |
| `kernel/kgdb-bugdemo/bootlab-bugdemo-buggy.c` | the buggy module (kept, reviewable) |
| `kernel/kgdb-bugdemo/bootlab-bugdemo-fixed.c` | the fixed module |
| `kernel/kgdb-bugdemo/Makefile` | out-of-tree build (`ccflags-y += -g`) |
| `results/logs/b2-kgdb-oops.log` | Run A: full oops, no debugger attached |
| `results/logs/b2-kgdb-gdb-transcript.txt` | Run B: complete gdb session transcript |
| `results/logs/b2-kgdb-fixed-run.log` | Run C: fixed module, same trigger sequence |

## 1. The bug (by design)

The module `bootlab-bugdemo` exposes two procfs files:

- `/proc/bootlab_bug/arm` — allocates the module's state object
  (`bootlab_state`, a `struct bootlab_state *`) and fills in a magic.
- `/proc/bootlab_bug/trigger` — uses the state.

In the buggy version, `trigger_write()` copies the global pointer
into a local and dereferences it **without a NULL check**:

```c
// kernel/kgdb-bugdemo/bootlab-bugdemo-buggy.c
72		struct bootlab_state *st = bootlab_state;
73		u32 magic;
74
75		magic = st->magic;          // <-- first dereference
76		st->trigger_count++;
```

If the user writes to `trigger` before ever writing to `arm`,
`bootlab_state` is still NULL and line 75 dereferences address 0.
This is the classic use-before-init / missing-NULL-check shape that
real drivers ship when an init path and a use path are reachable in
either order.

## 2. The debug-variant kernel

kgdb needs symbols and a kgdb-capable config, which the pinned
budget kernel does not have. A **debug variant** was built from the
same combined config plus: `CONFIG_DEBUG_INFO=y`, `CONFIG_KGDB=y`,
`CONFIG_KGDB_SERIAL_CONSOLE=y`, `CONFIG_KGDB_KDB=n` (gdb only),
`CONFIG_MAGIC_SYSRQ=y`, and — after the first session attempt —
`CONFIG_STRICT_MODULE_RWX=n`. Full delta and sha256s in
`config-delta.txt`. The variant is a separate artifact; the pinned
budget kernels and `configs/versions.md` are untouched.

Why `STRICT_MODULE_RWX=n` matters: on RISC-V, kgdb plants software
breakpoints with `copy_to_kernel_nofault()` stores. With strict
module RWX, module text is read-only, the store faults, and kgdb
answers gdb's `Z0` insert packets with **E14** — gdb reports the
breakpoint as set, but it never fires (diagnosed with
`set debug remote 1`; the packet log is the only place the E14
shows). Hardware breakpoints are not an escape hatch: this kgdb
answers `Z1` with "not supported". With module RWX relaxed in the
debug variant, `Z0` inserts return OK and breakpoints fire.

Toolchain notes: the conda-forge gdb has no RISC-V target support;
the session used **xPack riscv-none-elf-gdb 16.3** (the `-py3` build,
for its embedded Python 3.13). The modules were built out-of-tree
against the variant tree after `make modules_prepare` with
`Module.symvers` restored from `vmlinux.symvers` (same procedure as
B2 Task 1).

## 3. Run A — reproduce the oops (no debugger)

Boot the variant kernel directly (`-kernel/-initrd`, external initrd
carrying both `.ko` files), then:

```
insmod /bootlab-bugdemo-buggy.ko
echo 1 > /proc/bootlab_bug/trigger        # never armed
```

Result (`results/logs/b2-kgdb-oops.log`):

```
Unable to handle kernel access to user memory without uaccess routines
  at virtual address 0000000000000004
epc : trigger_write+0x1c/0x38 [bootlab_bugdemo_buggy]
epc : ffffffff01917090  ra : ffffffff803139ba
status: 0000000200000120  badaddr: 0000000000000004  cause: 000000000000000d
Call trace: trigger_write <- proc_reg_write <- vfs_write <- ksys_write
            <- __riscv_sys_write <- do_trap_ecall_u <- handle_exception
```

Decoded:

- `cause = 0xd` — load page fault (supervisor accessing an unmapped
  page).
- `badaddr = 0x4` — not 0. The compiler reordered the two
  dereferences in `trigger_write`: the first access actually executed
  is the `trigger_count` load (source line 76), and
  `offsetof(struct bootlab_state, trigger_count)` is 4, so the fault
  address is `NULL + 4`. The `Code:` line's parenthesised instruction
  at `epc` is that load.
- `epc = trigger_write+0x1c` — inside the module, 0x1c bytes into the
  handler; gdb's line table maps this address to the merged
  line-75/76 dereference block (see §4).
- The writing shell's subshell died with SIGSEGV (TRIGGER_RC=139);
  the parent shell and the kernel survived — the oops is confined to
  the calling task's context.

## 4. Run B — the kgdb session

### Transport (what was actually used, and why)

kgdboc on the guest's **single** UART: kernel command line
`kgdboc=ttyS0,115200 kgdbwait`. gdb attaches to the same UART before
boot completes (kgdbwait parks the kernel in the stub), and after
attach the UART is gdb's alone — so the guest cannot be driven from
the console during the session. Instead the guest **self-drives**:
the external initrd's `/init` (`runb-init.sh`) insmods the buggy
module, prints every module section address from
`/sys/module/bootlab_bugdemo_buggy/sections/`, fires SysRq-g to hand
control to gdb mid-boot, and after gdb detaches, fires the trigger
itself. gdb runs in **batch mode owning the QEMU pty directly**
(`riscv-none-elf-gdb-py3 -batch -x gdb-session.cmds vmlinux`).

Why this shape: an earlier interactive design (a Python byte bridge
multiplexing console and gdb over one UART, gdb driven through
pipes) failed six times for six distinct protocol-timing reasons.
An isolation test proved batch gdb + direct pty + guest self-drive
is deterministic, so the bridge was abandoned. The batch script, in
order:

1. `target remote <pty>` — attach to the kgdbwait stub; read `pc`.
2. `continue` — boot proceeds; the guest reaches SysRq-g and stops
   in `arch_kgdb_breakpoint` (backtrace shows
   `sysrq_handle_dbg` ← `__handle_sysrq` ← `write_sysrq_trigger`).
3. A Python block parses the guest's printed section addresses out
   of the QEMU chardev logfile and issues one `add-symbol-file`
   with **every** section relocated. (Relocating only `.text` is a
   trap: `trigger_write` lives in `.text.unlikely`, and unlisted
   sections stay at their ELF addresses near 0.) It then verifies:
   `&trigger_write = 0xffffffff01917074`,
   `bootlab_state = 0x0` — the NULL, read live from the guest.
4. `break trigger_write`, `break bootlab-bugdemo-buggy.c:75`,
   `continue`.
5. At the stops: `bt`, `print st`, `print bootlab_state`, `list`,
   `stepi`, `info line *$pc`; then `detach`.

### What the session showed (transcript: `results/logs/b2-kgdb-gdb-transcript.txt`)

- **Breakpoint 1 hit at `trigger_write` entry**, source line 72
  (`struct bootlab_state *st = bootlab_state;`), with the full call
  chain `pde_write → proc_reg_write → vfs_write → ksys_write →
  __riscv_sys_write → do_trap_ecall_u → handle_exception` — the same
  chain as the oops, caught *before* anything went wrong.
- **Breakpoint 2** was requested for line 75. gdb reports line 75
  "contains no code" (its load was merged by the compiler into the
  dereference block), so the breakpoint landed on the first
  instruction of that block, which gdb attributes to line 76. At
  that stop — **after the assignment, before the dereference block
  executed**:

  ```
  $1 = (struct bootlab_state *) 0x0
  $2 = (struct bootlab_state *) 0x0        (print st / print bootlab_state)
  ```

  `list` at the stop shows lines 71–80 with line 75
  (`magic = st->magic;`) as the next statement to execute. This is
  the root-cause evidence: the pointer the handler is about to
  dereference is NULL, in the live target, before the fault.
- One `stepi` executed the block's first (non-faulting, setup)
  instruction and stopped at line 78's address range; the session
  then detached. The guest resumed, reached the reordered
  `trigger_count` load at `trigger_write+0x1c`, and produced the same
  oops as Run A on the console (`badaddr 0x4`, `cause 0xd`) —
  confirming the faulting instruction is the one the line table and
  the oops agree on, one merged block after the inspected stop.

### Root cause

> `trigger_write()` in `kernel/kgdb-bugdemo/bootlab-bugdemo-buggy.c`
> dereferences the module-global `bootlab_state` pointer (assigned
> to the local `st` at line 72, first dereferenced at line 75,
> `magic = st->magic;`) with no NULL check. `bootlab_state` is only
> allocated by a write to `/proc/bootlab_bug/arm`; a write to
> `/proc/bootlab_bug/trigger` before arming therefore dereferences
> NULL (faulting at `NULL + offsetof(trigger_count) = 0x4` because
> the compiler executed the line-76 load first).

## 5. The fix

Minimal and local to `trigger_write()` (fixed file:
`kernel/kgdb-bugdemo/bootlab-bugdemo-fixed.c`, check at line 69):

```c
	struct bootlab_state *st = bootlab_state;

	if (!st) {
		pr_warn("bootlab-bugdemo: BOOTLAB_BUGDEMO_NOT_ARMED - "
			"write to /proc/bootlab_bug/arm first\n");
		return -ENODEV;
	}
```

## 6. Run C — after-fix verification

Same kernel, fixed module, same trigger sequence
(`results/logs/b2-kgdb-fixed-run.log`):

```
insmod /bootlab-bugdemo-fixed.ko                 -> INSMOD_RC=0
echo 1 > /proc/bootlab_bug/trigger  (not armed)  -> BOOTLAB_BUGDEMO_NOT_ARMED ...
                                                    TRIGGER_RC=1, no oops
echo 1 > /proc/bootlab_bug/arm                  -> BOOTLAB_BUGDEMO_ARMED
                                                    state=ff60000001c479b0 magic=0xb0071ab5
echo 1 > /proc/bootlab_bug/trigger  (armed)      -> BOOTLAB_BUGDEMO_TRIGGERED
                                                    magic=0xb0071ab5 count=1, TRIGGER_RC=0
rmmod bootlab_bugdemo_fixed                      -> RMMOD_RC=0
```

The previously fatal input now returns a graceful error; the armed
path works end to end (the magic written by `arm` is read back by
`trigger`); the module unloads cleanly.

## 7. Honest limits

- All timing/address values are from QEMU TCG simulation; addresses
  (module load base etc.) vary per boot and are not hardware data.
- The debug variant is a debugging tool only: it carries DWARF, kgdb
  and relaxed module RWX. It is not the pinned budget kernel and must
  not be used for boot-time numbers.
- The gdb session is scripted (batch mode) rather than typed
  interactively — a deliberate choice after the interactive bridge
  design proved unreliable in this sandbox; the transcript is the
  verbatim output of the script in `gdb-session.cmds`, and every
  stop, print and backtrace in it is real target state.
- gdb attributes the merged dereference block to line 76; the
  statement-level attribution to line 75 comes from `info line`
  (line 75's address is the block's start) and from the source
  itself. Both are stated here rather than smoothed over.
