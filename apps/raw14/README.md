# RAW14: 14-bit RAW (Classic Lantern D3300 app, experimental)

The D3300 only offers 12-bit RAW. With this app you choose in the camera's own menu between 12 bits, as always, and **14 bits
with lossless compression**. It applies to photos whose image quality includes RAW. The files are normal NEFs. LibRaw opens
them; other programs have not been tried.

<img src="../../docs/images/raw14-menu.jpg" width="450" alt="The page that the app adds to the SHOOTING MENU, in Spanish: 12 bits, or 14 bits without loss">

*The page in the menu of a D3300 set to Spanish.*

**Is it worth it?** Only at low ISO, and only in the deep shadows. Measured on one camera, same scene, smooth areas:

| | Noise with 14 bits compared to 12 |
|---|---|
| ISO 100, almost black | 10–28 % less |
| ISO 100, dark shadows | 7–11 % less |
| ISO 100, lower mid-tones | 3–5 % less |
| ISO 100, everything brighter | up to 2 % less |
| ISO 800 and above | no visible difference expected (calculated from the noise of real photos) |

## Install

It is in the `card` folder but it is **not loaded by default**. In `APPS/APPS.TXT`, delete the `#` in front of `RAW14`.
Then load the apps as always: hold **i** for about 3 seconds, or open MENU → SETUP MENU → Image comment. It works from
that moment until you turn the camera off. Focus peaking can be loaded at the same time.

## Choose 12 or 14 bits

MENU → SHOOTING MENU → **NEF (RAW) recording**, after Image size. The entry is there only while the app is loaded.

| Option | What you get |
|---|---|
| **12-bit** | What the camera always does: 12 bits, lossy compression, normal speed. Better for bursts. |
| **14-bit, lossless** | 14 bits, nothing lost in the compression. Bigger files and slower bursts. |

The choice applies from the next photo. The app writes it on the card 1.5 seconds later and uses it again the next time you load
the apps. The texts are in Spanish if the camera is in Spanish, and in English in any other language.

The box on the right of the entry, where the camera shows the current value, stays empty. Open the page to see it.

## RAW14.TXT

| Contents | Meaning |
|---|---|
| `14` | Starts with 14 bits, lossless. This is what the `card` folder has. Any other text, or no file, does the same. |
| `12` | Starts with 12 bits, as the camera always does |
| `14 LOSSY` | 14 bits with the lossy compression the camera always uses. The menu still says "lossless". |
| `OFF` | Changes nothing and adds nothing to the menu. It only checks and writes the log. |

The menu writes `12` or `14` here for you.

**If you used version 1.0:** `ON` without `LOSSLESS` used to mean lossy compression. Now it is lossless; write `14 LOSSY` to
get the old one.

## What changes with 14 bits

- **Bigger files:** lossless files were 24–29 MB up to ISO 800 and up to 45 MB at ISO 25600.
- **Slower continuous shooting:** about 2.7 photos per second in the test at 1/640. Reading the sensor takes longer with 14
  bits, and the app does not let the next photo start until the previous one has been read.
- Photos in JPEG only and videos are not changed.
- The menu page is borrowed from Color space. Your color space is not changed.

## Tested and not tested

On one D3300 with firmware 1.02:

- **Version 1.2:** 9 photos without errors: from Live View, then through the viewfinder, and a burst of 5. The published file
  differs from the one tested only in the version text. The exact fault it corrects did not come up in that test: it is
  reproduced in the emulator, where 1.1 fails and 1.2 does not.
- **Version 1.1, the menu:** changed the bits three times without errors. The photo taken with each option had the right
  format (12 bits lossy, 14 bits lossless), both at ISO 1600. The texts are right in Spanish and English.
- **Version 1.0, lossless:** 6 photos, including ISO 6400 and above, and a video in between, without errors.
- **Before 1.0, lossless:** 11 photos in two bursts without errors; the 5 files examined were complete.
- **First builds, lossy compression:** RAW+JPEG, Live View, flash, 1/4000 s and 2 s.
- **Not tested:** the menu in other languages, RAW+JPEG with lossless, long bursts until the memory is full, long exposure noise reduction, and
  any other D3300.

**Avoid ISO 25600 (Hi 1).** Noise compresses badly: one photo used about 43 of the 48 MB the camera reserves. If a photo did not
fit, the camera would switch to a format that has no valid tag with 14 bits. We do not know what that file would be like.

Try it with photos you can afford to lose. If something goes wrong, turn the camera off (remove the battery if needed):
everything the app changes is in RAM.

## If you see "Press shutter release button again"

**Version 1.1 and earlier** could show it on every photo once Live View had been used. The photos were complete, but the
protection between photos in quick succession stopped working too. Version 1.2 corrects it: replace `APPS/RAW14/RAW14.BIN`.

With 1.2 it should not happen. Without turning the camera off, open MENU → SETUP MENU → Image comment and open an issue with
`LOGS/RAW14.TXT` and `LOGS/RAW14.BIN` (times of each step of the sensor; no images). Say which ISO and shutter speed you used.

## Build

```
python3 sdk/mkapp.py RAW14.BIN apps/raw14/raw14.c --base 0x124F4800 --opt=-Os
```

How it works: [docs/TECHNICAL.md](../../docs/TECHNICAL.md#raw14-app-appsraw14).
