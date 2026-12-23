# RAW14: 14-bit RAW (Classic Lantern D3300 app, experimental)

The D3300 only offers 12-bit RAW. With this app, photos whose image quality includes RAW are recorded with **14
bits** and, if you want, with **lossless compression**. The files are normal NEFs. LibRaw opens them; other programs have
not been tried.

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

## RAW14.TXT

| Contents | Meaning |
|---|---|
| `ON LOSSLESS` | 14 bits, lossless compression. This is what the `card` folder has. |
| `ON` or no file | 14 bits, with the lossy compression the camera always uses |
| `OFF` | Changes nothing. It only checks and writes the log. |

## What changes when you use it

- **Bigger files:** lossless files were 24–29 MB up to ISO 800 and up to 45 MB at ISO 25600.
- **Slower continuous shooting:** about 2.7 photos per second in the test at 1/640. Reading the sensor takes longer with 14
  bits, and the app does not let the next photo start until the previous one has been read.
- Photos in JPEG only and videos are not changed.

## Tested and not tested

On one D3300 with firmware 1.02:

- **Final code, lossless:** 6 photos, including ISO 6400 and above, and a video in between, without errors. The published
  file differs from the one tested only in the version text.
- **Previous build, lossless:** 11 photos in two bursts without errors; the 5 files examined were complete.
- **First builds, lossy compression:** RAW+JPEG, Live View, flash, 1/4000 s and 2 s.
- **Not tested:** RAW+JPEG and Live View with lossless, long bursts until the memory is full, long exposure noise reduction, and
  any other D3300.

**Avoid ISO 25600 (Hi 1).** Noise compresses badly: one photo used about 43 of the 48 MB the camera reserves. If a photo did not
fit, the camera would switch to a format that has no valid tag with 14 bits. We do not know what that file would be like.

Try it with photos you can afford to lose. If something goes wrong, turn the camera off (remove the battery if needed):
everything the app changes is in RAM.

## If you see "Press shutter release button again"

It should not happen. Without turning the camera off, open MENU → SETUP MENU → Image comment and open an issue with
`LOGS/RAW14.TXT` and `LOGS/RAW14.BIN` (times of each step of the sensor; no images). Say which ISO and shutter speed you used.

## Build

```
python3 sdk/mkapp.py RAW14.BIN apps/raw14/raw14.c
```

How it works: [docs/TECHNICAL.md](../../docs/TECHNICAL.md#raw14-app-appsraw14).
