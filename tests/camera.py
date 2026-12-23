"""A small simulated D3300: runs the REAL firmware code (your own copy) in an emulated Cortex-A9 (Unicorn).

Real code: the menu, the button objects, the two screens, the hand-over of images to the display, the
updater checks. Simulated: the card, the kernel calls (tasks, waits), the physical display and buttons.
Passing these tests does not prove that something works on a real camera.

Environment: D3300_FW = official D3300_0102.bin, XORTABS = folder with xortabs.py (see loader/make_patch.py).
"""
import os, struct, subprocess, sys
from unicorn import *
from unicorn.arm_const import *
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, 'loader'), HERE]
if not os.environ.get('D3300_FW') or not os.environ.get('XORTABS'): sys.exit(__doc__)
sys.path.insert(0, os.environ['XORTABS'])
import make_patch as MP
from xortabs import T
BASE = MP.BASE
def decode(data): return MP.xor(data, T)
def block_b(data): d = decode(data); off, ln = MP.blocks(d)[1]; return d[off:off + ln]
OFFICIAL = open(os.environ['D3300_FW'], 'rb').read()
def patched():
    import json
    d = bytearray(OFFICIAL)
    for c in json.load(open(os.path.join(ROOT, 'patcher', 'd3300_102_loader_v1.json')))['changes']:
        b = bytes.fromhex(c['bytes']); d[c['offset']:c['offset'] + len(b)] = b
    return bytes(d)
def symbols(elf):
    out = subprocess.run(['arm-none-eabi-nm', os.path.join(ROOT, elf)], capture_output=True, text=True, check=True).stdout
    return {l.split()[2]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}
PK = symbols('apps/peaking/build/peaking.elf'); LD = symbols('loader/build/loader.elf')

# initialised RAM segments: (RAM address, source in flash, length)
SEG = [(0x10000000, 0x9158A358, 0x3B5B4), (0x1003B5B4, 0x915C590C, 0x179C), (0x1003CD50, 0x915C70B0, 0xE02EC), (0x1011D420, 0x916A73A0, 0x28B3C)]
COMMENT_VT, COMMENT_OPEN, READ, WRITE = 0x9152CACC, 0x90073326, 0x902B7CD2, 0x902B764A
CRE, STA, DLY, SVC, WAI = 0x10039530, 0x10039A04, 0x10039A8C, 0x10036D6C, 0x10039C00
SPARE, FREE0, FREE1 = 0x10099714, 0x124C0000, 0x12500000
BUTTONS, INFO, LIVE = 0x1012B908, 0x12701230, 0x12805550          # button table; where the tests put the two screens
RING = [0x267B9200 + i * 0x9AE00 for i in range(8)]                # Live View buffers seen on the real camera
STATE = open(os.path.join(HERE, 'data', 'display_state.bin'), 'rb').read()   # display controller state of a real D3300 in Live View
SAVED = [getattr(sys.modules[__name__], 'UC_ARM_REG_R%d' % i) for i in range(4, 12)] + [UC_ARM_REG_SP]
R0, R1, R2, R3 = UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3
word = lambda v: struct.pack('<I', v & 0xffffffff)

