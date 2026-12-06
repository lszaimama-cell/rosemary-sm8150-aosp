// SPDX-License-Identifier: GPL-2.0-only
/* DSH: minimal dynamic-manager extension (multiple manager apps). */

#include <linux/uaccess.h>
#include <linux/slab.h>
#include <linux/mutex.h>
#include <linux/string.h>

#define DSH_DM_MAX 16
#define DSH_DM_PKG_LEN 128
#define DSH_DM_HASH_LEN 65

struct dsh_dm_entry {
	__u32 cert_size;
	__u32 uid;
	char package[DSH_DM_PKG_LEN];
	char hash[DSH_DM_HASH_LEN];
};

struct dsh_dm_cmd {
	__u32 operation;
	__u32 enabled;
	__u32 count;
	__u32 cert_size;
	__u32 uid;
	char package[DSH_DM_PKG_LEN];
	char hash[DSH_DM_HASH_LEN];
	struct dsh_dm_entry entries[DSH_DM_MAX];
};

#define DSH_DM_GET 0
#define DSH_DM_ADD 1
#define DSH_DM_REMOVE 2
#define DSH_DM_SET_ENABLED 3
#define DSH_DM_CLEAR 4

static struct dsh_dm_entry dsh_dm_entries[DSH_DM_MAX];
static u32 dsh_dm_count;
static bool dsh_dm_enabled;
static DEFINE_MUTEX(dsh_dm_lock);

bool ksu_dyn_manager_uid_ok(uid_t uid)
{
	u32 i, appid = uid % 100000;
	bool ok = false;

	if (!dsh_dm_enabled)
		return false;

	mutex_lock(&dsh_dm_lock);
	for (i = 0; i < dsh_dm_count; i++) {
		if (dsh_dm_entries[i].uid % 100000 == appid) {
			ok = true;
			break;
		}
	}
	mutex_unlock(&dsh_dm_lock);
	return ok;
}

int ksu_dyn_manager_io(void __user *arg)
{
	struct dsh_dm_cmd *cmd;
	int ret = 0;

	if (!arg)
		return -EINVAL;

	cmd = kzalloc(sizeof(*cmd), GFP_KERNEL);
	if (!cmd)
		return -ENOMEM;

	if (copy_from_user(cmd, arg, sizeof(*cmd))) {
		kfree(cmd);
		return -EFAULT;
	}

	mutex_lock(&dsh_dm_lock);

	switch (cmd->operation) {
	case DSH_DM_GET:
		cmd->count = dsh_dm_count;
		cmd->enabled = dsh_dm_enabled ? 1 : 0;
		memcpy(cmd->entries, dsh_dm_entries, sizeof(dsh_dm_entries));
		break;

	case DSH_DM_ADD:
		if (dsh_dm_count >= DSH_DM_MAX) {
			ret = -ENOSPC;
			break;
		}
		cmd->package[DSH_DM_PKG_LEN - 1] = '\0';
		cmd->hash[DSH_DM_HASH_LEN - 1] = '\0';
		dsh_dm_entries[dsh_dm_count].uid = cmd->uid;
		dsh_dm_entries[dsh_dm_count].cert_size = cmd->cert_size;
		strscpy(dsh_dm_entries[dsh_dm_count].package, cmd->package,
			DSH_DM_PKG_LEN);
		strscpy(dsh_dm_entries[dsh_dm_count].hash, cmd->hash,
			DSH_DM_HASH_LEN);
		dsh_dm_count++;
		dsh_dm_enabled = true;
		cmd->count = dsh_dm_count;
		break;

	case DSH_DM_REMOVE: {
		u32 i, j;
		for (i = 0; i < dsh_dm_count; i++) {
			if ((cmd->uid && dsh_dm_entries[i].uid == cmd->uid) ||
			    (cmd->package[0] &&
			     !strncmp(dsh_dm_entries[i].package, cmd->package,
				      DSH_DM_PKG_LEN))) {
				for (j = i; j + 1 < dsh_dm_count; j++)
					dsh_dm_entries[j] = dsh_dm_entries[j + 1];
				dsh_dm_count--;
				memset(&dsh_dm_entries[dsh_dm_count], 0,
				       sizeof(dsh_dm_entries[0]));
				break;
			}
		}
		cmd->count = dsh_dm_count;
		break;
	}

	case DSH_DM_SET_ENABLED:
		dsh_dm_enabled = !!cmd->enabled;
		break;

	case DSH_DM_CLEAR:
		dsh_dm_count = 0;
		memset(dsh_dm_entries, 0, sizeof(dsh_dm_entries));
		break;

	default:
		ret = -EINVAL;
		break;
	}

	mutex_unlock(&dsh_dm_lock);

	if (!ret &&
	    copy_to_user(arg, cmd, sizeof(*cmd)))
		ret = -EFAULT;

	kfree(cmd);
	return ret;
}
