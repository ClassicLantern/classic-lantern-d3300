/* RAW14: 14-bit RAW on the Nikon D3300 1.02 (the camera only offers 12). Experimental.
   Active from the moment it is loaded until the camera is turned off, for photos whose image quality includes RAW.
   SHOOTING MENU -> NEF (RAW) recording: 12 bits (the camera as always) or 14 bits (compressed without loss). The choice is
   kept in APPS/RAW14/RAW14.TXT: "12" or "14". OFF = it changes nothing, it only checks and writes LOGS/RAW14.TXT.
   With the word LOSSY, 14 bits uses the lossy compression of the camera.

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
   With 14 bits it also changes, in the same way, the camera's own settings 0x633 (compression used for each photo: 0 = none,
   1 = lossless, 2 = lossy) and 0xDE (the same, for counting the photos that fit). The code for it is complete in the
   firmware: encoder mode and tables for 12 and 14 bits, file tags and a bigger file buffer (48 MB instead of 31).
   The menu entry is the camera's own, but the D3300 leaves it out of the list, has no text for it and never opens its page.
   In RAM, the app adds it to the list (a copy of the table, one pointer) and to the entries that the menu code asks for (a
   hook in the function that receives them). When it is chosen, the app opens the page of "Color space" instead, which also has
   two options with the values 0 and 1; until the menu is shown again, that page shows our texts and the value of the bits. Its
   code always stores the choice as color space, so the app also receives what is stored and turns it into the bits.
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
/* Menus: table of 1212 rows of 5 words {kind and flags, setting, -1, pointer to {parent row, parent entry}, list}
   list = {entries, submenu row of each entry (halfwords), value of each entry, number of entries} */
#define UI_TABLE  0x103851C8u     /* the interface reads this pointer every time it needs a row */
#define UI_ROM    0x90994DB4u
#define UI_ROWS   1212u
#define ROW_SHOOT 112u            /* SHOOTING MENU */
#define ROW_BITS  998u            /* setting 0xDD: two entries, values 0 and 1 */
#define E_SIZE    0x8000066u      /* Image size */
#define E_NEF     0x8000067u      /* NEF (RAW) recording: missing from the list */
#define ASK       0x10083F60u     /* (context, row, source rows, how many, entries, number of entries) */
#define ASK_FIRST 0xE92D4FFFu
#define ISLAND2   ((volatile u32 *)(SPARE_FN + 0x38))
#define ROW_COLOR 38u             /* Color space: setting 0xAD, two entries, values 0 and 1 */
#define COLOR     0xADu
#define VIEW_BITS 0x4Fu           /* number of the page of each entry */
#define VIEW_COLOR 0x82u
#define CREATOR   0x1034B48Cu     /* object that makes the pages; +4 = object that receives the orders of the menu */
#define CREATOR_VT 0x9151DB70u    /* fifth method: make page (object, number) */
#define CREATOR_MAKE 0x9003344Fu
/* Object that gives the texts, in UTF-16. Third method: by name (object, "M-0407", language, &bytes, info). Fourth: the same by
   number. The labels of the menu entries come by name; the title and the options of a page, by number */
#define TEXTS     0x10366C2Cu
#define TEXTS_VT  0x9154AD70u
#define TEXTS_GET 0x901659B7u
#define TEXTS_NUM 0x90165AE9u
#define N_COLOR   774u            /* "M-0407" Color space; the next two are sRGB and Adobe RGB */

