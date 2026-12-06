// SPDX-License-Identifier: GPL-2.0-only
/* DSH: AVC log spoofing without kprobes (hook in security/selinux/avc.c). */

#include <linux/kernel.h>
#include <linux/security.h>
#include <linux/string.h>

static u32 dsh_su_sid;
static u32 dsh_ksu_sid;
static u32 dsh_priv_app_sid;
static bool dsh_sids_ok;
static bool dsh_avc_enabled = true;

/* Called from slow_avc_audit(): returns the SID to log. */
u32 dsh_avc_spoof_tsid(u32 tsid)
{
	if (!dsh_avc_enabled || !dsh_sids_ok)
		return tsid;
	if (tsid == dsh_su_sid || tsid == dsh_ksu_sid)
		return dsh_priv_app_sid;
	return tsid;
}

void dsh_avc_resolve_sids(void)
{
	int ret;

	ret = security_secctx_to_secid("u:r:su:s0", strlen("u:r:su:s0"),
				       &dsh_su_sid);
	if (ret)
		goto out_fail;
	ret = security_secctx_to_secid("u:r:ksu:s0", strlen("u:r:ksu:s0"),
				       &dsh_ksu_sid);
	if (ret)
		goto out_fail;
	ret = security_secctx_to_secid("u:r:priv_app:s0:c512,c768",
				       strlen("u:r:priv_app:s0:c512,c768"),
				       &dsh_priv_app_sid);
	if (ret)
		goto out_fail;

	dsh_sids_ok = true;
	pr_info("avc_spoof: sids su=%u ksu=%u priv_app=%u\n", dsh_su_sid,
		dsh_ksu_sid, dsh_priv_app_sid);
	return;

out_fail:
	pr_info("avc_spoof: sid resolution failed (%d)\n", ret);
}

static int dsh_avc_feature_get(u64 *value)
{
	*value = dsh_avc_enabled ? 1 : 0;
	return 0;
}

static int dsh_avc_feature_set(u64 value)
{
	dsh_avc_enabled = value != 0;
	pr_info("avc_spoof: set to %d\n", dsh_avc_enabled);
	return 0;
}

static const struct ksu_feature_handler dsh_avc_handler = {
	.feature_id = KSU_FEATURE_AVC_SPOOF,
	.name = "avc_spoof",
	.get_handler = dsh_avc_feature_get,
	.set_handler = dsh_avc_feature_set,
};

static bool dsh_avc_registered;

void __init dsh_avc_spoof_init(void)
{
	dsh_avc_registered = !ksu_register_feature_handler(&dsh_avc_handler);
	if (!dsh_avc_registered)
		pr_err("avc_spoof: register feature failed\n");
}