class Camera:
    def __init__(s, code, files=None, fat32=True, logs=True):
        s.files = {k.upper(): v for k, v in (files or {}).items()}; s.fat32, s.logs = fat32, logs
        s.reads, s.written, s.tasks, s.bad, s.painted, s.ctx = [], {}, [], [], [], {}
        s.running = None; s.guard = False; s.bytes = 0; s.tick_every = 40000; s.next_tick = 0; s.cycles_per_ms = 0
        u = s.u = Uc(UC_ARCH_ARM, UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A9)
        u.mem_map(0x90000000, 0x2000000, UC_PROT_READ | UC_PROT_EXEC); u.mem_write(BASE, code)
        u.mem_map(0x10000000, 0x1DD00000); u.mem_map(0, 0x1000)
        for d, a, l in SEG: u.mem_write(d, code[a - BASE:a - BASE + l])
        u.mem_write(FREE0, b'\xA5' * (FREE1 - FREE0))               # RAM does not start at zero
        u.reg_write(UC_ARM_REG_CPSR, 0x1D3)
        s.ram = s.snapshot()
        for a in (COMMENT_OPEN, READ, WRITE, CRE, STA, DLY, SVC, 0x90226040, 0x90225CFC): u.hook_add(UC_HOOK_CODE, s.service, begin=a, end=a)
        u.hook_add(UC_HOOK_MEM_WRITE, s.on_write); u.hook_add(UC_HOOK_BLOCK, s.on_block)
        s.call(0x900FDCD5, 0)                                       # real constructors of the 62 controls
        for i in range(62): s.button(i, 0)
        for o, vt, x in ((INFO, 0x91519194, (0x108, 0x124, 0x130)), (LIVE, 0x91516850, (0x114, 0x130, 0x13C))):
            u.mem_write(o, word(vt) + bytes(0x14) + b''.join(word(vt + k) for k in x))
        s.guard = True
    # --- memory ---
    def get(s, a): return struct.unpack('<I', s.u.mem_read(a, 4))[0]
    def put(s, a, v): s.u.mem_write(a, word(v))
    def snapshot(s): return bytes(s.u.mem_read(0x10000000, 0x3B5B4)), bytes(s.u.mem_read(0x1003CD60, 0xE02DC))
    def changed_code(s):
        """addresses of the camera's RAM code that are different from the original"""
        now = s.snapshot(); return [b + i for b, x, y in zip((0x10000000, 0x1003CD60), s.ram, now) for i in range(len(x)) if x[i] != y[i]]
    def on_write(s, u, t, a, n, v, _):
        if not s.guard: return
        if 0x12B00000 <= a: s.painted.append(a); return
        if not (0x10F00000 <= a < 0x10F10000 or FREE0 <= a < FREE1 or SPARE <= a < SPARE + 0x28 or a == WAI or 0x1031AA80 <= a < 0x1031B500): s.bad.append(hex(a))
    def on_block(s, u, a, n, _):
        s.bytes += n
        if s.tick_every and s.bytes >= s.next_tick and s.get(0x124E0000) == 0x31444F4D:
            s.next_tick = s.bytes + s.tick_every; s.put(PK['tick'], s.get(PK['tick']) + 1)
    # --- services ---
    def ret(s, v):
        u = s.u
        for x in (R1, R2, R3, UC_ARM_REG_R12): u.reg_write(x, 0xDEAD0000)
        u.reg_write(R0, v & 0xffffffff); lr = u.reg_read(UC_ARM_REG_LR); c = u.reg_read(UC_ARM_REG_CPSR)
        u.reg_write(UC_ARM_REG_CPSR, c | 0x20 if lr & 1 else c & ~0x20); u.reg_write(UC_ARM_REG_PC, lr)
    @staticmethod
    def short(k): return '/'.join(c if len(c.split('.')[0]) <= 8 else c[:6] + '~1' for c in k.split('/'))
    def service(s, u, a, n, _):
        r = [u.reg_read(x) for x in (R0, R1, R2)]
        if a in (READ, WRITE): path = bytes(u.mem_read(r[0], 128)).split(b'\0')[0].decode().upper(); assert r[2] % 4 == 0
        if a == READ:
            s.reads.append(path); f = next((v for k, v in s.files.items() if (s.short(k) if s.fat32 else k) == path), b'')[:r[1]]
            u.mem_write(r[2], bytes(f)); s.ret(len(f))
        elif a == WRITE:
            if '/LOGS/' in path and not s.logs: return s.ret(0)
            s.written[path] = bytes(u.mem_read(r[2], r[1])); s.ret(r[1])
        elif a == CRE:
            t = struct.unpack('<13I', u.mem_read(r[0], 52)); assert t[1] == 0x80000041 and t[2] & 1 and t[12] == 1; s.tasks.append(t); s.ret(70 + len(s.tasks))
        elif a == DLY and s.running is not None:
            if s.step >= s.limit: s.ctx[s.running] = u.context_save(); u.emu_stop(); return
            s.script(s.step); s.step += 1; s.ret(0)
        elif a == DLY and r[0] == 100:                              # the app measures the clock while it sleeps
            s.put(PK['cal0'], 0xFFFFF000); s.put(PK['cal1'], (0xFFFFF000 + s.cycles_per_ms * 100) & 0xffffffff); s.ret(0)
        else: s.ret(0xCAFE0001 if a == COMMENT_OPEN else 0)
    # --- running code ---
    def call(s, a, r0=0, r1=0, r2=0, r3=0):
        u = s.u; keep = [0x44440000 + i for i in range(8)] + [0x10F0FF00]
        for g, v in zip(SAVED, keep): u.reg_write(g, v)
        for g, v in zip((R0, R1, R2, R3), (r0, r1, r2, r3)): u.reg_write(g, v)
        u.reg_write(UC_ARM_REG_LR, 0); u.emu_start(a, 0, count=400_000_000)
        assert u.reg_read(UC_ARM_REG_PC) & ~1 == 0, 'did not finish'; assert [u.reg_read(g) for g in SAVED] == keep, 'registers changed'
        assert not s.bad, 'write outside its place: %s' % s.bad[:3]
        return u.reg_read(R0)
    def comment_menu(s): assert s.call(s.get(COMMENT_VT), 0x10ABCDE0) == 0xCAFE0001
    def key(s, screen, event):
        """sends a key event to a screen, through its real method table"""
        s.u.mem_write(0x10F08000, bytes(64)); return s.call(s.get(s.get(screen) + 0x44), screen, event, 0x10F08000)
    def key_original(s, screen, event):
        s.u.mem_write(0x10F08000, bytes(64)); return s.call(0x901FC159 if screen == INFO else 0x90052445, screen, event, 0x10F08000)
    def button(s, i, v): s.put(s.get(BUTTONS + 8 * i) + 4, v)
    def run_task(s, k, script, steps):
        """runs task k until it has slept 'steps' times; it continues where it was"""
        u = s.u; s.running, s.script, s.step, s.limit = k, script, 0, steps
        if k in s.ctx: u.context_restore(s.ctx[k]); pc = DLY
        else: u.reg_write(UC_ARM_REG_SP, 0x10F0B000 - k * 0x2800); u.reg_write(R0, 0); pc = s.tasks[k][2]
        u.emu_start(pc, 0, count=600_000_000); s.running = None; assert not s.bad, s.bad[:3]
    def hold(s, first, last, others=()):
        """presses the i button from step 'first' to step 'last' (100 ms each)"""
        def f(i):
            if i == first: s.button(10, 1)
            if i == last: s.button(10, 0)
            for t, k, v in others:
                if i == t: s.button(k, v)
        return f
    def frame(s, i, data, d=1, l=0, ticks=1, **over):
        """hands an image to the display with the camera's real function; returns the image after it"""
        u = s.u; geo = 0x1031AA80 + d * 0xB0 + l * 0x2C; fmt = (0x1031B08C if l < 2 else 0x1031B15C) + d * 0x68 + (l & 1) * 0x34
        u.mem_write(0x1031AA80, STATE); s.put(0x101219D4 + 0x7C + 4 * d, 1)
        for k, a in (('width', geo + 8), ('height', geo + 12), ('pitch', geo + 36), ('fmt', fmt)):
            if k in over: s.put(a, over[k])
        addr = RING[i % 8]; u.mem_write(addr, data); s.painted = []
        if s.get(0x124E0000) == 0x31444F4D: s.put(PK['tick'], s.get(PK['tick']) + ticks)
        assert s.call(0x9003BE13, d, l, addr, 0x105C49E0) == 0
        assert s.get(geo) == addr and s.get(geo + 4) == 0x105C49E0, 'the camera did not get its image'
        assert all(addr <= x < addr + len(data) for x in s.painted), 'painted outside the image'
        return bytes(u.mem_read(addr, len(data)))
    @property
    def peaking(s): return s.get(PK['on']) if s.get(0x124E0000) == 0x31444F4D else None
    def log(s, name): return s.written.get('/SD0/LOGS/' + name, b'').decode()

def card():
    c = os.path.join(ROOT, 'card'); r = {}
    for d, _, fs in os.walk(c):
        for f in fs: r['/sd0' + os.path.join(d, f)[len(c):].replace(os.sep, '/')] = open(os.path.join(d, f), 'rb').read()
    return r
COUNT = [0]
def ok(text): COUNT[0] += 1; print('ok  ', text)
