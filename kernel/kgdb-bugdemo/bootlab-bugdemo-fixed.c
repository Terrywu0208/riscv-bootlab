// SPDX-License-Identifier: GPL-2.0
/*
 * bootlab-bugdemo-fixed.c - fixed version of the kgdb teaching module.
 *
 * Identical to bootlab-bugdemo-buggy.c except for the fix in
 * trigger_write(): the state pointer is checked for NULL before it
 * is dereferenced, and the write fails cleanly with -ENODEV (plus a
 * pr_warn explaining what to do) when the module was never armed.
 * See docs/kernel-debugging/README.md for the kgdb session that
 * root-caused the bug and the oops this version no longer produces.
 *
 * Interface (procfs):
 *   /proc/bootlab_bug/arm      write anything: allocate + initialise
 *                              the state (the "correct" first step)
 *   /proc/bootlab_bug/trigger  write anything: use the state; before
 *                              "arm" this now returns -ENODEV instead
 *                              of dereferencing NULL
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
 * allocates it.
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
 * FIX: check bootlab_state for NULL before dereferencing it.  The
 * buggy version read st->magic unconditionally and oopsed whenever
 * the user triggered before arming.
 */
static ssize_t trigger_write(struct file *file, const char __user *buf,
			     size_t count, loff_t *ppos)
{
	struct bootlab_state *st = bootlab_state;
	u32 magic;

	if (!st) {
		pr_warn("bootlab-bugdemo: BOOTLAB_BUGDEMO_NOT_ARMED - write to /proc/bootlab_bug/arm first\n");
		return -ENODEV;
	}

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

	pr_info("bootlab-bugdemo: loaded (fixed version - trigger before arm returns -ENODEV)\n");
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
MODULE_DESCRIPTION("NULL-deref demo for the kgdb exercise (fixed version)");
