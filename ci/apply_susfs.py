#!/usr/bin/env python3
"""Port SUSFS (susfs4ksu 4.14 style) into the LineageOS sm8150 tree."""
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

# 1) core files
for rel in ('fs/susfs.c', 'fs/susfs_prctl.c', 'include/linux/susfs.h'):
    shutil.copyfile(os.path.join(SRC, 'patches/susfs', rel), os.path.join(ROOT, rel))
print('susfs files copied')# KSU supercall: ensure susfs declaration is visible
fp = os.path.join(ROOT, 'drivers/staging/kernelsu/supercall/supercall.c')
if os.path.exists(fp):
    src = open(fp, encoding='utf-8', errors='ignore').read()
    if '#include <linux/susfs.h>' not in src:
        idx = src.find('#include')
        if idx >= 0:
            src = src[:idx] + '#include <linux/susfs.h>\n' + src[idx:]
            open(fp, 'w', encoding='utf-8').write(src)
            print('supercall.c: susfs.h added')

# declare path_umount (not part of stock 4.14 API)
fp = os.path.join(ROOT, 'fs/susfs.c')
src = open(fp, encoding='utf-8', errors='ignore').read()
if 'extern int path_umount' not in src:
    anchor_inc = '#include <linux/susfs.h>\n'
    if anchor_inc in src:
        src = src.replace(anchor_inc, anchor_inc + 'extern int path_umount(struct path *path, int flags);\n', 1)
        open(fp, 'w', encoding='utf-8').write(src)
        print('path_umount declared after includes')

# 4.14 compat: vm_flags_t -> unsigned long
for rel in ('include/linux/susfs.h', 'fs/susfs.c'):
    fp = os.path.join(ROOT, rel)
    src = open(fp, encoding='utf-8', errors='ignore').read()
    if 'vm_flags_t' in src:
        open(fp, 'w', encoding='utf-8').write(src.replace('vm_flags_t', 'unsigned long'))
        print('compat:', rel)



# 2) fs/Makefile
mk = read('fs/Makefile')
if 'susfs.o' not in mk:
    mk += '\nobj-$(CONFIG_KSU_SUSFS) += susfs.o\nobj-$(CONFIG_KSU_SUSFS) += susfs_prctl.o\n'
    write('fs/Makefile', mk)
    print('fs/Makefile updated')

# 3) kernel/sys.c: include + uname spoof + prctl hook
s = read('kernel/sys.c')
if 'linux/susfs.h' not in s:
    s = s.replace('#include <linux/prctl.h>', '#include <linux/prctl.h>\n#include <linux/susfs.h>', 1)
if 'susfs_spoof_uname' not in s:
    a = ('\tup_read(&uts_sem);\n'
         '\tif (copy_to_user(name, &tmp, sizeof(tmp)))\n')
    if a in s:
        s = s.replace(a, '\tup_read(&uts_sem);\n'
                          '#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME\n'
                          '\tsusfs_spoof_uname(&tmp);\n'
                          '#endif\n'
                          '\tif (copy_to_user(name, &tmp, sizeof(tmp)))\n', 1)
if 'susfs_handle_prctl' not in s:
    a = ('\tstruct task_struct *me = current;\n'
         '\tunsigned char comm[sizeof(me->comm)];\n'
         '\tlong error;\n')
    if a in s:
        s = s.replace(a, a + '\n#ifdef CONFIG_KSU_SUSFS\n'
                            '\tif (option == 0xDEADBEEF) {\n'
                            '\t\tif (susfs_handle_prctl(option, arg2, arg3, arg4, arg5))\n'
                            '\t\t\treturn 0;\n'
                            '\t}\n'
                            '#endif\n', 1)
write('kernel/sys.c', s)
print('kernel/sys.c patched')

# 4) fs/proc_namespace.c: hide mounts
s = read('fs/proc_namespace.c')
if 'linux/susfs.h' not in s:
    a_inc = '#include <linux/mnt_namespace.h>\n'
    if a_inc in s:
        s = s.replace(a_inc, a_inc + '#include <linux/susfs.h>\n', 1)
if 'susfs_sus_mount' not in s:
    a = ('\tstruct proc_mounts *p = m->private;\n'
         '\tstruct mount *r = real_mount(mnt);\n'
         '\tstruct super_block *sb = mnt->mnt_sb;\n'
         '\tstruct path mnt_path = { .dentry = mnt->mnt_root, .mnt = mnt };\n'
         '\tint err;\n')
    hook = a + ('\n#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n'
                '\tif (susfs_sus_mount(mnt, &mnt_path))\n'
                '\t\treturn 0;\n'
                '#endif\n')
    if a in s:
        s = s.replace(a, hook, 1)
write('fs/proc_namespace.c', s)
print('fs/proc_namespace.c patched')

# 5) fs/namespace.c: expose path_umount (needed by susfs.c)
s = read('fs/namespace.c')
if 'EXPORT_SYMBOL(path_umount)' not in s:
    s += ('\nint path_umount(struct path *path, int flags)\n'
          '{\n'
          '\tstruct mount *mnt = real_mount(path->mnt);\n'
          '\tint ret;\n'
          '\n'
          '\tif (!path)\n'
          '\t\treturn -EINVAL;\n'
          '\n'
          '\tdown_write(&namespace_sem);\n'
          '\tret = do_umount(mnt, flags);\n'
          '\tup_write(&namespace_sem);\n'
          '\n'
          '\treturn ret;\n'
          '}\n'
          'EXPORT_SYMBOL(path_umount);\n')
    write('fs/namespace.c', s)
    print('fs/namespace.c path_umount added')

print('susfs patch done')
