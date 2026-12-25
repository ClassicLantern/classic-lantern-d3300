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
UI, UI_ROM, ASK = 0x103851C8, 0x90994DB4, 0x10083F60
CREATOR, TEXTS = 0x1034B48C, 0x10366C2C; COLOR = struct.unpack_from('<I', CODE, 0x9146F6D0 + 20 * 0xAD - BASE)[0]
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
        s.put(QUALITY, quality); s.put(BITS, 0); s.put(COMP, 2); s.put(USED, used); s.put(SMALL, small); s.put(UI, UI_ROM); s.put(CREATOR, 0x9151DB70); s.put(TEXTS, 0x9154AD70); s.put(COLOR, 0)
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
        """the time is s.clock. The call of the step log goes through the app's hook first, as in the camera"""
        now = lambda: struct.pack('<II', 0, 70000 + s.clock); u = s.u; STEP = 0x902012F1; hooked = s.get(OTM) != 0xE92D4008
        def first(*_):
            if not (hooked and u.reg_read(LR) == STEP): u.mem_write(u.reg_read(R0), now()); s.ret(0)
        def second(*_):                                                    # after the hook and the instruction it replaces
            sp = u.reg_read(SP); u.reg_write(LR, s.get(sp + 4)); u.reg_write(SP, sp + 8); u.mem_write(u.reg_read(R0), now()); s.ret(0)
        u.hook_add(UC_HOOK_CODE, second, begin=OTM + 4, end=OTM + 4)
        return u.hook_add(UC_HOOK_CODE, first, begin=OTM, end=OTM)
    def note(s, name):
        """the camera's own code notes down a step"""
        s.call(0x902012D5, name[0], name[1])
    def shift(s, n):
        """the step log of the camera, moved n bytes"""
        s.u.mem_write(SNS + 0x16, b'\xff\x01'); s.u.mem_write(SNS + 0x1A, struct.pack('<H', n))

# on, off and checks
TASKS = len(Camera(CODE, {}).tasks); G14 = (1, 0, 0); G12 = (0, 1, 1)
c = Cam(FILES['/sd0/APPS/RAW14/RAW14.TXT'], files=FILES); t = c.log('LAUNCHER.TXT'); assert 'RAW14' not in t and 'apps running: 1' in t and c.get(BITS) == 0 and c.get(OTM) == 0xE92D4008; ok('the card folder as published does not load RAW14')
c = Cam(FILES['/sd0/APPS/RAW14/RAW14.TXT'], files={**FILES, '/sd0/APPS/APPS.TXT': FILES['/sd0/APPS/APPS.TXT'].replace(b'#RAW14', b'RAW14')}); t = c.log('LAUNCHER.TXT')
assert 'apps running: 2' in t and 'active, RAW' in c.text() and '(lossless)' in c.text() and c.photo() == G14, t; ok('without that #, it loads next to focus peaking, with 14 bits and lossless')
off = Cam(b'OFF'); assert 'NOT active' in off.text() and 'all as expected' in off.text() and len(off.tasks) == TASKS and not off.outside and off.get(OTM) == 0xE92D4008 and off.photo() == G12; ok('OFF: nothing changes, 12 bits')
for t in (b'off\r\n', b'OFF ', b'Off', b'OFF LOSSLESS'): c = Cam(t); assert c.get(BITS) == 0 and c.get(USED) == 2 and c.get(OTM) == 0xE92D4008
ok('OFF in any spelling, also together with LOSSLESS')
c = Cam(None); assert 'active, RAW' in c.text() and c.get(BITS) == 1 and c.notified == [0xDD, 0xDE, 0x633] and c.get(c.fl + 0xC) == 0; ok('on: the setting changes with the camera\'s own function and is not marked to be saved')
assert {a & ~3 for a in c.changed_code() if not SPARE <= a < SPARE + 0x28} <= {OTM, ASK, ISL, ISL + 4, ISL + 8, ISL + 12}; ok('on: two instructions of the camera code change in RAM (plus four words of the unused function)')
assert c.outside == {hex(a) for a in (ISL, ISL + 4, ISL + 8, ISL + 12, OTM, ASK, UI, CREATOR, TEXTS, 0x103C92DC, BITS, COMP, USED, IMPL + 0x24, 0x103F4D6C)}, c.outside; ok('on: outside its own memory it only writes those words, three settings, five pointers and one size')
assert c.photo() == G14 and c.photo() == G14; ok('RAW: settings, sensor and transfer agree on 14 bits')
c.put(QUALITY, 2); assert c.photo() == G12; c.put(QUALITY, 6); assert c.photo() == G14; ok('JPEG only: everything stays at 12 bits; back to RAW, 14')
c.u.mem_write(SNS, bytes([1]) + bytes(10) + bytes([1, 0])); c.call(0x902012D5, 0x51, 0xA); assert c.u.mem_read(SNS + 0xB, 1)[0] == 1; ok('Live View: the sensor driver is not touched')
def otm(c, lr):
    u = c.u; got = []; h = u.hook_add(UC_HOOK_CODE, lambda u, *_: got.append([u.reg_read(r) for r in (R0, R1, SP)]), None, 0x10036D6C, 0x10036D6C)
    for r, v in ((SP, 0x10F0F000), (LR, lr), (R0, 0x55), (R1, 1), (R2, 2), (R3, 3)): u.reg_write(r, v)
    u.emu_start(OTM, lr & ~1, count=400); u.hook_del(h); return got, u.reg_read(SP)
