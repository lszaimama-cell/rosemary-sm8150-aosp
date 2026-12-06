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


# 1b) wire KSU into staging Kconfig/Makefile
mk_st = read('drivers/staging/Makefile')
if 'kernelsu/' not in mk_st:
    mk_st += '\nobj-$(CONFIG_KSU)\t\t+= kernelsu/\n'
    write('drivers/staging/Makefile', mk_st)

kc_st = read('drivers/staging/Kconfig')
if 'kernelsu/Kconfig' not in kc_st:
    kc_st += '\nsource "drivers/staging/kernelsu/Kconfig"\n'
    write('drivers/staging/Kconfig', kc_st)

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
def patch_func(text, fn_sig, at_marker, inject, label):
    i = text.find(fn_sig)
    if i < 0:
        print('skip', label, '(function not found)'); return text
    j = text.find(at_marker, i)
    if j < 0:
        print('skip', label, '(marker not found)'); return text
    j += len(at_marker)
    return text[:j] + inject + text[j:]

try:
    pn = read('fs/proc_namespace.c')
    if 'dsh_mount_hidden' not in pn:
        pn = insert_before(pn, 'static int show_vfsmnt(struct seq_file *m, struct vfsmount *mnt)',
            '#ifdef CONFIG_KSU\nextern bool dsh_mount_hidden(const struct vfsmount *mnt);\n#endif\n\n', 'fs/proc_namespace.c')
        pn = patch_func(pn, 'static int show_vfsmnt(struct seq_file *m, struct vfsmount *mnt)',
            '\tint err;\n',
            '\n#ifdef CONFIG_KSU\n\tif (dsh_mount_hidden(mnt))\n\t\treturn SEQ_SKIP;\n#endif\n', 'mount_hide/vfsmnt')
        pn = patch_func(pn, 'static int show_mountinfo(struct seq_file *m, struct vfsmount *mnt)',
            '\tint err;\n',
            '\n#ifdef CONFIG_KSU\n\tif (dsh_mount_hidden(mnt))\n\t\treturn 0;\n#endif\n', 'mount_hide/mountinfo')
        write('fs/proc_namespace.c', pn)
except Exception as e:
    print('mount_hide patch skipped:', e)

# 7) security/selinux/avc.c : avc spoof (optional)
try:
    avc = read('security/selinux/avc.c')
    if 'dsh_avc_spoof_tsid' not in avc:
        avc = insert_before(avc, 'noinline int slow_avc_audit(struct selinux_state *state,',
            '#ifdef CONFIG_KSU\nextern u32 dsh_avc_spoof_tsid(u32 tsid);\n#endif\n\n', 'security/selinux/avc.c')
        avc = patch_func(avc, 'noinline int slow_avc_audit(struct selinux_state *state,',
            '\tstruct selinux_audit_data sad;\n',
            '\n#ifdef CONFIG_KSU\n\ttsid = dsh_avc_spoof_tsid(tsid);\n#endif\n', 'avc_spoof')
        write('security/selinux/avc.c', avc)
except Exception as e:
    print('avc_spoof patch skipped:', e)

print('patched OK')
