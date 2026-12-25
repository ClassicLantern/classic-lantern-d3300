# Writing apps for Classic Lantern D3300

An app is a small program written in C that the launcher reads from the card and runs inside the
camera. Start from the example in [apps/hello/hello.c](../apps/hello/hello.c).

Everything here is for the Nikon D3300 with firmware **1.02** only. Firmware addresses are different
in any other version, and apps for the D600 do not work here (different processor).

## Toolchain

`arm-none-eabi-gcc` and binutils in `PATH`, and Python 3.

```
python3 sdk/mkapp.py HELLO.BIN apps/hello/hello.c
```

Put it on the card as `APPS/HELLO/HELLO.BIN` (folder and program with the same name, 1–8 letters,
digits, `_` or `-`) and add a line `HELLO` to `APPS/APPS.TXT`. `./build_all.sh` rebuilds everything and
refreshes the `card` folder.

## The app

```c
#include "d3300.h"
#include "lib.h"

static int start(const char *dir);      /* loading. dir = "/sd0/APPS/HELLO/". Return 1 to stay in memory */
static void menu(const char *dir);      /* every later time the Image comment menu is opened */
CL_APP("HELLO", start, menu);           /* must come before any function */
```

- After a long press of the i button, `start` runs in the loader's own task (8 KB stack). When the
  apps are loaded from the Image comment menu, `start` runs in the menu's task. `menu` always does.
- Return within a second or so. Card access and short sleeps (`tk_dly_tsk`) are fine; endless loops are
  not. For continuous work create your own task, as focus peaking does.
- Later long presses of the i button are ignored: they never reach the apps.
- If `start` does not return 1, the launcher treats the app as not running. Do not leave hooks or tasks
  behind in that case.

## Memory

- An app is linked at a fixed address inside `0x124E0000`–`0x124FEFFF` (124 KB for all apps). Two apps
  can only run together if they do not overlap; the launcher refuses the second one.
- Focus peaking uses `0x124E0000`–`0x124F445F`. `mkapp.py` places apps at `0x124F8000` by default (28 KB
  free); choose another address with `--base`.
- RAW14 uses `0x124F4800`–`0x124FE8FF`, so an app built without `--base` cannot be loaded together with it. With focus peaking
  and RAW14 loaded there is no useful space left: turn one of them off to try your own app.
- The memory is not freed until the camera is turned off. Global variables start at zero.
- Build without floating point: `mkapp.py` uses `-mgeneral-regs-only`.

## Tasks

`tk_cre_tsk` takes 13 words. The ones used here, copied from how the firmware creates its own tasks:

| Word | Value |
|---|---|
| 1 | attributes, `0x80000041` |
| 2 | function (Thumb: bit 0 = 1) |
| 3 | priority; 100 is low |
| 4 | stack size in bytes |
| 10, 11 | name, up to 8 characters |
| 12 | 1 |

It returns the task id; start it with `tk_sta_tsk(id, 0)`. The task function must never return.

## SDK (sdk/)

| File | What it is |
|---|---|
| `d3300.h` | Firmware functions and addresses, memory map, app and package headers. |
| `lib.h` | Text buffer (`t_str`, `t_dec`, `t_hex`), `s_join`, `t_save` (writes a log in `LOGS`). |
| `app.ld` | Linker script. |
| `mkapp.py` | Compiles, links and writes the header with the checksum. |

Card paths look like `/sd0/LOGS/HELLO.TXT`. On FAT cards the camera only sees 8.3 names.

## Formats

- **App (`MOD1`):** 48-byte header (`struct cl_app` in `d3300.h`), then code and data. CRC-32 from byte 16.
- **Package run by the loader (`PKB1`):** 32-byte header (`struct cl_package`), linked at `0x124C0000`,
  up to 128 KB. CRC-32 from byte 16. Normally it is the launcher.

## Testing

Test in the emulator first (see [tests/README.md](../tests/README.md)), then on a camera. An app that
freezes the camera is gone after turning it off, or after removing the battery.