a, b = Cam(None), Cam(b'OFF')
for lr in (0x902012F1, 0x90100001, 0x10020000): x, y = otm(a, lr), otm(b, lr); assert x[0][-1:] == y[0] and x[1] == y[1] and len(x[0]) == (2 if lr == 0x902012F1 else 1), (x, y)   # for the step log the app also asks for the time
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
def line(raw=True, late=0, steps=[], burst=False, at=0, live=False, other=None):
    c = other or Cam(quality=6 if raw else 2); c.shift(at); c.fake_clock()
    if live:                                                               # Live View before: its flag is on, and off for the photo
        c.u.mem_write(SNS, b'\1'); [c.note(n) for n in (b'VD', b'DF', b'B\7') * 5]; c.shift(at)
    c.photo()
    if burst: c.u.mem_write(SNS + 0xB, bytes([1, 1]))                       # the next photo is already prepared
    c.note(b'MB'); c.note(b'VD'); todo = sorted(steps + ([(100, n) for n in (b'MB', b'KR', b'SP')] if burst else [])) if burst or steps else []; todo = list(todo)
    def tick(i): d = c.u.reg_read(R0); c.clock += d + 1 + (late if d > 20 else 0)
    c.pins.clear()
    for _ in range(40):
        k = len(c.tasks) - 3; d = c.ctx[k].reg_read(R0) if k in c.ctx else 0; now = c.clock      # what happens while the task sleeps
        while todo and todo[0][0] <= now + d: c.clock, name = todo.pop(0); c.note(name)
        c.clock = now; c.run_task(k, tick, 1)
    return c.pins
once = lambda p: len(p) == 1 and p[0][:3] == (0x12, 4, 1) and 182 <= p[0][3] <= 185
assert once(line()); ok('14 bits: the "photo read" line is raised once, at 182 ms')
assert line(raw=False) == []; ok('12 bits: the line is not touched')
assert once(line(steps=[(212, b'DF'), (213, b'CD')])); ok('steps of a real photo up to ISO 3200: raised')
assert once(line(steps=[(152, b'DF'), (213, b'CD')])); ok('steps of a real photo from ISO 6400: raised')
assert line(steps=[(150, b'DF'), (165, b'CD')]) == [] and line(steps=[(120, b'VD')]) == []; ok('not raised if the camera has already done it or another reading has started')
assert once(line(burst=True)); ok('continuous shooting: raised although the next photo is already prepared')
assert line(late=40) == []; ok('not raised if it is too late')
# the log of the camera ends up shifted in Live View (seen on the camera, 25 December 2026)
# optional control: OLD14 = RAW14.BIN of version 1.1 (commit 4e5f36b)
old = {**F, '/sd0/APPS/RAW14/RAW14.BIN': open(os.environ['OLD14'], 'rb').read()} if 'OLD14' in os.environ else None
if old:
    p = lambda **k: line(other=Cam(b'14', files=old), **k)
    assert once(p()) and p(at=2) == [] and p(at=2, live=True) == []; ok('control, version 1.1: with the shifted log it does not raise the line, before or after Live View')
