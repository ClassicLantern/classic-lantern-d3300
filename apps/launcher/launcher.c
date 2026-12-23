/* Classic Lantern D3300 app: launcher.
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.

   Installed as D3300MOD/D3300APP.BIN, the file the Classic Lantern loader runs. It loads the apps in
   the folder APPS at the root of the card, with the same layout as Classic Lantern D600:

     APPS/PEAKING/PEAKING.BIN     each app in its own folder; the program has the folder's name
     APPS/PEAKING/PEAKING.TXT     plus any files of its own
     APPS/APPS.TXT                the folders to load, one per line, in that order (# = comment)

   Without APPS.TXT it loads only PEAKING. Writes LOGS/LAUNCHER.TXT. */
#include "d3300.h"
#include "lib.h"

#define MAX_APPS 8
struct table { u32 n; struct { u32 addr, end; char dir[32]; } m[MAX_APPS]; };
#define TB ((struct table *)TABLE_ADDR)

static u32 crc32(const u8 *p, u32 n)
{
    u32 c = ~0u;
    while (n--) { c ^= *p++; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & -(c & 1)); }
    return ~c;
}
static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }

/* Folder name: 1-8 characters A-Z 0-9 _ - (the camera only sees 8.3 names on FAT32). Converts to upper case. */
static int folder_ok(char *n)
{
    int len = 0;
    for (; n[len]; len++) {
        if (n[len] >= 'a' && n[len] <= 'z') n[len] = (char)(n[len] - 32);
        char c = n[len];
        if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return 0;
    }
    return len >= 1 && len <= 8;
}

/* Loads one app. Returns the text for the log. */
static const char *run_app(const char *name)
{
    static char dir[32], path[48];
    char tail[8];
    if (!s_join(dir, sizeof dir, "/sd0/APPS/", name) || !s_join(path, sizeof path, dir, "/")) return "bad name";
    memcpy(dir, path, sizeof dir);
    for (u32 i = 0; i < TB->n; i++)
        if (same(TB->m[i].dir, dir)) { ((struct cl_app *)TB->m[i].addr)->menu(TB->m[i].dir); return "already running"; }
    char t[16];
    memcpy(tail, ".BIN", 5);
    if (!s_join(t, sizeof t, name, tail) || !s_join(path, sizeof path, dir, t)) return "bad name";
    int n = cl_read_file(path, TMP_MAX, (void *)TMP_ADDR);
    if (n <= 0) return "no NAME.BIN with the folder's name";
    const struct cl_app *h = (const struct cl_app *)TMP_ADDR;
    const char *id = "MOD1D3300102";
    if (n < (int)sizeof *h || n > TMP_MAX) return "bad size";
    for (int i = 0; i < 12; i++) if (((const char *)h)[i] != id[i]) return "not a Classic Lantern app for the D3300 1.02";
    if (h->size != (u32)n || crc32((const u8 *)h + 16, (u32)n - 16) != h->crc) return "corrupt (checksum)";
    u32 a = h->addr, e = a + h->mem;
    if ((a & 31) || a < APP_ADDR || h->mem < (u32)n || h->mem > APP_END - APP_ADDR || e > APP_END) return "address not allowed";
    if ((u32)h->start - a >= (u32)n || (u32)h->menu - a >= (u32)n) return "bad header";
    for (u32 i = 0; i < TB->n; i++) if (a < TB->m[i].end && e > TB->m[i].addr) return "its memory overlaps another app";
    if (TB->n >= MAX_APPS) return "ignored, already 8 apps";
    memcpy((void *)a, (const void *)TMP_ADDR, (u32)n);
    memset((void *)(a + (u32)n), 0, h->mem - (u32)n);
    cache_sync(a, h->mem);
    if (((struct cl_app *)a)->start(dir) != 1) return "did not start";
    memcpy(TB->m[TB->n].dir, dir, sizeof dir);
    TB->m[TB->n].addr = a; TB->m[TB->n].end = e; TB->n++;
    return "loaded";
}

int launcher_main(u32 from)
{
    static char list[1024] __attribute__((aligned(32)));
    /* The button only starts the apps. Once they run it does nothing, so they cannot be switched off by accident. */
    if (from == FROM_BUTTON && *ACTIVE_WORD == ACTIVE_MARK && TB->n) return 0;
    t_new(); t_str("Classic Lantern D3300 launcher 1.0, started from "); t_str(from == FROM_BUTTON ? "the i button" : "the Image comment menu"); t_nl();
    if (*ACTIVE_WORD != ACTIVE_MARK) {
        if (*ACTIVE_WORD != ACTIVE_FREE) { t_str("unexpected memory contents, nothing loaded"); t_nl(); t_save("LAUNCHER.TXT"); return 0; }
        memset(TB, 0, sizeof *TB); *ACTIVE_WORD = ACTIVE_MARK;
    }
    int n = cl_read_file("/sd0/APPS/APPS.TXT", sizeof list - 1, list);
    if (n <= 0 || n > (int)sizeof list - 1) { t_str("no APPS/APPS.TXT: loading PEAKING"); t_nl(); n = 7; memcpy(list, "PEAKING", 8); }
    list[n] = 0;
    for (char *p = list; *p; ) {
        char *q = p; while (*q && *q != '\r' && *q != '\n') q++;
        char *next = *q ? q + 1 : q, *e = q;
        while (*p == ' ' || *p == '\t') p++;
        while (e > p && (e[-1] == ' ' || e[-1] == '\t')) e--;
        *e = 0;
        if (*p && *p != '#') {
            if (folder_ok(p)) { t_str("APPS/"); t_str(p); t_str(": "); t_str(run_app(p)); }
            else { p[e - p > 40 ? 40 : e - p] = 0; t_str(p); t_str(": invalid folder name (1-8 letters, digits, _ -)"); }
            t_nl();
        }
        p = next;
    }
    t_str("apps running: "); t_dec(TB->n); t_nl();
    t_save("LAUNCHER.TXT");
    return 0;
}
