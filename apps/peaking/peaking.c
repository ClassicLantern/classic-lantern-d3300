/* Classic Lantern focus peaking for the Nikon D3300, firmware 1.02.
   Paints every Live View image just BEFORE the camera hands it to the display.
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later. */
#include "d3300.h"
#include "lib.h"
#include "peak.h"

static int start(const char *dir);
static void menu(const char *dir);
CL_APP("PEAKING", start, menu);

#define BUDGET_MS 8
static const u32 sens_base[4] = { 12, 9, 6, 4 };
static const struct { char name[10], es[10]; u32 w; } colors[] = {        /* Cr Cb Y Y */
    { "RED", "ROJO", 0xF05A5151 }, { "GREEN", "VERDE", 0x22369191 }, { "BLUE", "AZUL", 0x6EF02929 }, { "YELLOW", "AMARILLO", 0x9210D2D2 },
    { "CYAN", "CIAN", 0x10A6AAAA }, { "MAGENTA", "MAGENTA", 0xDECA6A6A }, { "WHITE", "BLANCO", 0x8080EBEB } };
static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }

static pk_state pk;
static volatile u32 tick, on;
static volatile u32 busy;
static u32 streak, lasttick, lastaddr, off, slow, cpms, level, icolor, cfg;
static u32 calls, frames, seen[2][4], rej, rejfmt, rejw, rejh, rejaddr, marks, ksum, kmax;

/* --- CPU cycle counter --- */
static u32 cyc(void) { u32 v; __asm__ volatile("mrc p15,0,%0,c9,c13,0" : "=r"(v)); return v; }
static void cyc_on(void)
{
    u32 v; __asm__ volatile("mrc p15,0,%0,c9,c12,0" : "=r"(v));
    if (v & 1) return;
    __asm__ volatile("mcr p15,0,%0,c9,c12,0" :: "r"((v & ~8u) | 1));     /* each core has its own */
    __asm__ volatile("mcr p15,0,%0,c9,c12,1" :: "r"(1u << 31));
}
static volatile u32 cal, cal0, cal1;
static void task(int c, void *x)
{
    (void)c; (void)x;
    /* Clock measurement: this task keeps the core busy while start() sleeps for 100 ms */
    cyc_on(); cal0 = cal1 = cyc();
    for (u32 i = 0; cal == 1 && i < 40000000; i++) cal1 = cyc();
    for (;;) { tk_dly_tsk(20); tick++; }
}

/* Called from the hook. addr = the image the camera is about to show. */
__attribute__((used)) void on_frame(u32 d, u32 l, u32 addr)
{
    calls++;
    if (d > 1 || l > 3) return;
    seen[d][l]++;
    if (d != 1 || l != 0 || !on || off) return;
    u32 w = DISP_GEO(1, 0)[2], h = DISP_GEO(1, 0)[3], f = DISP_FMT(1, 0);      /* FF000003 on the camera; the top byte is another field */
    /* only the format seen on the real camera, in the uncached image memory */
    if ((f & 0xFFFFFF) != 3 || w != PK_W || h < 200 || h > PK_HMAX || DISP_GEO(1, 0)[9] != PK_PITCH ||
        (addr & 3) || addr < 0x12b00000 || addr + h * PK_PITCH > 0x2dd00000) {
        rej++; rejfmt = f; rejw = w; rejh = h; rejaddr = addr; streak = 0; return;
    }
    u32 t = tick;
    if (t - lasttick > 10) streak = 0;                        /* isolated image: not Live View */
    lasttick = t;
    if (streak < 4) { streak++; return; }
    if (addr == lastaddr || busy) return;
    busy = 1; lastaddr = addr;
    if (pk.h != h) pk_reset(&pk, h);
    cyc_on();
    u32 c = cyc();
    marks = pk_frame(&pk, (u8 *)addr, cyc);
    __asm__ volatile("dsb" ::: "memory");                     /* everything written before it is shown */
    c = (cyc() - c) >> 10;
    frames++; ksum += c; if (c > kmax) kmax = c;
    if (frames >= 0x10000) { frames >>= 1; ksum >>= 1; }
    slow = tick - t >= 4 ? slow + 1 : 0;                      /* more than ~70 ms */
    if (slow >= 15) off = 1;                                  /* 15 in a row: switch off */
    lasttick = tick;                                          /* the pause counts from the end of our work */
    busy = 0;
}

