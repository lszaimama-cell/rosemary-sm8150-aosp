#!/usr/bin/env python3
"""Add KCAL colour control to a LineageOS sm8150 kernel tree."""
import os, shutil, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)

def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8', errors='ignore') as f:
        return f.read()

def write(p, s):
    with open(os.path.join(ROOT, p), 'w', encoding='utf-8') as f:
        f.write(s)

# 1) driver files
kcal_src = os.path.join(SRC, 'patches/kcal')
kcal_dst = os.path.join(ROOT, 'drivers/gpu/drm/msm/sde')
for f in ('sde_hw_kcal_ctrl.c', 'sde_hw_kcal_ctrl.h'):
    shutil.copyfile(os.path.join(kcal_src, f), os.path.join(kcal_dst, f))
print('kcal files copied')

# 2) Kconfig
kc = read('drivers/gpu/drm/msm/Kconfig')
if 'DRM_MSM_KCAL_CTRL' not in kc:
    kc += (
        '\nconfig DRM_MSM_KCAL_CTRL\n'
        '\tbool "Enable kernel-level color calibration control"\n'
        '\tdepends on DRM_MSM\n'
        '\tdefault y\n'
        '\thelp\n'
        '\t  Expose KCAL colour control through sysfs.\n'
    )
    write('drivers/gpu/drm/msm/Kconfig', kc)

# 3) Makefile
mk = read('drivers/gpu/drm/msm/Makefile')
if 'sde_hw_kcal_ctrl.o' not in mk:
    mk += '\nmsm_drm-$(CONFIG_DRM_MSM_KCAL_CTRL) += sde/sde_hw_kcal_ctrl.o\n'
    write('drivers/gpu/drm/msm/Makefile', mk)

# 4) header include
h = read('drivers/gpu/drm/msm/sde/sde_hw_mdss.h')
if 'sde_hw_kcal_ctrl.h' not in h:
    for a in ('#include "msm_drv.h"', '#include "sde_hw_util.h"', '#include "sde_hw_mdss.h"'):
        if a in h:
            h = h.replace(a, a + '\n#include "sde_hw_kcal_ctrl.h"', 1)
            break
    write('drivers/gpu/drm/msm/sde/sde_hw_mdss.h', h)

# 5) color processing: PCC capture + force update
cp = read('drivers/gpu/drm/msm/sde/sde_color_processing.c')
if 'g_pcc_crtc' not in cp:
    glob = (
        '#ifdef CONFIG_DRM_MSM_KCAL_CTRL\n'
        'static struct drm_crtc *g_pcc_crtc;\n'
        'static struct drm_property *g_pcc_property;\n'
        'static uint64_t g_pcc_val;\n'
        '#endif\n\n'
    )
    cp = cp.replace('int sde_cp_crtc_set_property(struct drm_crtc *crtc,',
                    glob + 'int sde_cp_crtc_set_property(struct drm_crtc *crtc,', 1)

    a2 = ('\tif (!found) {\n'
          '\t\tret = -ENOENT;\n'
          '\t\tgoto exit;\n'
          '\t}\n')
    hook = a2 + (
        '\n#ifdef CONFIG_DRM_MSM_KCAL_CTRL\n'
        '\tif (prop_node->feature == SDE_CP_CRTC_DSPP_PCC) {\n'
        '\t\tg_pcc_crtc = crtc;\n'
        '\t\tg_pcc_property = property;\n'
        '\t\tg_pcc_val = val;\n'
        '\t}\n'
        '#endif\n'
    )
    cp = cp.replace(a2, hook, 1)

    func = (
        '#ifdef CONFIG_DRM_MSM_KCAL_CTRL\n'
        'void kcal_force_update(void)\n'
        '{\n'
        '\tif (g_pcc_crtc)\n'
        '\t\tsde_cp_crtc_set_property(g_pcc_crtc, g_pcc_property, g_pcc_val);\n'
        '}\n'
        'EXPORT_SYMBOL(kcal_force_update);\n'
        '#endif\n\n'
    )
    cp = cp.replace('int sde_cp_crtc_get_property(struct drm_crtc *crtc,',
                    func + 'int sde_cp_crtc_get_property(struct drm_crtc *crtc,', 1)
    write('drivers/gpu/drm/msm/sde/sde_color_processing.c', cp)

# 6) refresh-rate helper needed by KCAL (69-90Hz presets)
try:
    hdr = os.path.join(SRC, 'patches/kcal/include/drm/drm_refresh_rate.h')
    hdr_dst = os.path.join(ROOT, 'include/drm/drm_refresh_rate.h')
    shutil.copyfile(hdr, hdr_dst)

    dd = read('drivers/gpu/drm/msm/dsi-staging/dsi_display.c')
    if 'cur_refresh_rate' not in dd:
        if '#include <drm/drm_refresh_rate.h>' not in dd:
            idx = dd.find('#include')
            dd = dd[:idx] + '#include <drm/drm_refresh_rate.h>\n' + dd[idx:]
        anchor_var = 'static void dsi_display_mask_ctrl_error_interrupts'
        dd = dd.replace(anchor_var,
                        'static unsigned int cur_refresh_rate = 60;\n\n' + anchor_var, 1)

        anchor_fn = '\tpriv_info = mode->priv_info;\n'
        insert = ('#ifdef CONFIG_DRM_MSM_KCAL_CTRL\n'
                  '\tWRITE_ONCE(cur_refresh_rate, mode->timing.refresh_rate);\n'
                  '#endif\n')
        dd = dd.replace(anchor_fn, insert + anchor_fn, 1)

        func = ('unsigned int dsi_panel_get_refresh_rate(void)\n'
                '{\n'
                '\treturn READ_ONCE(cur_refresh_rate);\n'
                '}\n')
        dd = dd + '\n' + func
        write('drivers/gpu/drm/msm/dsi-staging/dsi_display.c', dd)
        print('refresh rate helper added')
except Exception as e:
    print('refresh rate helper failed:', e)

print('kcal patched')
