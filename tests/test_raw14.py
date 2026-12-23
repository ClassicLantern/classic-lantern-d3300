#!/usr/bin/env python3
"""RAW14 with the real firmware code for the message before a photo, the photo's settings, the sensor request and the
"do not shoot" line. The sensor, the body processor and the writing of the NEF are not emulated."""
import struct
from camera import *
CODE = block_b(patched()); FILES = card(); APP14 = FILES['/sd0/APPS/RAW14/RAW14.BIN']
F = {**FILES, '/sd0/APPS/APPS.TXT': b'RAW14\r\n'}
SYM = {l.split()[-1]: int(l.split()[0], 16) for l in subprocess.run(['arm-none-eabi-nm', os.path.join(ROOT, 'apps/raw14/build/raw14.elf')], capture_output=True, text=True, check=True).stdout.split('\n') if l}
REL, IMPL, SNS, TRACE = 0x10491D88, 0x10700000, 0x1011EB0C, 0x10319120
QUALITY, BITS, COMP, USED, SMALL, NOSHOOT = 0x103DCB84, 0x103DF7E0, 0x103DF7E4, 0x103E0284, 0x103E027C, 0x103DFE5C
OTM, ISL = 0x1003A2C4, 0x10099744
SP, LR, R4, R10 = UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R4, UC_ARM_REG_R10
AT48 = struct.unpack_from('<I', CODE, 0x915432C0 + 0x48 - BASE)[0] & ~1

class Cam(Camera):
    """mode = contents of RAW14.TXT (None = no file)"""
    def __init__(s, mode=b'ON\r\n', quality=6, badvt=False, used=2, small=0, files=F):
        f = dict(files); f.pop('/sd0/APPS/RAW14/RAW14.TXT', None)
        if mode is not None: f['/sd0/APPS/RAW14/RAW14.TXT'] = mode
        super().__init__(CODE, f); s.tick_every = 0; s.guard = False; u = s.u
        hook = lambda a, fn: u.hook_add(UC_HOOK_CODE, fn, begin=a, end=a)
        s.call(0x90199475, REL)                                            # real constructor of the receiver
        s.put(IMPL, 0x91542D00); s.put(IMPL + 0x24, 0x915432C0 + (4 if badvt else 0)); s.put(REL + 0x64, IMPL + 0x24)
        s.put(QUALITY, quality); s.put(BITS, 0); s.put(COMP, 2); s.put(USED, used); s.put(SMALL, small)
        for k, v in enumerate((49702432, 48320512, 31423974, 48344576, 37313352, 36276480, 25380902, 36258432)): s.put(0x103F4D68 + 4 * k, v)
        q = 0x10710000; s.put(q, q + 0x10); s.put(q + 0x10 + 0x14, q + 0x81); s.put(REL + 0x60, q); u.mem_write(q + 0x80, b'\x00\x48\x70\x47' + word(q + 0x90))
        s.put(q + 0x94, 0); s.put(q + 0x90, q + 0x94); s.node, s.data = q + 0x100, q + 0x200
        s.put(REL + 0x5C, s.node); s.put(s.node, s.node); s.put(s.node + 0xC, s.data)
        for a in (0x9027476A, 0x902747A0, AT48, 0x901660F2, 0x901660D6, 0x901329D8): hook(a, lambda *_: s.ret(0xF0000000))     # locks
        # settings: real object, table and functions; only the delivery of the notices is simulated
        op, de, s.fl = 0x10750000, 0x10750100, 0x10750200; s.put(0x103C92DC, 0x91516DB4); s.notified = []
        for a in (0x10138BF4, 0x10138BF8, 0x10138BFC): s.put(a, op)
        s.put(op, 0x9151F5DC); s.put(op + 4, de); s.put(op + 8, op); s.put(op + 0x10, 0); s.put(de, 0x9146F6D0); s.put(de + 4, 1706); s.put(de + 8, s.fl)
        hook(0x9013291C, lambda u, *_: (s.notified.append(u.reg_read(R1)), s.ret(0xF0000000)))
        s.clock = 0; s.pins = []
        hook(0x9027429E, lambda u, *_: (s.pins.append((u.reg_read(R0), u.reg_read(R1), u.reg_read(R2), s.clock)), s.ret(0)))   # output lines
        kb = 0x10760000; s.put(0x10121D34, kb); s.put(0x10121D30, kb); s.put(0x10121D2C, 5); s.put(0x10320548, 0x9029BF21)
        s.guard = True
        try: s.comment_menu()
        except AssertionError as e:
            if 'write outside' not in str(e): raise
        s.guard = False; s.outside = set(s.bad); s.bad = []
    def text(s): return s.log('RAW14.TXT')
    def photo(s):
        """message -> photo settings -> request -> sensor driver. Returns (settings: 1 = 14 bits, sensor: 0 = 14, transfer: 0 = 14)"""
        s.call(0x90040DE7, IMPL); s.u.mem_write(s.data, bytes(0x18)); s.put(s.node + 8, 1); s.call(0x9019952B, REL)
        c = 0x10720000; s.u.mem_write(c, bytes(0xC00)); s.call(0x90041A85, IMPL, 0, c); d = s.u.mem_read(c + 0x24, 1)[0]
        q = 0x10730000; s.u.mem_write(q, bytes(0x40)); s.u.mem_write(q + 0x23, bytes([0 if d else 1]))
        s.u.mem_write(SNS, bytes(1)); s.call(0x9020528F, q); s.call(0x902012D5, 0x51, 0xA)
        m = s.u.mem_read(SNS, 16); return d, m[0xB], m[0xC]
    def fake_clock(s):
        s.u.hook_add(UC_HOOK_CODE, lambda u, *_: (u.mem_write(u.reg_read(R0), struct.pack('<II', 0, 70000 + s.clock)), s.ret(0)), begin=OTM, end=OTM)
    def steps(s, data, pos=None):
        """what the driver's step log contains"""
        s.u.mem_write(TRACE, data); s.u.mem_write(SNS + 0x1A, struct.pack('<H', len(data) if pos is None else pos))

