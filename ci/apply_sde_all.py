#!/usr/bin/env python3
"""Replace sde_encoder.c with the MIUI version, then re-insert functions that
exist only in the LineageOS file (pm_qos helpers and ctlstart timeout)."""
import os, re, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
PATH = 'drivers/gpu/drm/msm/sde/sde_encoder.c'

MIUI = os.path.join(SRC, 'patches/sde/sde_encoder.c')

def funcs(s):
    out = {}
    i = 0
    n = len(s)
    while i < n:
        m = re.compile(r'^(?:static\s+)?[A-Za-z_][\w \*]*\b(\w+)\s*\([^;]*?\)\s*\{').search(s, i)
        if not m:
            break
        name = m.group(1)
        st = m.start()
        d = 0
        e = s.find('{', st)
        while e < n:
            c = s[e]
            if c == '{':
                d += 1
            elif c == '}':
                d -= 1
                if d == 0:
                    break
            e += 1
        out.setdefault(name, (st, e + 1))
        i = e + 1
    return out

fp = os.path.join(ROOT, PATH)
los = open(fp, encoding='utf-8', errors='ignore').read()
miui = open(MIUI, encoding='utf-8', errors='ignore').read()

fl = funcs(los); fk = funcs(miui)
only_los = sorted(set(fl) - set(fk))
print('LOS-only functions:', only_los)

# take MIUI whole file, then append LOS-only functions at the end
out = miui.rstrip() + '\n\n/* LineageOS-only helpers preserved */\n'
for name in only_los:
    s0, e0 = fl[name]
    out += '\n' + los[s0:e0] + '\n'

# keep the struct field the MIUI code needs (it already has it in MIUI file)
open(fp, 'w', encoding='utf-8').write(out)
print('sde_encoder.c replaced with MIUI version + %d LOS-only funcs' % len(only_los))
