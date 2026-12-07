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

# 1) KSU driver only (no SuSFS, no DSH extras)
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

# 1c) strip DSH extras that need external hooks (susfs/avc/mount_hide/dyn_manager)
KSU = 'drivers/staging/kernelsu'
for f in ('feature/dsh_avc_spoof.c', 'feature/dsh_mount_hide.c', 'manager/dsh_dyn_manager.c'):
    fp = os.path.join(ROOT, KSU, f)
    if os.path.exists(fp):
        os.remove(fp)

def drop_lines(path, needles):
    fp = os.path.join(ROOT, path)
    src = open(fp, encoding='utf-8', errors='ignore').read().splitlines(True)
    out = [l for l in src if not any(n in l for n in needles)]
    if len(out) != len(src):
        open(fp, 'w', encoding='utf-8').write(''.join(out))
        print('cleaned', path, len(src) - len(out), 'lines')

drop_lines(KSU + '/ksu.c', ['dsh_avc_spoof', 'dsh_mount_hide', 'dsh_dyn_manager', 'susfs'])
drop_lines(KSU + '/runtime/ksud.c', ['dsh_avc_resolve_sids'])
# manager_identity.h: restore stock uid check (avoid dangling '||')
import re as _re
fp = os.path.join(ROOT, KSU, 'manager/manager_identity.h')
src = open(fp, encoding='utf-8', errors='ignore').read()
src = src.replace('extern bool ksu_dyn_manager_uid_ok(uid_t uid);\n\n', '')
src = _re.sub(r'return unlikely\(ksu_manager_appid == uid % KSU_PER_USER_RANGE\)\s*\|\|\s*ksu_dyn_manager_uid_ok\(uid\);',
              'return unlikely(ksu_manager_appid == uid % KSU_PER_USER_RANGE);', src)
open(fp, 'w', encoding='utf-8').write(src)
drop_lines(KSU + '/supercall/dispatch.c', ['ksu_dyn_manager_io'])

# 1d) drop SUSFS blocks that reference external susfs symbols
fp = os.path.join(ROOT, KSU, 'supercall/supercall.c')
if os.path.exists(fp):
    src = open(fp, encoding='utf-8', errors='ignore').read()
    new = _re.sub(r'\n#ifdef CONFIG_KSU_SUSFS\n.*?\n#endif\n', '\n', src, flags=_re.S) if '_re' in dir() else src
    if new != src:
        open(fp, 'w', encoding='utf-8').write(new)
        print('cleaned supercall.c susfs block')

# 8) display: bring the MIUI EA8076 panel (60/75/90Hz) into the dtbo overlay
_disp_src = os.path.join(SRC, 'patches/display')
_disp_dst = os.path.join(ROOT, 'arch/arm64/boot/dts/qcom/xiaomi/overlay/common/display')
if os.path.isdir(_disp_src) and os.path.isdir(_disp_dst):
    for f in os.listdir(_disp_src):
        shutil.copyfile(os.path.join(_disp_src, f), os.path.join(_disp_dst, f))
        print('display panel replaced:', f)
else:
    print('display patch skipped (dir missing)')

# 8b) drop non-raphael xiaomi overlays (they fail to compile on this tree)
try:
    def filter_cont(lines, marker, drop):
        out, i = [], 0
        while i < len(lines):
            if lines[i].startswith(marker):
                block = [lines[i]]
                i += 1
                while block[-1].rstrip().endswith('\\') and i < len(lines):
                    block.append(lines[i])
                    i += 1
                head, items = block[0], block[1:]
                kept = [b for b in items if not any(d in b for d in drop)]
                if kept:
                    kept[-1] = kept[-1].rstrip().rstrip('\\').rstrip() + '\n'
                    out.append(head)
                    out.extend(kept)
                continue
            out.append(lines[i])
            i += 1
        return out

    mkd = read('arch/arm64/boot/dts/qcom/Makefile')
    lines = filter_cont(mkd.splitlines(True), 'dtbo-$(CONFIG_ARCH_SM8150)',
                        ('andromeda', 'cepheus', 'crux', 'nabu', 'vayu'))
    new_mk = ''.join(lines)
    if new_mk != mkd:
        write('arch/arm64/boot/dts/qcom/Makefile', new_mk)
        print('dts Makefile: non-raphael xiaomi overlays dropped')
except Exception as e:
    print('dts Makefile filter skipped:', e)

print('patched OK (KSU only)')
