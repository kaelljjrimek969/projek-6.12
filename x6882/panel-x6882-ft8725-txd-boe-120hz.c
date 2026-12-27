// SPDX-License-Identifier: GPL-2.0
/*
 * Infinix Hot 50 4G (X6882), FT8725 TXD/BOE, video mode 1080x2460.
 * Direkonstruksi dari modul stok 5.10. BELUM DIUJI DI PERANGKAT.
 */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_graph.h>
#include <drm/drm_connector.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>

#include "../mediatek/mediatek_v2/mtk_drm_graphics_base.h"
#include "../mediatek/mediatek_v2/mtk_panel_ext.h"

#define CMD_DELAY 1

struct lcm_cmd {
	u8 type;
	u8 len;		/* jumlah byte, atau milidetik untuk CMD_DELAY */
	const u8 *data;
};

#include "x6882_ft8725_seq.h"

struct lcm {
	struct device *dev;
	struct drm_panel panel;
	struct i2c_client *bias;	/* mediatek,i2c_lcd_bias @0x3e */
	bool prepared;
	bool powered_off;
	int error;
};

static inline struct lcm *to_lcm(struct drm_panel *p)
{
	return container_of(p, struct lcm, panel);
}

static void push_seq(struct lcm *ctx, const struct lcm_cmd *s, unsigned int n)
{
	struct mipi_dsi_device *dsi = to_mipi_dsi_device(ctx->dev);
	ssize_t ret;

	for (; n; n--, s++) {
		if (s->type == CMD_DELAY) {
			msleep(s->len);
			continue;
		}
		if (ctx->error < 0)
			continue;
		if (s->data[0] < 0xB0)
			ret = mipi_dsi_dcs_write_buffer(dsi, s->data, s->len);
		else
			ret = mipi_dsi_generic_write(dsi, s->data, s->len);
		if (ret < 0) {
			dev_err(ctx->dev, "tulis DSI 0x%02x gagal: %zd\n", s->data[0], ret);
			ctx->error = ret;
		}
	}
}

/* index < 0: GPIO tanpa index */
static void set_gpio(struct lcm *ctx, const char *name, int index, int value)
{
	struct gpio_desc *g;

	if (index < 0)
		g = devm_gpiod_get(ctx->dev, name, GPIOD_OUT_HIGH);
	else
		g = devm_gpiod_get_index(ctx->dev, name, index, GPIOD_OUT_HIGH);
	if (IS_ERR(g)) {
		dev_err(ctx->dev, "gpio %s[%d]: %ld\n", name, index, PTR_ERR(g));
		return;
	}
	gpiod_set_value(g, value);
	devm_gpiod_put(ctx->dev, g);
}

static int lcm_prepare(struct drm_panel *panel)
{
	struct lcm *ctx = to_lcm(panel);
	int ret;

	if (ctx->prepared)
		return 0;

	if (ctx->powered_off) {
		set_gpio(ctx, "reset", -1, 0);
		mdelay(5);
		set_gpio(ctx, "bias", 0, 1);
		udelay(200);
		ret = i2c_smbus_write_byte_data(ctx->bias, 0x00, 0x0f);
		if (!ret)
			ret = i2c_smbus_write_byte_data(ctx->bias, 0x01, 0x0f);
		if (ret)
			dev_err(ctx->dev, "tulis bias IC gagal: %d\n", ret);
		mdelay(3);
		set_gpio(ctx, "bias", 1, 1);
		mdelay(5);
		ctx->powered_off = false;
	}

	set_gpio(ctx, "reset", -1, 1);
	mdelay(5);
	set_gpio(ctx, "reset", -1, 0);
	mdelay(5);
	set_gpio(ctx, "reset", -1, 1);
	mdelay(11);
	/* TODO touch: stok memanggil tran_call_tp_cmd_handle(1005) di sini */
	mdelay(10);

	ctx->error = 0;
	push_seq(ctx, init_seq, ARRAY_SIZE(init_seq));
	if (ctx->error < 0)
		return ctx->error;
	ctx->prepared = true;
	return 0;
}