/* Hook in tk_wai_sem. It only acts when the caller is the function that hands an image to the display. There:
   [sp] = output, [sp+4] = return address, r7 = image, r8 = layer. Any other caller continues as in the original. */
__attribute__((naked, target("arm"), used)) static void hook(void)
{
    __asm__ volatile(
        "ldr r12, 2f\n   cmp lr, r12\n   ldreq r12, 3f\n"
        "   push {r0}\n   ldreq r0, [sp, #8]\n   cmpeq r0, r12\n   pop {r0}\n   bne 1f\n"
        "   push {r0-r3, r12, lr}\n"
        "   ldr r0, [sp, #24]\n   mov r1, r8\n   mov r2, r7\n   bl on_frame\n"
        "   pop {r0-r3, r12, lr}\n"
        "1: str lr, [sp, #-4]!\n   sub sp, sp, #12\n   ldr pc, 4f\n"
        "2: .word %c0\n3: .word %c1\n4: .word %c2\n" :: "i"(RET_LOCK), "i"(RET_SETBUF), "i"(tk_wai_sem_ADDR + 8));
}

/* --- PEAKING.TXT: "2", "0 B20", "1 GREEN"... Same format as on the D600, plus the color (English or Spanish) --- */
static void settings(const char *dir)
{
    static char b[512] __attribute__((aligned(32))); char p[72];
    level = 0; icolor = 0; cfg = 0; pk.base = sens_base[0]; pk.kb = 10; pk.kauto = 1;
    int n = s_join(p, sizeof p, dir, "PEAKING.TXT") ? cl_read_file(p, sizeof b - 1, b) : 0;
    if (n > 0 && n < (int)sizeof b) {
        b[n] = 0; cfg = 1;
        for (const char *s = b; *s; ) {
            char k[12]; u32 m = 0;
            if (*s == '#') { while (*s && *s != '\n') s++; continue; }
            if (*s <= ' ') { s++; continue; }
            for (; *s > ' ' && *s != '#'; s++) if (m < sizeof k - 1) k[m++] = (char)(*s >= 'a' && *s <= 'z' ? *s - 32 : *s);
            k[m] = 0;
            u32 i = k[0] == 'B' && k[1] >= '0' && k[1] <= '9', v = 0, num = i < m;
            for (u32 j = i; j < m; j++) { if (k[j] < '0' || k[j] > '9' || j - i > 2) { num = 0; break; } v = v * 10 + (u32)(k[j] - '0'); }
            if (num && i) { if (v <= 30) { pk.kb = v; pk.kauto = 0; } else cfg = 2; }
            else if (num) { if (v < 4) { level = v; pk.base = sens_base[v]; } else if (v >= 10 && v <= 40) { level = v; pk.base = v; } else cfg = 2; }
            else {
                u32 q; for (q = 0; q < sizeof colors / sizeof *colors; q++) if (same(k, colors[q].name) || same(k, colors[q].es)) break;
                if (q < sizeof colors / sizeof *colors) icolor = q; else cfg = 2;
            }
        }
    }
    pk.color = colors[icolor].w; pk.budget = cpms * BUDGET_MS;
    pk.overflow = pk.rounds = pk.slices = 0; frames = ksum = kmax = slow = off = rej = streak = lastaddr = busy = 0;
    pk_reset(&pk, 426);
}
static void ms(u32 k) { u32 v = cpms ? k * 10 / (cpms / 1024 ? cpms / 1024 : 1) : 0; t_dec(v / 10); t_str("."); t_dec(v % 10); }
static void report(void)
{
    t_new(); t_str("Classic Lantern D3300 focus peaking 1.0"); t_nl();
    t_str("state: "); t_str(off ? "SWITCHED OFF (too slow)" : on ? "on" : "off"); t_nl();
    t_str("PEAKING.TXT: "); t_str(cfg == 1 ? "read" : cfg ? "read, with something not understood" : "not found, using defaults");
    t_str(", level/base "); t_dec(level); t_str(", threshold base "); t_dec(pk.base); t_str(", color "); t_str(colors[icolor].name); t_nl();
    t_str("brightness threshold: B"); t_dec(pk.kbe); t_str(pk.kauto ? " (automatic)" : " (fixed)"); t_nl();
    t_str("images "); t_dec(frames); t_str(", ms average "); ms(frames ? ksum / frames : 0); t_str(" max "); ms(kmax);
    t_str(", kcycles "); t_dec(frames ? ksum / frames : 0); t_str("/"); t_dec(kmax);
    t_str(", slices "); t_dec(pk.slices); t_str(", rounds "); t_dec(pk.rounds); t_nl();
    t_str("marks "); t_dec(marks); t_str(", overflow "); t_dec(pk.overflow); t_str(", noise median "); t_dec(pk.med); t_str(", thresholds");
    for (int i = 0; i < 8; i++) { t_str(" "); t_dec(pk.Tb[i * 32]); }
    t_nl(); t_str("hook calls "); t_dec(calls); t_str(", per display layer");
    for (int i = 0; i < 8; i++) { t_str(" "); t_dec(seen[i >> 2][i & 3]); }
    t_nl(); t_str("unexpected format: "); t_dec(rej); t_str(", last "); t_hex(rejfmt); t_str(" "); t_dec(rejw); t_str("x"); t_dec(rejh); t_str(" at "); t_hex(rejaddr); t_nl();
    t_str("cycles per ms "); t_dec(cpms); t_str(", measured "); t_dec(cal1 - cal0); t_str(", ticks "); t_dec(tick); t_nl();
    t_save("D3300PK.TXT");
}
static int start(const char *dir)
{
    volatile u32 *w = (volatile u32 *)tk_wai_sem_ADDR;
    static u32 ct[13];
    if (w[0] != 0xE52DE004 || w[1] != 0xE24DD00C) return 0;    /* not the expected function */
    ct[1] = 0x80000041; ct[2] = (u32)task; ct[3] = 100; ct[4] = 0x1000;
    ct[10] = 0x4B414550; ct[11] = 0x00474E49; ct[12] = 1;
    cal = 1;
    int id = tk_cre_tsk(ct);
    if (id <= 0 || tk_sta_tsk(id, 0) != 0) return 0;
    tk_dly_tsk(100); cal = 2;
    u32 c = (cal1 - cal0) / 100;
    cpms = c > 50000 && c < 2000000 ? c : 0;                   /* 0 = no reliable clock: fixed number of slices */
    settings(dir);
    SPARE_JUMP[1] = (u32)hook; SPARE_JUMP[0] = 0xE51FF004;     /* ldr pc, [pc, #-4] */
    cache_sync(SPARE_FN, 8);
    on = 1;
    w[0] = 0xEA000000 | (((SPARE_FN - tk_wai_sem_ADDR - 8) >> 2) & 0xFFFFFF);  /* a single word: atomic change */
    cache_sync(tk_wai_sem_ADDR, 4);
    report();
    return 1;
}
/* Image comment menu opened again: writes the log and switches peaking off or on. Switching on reads PEAKING.TXT again. */
static void menu(const char *dir)
{
    report();
    int was = on && !off;
    on = 0;
    for (int i = 0; i < 20 && busy; i++) tk_dly_tsk(10);      /* let the current image finish */
    if (!was) { settings(dir); on = 1; }
}
