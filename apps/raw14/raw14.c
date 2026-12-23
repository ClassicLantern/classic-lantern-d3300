/* RAW14: 14-bit RAW on the Nikon D3300 1.02 (the camera only offers 12). Experimental.
   Active from the moment it is loaded until the camera is turned off, for photos whose image quality includes RAW.
   APPS/RAW14/RAW14.TXT = OFF: it changes nothing, it only checks and writes LOGS/RAW14.TXT.
   With the word LOSSLESS in that file, the NEF is compressed without loss (the D3300 only offers "lossy, type 2").

   What it changes, all in RAM (gone at power-off):
   - the camera's own internal setting "NEF bit depth" (0xDD), with the camera's own function. The D3300 has it but never
     offers it. It is marked as not to be saved in the permanent memory;
   - the depth bit of the message that arrives from the body processor before each photo (one method-table pointer).
     The camera reserves the photo's memory and programs the transfer from that bit, so they stay in step;
   - the size of the 14-bit photo buffer: the camera reserves 4016 rows but later clears 2 more rows after them (for
     12 bits it reserves 4020). Without this it would write 24 KB outside the buffer;
   - the depth flag of the sensor driver, right after the driver prepares a still that was asked with 14 bits;
   - the line that tells the body processor "the photo has been read". That processor waits 198 ms for it (measured) and
     then shows "Error. Press shutter release button again" (code A5), although the photo is fine. The camera raises it
     after a fixed time, longer with 14 bits (212 ms), so the app raises it itself 182 ms after the reading starts.
   - the camera's own list of reasons not to shoot (setting 0x517, the one it uses when the memory is full): one reason of
     our own from the start of the reading until the sensor is off, about 0.3 seconds. Without it, a photo started at the
     wrong moment (seen 0.32 s after the previous one) came out broken. It is taken away after 1.5 s in any case.
   LOSSLESS changes, in the same way, the camera's own settings 0x633 (compression used for each photo: 0 = none,
   1 = lossless, 2 = lossy) and 0xDE (the same, for counting the photos that fit). The code for it is complete in the
   firmware: encoder mode and tables for 12 and 14 bits, file tags and a bigger file buffer (48 MB instead of 31).
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later. */
#include "d3300.h"
#include "lib.h"

static int start(const char *dir);
static void menu(const char *dir);
CL_APP("RAW14", start, menu);

#define W32(a) (*(volatile u32 *)(a))
#define W16(a) (*(volatile u16 *)(a))
#define W8(a)  (*(volatile u8 *)(a))
#define QUALITY   0x103DCB84u     /* setting 0x8F: 3-6 = includes RAW */
#define NEF_BITS  0x103DF7E0u     /* setting 0xDD: 0 = 12, 1 = 14 */
#define NEF_COMP  0x103DF7E4u     /* setting 0xDE */
#define NEF_USED  0x103E0284u     /* setting 0x633: compression used for the photos: 0 none, 1 lossless, 2 lossy */
#define NEF_SMALL 0x103E027Cu     /* setting 0x631: must be 0 */
#define BODY_ERR  0x103DF5C4u     /* setting 0x6D: 1 = the body processor reports an error */
#define SETTINGS  0x103C92DCu     /* the camera's settings; second method: change (object, number, address of the new value) */
#define SETTINGS_VT  0x91516DB4u
#define SETTINGS_SET 0x901661C7u
#define RELEASE   0x10491D88u     /* object that receives the "before release" message; +0x64 = who it is handed to */
#define RELEASE_VT 0x9152F874u
#define INFO_VT   0x915432C0u     /* method table of that receiver; first method: 0x900456A9 */
#define INFO_SET  0x900456A9u
#define VT_WORDS  72
#define SNS       0x1011EB0Cu     /* sensor driver: +0 Live View, +0xB depth of the sensor, +0xC depth of the transfer (0 = 14) */
#define TRACE     0x10319120u     /* step log kept by the driver: 2 letters + 16-bit milliseconds; next position at SNS+0x1A */
#define SIZES     0x103F4D68u     /* 32 words: buffer sizes, 14 bits first */
#define ROWS14    48320512u       /* SIZES[1] = 6016 x 4016 x 2 */
#define ROWS14_OK 48368640u       /* 4020 rows, as the camera does for 12 bits (36276480 = 6016 x 4020 x 1.5) */
#define OTM       0x1003A2C4u     /* tk_get_otm: the driver's step log calls it at every step */
#define OTM_FIRST 0xE92D4008u
#define STEP_RET  0x902012F1u
#define ISLAND    ((volatile u32 *)(SPARE_FN + 0x30))
#define NO_SHOOT  0x103DFE5Cu     /* setting 0x517: low half = reasons not to shoot, high half = which ones count */
#define OUR_REASON 0x4000u        /* nobody else uses it in the firmware */
#define SETTINGS_OR  0x901662C9u  /* sixth and seventh methods of the settings: set bits, clear bits (object, number, bits) */
#define SETTINGS_BIC 0x90166311u
#define GPIO_GET  ((void (*)(u32, u32, u8 *))0x902742C3u)
#define GPIO_SET  ((void (*)(u32, u32, u32))0x9027429Fu)   /* port, pin, level: a single masked write */
#define READY_AT  182u            /* milliseconds after the reading starts */
#define READY_MAX 196u            /* later than this it is useless */
#define ALL_OK    0xFFu