for at in (0, 2, 0x1FC, 0x1FE, 0x80, 0x82): assert once(line(at=at)) and once(line(at=at, live=True)) and once(line(at=at, live=True, steps=[(152, b'DF'), (213, b'CD')])) and line(at=at, steps=[(150, b'DF'), (165, b'CD')]) == [], at
ok('the line is raised wherever the log of the camera is, also after Live View')
def nested(a, b):
    """step b arrives while the camera is asking for the time of step a"""
    c = Cam(None); c.shift(0); c.photo(); u = c.u; done = []; st = SYM['on_step'] & ~1
    def inside(*_):
        if done: return
        done.append(1); regs = {x: u.reg_read(x) for x in (*range(UC_ARM_REG_R0, UC_ARM_REG_R0 + 13), SP, LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR)}; c.pend = regs
        for x, v in ((R0, b[0]), (R1, b[1]), (LR, 0x10F00801), (SP, regs[SP] - 0x100), (UC_ARM_REG_CPSR, regs[UC_ARM_REG_CPSR] | 0x20), (UC_ARM_REG_PC, 0x902012D5)): u.reg_write(x, v)
    def back(*_):
        for x, v in c.pend.items():
            if x != UC_ARM_REG_PC: u.reg_write(x, v)
        u.reg_write(UC_ARM_REG_PC, c.pend[UC_ARM_REG_PC])
    c.u.mem_write(0x10F00800, b'\x00\xbf\x00\xbf'); c.fake_clock(); u.hook_add(UC_HOOK_CODE, inside, begin=OTM, end=OTM); u.hook_add(UC_HOOK_CODE, back, begin=0x10F00800, end=0x10F00800)
    c.note(a); return c.get(SYM['readings']), c.get(SYM['vd']), len(done)
for a, b in ((b'MB', b'VD'), (b'VD', b'MB')): assert nested(a, b) == (1, 1, 1), (a, b, nested(a, b))
ok('a step in the middle of another: the start of the reading is not missed')

# log
c = Cam(None); c.run_task(len(c.tasks) - 3, lambda i: c.put(0x103DF5C4, 1 if i in (3, 4, 5, 9) else 0), 15); c.comment_menu(); assert 'camera errors seen 2' in c.text(); ok('the log counts the errors shown by the camera')
c = Cam(None); c.shift(2); c.fake_clock(); c.u.mem_write(SNS, b'\1'); [c.note(b'VD') for _ in range(50)]; c.u.mem_write(SNS, b'\0')
for i in range(140): c.clock = i; c.note(bytes([0x51, i % 16]))
c.comment_menu(); b = c.written['/SD0/LOGS/RAW14.BIN']; n = struct.unpack('<I', b[8:12])[0]; e = [b[32 + 8 * i:40 + 8 * i] for i in range(n)]
assert b[:8] == b'R14STP03' and n == 140 and len(b) == 32 + 8 * n and [(x[0], x[1], x[2] << 8 | x[3]) for x in e] == [(0x51, i % 16, 70000 + i & 0xFFFF) for i in range(140)] and 'shifted in the log of the camera 190' in c.text(); ok('RAW14.BIN: every step of the photos and none of Live View, also with the shifted log')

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
c, x = compression(b'14 LOSSY\r\n'); assert x == [1, 2, 2, 0] and 'lossy, as always' in c.text(); ok('with the word LOSSY: 14 bits with the usual compression')
for t in (None, b'14', b'ON LOSSLESS\r\n', b'ON'): c, x = compression(t); assert x == [1, 1, 1, 0] and '(lossless)' in c.text() and c.notified == [0xDD, 0xDE, 0x633] and c.photo() == G14, t
ok('14, ON or no file: 14 bits without loss')
c, x = compression(b'12\r\n'); assert x == [0, 2, 2, 0] and 'set to 12 bits' in c.text() and c.photo() == G12; ok('12: everything stays as the camera does it')
for k in (dict(used=0), dict(small=1)): c = Cam(b'14', **k); assert 'lossy, as always' in c.text() and c.get(COMP) == 2 and c.get(BITS) == 1
ok('if the compression settings are not as expected, they are not touched')

