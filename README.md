# Classic Lantern D3300

**To install it on your camera, [download this zip](https://github.com/ClassicLantern/classic-lantern-d3300/releases/latest/download/classic-lantern-d3300.zip) and follow the steps below.** You do not need to know how to
program or how to use GitHub. You need a Nikon D3300, a memory card and a computer.

> **Before you start:** this changes the software of your camera. It has been tested on **one** camera. If something goes wrong,
> the camera could stop starting up, and then only a service repair would help. Read the [risks](#risks-read-this-first). You do it at your own risk.

## How to install it, step by step

The zip has everything except the firmware (the software of the camera), which belongs to Nikon and cannot be shared here. You download it from
Nikon, for free, and a small program changes it on your computer. The same steps are in the zip, in `START-HERE.txt`.

### A. Prepare the firmware (on the computer, only once)

1. Unzip the file you downloaded.
2. Check the firmware of your D3300: MENU, SETUP MENU (the wrench), Firmware version. It has to say C 1.02. If it is older, install the official update first.
3. Download the official firmware from Nikon: <https://downloadcenter.nikonimglib.com/en/download/fw/249.html> On Windows, run the file you downloaded; on a Mac, open it. You get a folder called D3300Update with `D3300_0102.bin` inside. Do not rename it.
4. Copy `D3300_0102.bin` into the `patcher` folder of this zip.
5. Install Python 3 from <https://www.python.org/downloads/> if you do not have it.
6. Open a command window in the `patcher` folder. Windows: open the folder, click the address bar at the top, type cmd and press Enter. Mac: right-click the folder and choose New Terminal at Folder.
7. Type this and press Enter.

   ```
   Windows:       py cl_patch.py D3300_0102.bin
   Mac or Linux:  python3 cl_patch.py D3300_0102.bin
   ```

   It has to say OK. It makes a new file, `patched/D3300_0102.bin`, inside the `patcher` folder. If it says ERROR, stop: your file is not the right one.

### B. Put it in the camera (only once)

1. Charge the battery fully.
2. Copy `patched/D3300_0102.bin` to the card, outside any folder. Do not rename it. Take the one in `patched`, not the one from Nikon: they have the same name.
3. In the camera: MENU, then SETUP MENU (the wrench), then Firmware version. Accept the update.
4. Do not touch the camera until it says that it has finished.
5. Turn the camera off and delete `D3300_0102.bin` from the card.
6. Turn it on and check that all the buttons work as always. The version number does not change.

### C. Prepare the card

1. Open the `card` folder of this zip.
2. Copy everything inside it to the card, outside any folder: D3300MOD, APPS and LOGS. Copy what is inside, not the `card` folder itself.
3. If you format the card, these files are deleted: copy them again.

### D. Use it

1. Turn the camera on.
2. In Live View or in the information screen, hold **only** the **i** button for about 3 seconds. The quick settings may open: close them.
3. Press **Lv** to open Live View. The edges that are in focus are marked in color: turn the focus ring until the marks are on what you want sharp.

The apps stay on until you turn the camera off. Next time, hold the button again.

Something is not clear or does not work? [Open an issue](https://github.com/ClassicLantern/classic-lantern-d3300/issues) and tell us.

## What Classic Lantern is

A firmware modification for the **Nikon D3300 (firmware 1.02)** that lets the camera run apps
from the memory card, in the spirit of Magic Lantern. You flash it once; after that, new apps and
new versions of apps are just files you copy to the card. No more flashing.

> **Classic Lantern is an independent project.** It is inspired by
> [Magic Lantern](https://www.magiclantern.fm/) (Canon), WonderLantern (Nikon Z) and the
> [NikonHacker](https://nikonhacker.com/) community, but it is not affiliated with any of them,
> and it is not affiliated with, endorsed or supported by Nikon.

## How it works, in simple words

- **What it is:** a small change to the camera that lets it run extra programs, called *apps*, from the memory card. The main one is
  **focus peaking**: in Live View it marks what is in focus, which makes manual lenses much easier to use.
- **How it works:** when you hold the button, the camera reads the card and starts the apps. If you do not, it works as always. Focus peaking
  does not touch your photos: the marks are only on the screen.
- **Settings:** `APPS/PEAKING/PEAKING.TXT` holds a number and a color, for example `0 RED` or `2 GREEN`: `0` for fewest marks, up to `3` for most. You can change it on a computer with any text editor.
- **More apps:** on the computer, copy its folder into `APPS` and write its name in `APPS/APPS.TXT`. To turn it off, put a `#` in front of its name. You do not have to change the camera again.
- **14-bit photos:** there is also an experimental app for 14-bit RAW photos. It is on the card but turned off: read [its page](apps/raw14/README.md) before using it.
- **How apps are made:** only if you want to make your own. An app is a small program written in C. You write it on a computer, turn it into a file
  the camera understands, copy it to the card and hold the button to try it. Start from the [hello](apps/hello/hello.c) example, which only
  writes a text file, and follow [docs/APPS.md](docs/APPS.md).

## The Classic Lantern family

Classic Lantern is one project for different Nikon DSLRs, with one goal: letting them run apps from the
memory card, starting with focus peaking for manual lenses. Each camera has its own repository:

| Camera | Firmware | Repository |
|---|---|---|
| Nikon D600 | C 1.04 | [classic-lantern-d600](https://github.com/ClassicLantern/classic-lantern-d600) |
| Nikon D3300 | 1.02 | this repository |
| Nikon D700 | A 1.04 / B 1.03 | [classic-lantern-d700](https://github.com/ClassicLantern/classic-lantern-d700) |

They share the card layout, the idea of apps in folders and the focus peaking algorithm. **Their files are not
interchangeable:** each camera has a different processor or firmware. Never flash or load the files of one
camera on another.

## How it works, in more detail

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
| [RAW14](apps/raw14/README.md) | **Experimental.** Adds a page to the SHOOTING MENU to choose 12-bit or 14-bit lossless RAW. 14 bits helps in the deep shadows at low ISO. On the card, but not loaded by default. |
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
- **RAW14 (experimental):** 14-bit photos, single and in short bursts, at low and high ISO, and the choice of 12 or 14 bits in the
  menu. Its own page says exactly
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

## Installing it, in more detail

The same steps as [above](#how-to-install-it-step-by-step), with the technical details.

### What you need

- A Nikon D3300 with firmware **1.02**: MENU → SETUP MENU (wrench) → Firmware version.
- The official firmware file `D3300_0102.bin`, version 1.02, from Nikon's download center. Do not
  rename or edit it.
- Python 3 on your computer (no extra packages).
- The [zip of the latest release](https://github.com/ClassicLantern/classic-lantern-d3300/releases/latest/download/classic-lantern-d3300.zip), which has the `patcher` and
  `card` folders.

### 1. Patch the firmware (on your computer)

```
python3 cl_patch.py D3300_0102.bin d3300_102_loader_v1.json
```

The patcher checks that your file is exactly the official 1.02 (size and SHA-256), applies the
changes and checks that the result is exactly the tested build. It writes
`patched/D3300_0102.bin`. If either check fails, it writes nothing.

Expected SHA-256 of the result:
`76a937439133b0d118b59e4a33464fe51f16b0b74d49cd4a5d7c5d93cda268dc`

### 2. Flash it (on the camera, once)

1. Charge the battery fully.
2. Copy `patched/D3300_0102.bin` to the **root** of the card as `D3300_0102.bin`.
3. MENU → SETUP MENU → Firmware version, and start the update.
4. Wait until the screen says the update is complete. Do not touch anything or open the card door.
5. Turn the camera off.
6. Delete `D3300_0102.bin` from the card.

The firmware version still reads 1.02.

### 3. Install the apps (on the card)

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

### 4. Run it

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
