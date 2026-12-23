#!/usr/bin/env python3
"""The patched firmware: loader, i button, Image comment menu and launcher."""
import random, zlib
from camera import *
NEW, OLD = block_b(patched()), block_b(OFFICIAL)
APP, MENU_FILE = '/sd0/D3300MOD/D3300APP.BIN', '/sd0/PEAKING.BIN'
FILES = card(); PKG = FILES[APP]; PEAKING = FILES['/sd0/APPS/PEAKING/PEAKING.BIN']; rnd = random.Random(1)
def camera(files=FILES, **k): return Camera(NEW, files, **k)

diff = [i + BASE for i in range(len(NEW)) if NEW[i] != OLD[i]]
places = [(0x9152CACC, 4), (0x915191D8, 4), (0x91516894, 4), (0x916CFEE0, 0x400), (BASE + len(NEW) - 2, 2)]
assert len(NEW) == len(OLD) and all(any(a <= i < a + n for a, n in places) for i in diff)
ok('%d bytes changed: 3 pointers, the free area and the checksum' % len(diff))

for screen, name in ((INFO, 'information screen'), (LIVE, 'Live View')):
    c = camera()
    for ev in range(1, 45):
        if ev != 0x15: assert c.key(screen, ev) == c.key_original(screen, ev)
    assert not c.tasks and not c.reads and not c.changed_code()
    ok(name + ': 43 other key events behave like the original and do nothing else')
    assert c.key(screen, 0x15) == c.key_original(screen, 0x15) and len(c.tasks) == 1 and c.tasks[0][2] == LD['watch'] | 1
    c.key(INFO, 0x15); c.key(LIVE, 0x15); assert len(c.tasks) == 1
    c.run_task(0, c.hold(1, 20), 30); assert not c.reads
    for other in (0, 11, 17, 22): c.run_task(0, c.hold(1, 60, ((10, other, 1), (12, other, 0))), 80); assert not c.reads
    ok(name + ': 2 seconds, or another button at the same time, load nothing')
    c.run_task(0, c.hold(1, 60), 80); assert c.peaking == 1 and c.reads[0] == APP.upper() and 'APPS/PEAKING: loaded' in c.log('LAUNCHER.TXT') and 'from the i button' in c.log('LAUNCHER.TXT')
    ok(name + ': 3 seconds load the apps')
    del c.written['/SD0/LOGS/LAUNCHER.TXT']
    for _ in range(4): c.run_task(0, c.hold(1, 40), 50); assert c.peaking == 1 and not c.log('LAUNCHER.TXT') and c.get(SPARE + 0x10) == 0xE5940008
    ok(name + ': later long presses change nothing')

c = camera(); c.comment_menu(); assert c.peaking == 1; c.key(INFO, 0x15)
c.comment_menu(); assert c.peaking == 0; c.run_task(1, c.hold(1, 40), 50); assert c.peaking == 0; c.comment_menu(); assert c.peaking == 1
ok('the Image comment menu loads the apps, then switches peaking off and on')
c = camera({}); c.key(INFO, 0x15); c.run_task(0, c.hold(1, 40), 50); assert c.peaking is None; c.files = {k.upper(): v for k, v in FILES.items()}; c.run_task(0, c.hold(1, 40), 50); assert c.peaking == 1
ok('if loading fails it can be tried again')
c = camera({**{k: v for k, v in FILES.items() if k != APP}, MENU_FILE: PKG}); c.comment_menu(); assert c.peaking == 1
ok('PEAKING.BIN in the root also works')
bad = {'missing': None, 'one byte': b'\1', 'truncated': PKG[:-3], 'extra byte': PKG + b'\0', 'corrupt': PKG[:200] + b'\xff\xff' + PKG[202:], 'random 128 KB': rnd.randbytes(0x20000), 'random 590 KB': rnd.randbytes(0x90000)}
for name, f in bad.items():
    c = camera({APP: f} if f is not None else {}); c.comment_menu(); assert not c.changed_code(), name
    c.key(LIVE, 0x15); c.run_task(0, c.hold(1, 40), 50); assert c.peaking is None and all(SPARE + 0x24 <= a < SPARE + 0x28 for a in c.changed_code()), name
ok('%d kinds of missing or damaged package: nothing is run' % len(bad))
c = camera(); r = c.key_original(INFO, 0x15); c.u.hook_add(UC_HOOK_CODE, lambda u, a, n, x: c.ret(-33), None, CRE, CRE); assert c.key(INFO, 0x15) == r
ok('if the system cannot create the task, the i button works as usual')

P = '/sd0/APPS/PEAKING/PEAKING.BIN'
def forge(addr, mem, start=None):
    b = bytearray(PEAKING); b[20:28] = struct.pack('<II', addr, mem)
    if start: b[28:32] = word(start)
    b[12:16] = word(zlib.crc32(bytes(b[16:]))); return bytes(b)
for f, text in ((None, 'no NAME.BIN'), (PEAKING[:-4], 'corrupt'), (PEAKING[:500] + b'\0' * 4 + PEAKING[504:], 'corrupt'), (rnd.randbytes(9000), 'not a Classic Lantern app'), (forge(0x12500000, 0x5000), 'address not allowed'),
                (forge(0x10000000, 0x5000), 'address not allowed'), (forge(0x124E0000, 0x20000), 'address not allowed'), (forge(0x124F0000, 0xffffffff), 'address not allowed'), (forge(0x124E0000, 0x18000, 0x90020001), 'bad header')):
    d = dict(FILES); d.pop(P)
    if f is not None: d[P] = f
    c = camera(d); c.comment_menu(); assert text in c.log('LAUNCHER.TXT'), (text, c.log('LAUNCHER.TXT')); assert not c.tasks and c.get(WAI) == 0xE52DE004
ok('launcher: damaged apps and forbidden addresses are refused')
hello = open(os.path.join(ROOT, 'apps/hello/HELLO.BIN'), 'rb').read()
c = camera({**FILES, '/sd0/APPS/APPS.TXT': b'# my apps\r\n  peaking \r\n\r\nLEVEL\r\nLONG-FOLDER-NAME\r\nOTHER\r\nHELLO', '/sd0/APPS/OTHER/OTHER.BIN': PEAKING, '/sd0/APPS/HELLO/HELLO.BIN': hello}); c.comment_menu(); t = c.log('LAUNCHER.TXT')
assert t.count(': loaded') == 2 and 'no NAME.BIN' in t and 'invalid folder name' in t and 'overlaps' in t and 'apps running: 2' in t and 'times called: 1' in c.log('HELLO.TXT') and '/sd0/APPS/HELLO/' in c.log('HELLO.TXT')
c.comment_menu(); assert 'times called: 2' in c.log('HELLO.TXT')
ok('launcher: several apps from APPS.TXT, with the example app')
for junk in (b'A' * 3000, b'B' * 300 + b'\n' + b'C' * 45 + b'/' + b'D' * 40, bytes(range(256)) * 3): c = camera({**FILES, '/sd0/APPS/APPS.TXT': junk}); c.comment_menu()
ok('launcher: an absurd APPS.TXT does no harm')
for k in (dict(fat32=False), dict(logs=False)): c = camera(**k); c.comment_menu(); assert c.peaking == 1
assert '/SD0/LAUNCHER.TXT' in c.written; ok('exFAT names; without LOGS the logs go to the root')
print(COUNT[0], 'tests passed')