# ---- the menu entry, with the real menu code ----
ROM = lambda a: struct.unpack_from('<I', CODE, a - BASE)[0]
class Menu(Cam):
    """the interface context is zeros; its memory allocator and its drawing calls are simulated"""
    def prepare(s):
        s.uictx, s.heap = 0x10780000, 0x107A0000; s.u.mem_write(s.uictx, bytes(0x2000)); s.put(s.uictx + 0x11C, 0xFFFF0000); u = s.u
        def alloc(*_): p = s.heap; s.heap += u.reg_read(R0) + 15 & ~15; s.ret(p)
        for a, fn in ((0x1008EB80, alloc), (0x1008EB30, lambda *_: s.ret(0)), (0x10084B6C, lambda *_: s.ret(0)), (0x10083C8C, lambda *_: s.ret(0)), (0x90225704, lambda *_: s.ret(0)),
                      (0x902257B4, lambda *_: s.ret(0x107F0000)), (0x9022569C, lambda *_: s.ret(1)), (0x9022551C, lambda *_: (u.mem_write(u.reg_read(R3), struct.pack('<H', s.row)), s.ret(1))),
                      (0x9022577C, lambda *_: (s.put(u.reg_read(R2), s.vr), s.ret(1)))): u.hook_add(UC_HOOK_CODE, fn, begin=a, end=a)
        s.vr = 1; return s
    def arm(s, a, *args):
        for r, v in zip((R0, R1, R2, R3), args): s.u.reg_write(r, v)
        s.u.reg_write(SP, 0x10F0E000); s.u.reg_write(LR, 0x10F00000); s.u.emu_start(a, 0x10F00000, count=2000000); assert s.u.reg_read(UC_ARM_REG_PC) == 0x10F00000; return s.u.reg_read(R0)
    def open_list(s, row):
        """the menu code (0x903AF6A0) asks for the entries of a menu; returns [(entry, submenu row, value)] as the interface will use them"""
        s.row = row; s.arm(0x903AF6A0, s.uictx); d = s.get(s.uictx + 0x130); n = s.get(d + 12) & 0xFFFF
        return [(s.get(s.get(d) + 4 * i), struct.unpack('<H', s.u.mem_read(s.get(d + 4) + 2 * i, 2))[0], s.get(s.get(d + 8) + 4 * i)) for i in range(n)]
stock, m = Menu(b'OFF').prepare(), Menu(None).prepare()
for vr in (1, 0):
    stock.vr = m.vr = vr; a, b = stock.open_list(112), m.open_list(112); new = [e for e in b if e not in a]
    assert new == [(0x8000067, 998, 4)] and [e for e in b if e != new[0]] == a and b[3] == new[0] and b[2][0] == 0x8000066, (a, b)
