#!/usr/bin/env python3
"""Port MIUI's command-mode frame-done handling into sde_encoder.c.

LineageOS' sde_encoder_frame_done_callback lacks the cmd-mode branch: it never
calls sde_encoder_resource_control(SDE_ENC_RC_EVENT_FRAME_DONE) for command
mode panels, so frame resources are never released and the panel stays at a
low refresh rate.
"""
import os, re, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
PATH = 'drivers/gpu/drm/msm/sde/sde_encoder.c'

NEW_FUNC = r'''static void sde_encoder_frame_done_callback(
		struct drm_encoder *drm_enc,
		struct sde_encoder_phys *ready_phys, u32 event)
{
	struct sde_encoder_virt *sde_enc = to_sde_encoder_virt(drm_enc);
	unsigned int i;
	bool trigger = true, is_cmd_mode;
	enum sde_rm_topology_name topology = SDE_RM_TOPOLOGY_NONE;

	if (!drm_enc || !sde_enc->cur_master) {
		SDE_ERROR("invalid param: drm_enc %lx, cur_master %lx\n",
			  (unsigned long)drm_enc, drm_enc ?
			  (unsigned long)sde_enc->cur_master : 0);
		return;
	}

	sde_enc->crtc_frame_event_cb_data.connector =
				sde_enc->cur_master->connector;
	is_cmd_mode = sde_enc->disp_info.capabilities &
				MSM_DISPLAY_CAP_CMD_MODE;

	if (event & (SDE_ENCODER_FRAME_EVENT_DONE
			| SDE_ENCODER_FRAME_EVENT_ERROR
			| SDE_ENCODER_FRAME_EVENT_PANEL_DEAD) && is_cmd_mode) {
		if (ready_phys->connector)
			topology = sde_connector_get_topology_name(
							ready_phys->connector);

		for (i = 0; i < sde_enc->num_phys_encs; i++) {
			if (sde_enc->phys_encs[i] == ready_phys) {
				SDE_EVT32_VERBOSE(DRMID(drm_enc), i,
					atomic_read(
						&sde_enc->frame_done_cnt[i]));
				if (!atomic_add_unless(
					&sde_enc->frame_done_cnt[i], 1, 1)) {
					SDE_EVT32(DRMID(drm_enc), event,
						ready_phys->intf_idx,
						SDE_EVTLOG_ERROR);
					SDE_ERROR_ENC(sde_enc,
						"intf idx:%d, event:%d\n",
						ready_phys->intf_idx, event);
					return;
				}
			}

			if (topology != SDE_RM_TOPOLOGY_PPSPLIT &&
				atomic_read(&sde_enc->frame_done_cnt[i]) != 1)
				trigger = false;
		}

		if (trigger) {
			sde_encoder_resource_control(drm_enc,
					SDE_ENC_RC_EVENT_FRAME_DONE);

			if (sde_enc->crtc_frame_event_cb)
				sde_enc->crtc_frame_event_cb(
					&sde_enc->crtc_frame_event_cb_data,
					event);
			for (i = 0; i < sde_enc->num_phys_encs; i++)
				atomic_set(&sde_enc->frame_done_cnt[i], 0);
		}
	} else {
		if (sde_enc->crtc_frame_event_cb) {
			if (!is_cmd_mode)
				sde_encoder_resource_control(drm_enc,
						SDE_ENC_RC_EVENT_FRAME_DONE);

			sde_enc->crtc_frame_event_cb(
				&sde_enc->crtc_frame_event_cb_data, event);
		}
	}
}
'''

fp = os.path.join(ROOT, PATH)
s = open(fp, encoding='utf-8', errors='ignore').read()

# add frame_done_cnt to struct sde_encoder_virt (MIUI has it, LOS doesn't)
if 'frame_done_cnt' not in s.split('struct sde_encoder_virt')[1][:3000]:
    a = '\tuint32_t te_source;\n'
    if a in s:
        s = s.replace(a, a + '\tatomic_t frame_done_cnt[MAX_PHYS_ENCODERS_PER_VIRTUAL];\n', 1)
        open(fp, 'w', encoding='utf-8').write(s)
        print('sde_encoder.c: frame_done_cnt added')

m = re.search(r'^static void sde_encoder_frame_done_callback\s*\([^;]*?\)\s*\{', s, re.M)
if not m:
    print('anchor not found')
    sys.exit(1)

st = m.start()
d = 0
e = s.find('{', st)
while e < len(s):
    if s[e] == '{':
        d += 1
    elif s[e] == '}':
        d -= 1
        if d == 0:
            break
    e += 1

old = s[st:e+1]
if 'is_cmd_mode = sde_enc->disp_info.capabilities' in old:
    print('already patched')
else:
    s = s[:st] + NEW_FUNC.rstrip() + s[e+1:]
    open(fp, 'w', encoding='utf-8').write(s)
    print('sde_encoder.c: frame_done_callback ported')
