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

## RAW14 app (`apps/raw14`)

The firmware has complete 14-bit code for stills, but on the D3300 nothing asks for it. Two processors take part: the main one
and the *body processor* (shutter, mirror, buttons), which talk through messages and a few direct lines.

**Asking for 14 bits**

- Before each photo the body processor sends a message; bit 15 of its last word ends up at +0x24 of the photo's settings
  (0 = 12, 1 = 14). Memory, transfer and encoder follow that field. The app replaces one pointer, in the object that receives
  the message (`0x10491D88` +0x64), to set it.
- Setting `0xDD` (RAM `0x103DF7E0`) is the NEF bit depth; the app changes it with the camera's own function `0x901661C7`.
- The sensor driver (`0x1011EB0C`) always sets +0x0B to 12 bits; +0x0C is what the photo asked for. The app corrects +0x0B from a
  hook in `tk_get_otm`, which the driver's step log calls at every step.
- The buffer for 14 bits has 4016 rows, but the camera later clears 2 more rows after row 4016. The app raises that size
  (`0x103F4D6C`) to 4020 rows, as with 12 bits.

**"Press shutter release button again" (code A5)** (camera)

- The body processor waits 198 ms from the start of the reading for the line port 0x12, pin 4 ("photo read"). The driver raises it
  when a fixed timer ends: about 165 ms with 12 bits and 212 ms with 14. The photo is fine, but the error is shown.
- The app raises the line at 182 ms. The step log of the driver is at `0x10319120`: 2 letters and 16-bit milliseconds per step.
  `VD` = reading starts, `DF` = data received, `CD` = finished, `D0` = sensor off.
- **Do not follow that log by its position.** Each step is written in two parts (letters, then time) by `0x902012D4`. In Live View,
  with hundreds of steps per second, one can get in the middle of another and leave everything after it shifted by 2 bytes until
  the camera is turned off (seen in a log). Since 1.2 the app takes the letters from the call: at `tk_get_otm`, r3 − 1 is the
  position of the first letter and r1 is the second letter.
- `DF` does not tell whether the line is up: up to ISO 3200 it comes at 212 ms, from ISO 6400 at 152 ms.

**Photos in quick succession** (camera)

- A photo started while the sensor was being switched off (0.32 s after the previous one) came out broken.
- Setting `0x517` (RAM `0x103DFE5C`) is the camera's list of reasons not to shoot, the one it uses when the memory is full: low half =
  reasons, high half = mask. If any applies, port 0x14, pin 2 goes to 0. The app adds reason `0x4000` from `VD` to `D0`.
- In two bursts, the 9 photos that followed another one all started 4–10 ms after the reason was removed.

**Lossless compression** (camera)

- Setting `0x633` (RAM `0x103E0284`): 0 = none, 1 = lossless, 2 = lossy. `0xDE` is the same for counting the photos that fit.
- The files have compression tag 3 (lossless) and header `46 30`. Uncompressed 14 bits has no valid tag in this firmware.

**The page in the menu** (camera, except where it says otherwise)

The firmware still has part of a menu for the NEF bit depth, but it cannot be opened: the entry is not in any list, it has no
text and its page leads nowhere. The app fills in what is missing, all in RAM.

- **Menu rows:** table of 1212 rows at `0x90994DB4`, 5 words each: kind and flags, setting, −1, pointer to {parent row, parent
  entry}, list. A list is {entries, submenu row of each entry (halfwords), values, number of entries}. The interface reads the
  address of the table from RAM `0x103851C8` every time, so a changed copy is enough. Row 112 is the SHOOTING MENU and row 998 is
  setting `0xDD`.
- **Which entries are shown:** `0x10083F60` (in RAM) receives the entries of the menu that is about to be shown. The app adds
  `0x8000067` there.
- **Pages:** `0x9144EEFC`, 24 bytes per entry (`0x8000000` + n); +0x0C is the number of the page. Page `0x4F`, the one for the NEF
  bit depth, showed an empty screen. The app opens `0x82` (Color space) instead, which also has two options with values 0 and 1.
  The menu asks for a page with order 3 of the object at `0x1034B48C` +4.
- **Texts:** object `0x10366C2C`, UTF-16. Third method: by name (`M-0407`), used for the entries of a list. Fourth: by number (774
  = Color space), used for the title and options of a page. Language 3 is English and 4 is Spanish.
- **OK in that page** always stores setting `0xAD` (color space): the number is fixed in the code at `0x901F1124`. The app replaces
  the second method of the settings object (`0x103C92DC`, 43 methods) and turns `0xAD` into `0xDD` only while its page is open.
- **Method tables:** the words in front of a table belong to it. Copy them too, and copy every method.

## Tests

See [../tests/README.md](../tests/README.md).
