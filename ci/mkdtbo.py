#!/usr/bin/env python3
"""Wrap one or more .dtbo files into an Android dtbo.img (big-endian header)."""
import struct, sys

if len(sys.argv) < 3:
    sys.exit('usage: mkdtbo.py <out.img> <file.dtbo> [...]')
out = sys.argv[1]
files = sys.argv[2:]
blobs = [open(f, 'rb').read() for f in files]

header_size = 32
entry_size = 32
entries_off = header_size
data_off = 4096
cur = data_off
offsets = []
for b in blobs:
    offsets.append(cur)
    cur = (cur + len(b) + 4095) & ~4095
total = cur

buf = bytearray(total)
struct.pack_into('>8I', buf, 0, 0xd7b7ab1e, total, header_size, entry_size,
                 len(blobs), entries_off, 4096, 0)
for i, (b, off) in enumerate(zip(blobs, offsets)):
    struct.pack_into('>4I', buf, entries_off + i * entry_size, len(b), off, 0, 0)
    buf[off:off + len(b)] = b
open(out, 'wb').write(bytes(buf))
print('wrote', out, total, 'entries', len(blobs))
