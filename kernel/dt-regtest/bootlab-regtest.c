// SPDX-License-Identifier: GPL-2.0
/*
 * bootlab-regtest.c - minimal out-of-tree platform driver used to prove
 * that a hand-authored device tree node is really enumerated and probed.
 *
 * It binds to the custom node added to the QEMU `virt` device tree by
 * this project (see docs/device-tree/):
 *
 *     regtest@90000000 {
 *         compatible = "bootlab,regtest-1.0";
 *         reg = <0x0 0x90000000 0x0 0x1000>;
 *         bootlab,revision = <2>;
 *         bootlab,seed-value = <0xb0071ab5>;
 *         status = "okay";
 *     };
 *
 * The reg window is backed by a /reserved-memory no-map carve-out in
 * DRAM, so the register accesses below are plain RAM reads/writes and
 * cannot fault the way an undecoded MMIO hole could. On probe the
 * driver:
 *
 *   1. maps the reg window,
 *   2. reads the two custom properties from the device tree node,
 *   3. writes the DT-supplied seed value to register offset 0 and a
 *      fixed magic to offset 4, then reads both back,
 *   4. prints BOOTLAB_DT_PROBE_OK with every value, or
 *      BOOTLAB_DT_PROBE_FAIL and a negative errno if any step fails.
 *
 * The point of the exercise is the evidence trail, not the device:
 * probe success means the kernel's OF layer turned our DTS node into
 * a platform device and matched it to this driver by compatible
 * string.
 */

#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#define REGTEST_MAGIC	0x600d1ab5U
#define REG_SEED	0x00
#define REG_MAGIC	0x04

struct regtest_priv {
	void __iomem *base;
};

static int regtest_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct resource *res;
	struct regtest_priv *priv;
	resource_size_t size;
	u32 revision = 0;
	u32 seed = 0;
	u32 seed_readback, magic_readback;
	int ret;

	res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	if (!res)
		return -EINVAL;

	priv = devm_kzalloc(dev, sizeof(*priv), GFP_KERNEL);
	if (!priv)
		return -ENOMEM;

	priv->base = devm_ioremap_resource(dev, res);
	if (IS_ERR(priv->base))
		return PTR_ERR(priv->base);

	ret = of_property_read_u32(dev->of_node, "bootlab,revision",
				   &revision);
	if (ret) {
		dev_err(dev, "BOOTLAB_DT_PROBE_FAIL missing bootlab,revision (%d)\n",
			ret);
		return ret;
	}

	ret = of_property_read_u32(dev->of_node, "bootlab,seed-value",
				   &seed);
	if (ret) {
		dev_err(dev, "BOOTLAB_DT_PROBE_FAIL missing bootlab,seed-value (%d)\n",
			ret);
		return ret;
	}

	writel(seed, priv->base + REG_SEED);
	writel(REGTEST_MAGIC, priv->base + REG_MAGIC);
	/* Read back through the same mapping; RAM-backed, so no barrier games. */
	seed_readback = readl(priv->base + REG_SEED);
	magic_readback = readl(priv->base + REG_MAGIC);

	if (seed_readback != seed || magic_readback != REGTEST_MAGIC) {
		dev_err(dev,
			"BOOTLAB_DT_PROBE_FAIL readback mismatch seed 0x%08x != 0x%08x or magic 0x%08x != 0x%08x\n",
			seed_readback, seed, magic_readback, REGTEST_MAGIC);
		return -EIO;
	}

	platform_set_drvdata(pdev, priv);

	size = resource_size(res);
	dev_info(dev,
		 "BOOTLAB_DT_PROBE_OK reg=%pa size=%pa revision=%u seed=0x%08x seed_readback=0x%08x magic_readback=0x%08x\n",
		 &res->start, &size, revision, seed,
		 seed_readback, magic_readback);
	return 0;
}

static void regtest_remove(struct platform_device *pdev)
{
	dev_info(&pdev->dev, "BOOTLAB_DT_REMOVE\n");
}

static const struct of_device_id regtest_of_match[] = {
	{ .compatible = "bootlab,regtest-1.0" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, regtest_of_match);

static struct platform_driver regtest_driver = {
	.probe = regtest_probe,
	.remove = regtest_remove,
	.driver = {
		.name = "bootlab-regtest",
		.of_match_table = regtest_of_match,
	},
};
module_platform_driver(regtest_driver);

MODULE_DESCRIPTION("Bootlab DT regtest platform driver (device tree probe evidence)");
MODULE_AUTHOR("riscv-bootlab project");
MODULE_LICENSE("GPL");