# on, off and checks
TASKS = len(Camera(CODE, {}).tasks); G14 = (1, 0, 0); G12 = (0, 1, 1)
c = Cam(FILES['/sd0/APPS/RAW14/RAW14.TXT'], files=FILES); t = c.log('LAUNCHER.TXT'); assert 'RAW14' not in t and 'apps running: 1' in t and c.get(BITS) == 0 and c.get(OTM) == 0xE92D4008; ok('the card folder as published does not load RAW14')
c = Cam(FILES['/sd0/APPS/RAW14/RAW14.TXT'], files={**FILES, '/sd0/APPS/APPS.TXT': FILES['/sd0/APPS/APPS.TXT'].replace(b'#RAW14', b'RAW14')}); t = c.log('LAUNCHER.TXT')
assert 'apps running: 2' in t and 'active, RAW' in c.text() and '(lossless)' in c.text() and c.photo() == G14, t; ok('without that #, it loads next to focus peaking, with 14 bits and lossless')
off = Cam(b'OFF'); assert 'NOT active' in off.text() and 'all as expected' in off.text() and len(off.tasks) == TASKS and not off.outside and off.get(OTM) == 0xE92D4008 and off.photo() == G12; ok('OFF: nothing changes, 12 bits')
for t in (b'off\r\n', b'OFF ', b'Off', b'OFF LOSSLESS'): c = Cam(t); assert c.get(BITS) == 0 and c.get(USED) == 2 and c.get(OTM) == 0xE92D4008
ok('OFF in any spelling, also together with LOSSLESS')
c = Cam(None); assert 'active, RAW' in c.text() and c.get(BITS) == 1 and c.notified == [0xDD] and c.get(c.fl + 0xC) == 0; ok('on: the setting changes with the camera\'s own function and is not marked to be saved')
assert {a & ~3 for a in c.changed_code() if not SPARE <= a < SPARE + 0x28} <= {OTM, ISL, ISL + 4}; ok('on: one instruction of the camera code changes in RAM (plus two words of the unused function)')
assert c.outside == {hex(a) for a in (ISL, ISL + 4, OTM, BITS, IMPL + 0x24, 0x103F4D6C)}, c.outside; ok('on: outside its own memory it only writes those words, the setting, one pointer and one size')
assert c.photo() == G14 and c.photo() == G14; ok('RAW: settings, sensor and transfer agree on 14 bits')
c.put(QUALITY, 2); assert c.photo() == G12; c.put(QUALITY, 6); assert c.photo() == G14; ok('JPEG only: everything stays at 12 bits; back to RAW, 14')
c.u.mem_write(SNS, bytes([1]) + bytes(10) + bytes([1, 0])); c.call(0x902012D5, 0x51, 0xA); assert c.u.mem_read(SNS + 0xB, 1)[0] == 1; ok('Live View: the sensor driver is not touched')
def otm(c, lr):
    u = c.u; got = []; h = u.hook_add(UC_HOOK_CODE, lambda u, *_: got.append([u.reg_read(r) for r in (R0, R1, SP)]), None, 0x10036D6C, 0x10036D6C)
    for r, v in ((SP, 0x10F0F000), (LR, lr), (R0, 0x55), (R1, 1), (R2, 2), (R3, 3)): u.reg_write(r, v)
    u.emu_start(OTM, lr & ~1, count=400); u.hook_del(h); return got, u.reg_read(SP)
