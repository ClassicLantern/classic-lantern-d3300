/* Classic Lantern focus peaking core for the Nikon D3300. Shared by the camera app and the PC tests.
   Ported from Classic Lantern D600 (apps/peaking/peak.h, internal version v26).
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.

   Same criterion as on the D600: the WIDTH of each edge transition, not just its contrast.
     step  = |p[x+1]-p[x]|  (and vertically |p[y+1]-p[y]|);  range = max - min of p[x-3 .. x+4]
     A pixel is marked if step > T, the step is the largest of the 7 steps in the window and
     step >= 60 % of the range. Only even rows are analysed.
     T = base + 2 * max(global median, noise of that brightness zone * kb/10)

   What changes on the D3300:
   - Live View is 640x426, interleaved, 4 bytes for every 2 pixels: Y0 Y1 Cb Cr.
   - The image memory is not cached, so reading it byte by byte is slow: each slice is copied in bursts to
     normal RAM and analysed there.
   - A mark is a 2x2 pixel block = two 32-bit words. */
#ifndef PEAK_H
#define PEAK_H
#define PK_W 640
#define PK_HMAX 480
#define PK_PITCH 1280
#define PK_NS 8                 /* slices */
#define PK_SH 60                /* rows per slice, at most */
#define PK_MAXS 1500            /* marks per slice */
#define PK_HB 64
#define PK_NB 8                 /* brightness zones */
#define PK_MINB 800
typedef struct {
    u32 n[PK_NS], hcount, med, base, T, next, overflow, rounds, slices, tan, kb, kauto, kbe;
    u32 budget;                 /* cycles of analysis per image; 0 = no clock, PK_BLIND slices */
    u32 color;                  /* the word Y Y Cb Cr */
    u32 h, sh;                  /* image height and rows per slice */
    u8 Tb[256];
} pk_state;
#define PK_BLIND 3
static u16 pk_list[PK_NS][PK_MAXS];                        /* (row inside the slice)*640 + x */
static u32 pk_hist[PK_HB], pk_bhist[PK_NB][PK_HB];
static u8 pk_Y[(PK_SH + 7) * PK_W] __attribute__((aligned(32)));

static inline u32 pk_abs(int x) { int s = x >> 31; return (u32)((x ^ s) - s); }

