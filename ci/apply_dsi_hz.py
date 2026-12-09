#!/usr/bin/env python3
"""Port MIUI's command-mode DSI transfer-time calculation so high refresh works."""
import os, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')

def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8', errors='ignore') as f:
        return f.read()

def write(p, s):
    with open(os.path.join(ROOT, p), 'w', encoding='utf-8') as f:
        f.write(s)

D = 'drivers/gpu/drm/msm/dsi-staging/'

# 1) dsi_ctrl.h: add field
s = read(D + 'dsi_ctrl.h')
if 'frame_threshold_time_us' not in s:
    s = s.replace('\tu32 refcount;\n', '\tu32 refcount;\n\tu32 frame_threshold_time_us;\n', 1)
    write(D + 'dsi_ctrl.h', s)
    print('ctrl.h: field added')

# 2) dsi_ctrl.c: parse frame-threshold-time-us (default 2666)
s = read(D + 'dsi_ctrl.c')
if 'frame_threshold_time_us' not in s:
    anchor = ('\tdsi_ctrl->split_link_supported = of_property_read_bool(of_node,\n'
              '\t\t\t\t\t"qcom,split-link-supported");\n')
    add = ('\n\trc = of_property_read_u32(of_node, "frame-threshold-time-us",\n'
           '\t\t\t&dsi_ctrl->frame_threshold_time_us);\n'
           '\tif (rc) {\n'
           '\t\tpr_debug("frame-threshold-time not specified, defaulting\\n");\n'
           '\t\tdsi_ctrl->frame_threshold_time_us = 2666;\n'
           '\t}\n')
    if anchor in s:
        s = s.replace(anchor, anchor + add, 1)
        write(D + 'dsi_ctrl.c', s)
        print('ctrl.c: parse added')
    else:
        print('ctrl.c: anchor missing')

# 3) dsi_panel.c: add calc function
CALC = r'''
static void dsi_panel_calc_dsi_transfer_time(struct dsi_host_common_cfg *config,
			struct dsi_display_mode *mode, u32 frame_threshold_us)
{
	u32 frame_time_us, nslices;
	u64 min_bitclk_hz, total_active_pixels, bits_per_line, pclk_rate_hz,
		dsi_transfer_time_us, pixel_clk_khz;
	struct msm_display_dsc_info *dsc = mode->timing.dsc;
	struct dsi_mode_info *timing = &mode->timing;

	const u32 packet_overhead = 56;

	if (!config || !mode || !timing || !timing->refresh_rate)
		return;

	if (!mode->priv_info)
		return;

	frame_time_us = mult_frac(1000, 1000, (timing->refresh_rate));

	if (timing->dsc_enabled) {
		nslices = (timing->h_active) / (dsc->slice_width);
		bits_per_line = ((dsc->slice_width * dsc->bpp) +
				packet_overhead) * nslices;
		bits_per_line = bits_per_line / (config->num_data_lanes);
		min_bitclk_hz = (bits_per_line * timing->v_active *
					timing->refresh_rate);
	} else {
		total_active_pixels = ((DSI_H_ACTIVE_DSC(timing)
					* timing->v_active));
		min_bitclk_hz = (total_active_pixels * (timing->refresh_rate) *
				(config->bpp));
		do_div(min_bitclk_hz, config->num_data_lanes);
	}

	timing->min_dsi_clk_hz = min_bitclk_hz;

	if (timing->clk_rate_hz) {
		dsi_transfer_time_us = frame_time_us * min_bitclk_hz;
		do_div(dsi_transfer_time_us, timing->clk_rate_hz);
		timing->dsi_transfer_time_us = dsi_transfer_time_us;
	} else if (mode->priv_info->mdp_transfer_time_us) {
		timing->dsi_transfer_time_us =
			mode->priv_info->mdp_transfer_time_us;
	} else {
		timing->dsi_transfer_time_us = frame_time_us -
				frame_threshold_us;
	}

	if (!timing->dsi_transfer_time_us)
		timing->dsi_transfer_time_us = frame_time_us;

	pclk_rate_hz = min_bitclk_hz * frame_time_us;
	do_div(pclk_rate_hz, timing->dsi_transfer_time_us);
	pixel_clk_khz = pclk_rate_hz * config->num_data_lanes;
	do_div(pixel_clk_khz, config->bpp);
	mode->pixel_clk_khz = pixel_clk_khz / 1000;
}
'''
s = read(D + 'dsi_panel.c')
if 'dsi_panel_calc_dsi_transfer_time' not in s:
    anchor = 'int dsi_panel_get_mode(struct dsi_panel *panel,'
    s = s.replace(anchor, CALC + '\n' + anchor, 1)
    write(D + 'dsi_panel.c', s)
    print('panel.c: calc added')