static u32 vt[VT_WORDS + 2] __attribute__((aligned(32)));
static volatile u32 on, asked, vd, photos, ready, ready_ms, late, errors;
static u32 receiver, ok_all, sizes1, lossless, can_lossless, want_lossy;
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
    if (on && raw() && W32(NEF_BITS) == 1 && blk[0x24] == 0) { blk[0x24] = 1; photos++; }
    return ((int (*)(void *, u8 *))INFO_SET)(self, blk);
}
/* Every step of the sensor driver. The camera notes it down in two parts: first two letters, then asks for the time (that call is the
   hook) and writes it. In Live View it notes hundreds of steps per second, one gets in the middle of another and the whole log ends
   up shifted by two bytes until the camera is turned off. So the letters come from the call itself (r3 - 1 = where the first one
   is, r1 = the second one), never from a position worked out in the log, and the app keeps its own list and its own times.
   The preparation always sets +0xB to "12 bits"; +0xC says what the photo asked for. The depth of this photo is remembered from the
   steps that program the sensor ("Q" + number): in continuous shooting the camera may prepare the next photo before this one has been
   read, and changes the flags. Step "VD" = the reading of the sensor starts, "CD" = finished: the camera has raised the line by
   then, about 213 ms later. "DF" (all the data has arrived) does not count: from ISO 6400 up it comes at 152 ms, but the camera
   waits for a fixed time all the same */