a, b = Cam(None), Cam(b'OFF')
for lr in (0x902012F1, 0x90100001, 0x10020000): assert otm(a, lr) == otm(b, lr)
ok('the hooked system clock call behaves the same')
c = Cam(badvt=True); assert 'NOT as expected' in c.text() and c.get(BITS) == 0 and c.get(OTM) == 0xE92D4008; ok('if anything is not as expected, it changes nothing')

# memory of the photo: the camera's own calculation (0x9029A322-0x9029A362)
def alloc(c, d):
    sp, sh, cf = 0x10F0E000, 0x10740000, 0x10741000; c.u.mem_write(sp, bytes(0x100)); c.put(sh + 0x30, cf); c.u.mem_write(cf + 0x24, bytes([d])); c.put(cf + 0x848, 0); c.put(sp + 0x20, 1)
    for r, v in ((SP, sp), (R4, sh), (R0, cf), (R10, 1)): c.u.reg_write(r, v)
    c.u.emu_start(0x9029A323, 0x9029A362, count=60); return c.get(sp + 0x18)
need = lambda bytes_per_pixel: 0x13F + int(6016 * 4018 * bytes_per_pixel)
off, on = Cam(b'OFF'), Cam(); assert alloc(off, 0) >= need(1.5) and alloc(off, 1) < need(2) <= alloc(on, 1) and alloc(on, 0) >= need(1.5)
ok('memory: a 14-bit photo fits (without the fix, %d bytes would be missing)' % (need(2) - alloc(off, 1)))

# "photo read" line. steps = (ms after the reading starts, step), as recorded on the camera
def line(raw=True, late=0, steps=(), burst=False):
    c = Cam(quality=6 if raw else 2); c.photo(); c.u.mem_write(SNS + 0x16, b'\xff\x01'); c.fake_clock()
    if burst: c.u.mem_write(SNS + 0xB, bytes([1, 1]))                       # the next photo is already prepared
    c.steps(bytes(0x1FC) + b'VD', 0x1FE); c.call(SYM['on_step'] | 1); c.steps(bytes(0x1FC) + b'VD' + struct.pack('>H', 70000 & 0xFFFF), 0)
    def tick(i):
        d = c.u.reg_read(R0); c.clock += d + 1 + (late if d > 20 else 0)
        q = b''.join(n + struct.pack('>H', 70000 + t & 0xFFFF) for t, n in steps if c.clock >= t)
        if q: c.steps(q)
        elif burst and c.clock > 100: c.steps(b'MB\0\0KR\0\0SP\0\0')
    c.pins.clear(); c.run_task(len(c.tasks) - 2, tick, 40); return c.pins
once = lambda p: len(p) == 1 and p[0][:3] == (0x12, 4, 1) and 182 <= p[0][3] <= 185
assert once(line()); ok('14 bits: the "photo read" line is raised once, at 182 ms')
assert line(raw=False) == []; ok('12 bits: the line is not touched')
assert once(line(steps=[(212, b'DF'), (213, b'CD')])); ok('steps of a real photo up to ISO 3200: raised')
assert once(line(steps=[(152, b'DF'), (213, b'CD')])); ok('steps of a real photo from ISO 6400: raised')
assert line(steps=[(150, b'DF'), (165, b'CD')]) == [] and line(steps=[(120, b'VD')]) == []; ok('not raised if the camera has already done it or another reading has started')
assert once(line(burst=True)); ok('continuous shooting: raised although the next photo is already prepared')
assert line(late=40) == []; ok('not raised if it is too late')

# log
c = Cam(None); c.run_task(len(c.tasks) - 2, lambda i: c.put(0x103DF5C4, 1 if i in (3, 4, 5, 9) else 0), 15); c.comment_menu(); assert 'camera errors seen 2' in c.text(); ok('the log counts the errors shown by the camera')
c = Cam(None); c.u.mem_write(SNS + 0x16, b'\xff\x01')
def step(i):
    if i < 140: p = struct.unpack('<H', c.u.mem_read(SNS + 0x1A, 2))[0]; c.u.mem_write(TRACE + p, bytes([0x51, i % 16, i >> 8, i & 255])); c.u.mem_write(SNS + 0x1A, struct.pack('<H', p + 4 & 0x1FF))
c.run_task(len(c.tasks) - 2, step, 160); c.comment_menu(); b = c.written['/SD0/LOGS/RAW14.BIN']; n = struct.unpack('<I', b[8:12])[0]
assert b[:8] == b'R14STP02' and n == 140 and len(b) == 32 + 8 * n and [b[32 + 8 * i + 3] for i in range(n)] == list(range(140)); ok('RAW14.BIN: no step is lost when the camera\'s own log wraps around')