static int lcm_unprepare(struct drm_panel *panel)
{
	struct lcm *ctx = to_lcm(panel);

	if (!ctx->prepared)
		return 0;

	ctx->error = 0;
	push_seq(ctx, sleep_seq, ARRAY_SIZE(sleep_seq));
	/* TODO touch: stok memanggil handle(1003); daya tetap nyala jika gestur aktif */
	set_gpio(ctx, "bias", 1, 0);
	mdelay(3);
	set_gpio(ctx, "bias", 0, 0);
	ctx->powered_off = true;
	ctx->prepared = false;
	return 0;
}

#define MODE(clk, vfp_start, vfp_end, vtot) {				\
	.clock = clk, .hdisplay = 1080, .hsync_start = 1108,		\
	.hsync_end = 1116, .htotal = 1144, .vdisplay = 2460,		\
	.vsync_start = vfp_start, .vsync_end = vfp_end, .vtotal = vtot }

static const struct drm_display_mode modes[] = {
	MODE(349103, 5056, 5066, 5086),	/* 60 Hz */
	MODE(349034, 3360, 3370, 3390),	/* 90 Hz */
	MODE(348416, 2508, 2518, 2538),	/* 120 Hz */
};

static int lcm_get_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	int i;

	for (i = 0; i < ARRAY_SIZE(modes); i++) {
		struct drm_display_mode *m = drm_mode_duplicate(connector->dev, &modes[i]);

		if (!m)
			return -ENOMEM;
		drm_mode_set_name(m);
		m->type = DRM_MODE_TYPE_DRIVER | (i == 0 ? DRM_MODE_TYPE_PREFERRED : 0);
		drm_mode_probed_add(connector, m);
	}
	connector->display_info.width_mm = 69;
	connector->display_info.height_mm = 158;
	return ARRAY_SIZE(modes);
}

static const struct drm_panel_funcs panel_funcs = {
	.prepare = lcm_prepare,
	.unprepare = lcm_unprepare,
	.get_modes = lcm_get_modes,
};

/* Nilai dari ext_params stok; ketiga mode memakai nilai DSC yang sama. */
static struct mtk_panel_params ext_params = {
	.data_rate = 910,	/* dugaan dari posisi di struct stok, verifikasi */
	.physical_width_um = 69170,
	.physical_height_um = 157560,
	.output_mode = MTK_PANEL_DSC_SINGLE_PORT,	/* dugaan */
	.dsc_params = {
		.enable = 1, .ver = 17, .slice_mode = 1, .rgb_swap = 0,
		.dsc_cfg = 34, .rct_on = 1, .bit_per_channel = 8,
		.dsc_line_buf_depth = 9, .bp_enable = 1, .bit_per_pixel = 128,
		.pic_height = 2460, .pic_width = 1080, .slice_height = 20,
		.slice_width = 540, .chunk_size = 540, .xmit_delay = 512,
		.dec_delay = 616, .scale_value = 32, .increment_interval = 488,
		.decrement_interval = 7, .line_bpg_offset = 12,
		.nfl_bpg_offset = 1294, .slice_bpg_offset = 1302,
		.initial_offset = 6144, .final_offset = 4336,
		.flatness_minqp = 3, .flatness_maxqp = 12, .rc_model_size = 8192,
		.rc_edge_factor = 6, .rc_quant_incr_limit0 = 11,
		.rc_quant_incr_limit1 = 11, .rc_tgt_offset_hi = 3,
		.rc_tgt_offset_lo = 3,
	},
};

static int panel_ext_reset(struct drm_panel *panel, int on)
{
	set_gpio(to_lcm(panel), "reset", -1, on);
	return 0;
}