ok('SHOOTING MENU, real menu code: %d entries become %d; the new one is after Image size and opens the 12/14 page; the rest is identical' % (len(a), len(b)))
for row in (111, 114, 115, 157): assert stock.open_list(row) == m.open_list(row) if row in (114, 115) else True
ok('SETUP and the other menu are identical')
row = lambda c, i, k: c.get(c.get(UI) + 20 * i + 4 * k)
assert [i for i in range(1212) if any(row(m, i, k) != ROM(UI_ROM + 20 * i + 4 * k) for k in range(5))] == [112, 998]; ok('of the 1212 rows of the table only two are different')
d = row(m, 998, 4); assert row(m, 998, 1) == 0xDD and [ROM(ROM(d) + 4 * i) for i in (0, 1)] == [0x8000163, 0x8000164] and [ROM(ROM(d + 8) + 4 * i) for i in (0, 1)] == [0, 1]
p = 0x10770000; assert m.arm(0x100989D8, 998, p) == 1 and (m.get(p), m.get(p + 4)) == (112, 0x8000067) and stock.arm(0x100989D8, 998, p) == 0; ok('the 12/14 page knows the way back (without the app it has none)')
assert 'menu entry added, listed 0 times' in m.text(); m.comment_menu(); assert 'menu entry added, listed 2 times' in m.text(), m.text()
class Other(Menu):
    def comment_menu(s): s.put(UI, 0x90994DC8); return super().comment_menu()
o = Other(None); assert 'menu entry NOT added' in o.text() and o.get(ASK) == 0xE92D4FFF and o.photo() == G14; ok('if the menu is not as expected: no entry, and the 14 bits work the same')
# our page: the one of Color space, with the bits
def thumb(c, a, *args, sp=()):
    for r_, v in zip((R0, R1, R2, R3), args): c.u.reg_write(r_, v)
    c.u.mem_write(0x10F0E000, b''.join(word(x) for x in sp) + bytes(16)); c.u.reg_write(SP, 0x10F0E000); c.u.reg_write(LR, 0x10F00001); c.u.emu_start(a | 1, 0x10F00000, count=5000000); assert c.u.reg_read(UC_ARM_REG_PC) == 0x10F00000; return c.u.reg_read(R0)
def orders(c):
    """the object that receives the orders, simulated: it notes what arrives"""
    c.got = []; o, v, p = 0x10790000, 0x91527AF0, 0x10790100
    c.put(o, v); c.put(CREATOR + 4, o); recv = ROM(v) & ~1
    c.u.hook_add(UC_HOOK_CODE, lambda u, *_: (c.got.append((u.reg_read(R1), c.get(p + 8) if u.reg_read(R1) in (3, 4) else None)), c.ret(0)), begin=recv, end=recv)
    c.par = p; c.put(p, p + 0x20); c.put(p + 0x20, p + 0x41); c.u.mem_write(p + 0x40, bytes.fromhex('00f108007047'))      # returns par + 8
    c.o = o; return c
def order(c, what, page):
    c.put(c.par + 8, page); return thumb(c, c.get(c.get(c.o)), c.o, what, c.par)
def text(c, name, lang):
    """by name, or by number as the pages do (0x9012AE72)"""
    p = 0x10770000; c.u.mem_write(p, bytes(0x200)); num = isinstance(name, int); c.u.mem_write(p, b'' if num else name.encode()); c.put(0x101273BC, TEXTS); buf = 0x10772000; c.put(TEXTS + 4, buf + 0x400); c.put(TEXTS + 8, buf); c.u.mem_write(buf, b'\xff\xff\0\0' * 128)
    t = thumb(c, 0x9012AE72, name, lang, p + 0x100, p + 0x140) if num else thumb(c, c.get(c.get(TEXTS) + 8), TEXTS, p, lang, p + 0x100, sp=(p + 0x140,)); n = c.get(p + 0x100)
    return (bytes(c.u.mem_read(t, n)).decode('utf-16-le') if t else None), bytes(c.u.mem_read(p + 0x140, 17))
