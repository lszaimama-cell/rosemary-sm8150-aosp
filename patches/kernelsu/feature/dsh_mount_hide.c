// SPDX-License-Identifier: GPL-2.0-only
/* DSH: mount-view hiding for app processes (feature 16). */

#include <linux/dcache.h>
#include <linux/fs.h>
#include <linux/kernel.h>
#include <linux/mount.h>
#include <linux/path.h>
#include <linux/sched.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/uidgid.h>

static bool dsh_mh_enabled = true;

static bool dsh_mh_path_hidden(const char *path)
{
	if (!path)
		return false;
	if (strstr(path, "/adb/modules"))
		return true;
	if (strstr(path, "/data/adb"))
		return true;
	if (strstr(path, "KSU"))
		return true;
	return false;
}

bool dsh_mount_hidden(const struct vfsmount *mnt)
{
	struct path p;
	char *buf;
	bool hide = false;
	uid_t uid = current_uid().val;

	if (!dsh_mh_enabled)
		return false;

	/* only filter for apps; root / system / shell stay untouched */
	if (uid < 10000)
		return false;

	buf = kmalloc(PATH_MAX, GFP_KERNEL);
	if (!buf)
		return false;

	p.mnt = (struct vfsmount *)mnt;
	p.dentry = mnt->mnt_root;
	{
		char *s = d_path(&p, buf, PATH_MAX);
		if (!IS_ERR(s) && dsh_mh_path_hidden(s))
			hide = true;
	}

	kfree(buf);
	return hide;
}

static int dsh_mh_feature_get(u64 *value)
{
	*value = dsh_mh_enabled ? 1 : 0;
	return 0;
}

static int dsh_mh_feature_set(u64 value)
{
	dsh_mh_enabled = value != 0;
	pr_info("mount_hide: set to %d\n", dsh_mh_enabled);
	return 0;
}

static const struct ksu_feature_handler dsh_mh_handler = {
	.feature_id = KSU_FEATURE_MOUNT_HIDE,
	.name = "mount_hide",
	.get_handler = dsh_mh_feature_get,
	.set_handler = dsh_mh_feature_set,
};

void __init dsh_mount_hide_init(void)
{
	if (ksu_register_feature_handler(&dsh_mh_handler))
		pr_err("mount_hide: register feature failed\n");
}
