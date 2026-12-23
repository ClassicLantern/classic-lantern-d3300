# Classic Lantern D3300: technical notes

How the firmware modification and its loader work. For writing apps see [APPS.md](APPS.md).

Firmware 1.02. The B block runs on an ARM Cortex-A9 with two cores (EXPEED 4), from NOR flash at
`0x90020000`. The kernel is T-Kernel, copied to RAM at power-on. Addresses are CPU addresses. Names of
firmware functions are ours unless they come from the firmware's own class names.

**How sure we are.** "Camera" = seen on a real D3300. Everything else comes from reading or emulating the
firmware.

## Firmware patch (620 bytes)

| Address | Change |
|---|---|
| `0x9152CACC` | "Image comment" menu (`CMENUSetUpCommentView`), method *open*: `0x90073327` → `loader_open` |
| `0x915191D8` | information screen (`CSTBLInfoView`), method +0x44 *key pressed*: `0x901FC159` → `info_key` |
| `0x91516894` | Live View screen (`CSTBLLVView`), method +0x44 *key pressed*: `0x90052445` → `lv_key` |
| `0x916CFEE0`–`0x916D0183` | the loader (676 bytes), in an area that is all zeros up to the end of the block |
| end of block B | CRC-16 (0x1021) of block B |

`loader/make_patch.py` rebuilds the patch from source; it needs the NikonHacker XOR tables, which are not
included here. No code of the camera is replaced: only three pointers in method tables.

## Loader (`loader/loader.c`)

- Each replaced method calls the original first, always, and returns its result.
- The buttons are 62 objects; table at `0x1012B908`, 8 bytes per entry, first word = object. Object: +4
  state (1 = pressed), +0x10 number. The i button is number 10 and reaches the screens as event 0x15
  (camera).
- The first time a screen gets event 0x15, the loader creates one task. The task looks at the buttons every
  100 ms. After 29 checks in a row (about 3 s) with only the i button pressed, it loads the package.
  The button has to be released before another attempt.
- Why two screens: in Live View the information screen does not receive the button (camera).
- Why not the general button code, as on the D600: if the hook failed there, all buttons could stop
  working, and with them the way to the firmware update menu.
- Loading: reads `/sd0/D3300MOD/D3300APP.BIN` (or `/sd0/PEAKING.BIN`) to `0x124C0000`, checks size, header
  and CRC-32, synchronises the caches and calls `entry(from)`. `from` tells the launcher whether it was the
  button or the menu.
- The loader has no variables. Its state is kept in words of `0x10099714`, a graphics function that nothing
  calls; it is copied again from flash at every power-on, which clears the state.

## Memory

- `0x124AC980`–`0x124FFFFF` is not used by the firmware: its data ends at `0x124AC980`, the page tables start
  at `0x12500000` and the kernel only manages `0x12600000`–`0x12AFFFFF`. Used by apps (camera).
- `0x12B00000`–`0x2DCFFFFF`, the image memory, is mapped uncached.
- After writing code: clean the data cache (`c7,c11,1`), invalidate instructions and branch prediction in
  both cores (`c7,c1,0` and `c7,c1,6`).

## Card

- `readFile(path, max, buffer)` `0x902B7CD3` and `writeFile(path, length, buffer)` `0x902B764B` (camera). They
  turn `/sd0/` into `A:\`.
- On FAT12/16/32 the camera only accepts 8.3 names. Its exFAT code accepts long names.

## Display and Live View

- Output 1 = rear screen; layer 0 = Live View, layer 1 = interface (camera).
- Live View: 640×426, 1280 bytes per row, bytes `Y0 Y1 Cb Cr`, 8 buffers from `0x267B9200`, `0x9AE00` apart
  (camera). Format word `0xFF000003`; only the low 24 bits are the format.
- Each new image is handed over by `0x9003BE12(output, layer, address, cookie)`. It first waits for a
  semaphore with `tk_wai_sem` (`0x10039C00`, in RAM).

## Focus peaking app (`apps/peaking`)

- **Hook:** the first instruction of `tk_wai_sem` is replaced by a jump. Only when the return addresses are
  `0x9003A83B` and `0x9003BE47` (the function above) is the image painted, before it is shown. Every other
  call continues as in the original.
- **Checks before painting:** output 1, layer 0, format 3, 640 wide, 1280 bytes per row, address inside the
  image memory, and at least 4 images in a row without a long pause.
- **Algorithm** ([peak.h](../apps/peaking/peak.h)): the same as on the D600. Edge-width criterion on the luma,
  even rows only, 2×2 marks. Threshold T = base + 2·max(global median, strength·zone noise), with base
  12/9/6/4 for levels 0/1/2/3. On a real Live View image it marked exactly the same pixels as the D600
  version at the four levels.
- **Speed:** the image is uncached, so each slice is copied in bursts of 32 bytes to normal RAM first.
- The kernel call named `tk_dly_tsk` in the SDK (`0x10039A8C`) is, judging by its place in the call table, T-Kernel's
  `tk_slp_tsk`: it also sleeps for the given milliseconds, but a wake-up would end it early. By the same reading
  `0x1003A2E4` is `tk_dly_tsk` and `0x1003A2C4` is `tk_get_otm` (milliseconds since start). Not used, not tested.
- **Known issue:** the measurement of the CPU clock gives 0 on the camera, so the time budget is not used and
  the app analyses 3 of the 8 slices per image.

## Tests

See [../tests/README.md](../tests/README.md).
