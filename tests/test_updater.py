#!/usr/bin/env python3
"""Runs the camera's OWN update-file checks (its real code) on the official and on the patched firmware."""
from camera import *
CODE = block_b(OFFICIAL)
VALIDATE, DECRYPT, CRC, SEEK, READF, UPPER = 0x9015052D, 0x902D2B5D, 0x902D2B39, 0x90275D6C, 0x9027654E, 0x902B69E8   # the last three are simulated

def check(f):
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM); u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A9); u.reg_write(UC_ARM_REG_CPSR, 0x1D3)
    for a, n in ((0x90000000, 0x2000000), (0x10000000, 0x1000000), (0x20000000, 0x2000000), (0, 0x1000)): u.mem_map(a, n)
    u.mem_write(BASE, CODE)
    for d, a, l in SEG: u.mem_write(d, CODE[a - BASE:a - BASE + l])
    obj = 0x10E00000; pos = [0]; regs = (R0, R1, R2, R3)
    def call(fn, *args):
        u.mem_write(0x10F00000, bytes(16)); u.reg_write(UC_ARM_REG_SP, 0x10F00000); u.reg_write(UC_ARM_REG_LR, 0)
        for r, v in zip(regs, args): u.reg_write(r, v)
        u.emu_start(fn, 0); return u.reg_read(R0)
    def io(u, a, n, _):
        r = [u.reg_read(x) for x in regs]; v = 0
        if a == UPPER: v = r[0] - 32 if 97 <= r[0] <= 122 else r[0]
        elif a == SEEK:
            o = r[1] - (1 << 32 if r[1] >> 31 else 0); pos[0] = (0, pos[0], len(f))[r[2]] + o
        else:
            d = f[pos[0]:pos[0] + r[3]]; u.mem_write(r[2], d); pos[0] += len(d)
            u.mem_write(struct.unpack('<I', u.mem_read(u.reg_read(UC_ARM_REG_SP), 4))[0], word(len(d)))
        u.reg_write(R0, v); lr = u.reg_read(UC_ARM_REG_LR); c = u.reg_read(UC_ARM_REG_CPSR)
        u.reg_write(UC_ARM_REG_CPSR, c | 0x20 if lr & 1 else c & ~0x20); u.reg_write(UC_ARM_REG_PC, lr)
    hooks = [u.hook_add(UC_HOOK_CODE, io, begin=a, end=a) for a in (SEEK, READF, UPPER)]
    # the update object: file size, model 0x433, maximum block sizes
    u.mem_write(obj + 0x20, word(0x55)); u.mem_write(obj + 0x1B8, word(len(f))); u.mem_write(obj + 0x224, struct.pack('<4I', 0x4C, 0x433, 0x1C80000, 0xC0000)); u.mem_write(obj + 0x154, b'\7')
    valid = call(VALIDATE, obj); kind = u.mem_read(obj + 0x154, 1)[0]; version = bytes(u.mem_read(obj, 4))
    for h in hooks: u.hook_del(h)
    u.mem_write(0x20000000, f); call(DECRYPT, 0x20000000, 0, len(f))
    return valid == 1 and kind == 7 and version == b'1.02' and call(CRC, len(f) - 0xE, 0x20000000) == 0

new = patched()
assert check(OFFICIAL); ok('official file: accepted')
assert check(new); ok('patched file: accepted')
x = bytearray(new); x[len(x) // 2] ^= 1; assert not check(bytes(x)); ok('one damaged bit: refused')
print(COUNT[0], 'tests passed')
