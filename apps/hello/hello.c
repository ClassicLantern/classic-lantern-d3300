/* Classic Lantern D3300 example app: "hello".
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.
   When the apps are loaded it writes LOGS/HELLO.TXT. Every later time the Image comment menu is opened it
   rewrites the file with a counter. It stays in memory until the camera is turned off. */
#include "d3300.h"
#include "lib.h"

static int start(const char *dir);
static void menu(const char *dir);
CL_APP("HELLO", start, menu);

static u32 count;

static void write_hello(const char *dir)
{
    t_new();
    t_str("Hello from Classic Lantern on the Nikon D3300!"); t_nl();
    t_str("folder: "); t_str(dir); t_nl();
    t_str("times called: "); t_dec(count); t_nl();
    t_save("HELLO.TXT");
}
static int start(const char *dir) { count = 1; write_hello(dir); return 1; }
static void menu(const char *dir) { count++; write_hello(dir); }