# 4) dsi_panel.h: declare
s = read(D + 'dsi_panel.h')
if 'dsi_panel_calc_dsi_transfer_time' not in s:
    anchor = 'int dsi_panel_get_mode(struct dsi_panel *panel,'
    decl = ('static void dsi_panel_calc_dsi_transfer_time(struct dsi_host_common_cfg *config,\n'
            '\t\t\tstruct dsi_display_mode *mode, u32 frame_threshold_us);\n\n')
    s = s.replace(anchor, decl + anchor, 1)
    write(D + 'dsi_panel.h', s)
    print('panel.h: decl added')

# 5) dsi_display.c: call it for command mode
s = read(D + 'dsi_display.c')
if 'dsi_panel_calc_dsi_transfer_time' not in s:
    anchor = ('\t\tis_cmd_mode = (display_mode.panel_mode == DSI_OP_CMD_MODE);\n\n'
              '\t\tnum_dfps_rates = ((!dfps_caps.dfps_support ||\n')
    add = ('\t\tis_cmd_mode = (display_mode.panel_mode == DSI_OP_CMD_MODE);\n\n'
           '\t\tif (is_cmd_mode) {\n'
           '\t\t\tstruct dsi_ctrl *ctrl = display->ctrl[0].ctrl;\n'
           '\t\t\tu32 frame_threshold_us = ctrl ? ctrl->frame_threshold_time_us : 2666;\n'
           '\t\t\tdsi_panel_calc_dsi_transfer_time(&display->panel->host_config,\n'
           '\t\t\t\t&display_mode, frame_threshold_us);\n'
           '\t\t\tdisplay_mode.priv_info->dsi_transfer_time_us =\n'
           '\t\t\t\tdisplay_mode.timing.dsi_transfer_time_us;\n'
           '\t\t\tdisplay_mode.priv_info->min_dsi_clk_hz =\n'
           '\t\t\t\tdisplay_mode.timing.min_dsi_clk_hz;\n'
           '\t\t\tdisplay_mode.priv_info->mdp_transfer_time_us =\n'
           '\t\t\t\tdisplay_mode.priv_info->dsi_transfer_time_us;\n'
           '\t\t}\n\n'
           '\t\tnum_dfps_rates = ((!dfps_caps.dfps_support ||\n')
    if anchor in s:
        s = s.replace(anchor, add, 1)
        write(D + 'dsi_display.c', s)
        print('display.c: call added')
    else:
        print('display.c: anchor missing')

# 6) dsi_defs.h: add timing fields
s = read(D + 'dsi_defs.h')
changed = False
if 'min_dsi_clk_hz' not in s:
    s = s.replace('	u32 h_skew;\n',
                  '	u32 h_skew;\n\tu64 min_dsi_clk_hz;\n\tu32 dsi_transfer_time_us;\n', 1)
    changed = True
if 'dsi_transfer_time_us' not in s.split('struct dsi_display_mode_priv_info')[1][:4000]:
    s = s.replace('	u32 panel_jitter_numer;\n',
                  '	u32 dsi_transfer_time_us;\n\tu64 min_dsi_clk_hz;\n\n\tu32 panel_jitter_numer;\n', 1)
    changed = True
if changed:
    write(D + 'dsi_defs.h', s)
    print('defs.h: fields added')

print('dsi-hz patch done')