/* Copies the luma of one row: 640 pixels, 16 at a time */
static void pk_row(u8 *d, const u8 *s)
{
#ifdef __arm__
    const u8 *e = d + PK_W;
    __asm__ volatile(
        "1: ldmia %1!, {r3-r6, r8-r10, r12}\n"
        "   pkhbt r3, r3, r4, lsl #16\n   pkhbt r4, r5, r6, lsl #16\n"
        "   pkhbt r5, r8, r9, lsl #16\n   pkhbt r6, r10, r12, lsl #16\n"
        "   stmia %0!, {r3-r6}\n   cmp %0, %2\n   bne 1b\n"
        : "+r"(d), "+r"(s) : "r"(e) : "r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "cc", "memory");
#else
    for (int x = 0; x < PK_W; x += 2, s += 4) { d[x] = s[0]; d[x + 1] = s[1]; }
#endif
}
static void pk_reset(pk_state *st, u32 h)
{
    st->h = h; st->sh = ((h - 8 + PK_NS - 1) / PK_NS + 1) & ~1u;
    st->hcount = st->next = 0; st->med = 2; st->T = st->base + 4; st->kbe = st->kb;
    for (u32 i = 0; i < PK_NS; i++) st->n[i] = 0;
    for (u32 i = 0; i < PK_HB; i++) { pk_hist[i] = 0; for (u32 b = 0; b < PK_NB; b++) pk_bhist[b][i] = 0; }
    for (u32 i = 0; i < 256; i++) st->Tb[i] = (u8)st->T;
}
static inline __attribute__((always_inline)) int pk_win(const u8 *v, int s, u32 h)
{
    int a0 = v[-3*s], a1 = v[-2*s], a2 = v[-s], a3 = v[0], a4 = v[s], a5 = v[2*s], a6 = v[3*s], a7 = v[4*s];
    if (pk_abs(a3-a2) > h || pk_abs(a5-a4) > h) return 0;
    if (pk_abs(a2-a1) > h || pk_abs(a6-a5) > h) return 0;
    if (pk_abs(a1-a0) > h || pk_abs(a7-a6) > h) return 0;
    int mn = a0, mx = a0;
#define PK_MM(a) if (a < mn) mn = a; if (a > mx) mx = a;
    PK_MM(a1) PK_MM(a2) PK_MM(a3) PK_MM(a4) PK_MM(a5) PK_MM(a6) PK_MM(a7)
#undef PK_MM
    return 5 * h >= 3 * (u32)(mx - mn);
}
static void pk_slice(pk_state *st, const u8 *img, u32 k)
{
    u32 n = 0, y0 = 4 + k * st->sh, y1 = y0 + st->sh, ye = (st->h - 4) & ~1u;
    if (y1 > ye) y1 = ye;
    u16 *list = pk_list[k];
    if (y0 >= y1) { st->n[k] = 0; return; }
    for (u32 y = y0 - 3; y < y1 + 3; y++) pk_row(pk_Y + (y + 3 - y0) * PK_W, img + y * PK_PITCH);
    for (u32 r = 0; r < y1 - y0; r += 2) {
        const u8 *r0 = pk_Y + (r + 3) * PK_W, *r1 = r0 + PK_W;
        st->hcount += (PK_W - 8) / 4;
        for (u32 x = 3; x < PK_W - 5; x++) {
            u32 a = r0[x], b = r0[x + 1], c = r1[x], h = pk_abs((int)b - (int)a), v = pk_abs((int)c - (int)a);
            if (!(x & 3)) { u32 q = h > PK_HB - 1 ? PK_HB - 1 : h; pk_hist[q]++; pk_bhist[a >> 5][q]++; }
            u32 T = st->Tb[a];
            if (h <= T && v <= T) continue;
            if (!((h > T && pk_win(r0 + x, 1, h)) || (v > T && pk_win(r0 + x, PK_W, v)))) continue;
            if (n < PK_MAXS) list[n++] = (u16)(r * PK_W + x); else st->overflow++;
        }
    }
    st->n[k] = n;
}
static void pk_round(pk_state *st)                         /* thresholds for the next round */
{
    u32 half = st->hcount >> 1, acc = 0, med = 2;
    if (st->hcount) for (med = 0; med < PK_HB - 1; med++) { acc += pk_hist[med]; if (acc > half) break; }
    st->med = med; st->T = st->base + 2 * med; st->hcount = 0; st->rounds++;
    u32 kb = st->kauto ? (med <= 1 ? 10u : med == 2 ? 20u : 30u) : st->kb;
    st->kbe = kb;
    for (u32 b = 0; b < PK_NB; b++) {
        u32 *c = pk_bhist[b], n = 0, Tz = st->T;
        for (u32 i = 0; i < PK_HB; i++) n += c[i];
        if (kb && n >= PK_MINB) {
            u32 ac = 0, i = 0;
            while (i < PK_HB - 1 && (ac + c[i]) * 4 < n) { ac += c[i]; i++; }
            int q = (int)(i * 100) + (int)(((n - ac * 4) * 100) / ((c[i] ? c[i] : 1) * 4)) - 50;
            if (q < 0) q = 0;
            u32 m = (((u32)q * 211 + 5000) / 10000 * kb + 5) / 10;
            Tz = st->base + 2 * (m > med ? m : med);
        }
        for (u32 i = 0; i < 32; i++) st->Tb[b * 32 + i] = (u8)(Tz > 255 ? 255 : Tz);
        for (u32 i = 0; i < PK_HB; i++) c[i] = 0;
    }
    for (u32 i = 0; i < PK_HB; i++) pk_hist[i] = 0;
}
static u32 pk_paint(const pk_state *st, u8 *img)
{
    u32 m = 0, col = st->color;
    for (u32 k = 0; k < PK_NS; k++) {
        const u16 *l = pk_list[k]; u32 n = st->n[k]; m += n;
        volatile u32 *b = (volatile u32 *)(img + (4 + k * st->sh) * PK_PITCH);     /* 1 word = 2 pixels */
        for (u32 i = 0; i < n; i++) { u32 y = l[i] / PK_W, w = y * (PK_PITCH / 4) + ((l[i] - y * PK_W) >> 1); b[w] = col; b[w + PK_PITCH / 4] = col; }
    }
    return m;
}
/* clock: CPU cycles (or always 0 if there is no clock). Returns the number of marks painted. */
static u32 pk_frame(pk_state *st, u8 *img, u32 (*clock)(void))
{
    u32 t0 = clock(), done = 0;
    do {
        pk_slice(st, img, st->next);
        done++; st->slices++;
        if (++st->next >= PK_NS) { st->next = 0; pk_round(st); }
    } while (done < PK_NS && (st->budget ? clock() - t0 < st->budget : done < PK_BLIND));
    st->tan = clock() - t0;
    return pk_paint(st, img);
}
#endif