stock, m = orders(Menu(b'OFF').prepare()), orders(Menu(None).prepare())
assert m.open_list(112) and m.get(m.o) != 0x91527AF0 and stock.open_list(112) and stock.get(stock.o) == 0x91527AF0
S26 = [ROM(UI_ROM + 20 * 38 + 4 * k) for k in range(5)]; r26 = lambda c: [row(c, 38, k) for k in range(5)]
assert r26(m) == S26 and text(m, 'M-0407', 4) == text(stock, 'M-0407', 4) and text(m, 'M-0407', 4)[0] == 'Espacio de color' and text(m, 'M-0407-02', 3)[0] == 'Adobe RGB' and [text(m, k, 4) for k in (774, 775, 776)] == [text(stock, k, 4) for k in (774, 775, 776)] and text(m, 775, 4)[0] == 'sRGB'; ok('before choosing our entry, the texts and the page of Color space are the usual ones')
assert text(stock, 'M-0048', 4)[0] is None and [text(m, 'M-0048', l)[0] for l in (4, 3, 0)] == ['Grabaci\u00f3n NEF (RAW)', 'NEF (RAW) recording', 'NEF (RAW) recording'] and text(m, 'M-0048', 4)[1] == text(stock, 'M-0407', 4)[1]; ok('our entry has a text (the camera had none), in Spanish or English')
for n in ('M-0364', 'M-0364-04', 'MH-0364-00-04', 'E-0001', 'M-9999', 0, 718, 773, 777, 1453): assert text(m, n, 4) == text(stock, n, 4)
ok('other texts are the same')
order(m, 3, 0x4F); assert m.got[-1] == (3, 0x82) and r26(m) == [S26[0], 0xDD, S26[2], r26(m)[3], S26[4]] and (m.get(r26(m)[3]), m.get(r26(m)[3] + 4)) == (112, 0x8000067); ok('choosing our entry opens the page of Color space with the setting of the bits')
assert [text(m, n, 4)[0] for n in ('M-0407', 'M-0407-01', 'M-0407-02')] == ['Grabaci\u00f3n NEF (RAW)', '12 bits', '14 bits, sin p\u00e9rdida'] and [text(m, n, 7)[0] for n in ('M-0407-01', 'M-0407-02')] == ['12-bit', '14-bit, lossless']; ok('... with our title and options, asked by name')
assert [text(m, n, 4)[0] for n in (774, 775, 776)] == ['Grabaci\u00f3n NEF (RAW)', '12 bits', '14 bits, sin p\u00e9rdida'] and [text(m, n, 3)[0] for n in (774, 775, 776)] == ['NEF (RAW) recording', '12-bit', '14-bit, lossless'] and text(m, 775, 4)[1] == text(stock, 775, 4)[1]
for n in ('M-0364', 0, 718, 773, 777, 1453): assert text(m, n, 4) == text(stock, n, 4)
ok('... and asked by number, as the camera does in the pages; the rest is the same')
m.open_list(112); assert r26(m) == S26 and text(m, 'M-0407', 4)[0] == 'Espacio de color' and [text(m, k, 4) for k in (774, 775, 776)] == [text(stock, k, 4) for k in (774, 775, 776)]; ok('back in the SHOOTING MENU, Color space is the usual one again')
order(m, 3, 0x4F); order(m, 3, 0x82); assert m.got[-1] == (3, 0x82) and r26(m) == S26; order(m, 7, 0x4F); order(m, 4, 0x4F); assert m.got[-2:] == [(7, None), (4, 0x4F)] and r26(m) == S26; ok('the real page of Color space, and other orders, are not changed')
n = Menu(None).prepare(); made = []; n.u.hook_add(UC_HOOK_CODE, lambda u, *_: (made.append(u.reg_read(R1)), n.ret(1)), begin=0x9003344E, end=0x9003344E)
for k in (0x4F, 0x82, 0x4C): thumb(n, n.get(n.get(CREATOR) + 16), CREATOR, k)
assert made == [0x82, 0x82, 0x4C] and r26(n) == [S26[0], 0xDD, S26[2], r26(n)[3], S26[4]]; ok('if the number reaches the object that makes the pages, it is changed there')
class Early(Menu):
    def comment_menu(s): s.put(TEXTS, 0); s.put(CREATOR, 0); return super().comment_menu()
