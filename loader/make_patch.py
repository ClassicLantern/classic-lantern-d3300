#!/usr/bin/env python3
"""Developer tool: rebuilds the firmware patch from source.

    python3 make_patch.py D3300_0102.bin XORTABS_DIR [out.json]

Needs the official D3300_0102.bin and a file XORTABS_DIR/xortabs.py defining T = [table1, table2, table3]
(three lists of 256 bytes): the XOR tables of the Nikon firmware cipher published by the NikonHacker
project (see its "firmware decode" tools). They are not included here.
Run build.sh first. Writes the patch file used by cl_patch.py. With PATCHED=file it also writes the firmware.
Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.
"""
import hashlib, json, os, re, struct, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
OFFICIAL_SHA = '0484d43a471c64c2adcb0016868fcd937183e4f0b61ec964f6f23a62ad50152a'
BASE = 0x90020000                                   # address of block B (the ARM firmware)
CAVE = 0x916CFEE0                                   # free area: zeros up to the end of the block
SITES = [(0x9152CACC, 0x90073327, 'loader_open'),   # Image comment menu: open
         (0x915191D8, 0x901FC159, 'info_key'),      # information screen: key pressed
         (0x91516894, 0x90052445, 'lv_key')]        # Live View screen: key pressed

def xor(b, T):
    t1, t2, t3 = T
    out = bytearray(len(b))
    for p in range(0, len(b), 256):
        k = t2[(p >> 8) & 255] ^ t3[(p >> 16) & 255]
        for i, x in enumerate(b[p:p + 256]): out[p + i] = x ^ t1[i] ^ k
    return bytes(out)

TAB = []
for n in range(256):
    r = n << 8
    for _ in range(8): r = ((r << 1) ^ 0x1021) & 0xffff if r & 0x8000 else (r << 1) & 0xffff
    TAB.append(r)
def crc(b):
    r = 0
    for x in b: r = ((r << 8) & 0xffff) ^ TAB[(r >> 8) ^ x]
    return r

def blocks(pkg):
    n = struct.unpack('>I', pkg[0x20:0x24])[0]
    return [struct.unpack('>II', pkg[0x40 + 32 * k:0x48 + 32 * k]) for k in range(n)]

def main():
    src, tabdir = sys.argv[1], sys.argv[2]
    outj = sys.argv[3] if len(sys.argv) > 3 else os.path.join(here, '..', 'patcher', 'd3300_102_loader_v1.json')
    sys.path.insert(0, tabdir)
    from xortabs import T
    raw = open(src, 'rb').read()
    assert hashlib.sha256(raw).hexdigest() == OFFICIAL_SHA, 'not the official D3300_0102.bin'
    pkg = bytearray(xor(raw, T)); bl = blocks(pkg)
    for off, ln in bl:
        assert crc(pkg[off:off + ln - 2]) == struct.unpack('>H', pkg[off + ln - 2:off + ln])[0], 'bad CRC: wrong tables?'
    boff, blen = bl[1]
    B = lambda a: boff + a - BASE
    code = open(os.path.join(here, 'build', 'loader.bin'), 'rb').read()
    nm = subprocess.run(['arm-none-eabi-nm', os.path.join(here, 'build', 'loader.elf')], capture_output=True, text=True, check=True).stdout
    sym = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines()}
    assert sym['loader_open'] == CAVE and len(code) < 0x1000
    assert not any(pkg[B(CAVE):boff + blen - 2]), 'the free area is not empty'
    pkg[B(CAVE):B(CAVE) + len(code)] = code
    for a, orig, name in SITES:
        assert pkg[B(a):B(a) + 4] == struct.pack('<I', orig), 'unexpected pointer at %#x' % a
        pkg[B(a):B(a) + 4] = struct.pack('<I', sym[name] | 1)
    pkg[boff + blen - 2:boff + blen] = struct.pack('>H', crc(pkg[boff:boff + blen - 2]))
    enc = xor(bytes(pkg), T); runs = []; diff = [i for i in range(len(raw)) if raw[i] != enc[i]]
    for i in diff:
        if runs and i == runs[-1][0] + len(runs[-1][1]): runs[-1][1].append(enc[i])
        else: runs.append((i, bytearray([enc[i]])))
    patch = {"format": "classic-lantern-patch-1", "camera": "Nikon D3300", "firmware": "1.02 (D3300_0102.bin)",
             "name": "Classic Lantern loader v1 (i button long press)",
             "input": {"size": len(raw), "sha256": OFFICIAL_SHA},
             "output": {"size": len(enc), "sha256": hashlib.sha256(enc).hexdigest()},
             "note": "Offsets and bytes refer to the encrypted update file as distributed by Nikon. Only new bytes are stored; no Nikon code is included.",
             "changes": [{"offset": s, "bytes": b.hex()} for s, b in runs]}
    json.dump(patch, open(outj, 'w'), indent=1); open(outj, 'a').write('\n')
    if os.environ.get('PATCHED'): open(os.environ['PATCHED'], 'wb').write(enc)
    print(len(diff), 'bytes changed, SHA-256 of the result', patch["output"]["sha256"])

if __name__ == '__main__':
    main()
