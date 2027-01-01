// SPDX-License-Identifier: GPL-2.0
/*
 * bootlab-bugdemo-buggy.c - deliberately buggy teaching module (VERSION A).
 *
 * Purpose: give the kgdb exercise in docs/kernel-debugging/ a real,
 * reproducible kernel bug to root-cause.  The bug is a textbook
 * use-before-initialisation: the per-device state structure is only
 * allocated when userspace writes to /proc/bootlab_bug/arm, but the
 * trigger handler dereferences the state pointer without checking
 * whether the arm step ever happened.
 *
 * Interface (procfs):
 *   /proc/bootlab_bug/arm      write anything: allocate + initialise
 *                              the state (the "correct" first step)
 *   /proc/bootlab_bug/trigger  write anything: use the state
 *
 * Writing "trigger" before "arm" dereferences a NULL pointer and
 * oopses the kernel.  Writing "arm" first works fine.  The fixed
 * version of this module lives in bootlab-bugdemo-fixed.c; the only
 * difference is the missing NULL check, marked BUG below.
 *
 * DO NOT load this module on a kernel you care about.  It exists to
 * crash, on purpose, inside QEMU.
 */

#include <linux/module.h>
#include <linux/proc_fs.h>
#include <linux/slab.h>
#include <linux/uaccess.h>

#define BOOTLAB_MAGIC 0xb0071ab5U

struct bootlab_state {
	u32 magic;		/* BOOTLAB_MAGIC once initialised */
	u32 trigger_count;	/* how many times trigger fired */
};

/*
 * The state pointer.  NULL from module load until the "arm" write
 * allocates it.  This is the pointer the bug is about.
 */
static struct bootlab_state *bootlab_state;

static struct proc_dir_entry *bug_dir;

/* "arm" handler: allocate and initialise the state. */
static ssize_t arm_write(struct file *file, const char __user *buf,
			 size_t count, loff_t *ppos)
{
	if (!bootlab_state) {
		bootlab_state = kzalloc(sizeof(*bootlab_state), GFP_KERNEL);
		if (!bootlab_state)
			return -ENOMEM;
		bootlab_state->magic = BOOTLAB_MAGIC;
		bootlab_state->trigger_count = 0;
		pr_info("bootlab-bugdemo: BOOTLAB_BUGDEMO_ARMED state=%px magic=0x%08x\n",
			bootlab_state, bootlab_state->magic);
	}
	return count;
}

/*
 * "trigger" handler: use the state.
 *
 * BUG: bootlab_state is dereferenced without a NULL check.  If the
 * user never wrote to "arm", bootlab_state is still NULL and the
 * read of st->magic below faults at address 0.
 */
static ssize_t trigger_write(struct file *file, const char __user *buf,
			     size_t count, loff_t *ppos)
{
	struct bootlab_state *st = bootlab_state;
	u32 magic;

	magic = st->magic;
	st->trigger_count++;

	pr_info("bootlab-bugdemo: BOOTLAB_BUGDEMO_TRIGGERED magic=0x%08x count=%u\n",
		magic, st->trigger_count);
	return count;
}

static const struct proc_ops arm_fops = {
	.proc_write = arm_write,
};

static const struct proc_ops trigger_fops = {
	.proc_write = trigger_write,
};

static int __init bootlab_bugdemo_init(void)
{
	bug_dir = proc_mkdir("bootlab_bug", NULL);
	if (!bug_dir)
		return -ENOMEM;

	if (!proc_create("arm", 0200, bug_dir, &arm_fops))
		goto err;
	if (!proc_create("trigger", 0200, bug_dir, &trigger_fops))
		goto err;

	pr_info("bootlab-bugdemo: loaded (buggy version - trigger before arm will oops)\n");
	return 0;
err:
	remove_proc_subtree("bootlab_bug", NULL);
	return -ENOMEM;
}

static void __exit bootlab_bugdemo_exit(void)
{
	remove_proc_subtree("bootlab_bug", NULL);
	kfree(bootlab_state);
	bootlab_state = NULL;
	pr_info("bootlab-bugdemo: unloaded\n");
}

module_init(bootlab_bugdemo_init);
module_exit(bootlab_bugdemo_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("riscv-bootlab");
MODULE_DESCRIPTION("Deliberately buggy NULL-deref demo for the kgdb exercise (buggy version)");
