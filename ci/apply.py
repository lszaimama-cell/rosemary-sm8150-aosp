#!/usr/bin/env python3
"""Apply Rosemary (KSU + SUSFS + extensions) patches onto a LineageOS sm8150 kernel tree."""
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

def copy_tree(src, dst):
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)

def insert_before(s, anchor, text, path):
    if text.strip() in s:
        return s
    i = s.find(anchor)
    if i < 0:
        raise SystemExit('anchor not found in %s: %r' % (path, anchor[:60]))
    return s[:i] + text + s[i:]

# 1) KSU driver
copy_tree(os.path.join(SRC, 'patches/kernelsu'), os.path.join(ROOT, 'drivers/staging/kernelsu'))

# 2) SuSFS files
for f in ('fs/susfs.c', 'fs/susfs_prctl.c', 'include/linux/susfs.h'):
    shutil.copyfile(os.path.join(SRC, 'patches/susfs', f), os.path.join(ROOT, f))

# 3) fs/Makefile
mk = read('fs/Makefile')
if 'susfs.o' not in mk:
    mk += '\nobj-$(CONFIG_KSU_SUSFS) += susfs.o susfs_prctl.o\n'
    write('fs/Makefile', mk)

# 4) fs/namespace.c : path_umount backport appended at EOF (do_umount defined earlier)
ns = read('fs/namespace.c')
if 'int path_umount(struct path *path, int flags)' not in ns:
    ns += '''
#ifdef CONFIG_KSU_SUSFS
int path_umount(struct path *path, int flags)
{
	struct mount *mnt = real_mount(path->mnt);

	if (!path)
		return -EINVAL;
	if (flags & ~(MNT_FORCE | MNT_DETACH | MNT_EXPIRE | UMOUNT_NOFOLLOW))
		return -EINVAL;
	if (!may_mount())
		return -EPERM;
	if (path->dentry != path->mnt->mnt_root)
		return -EINVAL;
	if (!check_mnt(mnt))
		return -EINVAL;
	if (mnt->mnt.mnt_flags & MNT_LOCKED)
		return -EINVAL;

	return do_umount(mnt, flags);
}
#endif
'''
    write('fs/namespace.c', ns)

# 5) kernel/sys.c : prctl hook
sysc = read('kernel/sys.c')
if 'susfs_handle_prctl' not in sysc:
    sysc = insert_before(sysc, 'SYSCALL_DEFINE5(prctl, int, option',
        '#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs.h>\n#endif\n\n', 'kernel/sys.c')
    anchor = '''	error = security_task_prctl(option, arg2, arg3, arg4, arg5);
	if (error != -ENOSYS)
		return error;
'''
    hook = anchor + '''
#ifdef CONFIG_KSU_SUSFS
	if (susfs_handle_prctl(option, arg2, arg3, arg4, arg5))
		return 0;
#endif
'''
    if anchor in sysc:
        sysc = sysc.replace(anchor, hook, 1)
    else:
        raise SystemExit('prctl anchor not found')
    write('kernel/sys.c', sysc)

# 6) fs/proc_namespace.c : mount_hide (optional)
try:
    pn = read('fs/proc_namespace.c')
    if 'dsh_mount_hidden' not in pn:
        pn = insert_before(pn, 'static int show_vfsmnt(struct seq_file *m, struct vfsmount *mnt)',
            '#ifdef CONFIG_KSU\nextern bool dsh_mount_hidden(const struct vfsmount *mnt);\n#endif\n\n', 'fs/proc_namespace.c')
        pn = pn.replace('''	struct super_block *sb = mnt_path.dentry->d_sb;
	int err;
''', '''	struct super_block *sb = mnt_path.dentry->d_sb;
	int err;

#ifdef CONFIG_KSU
	if (dsh_mount_hidden(mnt))
		return SEQ_SKIP;
#endif
''', 1)
        pn = pn.replace('''	struct path mnt_path = { .dentry = mnt->mnt_root, .mnt = mnt };
	int err;
''', '''	struct path mnt_path = { .dentry = mnt->mnt_root, .mnt = mnt };
	int err;

#ifdef CONFIG_KSU
	if (dsh_mount_hidden(mnt))
		return 0;
#endif
''', 1)
        write('fs/proc_namespace.c', pn)
except Exception as e:
    print('mount_hide patch skipped:', e)

# 7) security/selinux/avc.c : avc spoof (optional)
try:
    avc = read('security/selinux/avc.c')
    if 'dsh_avc_spoof_tsid' not in avc:
        avc = insert_before(avc, 'noinline int slow_avc_audit(struct selinux_state *state,',
            '#ifdef CONFIG_KSU\nextern u32 dsh_avc_spoof_tsid(u32 tsid);\n#endif\n\n', 'security/selinux/avc.c')
        old = '''	struct common_audit_data stack_data;
	struct selinux_audit_data sad;
'''
        new = '''	struct common_audit_data stack_data;
	struct selinux_audit_data sad;

#ifdef CONFIG_KSU
	tsid = dsh_avc_spoof_tsid(tsid);
#endif
'''
        if old in avc:
            avc = avc.replace(old, new, 1)
            write('security/selinux/avc.c', avc)
except Exception as e:
    print('avc_spoof patch skipped:', e)

print('patched OK')