static int ext_param_set(struct drm_panel *panel, struct drm_connector *connector,
			 unsigned int mode)
{
	struct mtk_panel_ext *ext = find_panel_ext(panel);

	if (mode >= ARRAY_SIZE(modes))
		return -EINVAL;
	ext->params = &ext_params;
	return 0;
}

static struct mtk_panel_funcs ext_funcs = {
	.reset = panel_ext_reset,
	.ext_param_set = ext_param_set,
};

static void put_bias(void *client)
{
	put_device(&((struct i2c_client *)client)->dev);
}

static int lcm_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev = &dsi->dev;
	struct device_node *host, *ep, *remote, *np;
	struct lcm *ctx;
	bool ours;
	int ret;

	/* DTB punya dua panel; hanya pasang yang tersambung di graph */
	host = of_get_parent(dev->of_node);
	ep = of_graph_get_next_endpoint(host, NULL);
	remote = ep ? of_graph_get_remote_port_parent(ep) : NULL;
	ours = remote == dev->of_node;
	of_node_put(remote);
	of_node_put(ep);
	of_node_put(host);
	if (!ours)
		return -ENODEV;

	ctx = devm_kzalloc(dev, sizeof(*ctx), GFP_KERNEL);
	if (!ctx)
		return -ENOMEM;
	ctx->dev = dev;
	mipi_dsi_set_drvdata(dsi, ctx);

	np = of_find_compatible_node(NULL, NULL, "mediatek,i2c_lcd_bias");
	ctx->bias = np ? of_find_i2c_device_by_node(np) : NULL;
	of_node_put(np);
	if (!ctx->bias)
		return -EPROBE_DEFER;
	ret = devm_add_action_or_reset(dev, put_bias, ctx->bias);
	if (ret)
		return ret;

	dsi->lanes = 4;
	dsi->format = MIPI_DSI_FMT_RGB888;
	dsi->mode_flags = MIPI_DSI_MODE_VIDEO | MIPI_DSI_MODE_VIDEO_SYNC_PULSE |
			  MIPI_DSI_MODE_LPM;

	ctx->prepared = true;	/* bootloader sudah menyalakan panel */

	drm_panel_init(&ctx->panel, dev, &panel_funcs, DRM_MODE_CONNECTOR_DSI);
	drm_panel_add(&ctx->panel);
	ret = mipi_dsi_attach(dsi);
	if (ret < 0) {
		drm_panel_remove(&ctx->panel);
		return ret;
	}
	mtk_panel_tch_handle_reg(&ctx->panel);
	ret = mtk_panel_ext_create(dev, &ext_params, &ext_funcs, &ctx->panel);
	if (ret < 0) {
		mipi_dsi_detach(dsi);
		drm_panel_remove(&ctx->panel);
	}
	return ret;
}

static void lcm_remove(struct mipi_dsi_device *dsi)
{
	struct lcm *ctx = mipi_dsi_get_drvdata(dsi);
	struct mtk_panel_ctx *ext_ctx = find_panel_ctx(&ctx->panel);

	mipi_dsi_detach(dsi);
	drm_panel_remove(&ctx->panel);
	mtk_panel_detach(ext_ctx);
	mtk_panel_remove(ext_ctx);
}

static const struct of_device_id lcm_of_match[] = {
	{ .compatible = "ft8725,fhdp,dsi,vdo,txd,boe,120hz,x6882" },
	{ }
};
MODULE_DEVICE_TABLE(of, lcm_of_match);

static struct mipi_dsi_driver lcm_driver = {
	.probe = lcm_probe,
	.remove = lcm_remove,
	.driver = {
		.name = "panel-x6882-ft8725-txd-boe-120hz",
		.of_match_table = lcm_of_match,
	},
};
module_mipi_dsi_driver(lcm_driver);

MODULE_DESCRIPTION("Infinix X6882 FT8725 TXD/BOE panel");
MODULE_LICENSE("GPL");
