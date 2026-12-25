# Installing Classic Lantern D3300

> **Before you start:** this changes the software of your camera. It has been tested on **one** camera. If something goes wrong,
> the camera could stop starting up, and then only a service repair would help. You do it at your own risk. Read [all the risks](#risks).

You do not need to know how to program. Take your time and do not skip steps.

## Step by step

The zip has everything except the firmware (the software of the camera), which belongs to Nikon and cannot be shared here. You download it from
Nikon, for free, and a small program changes it on your computer. The same steps are in the zip, in `START-HERE.txt`.

### A. Prepare the firmware (on the computer, only once)

1. [Download the zip](https://github.com/ClassicLantern/classic-lantern-d3300/releases/latest/download/classic-lantern-d3300.zip) and unzip it.
2. Check the firmware of your D3300: MENU, SETUP MENU (the wrench), Firmware version. It has to say C 1.02. If it is older, install the official update first.
3. Download the official firmware from Nikon: <https://downloadcenter.nikonimglib.com/en/download/fw/249.html> On Windows, run the file you downloaded; on a Mac, open it. You get a folder called D3300Update with `D3300_0102.bin` inside. Do not rename it.
4. Copy `D3300_0102.bin` into the `patcher` folder of the zip.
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

1. Open the `card` folder of the zip.
2. Copy everything inside it to the card, outside any folder: D3300MOD, APPS and LOGS. Copy what is inside, not the `card` folder itself.
3. If you format the card, these files are deleted: copy them again.

### D. Use it

1. Turn the camera on.
2. In Live View or in the information screen, hold **only** the **i** button for about 3 seconds. The quick settings may open: close them.
3. Press **Lv** to open Live View. The edges that are in focus are marked in color: turn the focus ring until the marks are on what you want sharp.

The apps stay on until you turn the camera off. Next time, hold the button again.

Something is not clear or does not work? [Open an issue](https://github.com/ClassicLantern/classic-lantern-d3300/issues) and tell us.

## Going back to the official firmware

Flash the unmodified `D3300_0102.bin` from Nikon with the same steps as in part B.

## Risks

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

## What has been tested

What has been checked on a real Nikon D3300 (firmware 1.02), and what has not. The unedited log
files written by the camera are in [docs/camera-tests](camera-tests).

- **Firmware patch:** flashed on the camera. It powers on, and holding the i button loads the apps.
- **Launcher:** starts focus peaking from the card.
- **Focus peaking:** the marks show in Live View and follow the focused area. They are not
  recorded in the video. This was checked with the test builds that led to this version.
- **RAW14 (experimental):** 14-bit photos through the viewfinder and in Live View, single and in short bursts, at low and high ISO, and the choice of 12 or 14 bits in the
  menu. Its own page says exactly
  [what was tested and what was not](../apps/raw14/README.md#tested-and-not-tested).
- **Not checked yet on the camera:** the long press right after power-on without entering Live View
  (with a test build it worked in the information screen), the time it takes per image, HDMI output, behaviour after
  the camera goes to standby, the `hello` example and cards formatted as exFAT. These work in the
  emulator tests or are simply unknown.

It has been tested on **one** camera so far. If you try it on yours, please open an issue with
your `LOGS` folder, whether it works or not.

## Technical details

You do not need this part to install it.

### The patcher

```
python3 cl_patch.py D3300_0102.bin d3300_102_loader_v1.json
```

The patcher checks that your file is exactly the official 1.02 (size and SHA-256), applies the
changes and checks that the result is exactly the tested build. It writes
`patched/D3300_0102.bin`. If either check fails, it writes nothing.

Expected SHA-256 of the result:
`76a937439133b0d118b59e4a33464fe51f16b0b74d49cd4a5d7c5d93cda268dc`

### Files on the card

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

### How apps are loaded

- The camera powers on and behaves exactly like stock. Nothing is loaded and the card is not read.
- In Live View or in the information screen, hold **only** the **i** button for about 3 seconds:
  Classic Lantern loads the apps in the `APPS` folder of the card and runs them.
- Apps stay active until you turn the camera off.
- This repository contains no Nikon firmware, original or modified. The patcher applies the
  changes on your own computer to the official file you download from Nikon.

- Holding another button at the same time cancels the long press.
- Once the apps are running, later long presses do nothing, so you cannot switch them off by
  accident.
- **To switch focus peaking off or on:** MENU → SETUP MENU → Image comment. Opening it also writes
  the log, and switching on reads `PEAKING.TXT` again. If no app is loaded yet, opening this menu
  loads them, like the i button.
- After turning the camera on, the first long press only counts in Live View or in the information
  screen, not in the menus or in playback.

### Differences between the cameras

| | D600 | D3300 |
|---|---|---|
| Button | zoom-out (ISO), loads on release | i, loads after 3 seconds |
| Later long presses | passed to the apps | ignored |
| Finding apps | every folder in `APPS` | the folders listed in `APPS/APPS.TXT` |
| Peaking color | red | 7 colors |
| App files | not interchangeable: different processor and firmware | |

[Back to the main page](../README.md)
