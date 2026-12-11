#!/usr/bin/env python3
"""Port every differing function of sde_encoder.c from MIUI tree into LineageOS.

Both trees share the same file layout; 15 functions differ. Replace each of
them with the MIUI implementation, keeping LineageOS-only functions intact.
"""
import os, re, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
PATH = 'drivers/gpu/drm/msm/sde/sde_encoder.c'

MIUI = os.path.join(SRC, 'patches/sde/sde_encoder.c')

def funcs(s):
    out = {}
    for m in re.finditer(r'^(?:static\s+)?[A-Za-z_][\w \*]*\b(\w+)\s*\([^;]*\)\s*\{', s, re.M):
        name = m.group(1)
        st = m.start()
        d = 0
        e = s.find('{', st)
        while e < len(s):
            if s[e] == '{': d += 1
            elif s[e] == '}':
                d -= 1
                if d == 0: break
            e += 1
        out.setdefault(name, (st, e + 1))
    return out

fp = os.path.join(ROOT, PATH)
los = open(fp, encoding='utf-8', errors='ignore').read()
miui = open(MIUI, encoding='utf-8', errors='ignore').read()
fk = funcs(miui); fl = funcs(los)

# struct field needed by the MIUI cmd-mode frame-done path
if 'frame_done_cnt' not in los.split('struct sde_encoder_virt')[1][:3000]:
    a = '\tuint32_t te_source;\n'
    if a in los:
        los = los.replace(a, a + '\tatomic_t frame_done_cnt[MAX_PHYS_ENCODERS_PER_VIRTUAL];\n', 1)
        print('frame_done_cnt field added')

replaced = []
for name in sorted(set(fk) & set(fl)):
    ks, ke = fk[name]; ls, le = fl[name]
    if miui[ks:ke] == los[ls:le]:
        continue
    # replace right-to-left to keep offsets valid later; collect first
    replaced.append((ls, le, miui[ks:ke], name))

for ls, le, new, name in sorted(replaced, key=lambda x: -x[0]):
    los = los[:ls] + new + los[le:]

open(fp, 'w', encoding='utf-8').write(los)
print('replaced %d functions: %s' % (len(replaced), [n for _,_,_,n in sorted(replaced, key=lambda x: x[3])][:16]))