e = Early(None).prepare(); assert 'menu entry added (no texts) (no pages)' in e.text(); e.put(TEXTS, 0x9154AD70); e.put(CREATOR, 0x9151DB70); orders(e); e.open_list(112)
assert text(e, 'M-0048', 4)[0] == 'Grabaci\u00f3n NEF (RAW)' and order(e, 3, 0x4F) == 0 and e.got[-1] == (3, 0x82); ok('loaded before any menu has been opened: ready the first time the list is shown')
def methods(v):
    n = 0
    while 0x90020000 <= (ROM(v + 4 * n) & ~1) < 0x90400000 and ROM(v + 4 * n) & 1: n += 1
    return n
for name, obj, v, changed in (('settings', 0x103C92DC, 0x91516DB4, {1}), ('pages', CREATOR, 0x9151DB70, {4}), ('texts', TEXTS, 0x9154AD70, {2, 3}), ('orders', m.o, 0x91527AF0, {0})):
    p, n = m.get(obj), methods(v); assert p != v and 0x124F4800 <= p < 0x124FF000 and n >= 2, name
    assert {i for i in range(-6, n + 2) if m.get(p + 4 * i) != ROM(v + 4 * i)} == changed, (name, n, [i for i in range(-6, n + 2) if m.get(p + 4 * i) != ROM(v + 4 * i)])
ok('the copies of the method tables are complete (settings: %d methods); only the methods of the app are different' % methods(0x91516DB4))
def press_ok(c, page, v, id=0xAD):
    """the camera stores the option chosen in the page of Color space: its own code, which always uses setting 0xAD (0x9025C494)"""
    order(c, 3, page); c.put(0x10778000, v); thumb(c, 0x9025C494, 0x10779000, id, 0x10778000, 0); return c.get(BITS), c.get(COLOR)
for start in (0, 1):
    for first, second in ((0, 1), (1, 0)):
        c = orders(Menu(b'14').prepare()); c.put(COLOR, start); c.open_list(112)
        assert press_ok(c, 0x4F, first) == (first, start) and (c.open_list(112), press_ok(c, 0x4F, second))[1] == (second, start)
ok('OK in our page changes the bits, whatever the color space is, and never the color space')
c.open_list(112); b0 = c.get(BITS); assert press_ok(c, 0x82, 1) == (b0, 1) and press_ok(c, 0x82, 0) == (b0, 0); ok('OK in the real page of Color space changes the color space and not the bits')
order(c, 3, 0x4F); q8 = c.get(QUALITY); c.put(0x10778000, 4 if q8 != 4 else 3); thumb(c, 0x9025C494, 0x10779000, 0x8F, 0x10778000, 0); assert c.get(QUALITY) != q8 and c.get(BITS) == b0; ok('other settings are stored as always')
def color(start, page, new):
    """the camera writes the color space (as its own page does) while our page, or the real one, is open"""
    c = orders(Menu(b'14').prepare()); c.put(COLOR, start); c.open_list(112); order(c, 3, page); h = c.fake_clock(); c.written.pop('/SD0/APPS/RAW14/RAW14.TXT', None)
    def tick(i):
        c.clock += c.u.reg_read(R0) + 1
        if i == 3: c.put(COLOR, new)
    c.run_task(len(c.tasks) - 1, tick, 60); c.u.hook_del(h); return c.get(COLOR), c.get(BITS), c.written.get('/SD0/APPS/RAW14/RAW14.TXT', b'').split()
assert color(1, 0x4F, 0) == (1, 0, [b'12']) and color(0, 0x82, 1) == (1, 1, []); ok('if our page wrote the color space, it is put back and taken as the choice of the bits; from the real page it is respected')
def choose(c, values):
    """values: [(time, new value of the setting, as the menu writes it)]"""
    h = c.fake_clock(); todo = list(values); c.written.pop('/SD0/APPS/RAW14/RAW14.TXT', None); seen = []
    def tick(i):
        c.clock += c.u.reg_read(R0) + 1
        if todo and c.clock >= todo[0][0]: c.put(BITS, todo.pop(0)[1])
        seen.append((c.clock, c.get(COMP), c.get(USED)))
    c.run_task(len(c.tasks) - 1, tick, 120); c.u.hook_del(h); return seen, c.written.get('/SD0/APPS/RAW14/RAW14.TXT')