static volatile u32 is14, busy, readings, early, vd_ms, over, shifted;
#define NLOG 700u
static struct { char id[8]; u32 n, pad[5]; struct { u8 c0, c1, m1, m0, flags, pos, photos, ready; } e[NLOG]; } L __attribute__((aligned(32)));
__attribute__((used)) static void on_step(u32 at, u32 c1)
{
    u32 c0 = W8(TRACE + at), lv = W8(SNS), t = 0, n = L.n;
    shifted += at >> 1 & 1;                                               /* the right places are multiples of 4 */
    if (!lv) {
        t = now_ms();
        if (n < NLOG) {                                                    /* for LOGS/RAW14.BIN: only photos, not Live View */
            L.n = n + 1; L.e[n].c0 = (u8)c0; L.e[n].c1 = (u8)c1; L.e[n].m1 = (u8)(t >> 8); L.e[n].m0 = (u8)t; L.e[n].pos = (u8)(at & 3);
            L.e[n].flags = (u8)((W8(SNS + 0xB) & 1) << 1 | (W8(SNS + 0xC) & 1) << 2 | (is14 & 1) << 3 | (asked & 15) << 4);
            L.e[n].photos = (u8)photos; L.e[n].ready = (u8)ready;
        }
    }
    if (c0 == 'D' && c1 == '0') busy = 0;                                  /* the sensor is off: free again */
    if (c0 == 'K' && c1 == 'R' && busy) early++;                           /* another photo starts too soon */
    if (!on || lv) { is14 = 0; return; }
    if (W8(SNS + 0xC) == 0 && W8(SNS + 0xB) == 1) W8(SNS + 0xB) = 0;
    if (c0 == 'Q' && c1 < 0x20) is14 = W8(SNS + 0xC) == 0;
    if ((c0 == 'C' || c0 == 'V') && c1 == 'D') over = 1;
    if (c0 == 'V' && c1 == 'D' && is14) { vd_ms = t; over = 0; vd = 1; is14 = 0; busy = 1; readings++; }
}
__attribute__((naked, target("arm"), used)) static void otm_hook(void)
{
    __asm__ volatile("ldr r12, 2f\n cmp lr, r12\n bne 1f\n push {r0-r3, r12, lr}\n sub r0, r3, #1\n bl on_step\n pop {r0-r3, r12, lr}\n"
                     "1: push {r3, lr}\n ldr pc, 3f\n2: .word %c0\n3: .word %c1\n" :: "i"(STEP_RET), "i"(OTM + 4));
}
/* Raises the "photo read" line in time, only if the camera has not done it yet */
static void ready_task(int c, void *x)
{
    u32 err = 0;
    (void)c; (void)x;
    for (;;) {
        tk_dly_tsk(8);
        u32 e = W32(BODY_ERR) == 1; if (e && !err) errors++; err = e;     /* only counts them for the log */
        if (!vd) continue;
        u32 t0 = vd_ms, el = now_ms() - t0;
        if (el < READY_AT) { tk_dly_tsk(READY_AT - el); el = now_ms() - t0; }
        vd = 0;
        if (!over && el >= READY_AT - 5 && el <= READY_MAX && !W8(SNS)) { GPIO_SET(0x12, 4, 1); ready++; ready_ms = el; } else late++;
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
/* ---- the menu entry ---- */
#define VT_PRE 6u                 /* the words in front of a method table belong to it: they are copied too */
static void vt_copy(u32 *to, u32 from, u32 n) { for (u32 i = 0; i < VT_PRE + n; i++) to[i] = W32(from - VT_PRE * 4 + 4 * i); }
static u32 table[UI_ROWS * 5], list[4], ids[24], vals[24], parent[2], asked_ids[40]; static u16 subs[24];
static u32 menu_on; static volatile u32 shown, changes, saves, save_err;
/* page: 1 while the page of "Color space" is ours. color0: the color space when it was opened */
static volatile u32 page, opened, chosen, color0, guarded, n_calls; static u32 color_at, make_vt[VT_PRE + 8], text_vt[VT_PRE + 8], set_vt[VT_PRE + 48], order_obj, order_vt[VT_PRE + 40], order_fn;
static u8 calls[16][2];                                                    /* last orders of the menu: order, page */
static void page_set(u32 v)
{
    if (v && !page) { color0 = W32(color_at); opened++; }
    page = v;
    table[ROW_COLOR * 5 + 1] = v ? 0xDDu : COLOR;
    table[ROW_COLOR * 5 + 3] = v ? (u32)parent : W32(UI_ROM + ROW_COLOR * 20 + 12);
}
static u32 page_number(u32 n) { if (n == VIEW_BITS) { page_set(1); return VIEW_COLOR; } if (page) page_set(0); return n; }
/* Orders of the menu. 3 and 4 = open a page: the first method of the parameter gives the address of its number */
static int order(void *self, u32 what, u32 *par)
{
    u32 *d = 0;
    if ((what == 3 || what == 4) && par) d = ((u32 *(*)(void *))W32(W32((u32)par)))(par);
    u32 k = n_calls++ & 15; calls[k][0] = (u8)what; calls[k][1] = d ? (u8)*d : 0xFF;
    if (d && what == 3) *d = page_number(*d);
    return ((int (*)(void *, u32, u32 *))order_fn)(self, what, par);
}
/* Second method of the settings: change one (object, number, address of the new value) */
static u32 store(void *self, u32 id, const u32 *v)
{
    if (id == COLOR && page && v && *v <= 1) { id = 0xDD; chosen++; }
    return ((u32 (*)(void *, u32, const u32 *))SETTINGS_SET)(self, id, v);
}
/* The same, if the number arrives here unchanged */
static void *make_page(void *self, u32 n)
{
    if (n == VIEW_BITS) n = page_number(n);
    return ((void *(*)(void *, u32))CREATOR_MAKE)(self, n);
}
static const u16 T_ENTRY[2][19] = { u"NEF (RAW) recording", u"Grabaci\u00F3n NEF (RAW)" }, T_12[2][8] = { u"12-bit", u"12 bits" },
    T_14[2][20] = { u"14-bit, lossless", u"14 bits, sin p\u00E9rdida" };
static int same(const char *a, const char *b, int n) { while (n-- > 0) { if (*a != *b) return 0; if (!*a) return 1; a++; b++; } return 1; }
typedef const void *(*by_name_t)(void *, const char *, u32, u32 *, void *);
typedef const void *(*by_number_t)(void *, u32, u32, u32 *, void *);
static volatile u32 texts;
/* which: 0 = the entry and the title, 1 and 2 = the options. The information about the letters is the one of "Color space" */
static const void *ours(void *self, u32 which, u32 lang, u32 *bytes, void *info)
{
    u32 es = lang == 4, n = 0;
    const u16 *t = which == 0 ? T_ENTRY[es] : which == 1 ? T_12[es] : T_14[es]; u32 max = which == 0 ? 19 : which == 1 ? 8 : 20;
    ((by_number_t)TEXTS_NUM)(self, N_COLOR, lang, bytes, info);
    while (n < max && t[n]) n++;
    *bytes = n * 2; texts++; return t;
}
static const void *text(void *self, const char *name, u32 lang, u32 *bytes, void *info)
{
    if (name && bytes) {
        if (same(name, "M-0048", 7)) return ours(self, 0, lang, bytes, info);
        if (page && same(name, "M-0407", 7)) return ours(self, 0, lang, bytes, info);
        if (page && same(name, "M-0407-01", 10)) return ours(self, 1, lang, bytes, info);
        if (page && same(name, "M-0407-02", 10)) return ours(self, 2, lang, bytes, info);
    }
    return ((by_name_t)TEXTS_GET)(self, name, lang, bytes, info);
}
static const void *text_number(void *self, u32 n, u32 lang, u32 *bytes, void *info)
{
    if (page && bytes && n - N_COLOR <= 2) return ours(self, n - N_COLOR, lang, bytes, info);
    return ((by_number_t)TEXTS_NUM)(self, n, lang, bytes, info);
}
/* These objects may be created with the first menu: looked for every time the list is shown */
__attribute__((noinline)) static void swap(u32 addr, u32 from, u32 to) { u32 v = W32(addr); if (v == from) { v = to; __asm__ volatile("" ::: "memory"); W32(addr) = v; } }
static void late_install(void)
{
    swap(TEXTS, TEXTS_VT, (u32)&text_vt[VT_PRE]); swap(CREATOR, CREATOR_VT, (u32)&make_vt[VT_PRE]);
    u32 o = W32(CREATOR + 4), v, f;
    if (o < 0x10000000 || o >= 0x12B00000 || (o & 3)) return;
    v = W32(o); if (v == (u32)&order_vt[VT_PRE]) return;
    if (v < 0x91400000 || v >= 0x91700000 || (v & 3)) return;
    f = W32(v); if (!(f & 1) || f < 0x90020000 || f >= 0x90380000 || (order_fn && f != order_fn)) return;
    order_fn = f; order_obj = v;
    vt_copy(order_vt, v, 40);
    order_vt[VT_PRE] = (u32)order;
    __asm__ volatile("dsb" ::: "memory");
    W32(o) = (u32)&order_vt[VT_PRE];
}
/* sp: r0-r3, r12, lr and then the arguments that came on the stack */
__attribute__((used)) static void ask_fix(u32 *sp)
{
    u32 *e = (u32 *)sp[6], n = sp[7], k = 0;
    if (sp[1] != ROW_SHOOT || n < 2 || n > 38) return;
    if (page) page_set(0);
    late_install();
    for (u32 i = 0; i < n; i++) if (e[i] == E_NEF) return;
    for (u32 i = 0; i < n; i++) { asked_ids[k++] = e[i]; if (e[i] == E_SIZE) asked_ids[k++] = E_NEF; }
    if (k != n + 1) return;
    sp[6] = (u32)asked_ids; sp[7] = k; shown++;
}
__attribute__((naked, target("arm"), used)) static void ask_hook(void)
{
    __asm__ volatile("push {r0-r3, r12, lr}\n mov r0, sp\n bl ask_fix\n pop {r0-r3, r12, lr}\n"
                     "push {r0-r11, lr}\n ldr pc, 3f\n3: .word %c0\n" :: "i"(ASK + 4));
}
__attribute__((noinline)) static int menu_prepare(void)
{
    u32 a = UI_ROM + ROW_SHOOT * 20, b = UI_ROM + ROW_BITS * 20, d = W32(a + 16), k = 0;
    if (W32(UI_TABLE) != UI_ROM || W32(ASK) != ASK_FIRST || ISLAND2[0] != *(volatile u32 *)(0x915C70B0 + SPARE_FN + 0x38 - 0x1003CD50)) return 0;
    if (W32(a) != 0 || W32(a + 8) != 0x8000054 || d != 0x90989F7C || W32(d + 12) != 17) return 0;
    if (W32(b) != 0x10000 || W32(b + 4) != 0xDD || W32(b + 12) != 0 || W32(W32(b + 16) + 12) != 2) return 0;
    for (u32 i = 0; i < 17; i++) {
        ids[k] = W32(W32(d) + 4 * i); subs[k] = W16(W32(d + 4) + 2 * i); vals[k] = W32(W32(d + 8) + 4 * i);
        if (ids[k] == E_NEF) return 0;
        if (ids[k++] == E_SIZE) { ids[k] = E_NEF; subs[k] = ROW_BITS; vals[k++] = 4; }     /* 4 = its place in the full menu */
    }
    if (k != 18) return 0;
    u32 c = UI_ROM + ROW_COLOR * 20, e = W32(c + 16);
    if (W32(c) != 0x10000 || W32(c + 4) != COLOR || W32(e + 12) != 2 || W32(W32(e + 8)) != 0 || W32(W32(e + 8) + 4) != 1) return 0;
    if ((W32(CREATOR) && W32(CREATOR) != CREATOR_VT) || W32(CREATOR_VT + 16) != CREATOR_MAKE || (W32(TEXTS) && W32(TEXTS) != TEXTS_VT) || W32(TEXTS_VT + 8) != TEXTS_GET || W32(TEXTS_VT + 12) != TEXTS_NUM) return 0;
    color_at = W32(0x9146F6D0u + 20 * COLOR);
    vt_copy(make_vt, CREATOR_VT, 8); vt_copy(text_vt, TEXTS_VT, 8); vt_copy(set_vt, SETTINGS_VT, 48);     /* 5, 6 and 43 methods */
    set_vt[VT_PRE + 1] = (u32)store; make_vt[VT_PRE + 4] = (u32)make_page; text_vt[VT_PRE + 2] = (u32)text; text_vt[VT_PRE + 3] = (u32)text_number;
    list[0] = (u32)ids; list[1] = (u32)subs; list[2] = (u32)vals; list[3] = k; parent[0] = ROW_SHOOT; parent[1] = E_NEF;
    memcpy(table, (const void *)UI_ROM, sizeof table);
    table[ROW_SHOOT * 5 + 4] = (u32)list; table[ROW_BITS * 5 + 3] = (u32)parent;
    return 1;
}
static void menu_install(void)
{
    ISLAND2[1] = (u32)ask_hook; ISLAND2[0] = 0xE51FF004;                   /* ldr pc, [pc, #-4] */
    cache_sync(SPARE_FN + 0x38, 8);
    __asm__ volatile("dsb" ::: "memory");
    W32(UI_TABLE) = (u32)table;                                            /* the table first: the hook needs the new entry */
    __asm__ volatile("dsb" ::: "memory");
    W32(ASK) = 0xEA000000 | (((SPARE_FN + 0x38 - ASK - 8) >> 2) & 0xFFFFFF);
    cache_sync(ASK, 4);
    late_install(); W32(SETTINGS) = (u32)&set_vt[VT_PRE];
    menu_on = 1;
}
/* The compression follows the bits: 12 = the camera's own lossy one, 14 = lossless */
__attribute__((noinline)) static void compression(u32 bits14)
{
    u32 v = bits14 && !want_lossy ? 1 : 2;
    if (!can_lossless) return;
    lossless = 0;
    if (set(0xDE, NEF_COMP, v) && set(0x633, NEF_USED, v)) lossless = v == 1;
    else { set(0x633, NEF_USED, 2); set(0xDE, NEF_COMP, 2); }
}
/* Watches the setting that the menu changes, and keeps the choice on the card 1.5 s later */
static char choice[32] __attribute__((aligned(32))), choice_path[48];
static void menu_task(int c, void *x)
{
    u32 last = W32(NEF_BITS), t = 0, due = 0, watch = 0;
    (void)c; (void)x;
    for (;;) {
        tk_dly_tsk(50);
        u32 b = W32(NEF_BITS), c = W32(color_at);
        /* our page must never change the color space: if it did, that was the choice of the bits */
        if (page || watch) { if (c != color0 && c <= 1) { set(COLOR, color_at, color0); set(0xDD, NEF_BITS, c); b = c; guarded++; } watch = page; }
        if (b != last && b <= 1) { last = b; compression(b); changes++; due = 1; t = now_ms(); }
        if (due && !busy && now_ms() - t >= 1500) {
            due = 0;
            for (u32 i = 0; i < 30; i++) choice[i] = ' ';
            choice[0] = '1'; choice[1] = b ? '4' : '2'; if (want_lossy) memcpy(choice + 3, "LOSSY", 5);
            choice[30] = '\r'; choice[31] = '\n';
            if (cl_write_file(choice_path, 32, choice) == 32) saves++; else save_err++;
        }
    }
}
static void report(void)
{
    t_new(); t_str("Classic Lantern D3300, RAW14 1.2: "); t_str(on ? W32(NEF_BITS) == 1 ? "active, RAW photos have 14 bits" : "active, set to 12 bits: the camera works as always" : "NOT active, the camera works as always"); t_nl();
    t_str("checks "); t_hex(ok_all); t_str(ok_all == ALL_OK ? " (all as expected)" : " (NOT as expected: nothing was changed)"); t_nl();
    t_str("quality "); t_dec(W32(QUALITY)); t_str(raw() ? " (includes RAW)" : " (no RAW: these photos are not changed)"); t_str(", NEF bits "); t_dec(W32(NEF_BITS)); t_str(", compression "); t_dec(W32(NEF_USED)); t_str(" "); t_dec(W32(NEF_COMP)); t_str(" "); t_dec(W32(NEF_SMALL)); t_str(lossless ? " (lossless)" : " (lossy, as always)"); t_nl();
    t_str("14-bit photos asked "); t_dec(photos); t_str(", readings seen "); t_dec(readings); t_str(", photo-read line raised "); t_dec(ready); t_str(" (last at "); t_dec(ready_ms); t_str(" ms), not raised "); t_dec(late); t_str(", camera errors seen "); t_dec(errors); t_nl();
    t_str("shooting held "); t_dec(holds); t_str(" times (line "); t_dec(line_held); t_str(", free "); t_dec(line_free); t_str("), expired "); t_dec(expired); t_str(", photos started too soon "); t_dec(early); t_str(", reasons now "); t_hex(W32(NO_SHOOT)); t_nl();
    t_str("menu entry "); t_str(menu_on ? "added" : "NOT added"); if (W32(TEXTS) != (u32)&text_vt[VT_PRE]) t_str(" (no texts)"); if (W32(CREATOR) != (u32)&make_vt[VT_PRE]) t_str(" (no pages)"); t_str(", listed "); t_dec(shown); t_str(" times, bits changed "); t_dec(changes); t_str(" times, saved "); t_dec(saves); t_str(", save errors "); t_dec(save_err); t_nl();
    t_str("page opened "); t_dec(opened); t_str(" times, chosen "); t_dec(chosen); t_str(" times, now "); t_dec(page); t_str(", texts "); t_dec(texts); t_str(", color space "); t_dec(menu_on ? W32(color_at) : 9); t_str(" put back "); t_dec(guarded); t_str(", orders "); t_dec(n_calls); t_str(" by "); t_hex(order_obj); t_str(":");
    for (u32 i = n_calls > 16 ? n_calls - 16 : 0; i < n_calls; i++) { t_str(" "); t_dec(calls[i & 15][0]); t_str("/"); t_dec(calls[i & 15][1]); }
    t_nl();
    t_str("sensor driver flags "); t_hex(W32(SNS + 0x20)); t_str(", steps "); t_dec(L.n); t_str(", shifted in the log of the camera "); t_dec(shifted); t_nl();
    t_save("RAW14.TXT");
    memcpy(L.id, "R14STP03", 8);
    if (L.n) cl_write_file("/sd0/LOGS/RAW14.BIN", 32 + L.n * 8, &L);
}
static void menu(const char *dir) { (void)dir; report(); }

/* Only if everything is as expected. "46 30" is the header of the 14-bit lossless NEF in the firmware */
__attribute__((noinline)) static int lossless_ready(void)
{
    if (W32(NEF_USED) != 2 || W32(NEF_COMP) != 2 || W32(NEF_SMALL) != 0) return 0;
    if (W32(0x9146F6D0u + 20 * 0x633) != NEF_USED || W32(0x9146F6D0u + 20 * 0xDE) != NEF_COMP) return 0;
    return W16(0x912821C2u) == 0x3046 && W16(0x912821C4u) == 0x0800;
}
static int start(const char *dir)
{
    static char b[64] __attribute__((aligned(32))); static u32 ct[13]; char p[48];
    int n = s_join(p, sizeof p, dir, "RAW14.TXT") ? cl_read_file(p, sizeof b - 4, b) : 0;
    for (int i = 0; i + 5 <= n; i++) { int k = 0; while (k < 5 && (b[i + k] | 32) == "lossy"[k]) k++; if (k == 5) want_lossy = 1; }
    int first = !(n >= 2 && b[0] == '1' && b[1] == '2');                   /* 1 = start with 14 bits */
    int off = n >= 3 && (b[0] | 32) == 'o' && (b[1] | 32) == 'f' && (b[2] | 32) == 'f';
    ok_all = check();
    if (!off && ok_all == ALL_OK) {
        ct[1] = 0x80000041; ct[2] = (u32)ready_task; ct[3] = 20; ct[4] = 0x800; ct[10] = 0x31574152; ct[11] = 0x34; ct[12] = 1;
        int id = tk_cre_tsk(ct);
        if (id <= 0 || tk_sta_tsk(id, 0) != 0) return 0;
        ct[2] = (u32)hold_task; ct[3] = 30; ct[10] = 0x32574152;
        id = tk_cre_tsk(ct);
        if (id <= 0 || tk_sta_tsk(id, 0) != 0) return 0;
        int menu_ok = s_join(choice_path, sizeof choice_path, dir, "RAW14.TXT") && menu_prepare();
        for (u32 i = 0; i < VT_WORDS + 2; i++) vt[i] = W32(INFO_VT - 8 + i * 4);
        vt[2] = (u32)info_set;
        ISLAND[1] = (u32)otm_hook; ISLAND[0] = 0xE51FF004;                 /* ldr pc, [pc, #-4] */
        cache_sync(SPARE_FN + 0x30, 8);
        W32(OTM) = 0xEA000000 | (((SPARE_FN + 0x30 - OTM - 8) >> 2) & 0xFFFFFF);
        cache_sync(OTM, 4);
        W32(SIZES + 4) = ROWS14_OK;
        __asm__ volatile("dsb" ::: "memory");
        W32(receiver) = (u32)&vt[2];                                       /* a single word: for the next photos */
        can_lossless = lossless_ready();
        if (!first || set(0xDD, NEF_BITS, 1)) on = 1;
        if (on) compression(first);
        if (on && menu_ok) {
            ct[2] = (u32)menu_task; ct[3] = 100; ct[10] = 0x33574152;
            id = tk_cre_tsk(ct);
            if (id > 0 && tk_sta_tsk(id, 0) == 0) menu_install();
        }
    }
    report();
    return 1;
}
