/* Classic Lantern loader for the Nikon D3300, firmware 1.02: the only code written to the camera's flash.
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later. */
/* It runs when the i button is held for 3 seconds in the information screen or in Live View, or when the
   "Image comment" menu is opened. It does nothing at power-on. It has no variables: it runs from flash, and its
   state is kept in a spare RAM area that the camera restores at every power-on (see sdk/d3300.h). */
#include "d3300.h"

#define APP_PATH "/sd0/D3300MOD/D3300APP.BIN"
#define PK_PATH  "/sd0/PEAKING.BIN"
#define EV_I     0x15                                          /* event number of the i button */

/* Original methods whose pointers the patch replaces */
#define fw_comment_open FN(int, 0x90073327, void *)            /* Image comment menu: open */
#define fw_info_key     FN(int, 0x901fc159, void *, u32, void *)   /* information screen: key pressed */
#define fw_lv_key       FN(int, 0x90052445, void *, u32, void *)   /* Live View screen: key pressed */

static u32 crc32(const u8 *p, u32 n)
{
    u32 c = ~0u;
    while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & -(c & 1)); }
    return ~c;
}
/* Reads D3300MOD/D3300APP.BIN (or, as in the first test builds, PEAKING.BIN in the root), checks it and runs it.
   Any doubt = do nothing. Returns 1 if it was run. */
static int load(u32 from)
{
    const char *id = "PKB1D3300102";
    u8 *b = (u8 *)PKG_ADDR;
    const struct cl_package *h = (const struct cl_package *)b;
    if (*SPARE_MARK != MARK_FREE) return 0;                  /* already loading */
    *SPARE_MARK = MARK_USED;
    int ok = 0, n = cl_read_file(APP_PATH, PKG_MAX, b);
    if (n <= (int)sizeof *h) n = cl_read_file(PK_PATH, PKG_MAX, b);
    if (n <= (int)sizeof *h || n > PKG_MAX) goto out;
    for (int i = 0; i < 12; i++) if (b[i] != (u8)id[i]) goto out;
    if (h->size != (u32)n || crc32(b + PKG_CRC_FROM, (u32)n - PKG_CRC_FROM) != h->crc) goto out;
    u32 e = h->entry - PKG_ADDR;
    if (e < sizeof *h || e >= (u32)n) goto out;
    cache_sync(PKG_ADDR, (u32)n);
    ((int (*)(u32))h->entry)(from);
    ok = 1;
out:
    *SPARE_MARK = MARK_FREE;
    return ok;
}
static int btn_down(u32 i)
{
    u32 o = BTN_OBJ(i);
    return o >= 0x10000000 && o < 0x12000000 && !(o & 3) && *(volatile u32 *)(o + 4) == 1;
}
/* Watcher task: 3 seconds with ONLY the i button pressed. It has to be released before trying again. */
static void watch(int c, void *x)
{
    (void)c; (void)x;
    for (u32 held = 0;;) {
        tk_dly_tsk(100);
        if (!btn_down(BTN_I)) { held = 0; continue; }
        for (u32 i = 0; i < 24; i++) if (i != BTN_I && i != 8 && i != 9 && btn_down(i)) held = 1000;
        if (held < 1000 && ++held == 29) { load(FROM_BUTTON); held = 1000; }
    }
}
static const u32 watch_ct[13] = { 0, 0x80000041, (u32)watch, 100, 0x2000, 0, 0, 0, 0, 0, 0x52414F43, 0x00414752, 1 };
/* Creates the watcher the first time the i button is pressed. Does nothing after that. */
static void arm(u32 ev)
{
    if (ev != EV_I || *WATCH_WORD != WATCH_FREE) return;
    *WATCH_WORD = WATCH_MARK;
    int id = tk_cre_tsk(watch_ct);
    if (id > 0) tk_sta_tsk(id, 0);
}
/* Replace the "key pressed" method of the two screens: always the original first. */
__attribute__((used)) int info_key(void *self, u32 ev, void *p) { int r = fw_info_key(self, ev, p); arm(ev); return r; }
__attribute__((used)) int lv_key(void *self, u32 ev, void *p)   { int r = fw_lv_key(self, ev, p);   arm(ev); return r; }

/* Replaces the "open" method of the Image comment menu: always the original first, then load. */
__attribute__((section(".text.entry"), used)) int loader_open(void *self)
{
    int r = fw_comment_open(self);
    load(FROM_MENU);
    return r;
}
