# Classic Lantern D3300

A firmware modification for the **Nikon D3300 (firmware 1.02)** that lets the camera run apps
from the memory card, in the spirit of Magic Lantern. You flash it once; after that, new apps and
new versions of apps are just files you copy to the card. No more flashing.

> **Classic Lantern is an independent project.** It is inspired by
> [Magic Lantern](https://www.magiclantern.fm/) (Canon), WonderLantern (Nikon Z) and the
> [NikonHacker](https://nikonhacker.com/) community, but it is not affiliated with any of them,
> and it is not affiliated with, endorsed or supported by Nikon.

## The Classic Lantern family

Classic Lantern is one project for different Nikon DSLRs, with one goal: letting them run apps from the
memory card, starting with focus peaking for manual lenses. Each camera has its own repository:

| Camera | Firmware | Repository |
|---|---|---|
| Nikon D600 | C 1.04 | [classic-lantern-d600](https://github.com/ClassicLantern/classic-lantern-d600) |
| Nikon D3300 | 1.02 | this repository |
| Nikon D700 | A 1.04 / B 1.03 | [classic-lantern-d700](https://github.com/ClassicLantern/classic-lantern-d700) |

They share the idea of apps on the card and the focus peaking algorithm. **Their files are not
interchangeable:** each camera has a different processor or firmware. Never flash or load the files of one
camera on another.

## How it works

- The camera powers on and behaves exactly like stock. Nothing is loaded and the card is not read.
- In Live View or in the information screen, hold **only** the **i** button for about 3 seconds:
  Classic Lantern loads the apps in the `APPS` folder of the card and runs them.
- Apps stay active until you turn the camera off.
- This repository contains no Nikon firmware, original or modified. The patcher applies the
  changes on your own computer to the official file you download from Nikon.

## Apps

| App | What it does |
|---|---|
| [Launcher](apps/launcher/launcher.c) | Loads the apps in the `APPS` folder. Installed by default. |
| [Focus peaking](apps/peaking/README.md) | Marks in-focus edges in Live View, in the color you choose, with automatic low-light noise filtering. |
| [RAW14](apps/raw14/README.md) | **Experimental.** 14-bit RAW, with optional lossless compression. It helps in the deep shadows at low ISO. On the card, but not loaded by default. |
| [Hello](apps/hello/hello.c) | Minimal example for developers: writes a text file. Not installed by default. |

Ready-to-copy binaries of the launcher, focus peaking and RAW14 are in the [card](card) folder.
Writing your own app: see [docs/APPS.md](docs/APPS.md).

## Tested on a real camera

What has been checked on a real Nikon D3300 (firmware 1.02), and what has not. The unedited log
files written by the camera are in [docs/camera-tests](docs/camera-tests).

- **Firmware patch:** flashed on the camera. It powers on, and holding the i button loads the apps.
- **Launcher:** starts focus peaking from the card.
- **Focus peaking:** the marks show in Live View and follow the focused area. They are not
  recorded in the video. This was checked with the test builds that led to this version.
- **RAW14 (experimental):** 14-bit photos, single and in short bursts, at low and high ISO. Its own page says exactly
  [what was tested and what was not](apps/raw14/README.md#tested-and-not-tested).
- **Not checked yet on the camera:** the long press right after power-on without entering Live View
  (with a test build it worked in the information screen), the time it takes per image, HDMI output, behaviour after
  the camera goes to standby, the `hello` example and cards formatted as exFAT. These work in the
  emulator tests or are simply unknown.

It has been tested on **one** camera so far. If you try it on yours, please open an issue with
your `LOGS` folder, whether it works or not.

## Risks: read this first

Classic Lantern patches the camera firmware (620 bytes). The new code runs when you press a
button in the information screen or in Live View, and when you open the "Image comment" menu. It
does not run at power-on. It was tested in an emulator with the real patched code and on one D3300,
but:

- **There is no known home recovery if the camera stops starting up.** An interrupted update, or a
  mistake in the patch, could leave the camera unusable without a service repair. This has not
  happened in testing, but it is the main risk.
- Do not let the battery run out and do not open the card door during the update.
- Apps run inside the camera's own software. A faulty app can freeze the camera until you turn it
  off (removing the battery if needed); because nothing loads at power-on, the camera then starts
  normally.
- No warranty of any kind. Nikon does not support this.

Use a fully charged battery and keep a copy of the official `D3300_0102.bin`.

## What you need

- A Nikon D3300 with firmware **1.02**: MENU → SETUP MENU (wrench) → Firmware version.
- The official firmware file `D3300_0102.bin`, version 1.02, from Nikon's download center. Do not
  rename or edit it.
- Python 3 on your computer (no extra packages).
- From this repository (green **Code** button → **Download ZIP**, or the Releases page): the
  `patcher` folder and the `card` folder.

## 1. Patch the firmware (on your computer)

```
python3 cl_patch.py D3300_0102.bin d3300_102_loader_v1.json
```

The patcher checks that your file is exactly the official 1.02 (size and SHA-256), applies the
changes and checks that the result is exactly the tested build. It writes
`patched/D3300_0102.bin`. If either check fails, it writes nothing.

Expected SHA-256 of the result:
`76a937439133b0d118b59e4a33464fe51f16b0b74d49cd4a5d7c5d93cda268dc`

## 2. Flash it (on the camera, once)

1. Charge the battery fully.
2. Copy `patched/D3300_0102.bin` to the **root** of the card as `D3300_0102.bin`.
3. MENU → SETUP MENU → Firmware version, and start the update.
4. Wait until the screen says the update is complete. Do not touch anything or open the card door.
5. Turn the camera off.
6. Delete `D3300_0102.bin` from the card.

The firmware version still reads 1.02.

## 3. Install the apps (on the card)

Copy the contents of the `card` folder of this repository to the **root** of the card:

```
D3300MOD/D3300APP.BIN      the launcher (Classic Lantern runs this file; do not move it)
APPS/APPS.TXT              the apps to load: one folder name per line
APPS/PEAKING/PEAKING.BIN   focus peaking: each app in its own folder,
APPS/PEAKING/PEAKING.TXT   with the program named like the folder, plus its own files
APPS/RAW14/                14-bit RAW, experimental: not loaded unless you enable it in APPS.TXT
LOGS/                      the apps write their logs here
```

- **Add an app:** copy its folder into `APPS` and add its name to `APPS/APPS.TXT`.
  **Disable it:** put a `#` in front of its name.
- Folder names: 1–8 letters, digits, `_` or `-`. Up to 8 apps.
- `LOGS/LAUNCHER.TXT` shows what was loaded. Checksums are in `card/SHA256SUMS.txt`.
- Formatting the card deletes these files: copy them again afterwards.

## 4. Run it

1. Turn the camera on normally.
2. In Live View or in the information screen, hold **only** the **i** button for about 3 seconds.
   The i button also does its usual job, so the quick settings may open: close them.
3. Use the apps (for focus peaking: press **Lv**).

- Holding another button at the same time cancels the long press.
- Once the apps are running, later long presses do nothing, so you cannot switch them off by
  accident.
- **To switch focus peaking off or on:** MENU → SETUP MENU → Image comment. Opening it also writes
  the log, and switching on reads `PEAKING.TXT` again. If no app is loaded yet, opening this menu
  loads them, like the i button.
- After turning the camera on, the first long press only counts in Live View or in the information
  screen, not in the menus or in playback.

## Going back to the official firmware

Flash the unmodified `D3300_0102.bin` from Nikon with the same steps as in section 2.

## Differences from Classic Lantern D600

| | D600 | D3300 |
|---|---|---|
| Button | zoom-out (ISO), loads on release | i, loads after 3 seconds |
| Later long presses | passed to the apps | ignored |
| Finding apps | every folder in `APPS` | the folders listed in `APPS/APPS.TXT` |
| Peaking color | red | 7 colors |
| App files | not interchangeable: different processor and firmware | |

## For developers

- [docs/APPS.md](docs/APPS.md): how to write and build an app.
- [docs/TECHNICAL.md](docs/TECHNICAL.md): how the firmware modification works.
- [tests/README.md](tests/README.md): emulator and PC tests.

## Credits

- [nikon-firmware-tools](https://github.com/simeonpilgrim/nikon-firmware-tools) (Simeon Pilgrim) and
  [NikonHacker](https://nikonhacker.com/) for the firmware format and Nikon Patch.
- [nikon-d3300-firmware-tools](https://github.com/iampaulc/nikon-d3300-firmware-tools) for the
  decompilation of the 1.02 firmware, used to find the functions documented here.
- [Unicorn](https://www.unicorn-engine.org/) and [Capstone](https://www.capstone-engine.org/) for the
  emulator and the disassembler.
- Magic Lantern and WonderLantern for showing the way.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE). Nikon, D3300 and other names are trademarks of their
respective owners.