# lossless: setting -> group of settings (delivery simulated) -> the photo's settings (real code)
def group(a):
    while True:
        i, n, p = struct.unpack_from('<III', CODE, a - BASE)
        if not (0 < i < 0x6AB and 0 < n < 0x100 and 0x103E4000 <= p < 0x103E6000): return
        yield i, n, p; a += 12
def compression(mode):
    c = Cam(mode); u = c.u; out = 0x10720000
    def deliver(*_):
        for i, n, p in group(0x9144DB94): u.mem_write(p, bytes(u.mem_read(struct.unpack_from('<I', CODE, 0x9146F6D0 + 20 * i - BASE)[0], n)))
        c.ret(0xF0000000)
    u.hook_add(UC_HOOK_CODE, deliver, begin=0x90166296, end=0x90166296); u.hook_add(UC_HOOK_CODE, lambda *_: c.ret(0x103C92DC), begin=0x90169132, end=0x90169132)
    u.mem_write(out, bytes(0xD00))
    for r, v in ((SP, 0x10F0F000), (LR, 0), (R0, IMPL), (R1, 0), (R2, out)): u.reg_write(r, v)
    u.emu_start(0x9004180D, 0x900418BC, count=2000000); return c, [c.get(out + o) for o in (0x3E8, 0x3EC, 0x834, 0x848)]
c, x = compression(b'ON\r\n'); assert x == [1, 2, 2, 0] and 'lossy, as always' in c.text(); ok('without the word LOSSLESS: 14 bits with the usual compression')
for t in (b'ON LOSSLESS\r\n', b'on\r\nlossless'): c, x = compression(t); assert x == [1, 1, 1, 0] and '(lossless)' in c.text() and c.notified == [0xDD, 0xDE, 0x633] and c.photo() == G14
ok('LOSSLESS: the photo asks for 14 bits without loss')
for k in (dict(used=0), dict(small=1)): c = Cam(b'LOSSLESS', **k); assert 'lossy, as always' in c.text() and c.get(COMP) == 2 and c.get(BITS) == 1
ok('if the compression settings are not as expected, they are not touched')

# no other photo until this one has been read
def hold(events, n, start=0xFFFF0000):
    c = Cam(None); c.fake_clock(); c.put(NOSHOOT, start); seen = [(0, start)]; todo = list(events)
    c.u.hook_add(UC_HOOK_CODE, lambda u, *_: (u.mem_write(u.reg_read(R2), b'\x01'), c.ret(0)), begin=0x902742C2, end=0x902742C2)
    def tick(i):
        c.clock += c.u.reg_read(R0) + 1
        if c.get(NOSHOOT) != seen[-1][1]: seen.append((c.clock, c.get(NOSHOOT)))
        if todo and c.clock >= todo[0][0]:
            busy = todo.pop(0)[1] == 'VD'; c.put(SYM['busy'], busy); c.put(SYM['readings'], c.get(SYM['readings']) + busy)
    c.run_task(len(c.tasks) - 1, tick, n); return seen[1:]
e = hold([(100, 'VD'), (380, 'D0')], 120); assert [v for _, v in e] == [0xFFFF4000, 0xFFFF0000] and 100 <= e[0][0] <= 112 and 380 <= e[1][0] <= 392; ok('no other photo is accepted from the start of the reading until the sensor is off')
assert [v for _, v in hold([(100, 'VD'), (380, 'D0')], 120, 0xFFFF0004)] == [0xFFFF4004, 0xFFFF0004]; ok('the camera\'s own reasons not to shoot are kept')
e = hold([(100, 'VD')], 500); assert len(e) == 2 and 1500 <= e[1][0] - e[0][0] <= 1520; ok('it never holds the shutter for more than 1.5 s')
def permission(new, old):
    c = Cam(b'OFF'); c.put(0x10770000, new); c.put(0x10770004, old); c.pins.clear(); c.call(0x9013C945, 0x10770100, 0x517, 0x10770000, 0x10770004); return [p[:3] for p in c.pins]
assert permission(0xFFFF4000, 0xFFFF0000) == [(0x14, 2, 0)] and permission(0xFFFF0000, 0xFFFF4000) == [(0x14, 2, 1)] and permission(0xFFFF4004, 0xFFFF0004) == []; ok('the camera code lowers the permission line for that reason and raises it afterwards')
c = Cam(None); c.photo(); c.u.mem_write(SNS + 0x16, b'\xff\x01')
def real_step(name): c.steps(name, 2); c.call(SYM['on_step'] | 1); return c.get(SYM['busy']), c.get(SYM['early'])
assert [real_step(n) for n in (b'VD', b'DF', b'KR', b'D0', b'KR')] == [(1, 0), (1, 0), (1, 1), (0, 1), (0, 1)]; ok('busy from step VD to step D0; photos that start in between are counted')
print('%d tests passed' % COUNT[0])
