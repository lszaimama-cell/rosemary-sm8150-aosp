#!/usr/bin/env python3
"""Recompute MDP transfer time for command-mode panels at the active refresh rate.

Stock LineageOS reads qcom,mdss-mdp-transfer-time-us from DT as a fixed value
(tuned for 60Hz). At higher refresh rates MDSS keeps scheduling with the 60Hz
budget, so the real frame rate collapses (25/35Hz). This tiny patch recalculates
it per mode. No struct/header changes.
"""
import os, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')

def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8', errors='ignore') as f:
        return f.read()

def write(p, s):
    with open(os.path.join(ROOT, p), 'w', encoding='utf-8') as f:
        f.write(s)

D = 'drivers/gpu/drm/msm/dsi-staging/'

s = read(D + 'dsi_display.c')
if 'rosemary_recalc_mdp_transfer' not in s:
    anchor = ('\t\tis_cmd_mode = (display_mode.panel_mode == DSI_OP_CMD_MODE);\n'
              '\n'
              '\t\tnum_dfps_rates = ((!dfps_caps.dfps_support ||\n')
    add = ('\t\tis_cmd_mode = (display_mode.panel_mode == DSI_OP_CMD_MODE);\n'
           '\n'
           '\t\t/* rosemary_recalc_mdp_transfer: per-mode MDP transfer budget */\n'
           '\t\tif (is_cmd_mode && display_mode.timing.refresh_rate > 0) {\n'
           '\t\t\tu32 frame_us = 1000000 / display_mode.timing.refresh_rate;\n'
           '\t\t\tu32 thr_us = 2666;\n'
           '\n'
           '\t\t\tif (frame_us > thr_us) {\n'
           '\t\t\t\tdisplay_mode.priv_info->mdp_transfer_time_us =\n'
           '\t\t\t\t\tframe_us - thr_us;\n'
           '\t\t\t\tdisplay_mode.timing.mdp_transfer_time_us =\n'
           '\t\t\t\t\tframe_us - thr_us;\n'
           '\t\t\t}\n'
           '\t\t}\n'
           '\n'
           '\t\tnum_dfps_rates = ((!dfps_caps.dfps_support ||\n')
    if anchor in s:
        s = s.replace(anchor, add, 1)
        write(D + 'dsi_display.c', s)
        print('dsi_display.c: mdp transfer recalc added')
    else:
        print('dsi_display.c: anchor missing')

# diagnostic print: what the kernel actually parsed for this mode
if 'rosemary_dsi_dbg' not in s:
    a2 = ('\t\tis_cmd_mode = (display_mode.panel_mode == DSI_OP_CMD_MODE);\n')
    dbg = ('\t\tpr_info("rosemary_dsi_dbg: fps=%u hfp=%u hbp=%u hpw=%u vfp=%u vbp=%u vpw=%u clk=%llu pclk=%u cmd=%d\\n",\n'
           '\t\t\tdisplay_mode.timing.refresh_rate,\n'
           '\t\t\tdisplay_mode.timing.h_front_porch,\n'
           '\t\t\tdisplay_mode.timing.h_back_porch,\n'
           '\t\t\tdisplay_mode.timing.h_sync_width,\n'
           '\t\t\tdisplay_mode.timing.v_front_porch,\n'
           '\t\t\tdisplay_mode.timing.v_back_porch,\n'
           '\t\t\tdisplay_mode.timing.v_sync_width,\n'
           '\t\t\tdisplay_mode.timing.clk_rate_hz,\n'
           '\t\t\tdisplay_mode.pixel_clk_khz,\n'
           '\t\t\tis_cmd_mode);\n')
    if a2 in s:
        s = s.replace(a2, a2 + dbg, 1)
        open(os.path.join(ROOT, D + 'dsi_display.c'), 'w').write(s)
        print('dsi_display.c: diagnostic print added')

else:
    print('already applied')
