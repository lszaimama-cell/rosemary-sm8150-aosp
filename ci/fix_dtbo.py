#!/usr/bin/env python3
"""Keep only the raphael overlay in the sm8150 dtbo list (others fail on this tree)."""
import re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
path = root + '/arch/arm64/boot/dts/qcom/Makefile'
s = open(path).read()
pat = re.compile(r'dtbo-\$\(CONFIG_ARCH_SM8150\) \+= \\\n(?:[^\n]*\\\n)*[^\n]*\n')
new = pat.sub('dtbo-$(CONFIG_ARCH_SM8150) += raphael-sm8150-overlay.dtbo\n', s, count=1)
if new != s:
    open(path, 'w').write(new)
    print('dtbo list: raphael only')
else:
    print('dtbo list unchanged')