static u32 vt[VT_WORDS + 2] __attribute__((aligned(32)));
static volatile u32 on, asked, vd, vd_pos, photos, ready, ready_ms, late, errors;
static u32 receiver, ok_all, sizes1, lossless;
__attribute__((noinline)) static int set(u32 id, u32 addr, u32 v)
{
    u32 x = v; ((u32 (*)(u32, u32, const u32 *))SETTINGS_SET)(SETTINGS, id, &x);
    return W32(addr) == v;
}

static int raw(void) { u32 q = W32(QUALITY); return q >= 3 && q <= 6; }
static u32 now_ms(void) { u32 t[2]; ((int (*)(u32 *))OTM)(t); return t[1]; }

/* First method of the receiver: the camera hands over the 40-byte block of the coming photo */
__attribute__((used)) static int info_set(void *self, u8 *blk)
{
    asked++;
    if (on && raw() && blk[0x24] == 0) { blk[0x24] = 1; photos++; }
    return ((int (*)(void *, u8 *))INFO_SET)(self, blk);
}
/* Every step of the sensor driver, just after it has been written down. The preparation always sets +0xB to "12 bits";
   +0xC says what the photo asked for. The depth of this photo is remembered from the steps that program the sensor ("Q" + number):
   in continuous shooting the camera may prepare the next photo before this one has been read, and changes the flags.
   Step "VD" = the reading of the sensor starts */
static volatile u32 is14, busy, readings, early; static volatile u8 flags[128];
__attribute__((used)) static void on_step(void)
{
    u32 a = (W16(SNS + 0x1A) - 2u) & 0x1FC, c0 = W8(TRACE + a), c1 = W8(TRACE + a + 1);
    flags[a >> 2] = (u8)((W8(SNS) & 1) | (W8(SNS + 0xB) & 1) << 1 | (W8(SNS + 0xC) & 1) << 2 | (is14 & 1) << 3 | (asked & 15) << 4);
    if (c0 == 'D' && c1 == '0') busy = 0;                                  /* the sensor is off: free again */
    if (c0 == 'K' && c1 == 'R' && busy) early++;                           /* another photo starts too soon */
    if (!on || W8(SNS)) { is14 = 0; return; }
    if (W8(SNS + 0xC) == 0 && W8(SNS + 0xB) == 1) W8(SNS + 0xB) = 0;
    if (c0 == 'Q' && c1 < 0x20) is14 = W8(SNS + 0xC) == 0;
    if (c0 == 'V' && c1 == 'D' && is14) { vd_pos = a; vd = 1; is14 = 0; busy = 1; readings++; }
}
__attribute__((naked, target("arm"), used)) static void otm_hook(void)
{
    __asm__ volatile("ldr r12, 2f\n cmp lr, r12\n bne 1f\n push {r0-r3, r12, lr}\n bl on_step\n pop {r0-r3, r12, lr}\n"
                     "1: push {r3, lr}\n ldr pc, 3f\n2: .word %c0\n3: .word %c1\n" :: "i"(STEP_RET), "i"(OTM + 4));
}
/* Copy of the driver's step log, which only holds the last 128: for LOGS/RAW14.BIN */
#define NLOG 1500u
static struct { char id[8]; u32 n, pos, pad[4]; struct { u8 c0, c1, m1, m0, flags, tick, photos, ready; } e[NLOG]; } L __attribute__((aligned(32)));
static u32 lpos, ticks;
static void copy_steps(void)
{
    ticks++;
    while (lpos != (W16(SNS + 0x1A) & 0x1FCu) && L.n < NLOG) {
        u32 n = L.n; volatile u8 *p = &W8(TRACE + lpos);
        L.e[n].c0 = p[0]; L.e[n].c1 = p[1]; L.e[n].m1 = p[2]; L.e[n].m0 = p[3]; L.e[n].flags = flags[lpos >> 2];
        L.e[n].tick = (u8)ticks; L.e[n].photos = (u8)photos; L.e[n].ready = (u8)ready;
        L.n = n + 1; lpos = (lpos + 4) & 0x1FC;
    }
}
/* Is the camera still to raise the line for the reading that started at position a? It does it when a fixed timer ends (about
   210 ms), just before the step "CD". The step "DF" (all the data has arrived) does not count: from ISO 6400 up the sensor is
   faster and it comes at 152 ms, but the camera waits for the timer all the same */
