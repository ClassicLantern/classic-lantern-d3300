/* Small helpers for apps: text buffer, joining strings, saving a log.
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later. */
#ifndef CL_LIB_H
#define CL_LIB_H
void *memset(void *d, int c, unsigned n) { u8 *p = d; while (n--) *p++ = (u8)c; return d; }
void *memcpy(void *d, const void *s, unsigned n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }
static char lib_buf[2048] __attribute__((aligned(32))), *lib_p;
static inline void t_new(void) { lib_p = lib_buf; }
static inline void t_str(const char *s) { while (*s && lib_p < lib_buf + sizeof lib_buf - 1) *lib_p++ = *s++; }
static inline void t_hex(u32 v) { char b[9]; for (int i = 0; i < 8; i++) b[i] = "0123456789ABCDEF"[(v >> (28 - 4 * i)) & 15]; b[8] = 0; t_str(b); }
static inline void t_dec(u32 v) { char b[11]; int i = 10; b[10] = 0; do { b[--i] = (char)('0' + v % 10); v /= 10; } while (v); t_str(b + i); }
static inline void t_nl(void) { t_str("\r\n"); }
/* Joins two strings into d (at most n bytes). Returns 0 if they do not fit. */
static inline int s_join(char *d, u32 n, const char *a, const char *b)
{
    u32 i = 0;
    for (; *a; a++) { if (i + 1 >= n) return 0; d[i++] = *a; }
    for (; *b; b++) { if (i + 1 >= n) return 0; d[i++] = *b; }
    d[i] = 0; return 1;
}
/* Saves the text buffer in the LOGS folder or, if that fails (no such folder), in the root of the card. */
static inline void t_save(const char *name)
{
    char p[48]; u32 n = (u32)(lib_p - lib_buf);
    if (s_join(p, sizeof p, "/sd0/LOGS/", name) && cl_write_file(p, n, lib_buf) == (int)n) return;
    if (s_join(p, sizeof p, "/sd0/", name)) cl_write_file(p, n, lib_buf);
}
#endif
