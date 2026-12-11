#!/usr/bin/env python3
"""Integrate NoMount into the kernel tree via its own setup script."""
import os, subprocess, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
SCRIPT = os.path.join(SRC, 'patches/nomount/setup.sh')

r = subprocess.run(['sh', SCRIPT], cwd=ROOT, capture_output=True, text=True)
print(r.stdout[-1500:])
if r.returncode != 0:
    print(r.stderr[-1500:])
    sys.exit(1)
print('nomount integrated')