static int pending(u32 a)
{
    u32 end = W16(SNS + 0x1A) & 0x1FCu;
    for (u32 p = (a + 4) & 0x1FC, k = 0; p != end && k < 127; p = (p + 4) & 0x1FC, k++) {
        u32 c0 = W8(TRACE + p), c1 = W8(TRACE + p + 1);
        if ((c0 == 'V' || c0 == 'C') && c1 == 'D') return 0;
    }
    return 1;
}
/* Raises the "photo read" line in time, only if the camera has not done it yet */
static void ready_task(int c, void *x)
{
    u32 err = 0;
    (void)c; (void)x;
    for (;;) {
        tk_dly_tsk(8);
        copy_steps();
        u32 e = W32(BODY_ERR) == 1; if (e && !err) errors++; err = e;     /* only counts them for the log */
        if (!vd) continue;
        u32 a = vd_pos, t0 = (u32)W8(TRACE + a + 2) << 8 | W8(TRACE + a + 3), el = (now_ms() - t0) & 0xFFFF;
        if (el < READY_AT) { tk_dly_tsk(READY_AT - el); el = (now_ms() - t0) & 0xFFFF; }
        vd = 0;
        if (pending(a) && el >= READY_AT - 5 && el <= READY_MAX && !W8(SNS)) { GPIO_SET(0x12, 4, 1); ready++; ready_ms = el; } else late++;
    }
}

/* Keeps the camera from accepting another photo while a 14-bit one is being read */
static volatile u32 held, holds, expired, line_held = 9, line_free = 9;
static u32 line(void) { u8 v[4] = { 9 }; GPIO_GET(0x14, 2, v); return v[0]; }
static void hold_task(int c, void *x)
{
    u32 last = 0, t = 0;
    (void)c; (void)x;
    for (;;) {
        tk_dly_tsk(4);
        u32 b = busy, n = readings;
        if (b && n != last) { last = n; t = now_ms(); }
        if (b && held && now_ms() - t > 1500) { busy = b = 0; expired++; }
        if (b && !held) { held = 1; holds++; ((u32 (*)(u32, u32, u32))SETTINGS_OR)(SETTINGS, 0x517, OUR_REASON); line_held = line(); }
        else if (!b && held) { ((u32 (*)(u32, u32, u32))SETTINGS_BIC)(SETTINGS, 0x517, OUR_REASON); held = 0; line_free = line(); }
    }
}
static u32 check(void)
{
    u32 r = W32(RELEASE + 0x64), k = 0;
    receiver = r; sizes1 = W32(SIZES + 4);
    if (W32(RELEASE) == RELEASE_VT) k |= 1;
    if (!(r & 3) && r >= 0x10000000 && r < 0x12600000 && W32(r) == INFO_VT) k |= 2;
    if (W32(INFO_VT) == INFO_SET) k |= 4;
    if (W32(OTM) == OTM_FIRST) k |= 8;
    if (ISLAND[0] == *(volatile u32 *)(0x915C70B0 + SPARE_FN + 0x30 - 0x1003CD50)) k |= 16;
    if (W32(NEF_BITS) == 0 && W32(NEF_COMP) <= 2 && W32(QUALITY) <= 6) k |= 32;
    if (sizes1 == ROWS14 && W32(SIZES + 12) == 48344576u && W32(SIZES + 20) == 36276480u && W32(SIZES + 28) == 36258432u) k |= 64;
    if (W32(SETTINGS) == SETTINGS_VT && W32(SETTINGS_VT + 4) == SETTINGS_SET && W32(0x9146F6D0u + 20 * 0xDD) == NEF_BITS) k |= 128;
    if (W32(SETTINGS_VT + 0x14) != SETTINGS_OR || W32(SETTINGS_VT + 0x18) != SETTINGS_BIC || W32(0x9146F6D0u + 20 * 0x517) != NO_SHOOT
        || (W32(NO_SHOOT) & OUR_REASON)) k &= ~128u;
    return k;
}
static void report(void)
{
    t_new(); t_str("Classic Lantern D3300, RAW14 1.0: "); t_str(on ? "active, RAW photos have 14 bits until power-off" : "NOT active, the camera works as always"); t_nl();
    t_str("checks "); t_hex(ok_all); t_str(ok_all == ALL_OK ? " (all as expected)" : " (NOT as expected: nothing was changed)"); t_nl();
    t_str("quality "); t_dec(W32(QUALITY)); t_str(raw() ? " (includes RAW)" : " (no RAW: these photos are not changed)"); t_str(", NEF bits "); t_dec(W32(NEF_BITS)); t_str(", compression "); t_dec(W32(NEF_USED)); t_str(" "); t_dec(W32(NEF_COMP)); t_str(" "); t_dec(W32(NEF_SMALL)); t_str(lossless ? " (lossless)" : " (lossy, as always)"); t_nl();
    t_str("14-bit photos asked "); t_dec(photos); t_str(", photo-read line raised "); t_dec(ready); t_str(" (last at "); t_dec(ready_ms); t_str(" ms), not raised "); t_dec(late); t_str(", camera errors seen "); t_dec(errors); t_nl();
    t_str("shooting held "); t_dec(holds); t_str(" times (line "); t_dec(line_held); t_str(", free "); t_dec(line_free); t_str("), expired "); t_dec(expired); t_str(", photos started too soon "); t_dec(early); t_str(", reasons now "); t_hex(W32(NO_SHOOT)); t_nl();
    t_str("sensor driver flags "); t_hex(W32(SNS + 0x20)); t_nl();
    t_save("RAW14.TXT");
    memcpy(L.id, "R14STP02", 8); L.pos = lpos;
    if (L.n) cl_write_file("/sd0/LOGS/RAW14.BIN", 32 + L.n * 8, &L);
}
static void menu(const char *dir) { (void)dir; report(); }

