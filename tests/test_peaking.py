#!/usr/bin/env python3
"""Focus peaking on the real display code of the firmware, compared with the same core run on the PC."""
import random, re, tempfile
from camera import *
import gen_frame
CODE = block_b(patched()); FILES = card(); rnd = random.Random(1); tmp = tempfile.mkdtemp()
native = os.path.join(tmp, 'native'); subprocess.run(['gcc', '-O2', '-o', native, os.path.join(HERE, 'native.c')], check=True)
IMG = gen_frame.frame(); open(tmp + '/in', 'wb').write(IMG)
def pc(base, kb=-1, n=12):
    t = subprocess.run([native, tmp + '/in', tmp + '/out', str(n), str(base), str(kb)], capture_output=True, text=True, check=True).stdout
    return open(tmp + '/out', 'rb').read(), dict(zip(t.split()[::2], map(int, t.split()[1::2])))
def camera(settings=None, **k):
    f = dict(FILES)
    if settings is not None: f['/sd0/APPS/PEAKING/PEAKING.TXT'] = settings
    c = Camera(CODE, f); c.cycles_per_ms = k.get('clock', 0); c.comment_menu(); c.tick_every = 0; return c

ref, st = pc(12); assert st['left'] > 500 and st['right'] == 0; ok('PC: %d marks on the sharp half, none on the blurred half' % st['left'])
c = camera(); assert {a & ~3 for a in c.changed_code() if not SPARE <= a < SPARE + 0x28} == {WAI}; ok('only one instruction of the camera code changes in RAM (plus the unused function)')
out = [c.frame(i, IMG) for i in range(40)]; assert out[:4] == [IMG] * 4 and out[-1] == ref != IMG; ok('the painted image is identical to the one computed on the PC')
for text, base, kb, color in ((b'0', 12, -1, 'RED'), (b'2 B20 green', 6, 20, 'GREEN'), (b'# 3 blue\r\n1 AZUL', 9, -1, 'BLUE'), (b'25 B0', 25, 0, 'RED'), (b'nonsense 99', 12, -1, 'RED')):
    c = camera(text); x = [c.frame(i, IMG) for i in range(40)][-1]; r, st = pc(base, kb); c.comment_menu(); t = c.log('D3300PK.TXT')
    assert [a for a in range(0, len(x), 4) if x[a:a + 4] != IMG[a:a + 4]] == [a for a in range(0, len(r), 4) if r[a:a + 4] != IMG[a:a + 4]], text
    assert 'threshold base %d, color %s' % (base, color) in t and ('not understood' in t) == (text[:1] == b'n'), t
ok('PEAKING.TXT: levels, filter, colors, comments and errors')
c = camera(); assert all(c.frame(i, IMG, ticks=20) == IMG for i in range(12)); ok('isolated images (playback): not painted')
for over in (dict(fmt=0xFF010006), dict(fmt=0xFF000000), dict(fmt=0xFF010003), dict(width=720), dict(pitch=2560), dict(height=100), dict(height=600), dict(l=2), dict(d=0)):
    c = camera(); assert all(c.frame(i, IMG, **over) == IMG for i in range(8)), over
ok('other formats, sizes, layers and outputs: not touched')
for name, data in (('noise', rnd.randbytes(len(IMG))), ('black', bytes(len(IMG))), ('white', b'\xff' * len(IMG)), ('checkerboard', (b'\x00\xff\x80\x80' * 320 + b'\xff\x00\x80\x80' * 320) * 213)):
    c = camera(b'3'); [c.frame(i, data) for i in range(20)]
ok('extreme images: it never writes outside the image or its own memory')
for clock, lo, hi in ((60000, 1, 1), (600000, 2, 5), (0, 3, 3), (40000000, 3, 3)):
    c = camera(clock=clock); assert c.get(PK['cpms']) == (clock if 50000 < clock < 2000000 else 0)
    regs = {'r%d' % i: UC_ARM_REG_R0 + i for i in range(13)}; regs.update(ip=UC_ARM_REG_R12, lr=UC_ARM_REG_LR)
    dis = subprocess.run(['arm-none-eabi-objdump', '-d', os.path.join(ROOT, 'apps/peaking/build/peaking.elf')], capture_output=True, text=True).stdout
    for a, r in re.findall(r'^\s*([0-9a-f]+):.*?mrc\s+15, 0, (r\d+|lr|ip), cr9, cr13, \{0\}', dis, re.M): c.u.hook_add(UC_HOOK_CODE, lambda u, x, n, g: u.reg_write(g, c.bytes & 0xffffffff), regs[r], int(a, 16) + 4, int(a, 16) + 4)
    for i in range(30): c.frame(i, IMG)
    n = c.get(PK['frames']); c.comment_menu(); assert lo <= int(re.search(r'slices (\d+)', c.log('D3300PK.TXT'))[1]) / n <= hi
ok('the time budget is respected; without a reliable clock it analyses 3 slices per image')
c = camera(); c.tick_every = 250000; p = []
for i in range(40): c.next_tick = c.bytes + 300000; p.append(c.frame(i, IMG) != IMG)
c.comment_menu(); assert any(p) and not any(p[-10:]) and 'SWITCHED OFF' in c.log('D3300PK.TXT'); ok('if it is too slow it switches itself off')
def wait(c, lr, s0, s1):
    u = c.u; got = []; h = u.hook_add(UC_HOOK_CODE, lambda u, a, n, _: got.append([u.reg_read(r) for r in (R0, R1, R2, UC_ARM_REG_SP)] + [bytes(u.mem_read(u.reg_read(UC_ARM_REG_SP), 16))]), None, SVC, SVC)
    u.mem_write(0x10F0F000, struct.pack('<2I', s0, s1))
    for r, v in ((UC_ARM_REG_SP, 0x10F0F000), (UC_ARM_REG_LR, lr), (R0, 0x55), (R1, 1), (R2, 0xffffffff)): u.reg_write(r, v)
    u.emu_start(WAI, lr & ~1, count=500); u.hook_del(h); return got
a, b = camera(), Camera(CODE)
for x in ((0x900250D5, 1, 2), (0x9003A83B, 1, 0x9003BCA5), (0x9003A83B, 1, 0x9003BF39), (0x9003A83A, 1, 0x9003BE47)): assert wait(a, *x) == wait(b, *x) and len(wait(a, *x)) == 1
assert a.get(PK['calls']) == 0; ok('every other wait of the system behaves like the original')
print(COUNT[0], 'tests passed')
