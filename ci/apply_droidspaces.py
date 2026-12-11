#!/usr/bin/env python3
"""Apply Droidspaces non-GKI kernel patches."""
import os, subprocess, sys, glob

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
PD = os.path.join(SRC, 'patches/droidspaces')

patches = sorted(glob.glob(os.path.join(PD, '*.patch')))
for p in patches:
    r = subprocess.run(['patch', '-p1', '--forward', '-i', p], cwd=ROOT,
                       capture_output=True, text=True)
    if r.returncode == 0:
        print('applied', os.path.basename(p))
    elif 'previously applied' in (r.stdout + r.stderr) or 'Reversed' in (r.stdout + r.stderr):
        print('already applied', os.path.basename(p))
    else:
        print('FAILED', os.path.basename(p))
        print(r.stdout[-600:], r.stderr[-600:])
        sys.exit(1)
print('droidspaces patches done')
