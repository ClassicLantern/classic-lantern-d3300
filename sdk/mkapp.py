#!/usr/bin/env python3
"""Builds a Classic Lantern D3300 app or the launcher package.

    python3 mkapp.py OUT.BIN app.c [--base 0x124F8000] [--opt -O2]
    python3 mkapp.py OUT.BIN launcher.c --launcher

Apps are linked at a fixed address (--base). Two apps can only run together if their memory does not
overlap: focus peaking uses 0x124E0000-0x124F445F, so 0x124F8000 (the default) is free for yours.
Needs arm-none-eabi-gcc and binutils in PATH. The ELF file is left next to the C file, in build/.
Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.
"""
import argparse, os, struct, subprocess, sys, zlib
SDK = os.path.dirname(os.path.abspath(__file__)); CC = 'arm-none-eabi-'
FLAGS = ('-mcpu=cortex-a9 -mthumb -mgeneral-regs-only -std=gnu11 -ffreestanding -fno-builtin -fno-common '
         '-fno-tree-loop-distribute-patterns -Wall -Wextra -Werror -nostdlib -Wl,--build-id=none').split()

def run(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr)
    return r.stdout

def symbols(elf):
    return {l.split()[2]: int(l.split()[0], 16) for l in run(CC + 'nm', elf).splitlines() if len(l.split()) == 3}

def build(src, base, opt, launcher):
    here = os.path.dirname(os.path.abspath(src)); out = os.path.join(here, 'build'); os.makedirs(out, exist_ok=True)
    elf = os.path.join(out, os.path.splitext(os.path.basename(src))[0] + '.elf'); raw = elf[:-3] + 'raw'
    if launcher:
        run(CC + 'gcc', *FLAGS, opt, '-I' + SDK, '-T', os.path.join(here, 'launcher.ld'), '-o', elf, src, '-lgcc')
        run(CC + 'objcopy', '-O', 'binary', '--set-section-flags', '.bss=alloc,load,contents', elf, raw)
        g = symbols(elf); b = bytearray(32) + open(raw, 'rb').read(); b += bytes(g['pkg_end'] - 0x124C0000 - len(b))
        b[16:32] = struct.pack('<II8x', len(b), g['launcher_main'] | 1)
        b[:16] = struct.pack('<4s8sI', b'PKB1', b'D3300102', zlib.crc32(bytes(b[16:])))
    else:
        if base % 32 or not 0x124E0000 <= base < 0x124FF000: sys.exit('the base must be a multiple of 32 inside 0x124E0000-0x124FEFFF')
        run(CC + 'gcc', *FLAGS, opt, '-I' + SDK, '-Wl,--defsym=APP_BASE=%#x' % base, '-T', os.path.join(SDK, 'app.ld'), '-o', elf, src, '-lgcc')
        run(CC + 'objcopy', '-O', 'binary', '-R', '.bss', elf, raw)
        g = symbols(elf); b = bytearray(open(raw, 'rb').read())
        if b[:12] != b'MOD1D3300102' or g['app_file_end'] - base != len(b): sys.exit('CL_APP(...) is missing or not first')
        b[16:28] = struct.pack('<III', len(b), base, g['app_end'] - base)
        b[12:16] = struct.pack('<I', zlib.crc32(bytes(b[16:])))
    return bytes(b)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out'); p.add_argument('src'); p.add_argument('--base', type=lambda x: int(x, 0), default=0x124F8000)
    p.add_argument('--opt', default=None); p.add_argument('--launcher', action='store_true'); a = p.parse_args()
    b = build(a.src, a.base, a.opt or ('-Os' if a.launcher else '-O2'), a.launcher)
    open(a.out, 'wb').write(b)
    print('%s: %d bytes%s' % (a.out, len(b), '' if a.launcher else ', %d bytes of RAM at %#x' % (struct.unpack('<I', b[24:28])[0], a.base)))
