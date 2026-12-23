/* Classic Lantern D3300 app SDK: firmware functions, addresses and app format (Nikon D3300, firmware 1.02).
   Copyright (C) 2026 Classic Lantern contributors. GPL-3.0-or-later.
   Addresses are only valid for firmware 1.02. See docs/APPS.md and docs/TECHNICAL.md. */
#ifndef CL_D3300_H
#define CL_D3300_H
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#define FN(ret, addr, ...) ((ret (*)(__VA_ARGS__))(addr))

/* --- Card files. Paths: "/sd0/FOLDER/FILE.EXT", 8.3 names. Both return the number of bytes, 0 or less on error. --- */
#define cl_read_file   FN(int, 0x902b7cd3, const char *path, u32 max, void *buf)
#define cl_write_file  FN(int, 0x902b764b, const char *path, u32 len, const void *buf)   /* creates or replaces */

/* --- Kernel (T-Kernel, ARM code in RAM) --- */
#define tk_cre_tsk     FN(int, 0x10039530, const void *)   /* 13 words, see docs/APPS.md; returns the task id */
#define tk_sta_tsk     FN(int, 0x10039a04, int, int)
#define tk_dly_tsk     FN(int, 0x10039a8c, u32)            /* sleep, milliseconds. By its place in the kernel's call
                                                              table it is really tk_slp_tsk: a wake-up ends it early */
#define tk_wai_sem_ADDR 0x10039c00

/* --- Free RAM. Nothing in the firmware refers to 0x124AC980-0x124FFFFF ---
   0x124C0000  launcher (the package the loader reads), up to 16 KB
   0x124C4000  temporary buffer for reading files, 112 KB
   0x124E0000  apps, 124 KB in total
   0x124FF000  table of running apps
   0x12500000  the system's page tables: DO NOT TOUCH */
#define PKG_ADDR   0x124C0000
#define PKG_MAX    0x20000
#define TMP_ADDR   0x124C4000
#define TMP_MAX    0x1C000
#define APP_ADDR   0x124E0000
#define APP_END    0x124FF000
#define TABLE_ADDR 0x124FF000

/* --- A graphics function the firmware never calls. The camera copies it to RAM again at every power-on, so
   it is a safe place for flags and one jump that must disappear when the camera is turned off.
   +0x00 jump used by focus peaking, +0x10 loader busy, +0x20 app table valid, +0x24 button watcher created --- */
#define SPARE_FN    0x10099714
#define SPARE_JUMP  ((volatile u32 *)SPARE_FN)
#define SPARE_MARK  ((volatile u32 *)(SPARE_FN + 0x10))
#define MARK_FREE   0xE5940008u     /* original contents */
#define MARK_USED   0x4E4F4B50u
#define ACTIVE_WORD ((volatile u32 *)(SPARE_FN + 0x20))
#define ACTIVE_FREE 0xE58D2000u     /* original contents */
#define ACTIVE_MARK 0x4C41554Eu
#define WATCH_WORD  ((volatile u32 *)(SPARE_FN + 0x24))
#define WATCH_FREE  0xE28D300Cu     /* original contents */
#define WATCH_MARK  0x48435457u

/* --- Package run by the loader (D3300MOD/D3300APP.BIN): 32-byte header, loaded at PKG_ADDR --- */
struct cl_package {
    char magic[4];   /* "PKB1" */
    char fw[8];      /* "D3300102" */
    u32 crc;         /* CRC-32 of everything after this field */
    u32 size;        /* size of the whole file */
    u32 entry;       /* address of int entry(u32 from) (Thumb: bit 0 = 1) */
    u32 zero[2];
};
#define PKG_CRC_FROM 16
#define FROM_BUTTON 0x4F544F42u     /* entry argument: started with the i button ... */
#define FROM_MENU   0x554E454Du     /* ... or by opening the Image comment menu */

/* --- App run by the launcher (APPS/NAME/NAME.BIN): 48-byte header, loaded at its own fixed address --- */
struct cl_app {
    char magic[4];                    /* "MOD1" */
    char fw[8];                       /* "D3300102" */
    u32 crc;                          /* CRC-32 from byte 16 to the end */
    u32 size;                         /* size of the file */
    u32 addr;                         /* load address, inside APP_ADDR..APP_END */
    u32 mem;                          /* RAM it needs, variables included */
    int  (*start)(const char *dir);   /* dir = the app's folder, ending in '/'. Return 1 to stay running */
    void (*menu)(const char *dir);    /* called every later time the Image comment menu is opened */
    char name[12];
};
/* mkapp.py fills in crc, size, addr and mem. Use it once, before any function of the app. */
#define CL_APP(NAME, START, MENU) \
    struct cl_app cl_head __attribute__((section(".head"), used)) = { .magic = "MOD1", .fw = {'D','3','3','0','0','1','0','2'}, .start = START, .menu = MENU, .name = NAME }

/* --- Display controller. Output d: 1 = rear screen. Layer l: 0 = Live View image, 1 = interface, 2-3 = overlays --- */
#define DISP_GEO(d,l)  ((volatile u32 *)(0x1031aa80 + (d)*0xb0 + (l)*0x2c))   /* [2] width, [3] height, [9] bytes per row */
#define DISP_FMT(d,l)  (*(volatile u32 *)((l) < 2 ? 0x1031b08c + (d)*0x68 + (l)*0x34 : 0x1031b15c + (d)*0x68 + ((l)-2)*0x34 ))
/* When a new image is handed to the display, tk_wai_sem is called with these return addresses */
#define RET_LOCK   0x9003a83bu
#define RET_SETBUF 0x9003be47u

/* --- Controls: 62 entries of 8 bytes, the first word points to the object.
   Object: +4 state (1 = pressed), +0x10 number --- */
#define BTN_OBJ(i) (*(volatile u32 *)(0x1012b908 + (i) * 8))
#define BTN_I 10

/* Makes freshly written code visible to both CPU cores (Cortex-A9, 32-byte lines) */
static inline void cache_sync(u32 a, u32 n)
{
    u32 e = a + n, p;
    for (p = a & ~31u; p < e; p += 32)
        __asm__ volatile("mcr p15,0,%0,c7,c11,1" :: "r"(p)); /* clean data */
    __asm__ volatile("dsb" ::: "memory");
    __asm__ volatile("mcr p15,0,%0,c7,c1,0" :: "r"(0));      /* invalidate instructions, both cores */
    __asm__ volatile("mcr p15,0,%0,c7,c1,6" :: "r"(0));      /* invalidate branch prediction */
    __asm__ volatile("dsb\n isb" ::: "memory");
}
#endif
