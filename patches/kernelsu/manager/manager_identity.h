#ifndef __KSU_H_MANAGER_IDENTITY
#define __KSU_H_MANAGER_IDENTITY

// #include "allowlist.h"

#define KSU_INVALID_APPID -1
#define KSU_PER_USER_RANGE 100000

extern uid_t ksu_manager_appid; // DO NOT DIRECT USE

static inline bool ksu_is_manager_appid_valid()
{
	return ksu_manager_appid != KSU_INVALID_APPID;
}

static inline bool is_manager()
{
	return unlikely(ksu_manager_appid == current_uid().val % KSU_PER_USER_RANGE);
}

extern bool ksu_dyn_manager_uid_ok(uid_t uid);

static inline bool is_uid_manager(uid_t uid)
{
	return unlikely(ksu_manager_appid == uid % KSU_PER_USER_RANGE) ||
	       ksu_dyn_manager_uid_ok(uid);
}

static inline uid_t ksu_get_manager_appid()
{
	return ksu_manager_appid;
}

static inline void ksu_set_manager_appid(uid_t appid)
{
	ksu_manager_appid = appid;
}

static inline void ksu_invalidate_manager_uid()
{
	ksu_manager_appid = KSU_INVALID_APPID;
}

/* Extra manager apps accepted regardless of APK signature.
 * SukiSU Nova (com.sukisu.*), KernelSU official, KowSU. */
static inline bool ksu_is_manager_pkg(const char *pkg)
{
	if (!pkg || !*pkg)
		return false;
	if (!strncmp(pkg, "com.sukisu", 10) ||
	    !strncmp(pkg, "me.weishu.kernelsu", 18) ||
	    !strncmp(pkg, "com.kowx712.supermanager", 24))
		return true;

	/* fallback: any package whose name mentions the usual manager names */
	if (strstr(pkg, "sukisu") || strstr(pkg, "kernelsu"))
		return true;

	return false;
}

#endif