/* Only if everything is as expected. "46 30" is the header of the 14-bit lossless NEF in the firmware */
__attribute__((noinline)) static void go_lossless(void)
{
    if (!on) return;
    if (W32(NEF_USED) != 2 || W32(NEF_COMP) != 2 || W32(NEF_SMALL) != 0) return;
    if (W32(0x9146F6D0u + 20 * 0x633) != NEF_USED || W32(0x9146F6D0u + 20 * 0xDE) != NEF_COMP) return;
    if (W16(0x912821C2u) != 0x3046 || W16(0x912821C4u) != 0x0800) return;
    if (set(0xDE, NEF_COMP, 1) && set(0x633, NEF_USED, 1)) { lossless = 1; return; }
    set(0x633, NEF_USED, 2); set(0xDE, NEF_COMP, 2);
}
static int start(const char *dir)
{
    static char b[64] __attribute__((aligned(32))); static u32 ct[13]; char p[48];
    int n = s_join(p, sizeof p, dir, "RAW14.TXT") ? cl_read_file(p, sizeof b - 4, b) : 0;
    int ll = 0;
    for (int i = 0; i + 8 <= n; i++) { int k = 0; while (k < 8 && (b[i + k] | 32) == "lossless"[k]) k++; if (k == 8) ll = 1; }
    int off = n >= 3 && (b[0] | 32) == 'o' && (b[1] | 32) == 'f' && (b[2] | 32) == 'f';
    ok_all = check();
    if (!off && ok_all == ALL_OK) {
        lpos = W16(SNS + 0x1A) & 0x1FC;
        ct[1] = 0x80000041; ct[2] = (u32)ready_task; ct[3] = 20; ct[4] = 0x800; ct[10] = 0x31574152; ct[11] = 0x34; ct[12] = 1;
        int id = tk_cre_tsk(ct);
        if (id <= 0 || tk_sta_tsk(id, 0) != 0) return 0;
        ct[2] = (u32)hold_task; ct[3] = 30; ct[10] = 0x32574152;
        id = tk_cre_tsk(ct);
        if (id <= 0 || tk_sta_tsk(id, 0) != 0) return 0;
        for (u32 i = 0; i < VT_WORDS + 2; i++) vt[i] = W32(INFO_VT - 8 + i * 4);
        vt[2] = (u32)info_set;
        ISLAND[1] = (u32)otm_hook; ISLAND[0] = 0xE51FF004;                 /* ldr pc, [pc, #-4] */
        cache_sync(SPARE_FN + 0x30, 8);
        W32(OTM) = 0xEA000000 | (((SPARE_FN + 0x30 - OTM - 8) >> 2) & 0xFFFFFF);
        cache_sync(OTM, 4);
        W32(SIZES + 4) = ROWS14_OK;
        __asm__ volatile("dsb" ::: "memory");
        W32(receiver) = (u32)&vt[2];                                       /* a single word: for the next photos */
        if (set(0xDD, NEF_BITS, 1)) on = 1;
        if (ll) go_lossless();
    }
    report();
    return 1;
}