c = Menu(b'14'); seen, f = choose(c, [(500, 0)]); assert seen[-1][1:] == (2, 2) and c.photo() == G12 and f.split() == [b'12'] and [x for x in seen if x[1:] == (2, 2)][0][0] < 620; ok('choosing 12 in the menu: next photo with 12 bits and the usual compression; "12" saved on the card')
n = Menu(f); assert 'set to 12 bits' in n.text() and n.photo() == G12; seen, f = choose(n, [(300, 1)]); assert seen[-1][1:] == (1, 1) and n.photo() == G14 and f.split() == [b'14']; ok('next time it starts with 12; choosing 14: 14 bits, lossless, "14" saved')
c = Menu(b'14 LOSSY'); seen, f = choose(c, [(300, 0), (600, 1)]); assert f.split() == [b'14', b'LOSSY'] and seen[-1][1:] == (2, 2); ok('LOSSY is kept')
c = Menu(b'14'); seen, f = choose(c, []); assert f is None; ok('without changes nothing is written on the card')

# no other photo until this one has been read
def hold(events, n, start=0xFFFF0000):
    c = Cam(None); c.fake_clock(); c.put(NOSHOOT, start); seen = [(0, start)]; todo = list(events)
    c.u.hook_add(UC_HOOK_CODE, lambda u, *_: (u.mem_write(u.reg_read(R2), b'\x01'), c.ret(0)), begin=0x902742C2, end=0x902742C2)
    def tick(i):
        c.clock += c.u.reg_read(R0) + 1
        if c.get(NOSHOOT) != seen[-1][1]: seen.append((c.clock, c.get(NOSHOOT)))
        if todo and c.clock >= todo[0][0]:
            busy = todo.pop(0)[1] == 'VD'; c.put(SYM['busy'], busy); c.put(SYM['readings'], c.get(SYM['readings']) + busy)
    c.run_task(len(c.tasks) - 2, tick, n); return seen[1:]
e = hold([(100, 'VD'), (380, 'D0')], 120); assert [v for _, v in e] == [0xFFFF4000, 0xFFFF0000] and 100 <= e[0][0] <= 112 and 380 <= e[1][0] <= 392; ok('no other photo is accepted from the start of the reading until the sensor is off')
assert [v for _, v in hold([(100, 'VD'), (380, 'D0')], 120, 0xFFFF0004)] == [0xFFFF4004, 0xFFFF0004]; ok('the camera\'s own reasons not to shoot are kept')
e = hold([(100, 'VD')], 500); assert len(e) == 2 and 1500 <= e[1][0] - e[0][0] <= 1520; ok('it never holds the shutter for more than 1.5 s')
def permission(new, old):
    c = Cam(b'OFF'); c.put(0x10770000, new); c.put(0x10770004, old); c.pins.clear(); c.call(0x9013C945, 0x10770100, 0x517, 0x10770000, 0x10770004); return [p[:3] for p in c.pins]
assert permission(0xFFFF4000, 0xFFFF0000) == [(0x14, 2, 0)] and permission(0xFFFF0000, 0xFFFF4000) == [(0x14, 2, 1)] and permission(0xFFFF4004, 0xFFFF0004) == []; ok('the camera code lowers the permission line for that reason and raises it afterwards')
for at in (0, 2):
    c = Cam(None); c.shift(at); c.fake_clock(); c.photo()
    def real_step(name): c.note(name); return c.get(SYM['busy']), c.get(SYM['early'])
    assert [real_step(n) for n in (b'VD', b'DF', b'KR', b'D0', b'KR')] == [(1, 0), (1, 0), (1, 1), (0, 1), (0, 1)]
ok('busy from step VD to step D0; photos that start in between are counted')
print('%d tests passed' % COUNT[0])
