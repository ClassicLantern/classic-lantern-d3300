# Classic Lantern D3300

**Focus peaking, and more, for your Nikon D3300.** Classic Lantern adds functions that Nikon did not include. You install it once, and new functions are just files that you
copy to the memory card.

### [⬇️ Download](https://github.com/ClassicLantern/classic-lantern-d3300/releases/latest/download/classic-lantern-d3300.zip) &nbsp;·&nbsp; [📖 How to install it](docs/INSTALL.md) &nbsp;·&nbsp; [⚠️ Risks](#is-it-for-me)

You do not need to know how to program or how to use GitHub.

## What you get

| | Function | What it does for you | Status |
|---|---|---|---|
| 🔴 | **[Focus peaking](apps/peaking/README.md)** | Marks what is in focus in Live View, so you can focus manual lenses without zooming in. 7 colors, 4 levels of sensitivity. | ✅ On by default |
| 🎞️ | **[14-bit RAW](apps/raw14/README.md)** | Adds a page to the camera's menu to choose between 12-bit and 14-bit lossless RAW. A bit less noise in deep shadows at low ISO. | 🧪 Experimental, off by default |
| 📂 | **Apps on the card** | Each function is a folder on the card. Add, remove or update them without changing the camera again. | ✅ On by default |

<img src="docs/images/raw14-menu.jpg" width="400" alt="The 14-bit RAW page in the camera's menu, in Spanish">

*The 14-bit RAW page, in a camera set to Spanish.*

## How to use it

1. Turn the camera on and press **Lv** to open Live View.
2. Hold **only** the **i** button for about 3 seconds. If the quick settings open, close them.
3. Turn the focus ring until the marks are on what you want sharp.

It stays on until you turn the camera off. If you do not hold the button, the camera works as always.

**Want another color, or more marks?** On the computer, open `APPS/PEAKING/PEAKING.TXT` on the card and write, for example, `2 GREEN`. The number goes
from `0` (fewest marks) to `3` (most).

<a name="risks-read-this-first"></a>
## Is it for me?

**Yes, if** you have a Nikon **D3300** with firmware **1.02** and a computer. The [guide](docs/INSTALL.md) explains how to check it.

**Think twice if** you cannot afford to be without the camera:

- It changes the camera's software. **If the installation went wrong, the camera could stop starting up**, and it would need a service repair: there is no known way to fix it at home.
  This has not happened in testing.
- It has been tested on **one** camera.
- Nikon does not support it, and there is no warranty of any kind.

[All the risks](docs/INSTALL.md#risks) · [What has been tested](docs/INSTALL.md#what-has-been-tested)

## Questions

<details>
<summary><b>Does it change my photos?</b></summary>
<br>
Focus peaking does not: the marks are only on the screen, and they are not recorded in video. 14-bit RAW does change your RAW files, that is its job, and it
is off until you turn it on.
</details>

<details>
<summary><b>Can I go back to normal?</b></summary>
<br>
Turn the camera off and it is back to normal until you hold the button again. To remove it completely, install the official firmware from Nikon in the
same way.
</details>

<details>
<summary><b>I formatted the card and it stopped working</b></summary>
<br>
Formatting deletes the apps. Copy the contents of the <code>card</code> folder to the card again. You do not have to install anything in the camera.
</details>

<details>
<summary><b>How do I turn on 14-bit RAW?</b></summary>
<br>
Read <a href="apps/raw14/README.md">its page</a> first. Then open <code>APPS/APPS.TXT</code> on the card and delete the <code>#</code> in front of
<code>RAW14</code>.
</details>

<details>
<summary><b>Why do I have to download the firmware from Nikon?</b></summary>
<br>
Because it belongs to Nikon and we cannot share it. You download it for free, and a small program changes it on your computer.
</details>

<details>
<summary><b>It does not work, or I have another question</b></summary>
<br>
<a href="https://github.com/ClassicLantern/classic-lantern-d3300/issues">Open an issue</a> and tell us what you did and what you saw. If you can, attach the files in the <code>LOGS</code> folder of the
card.
</details>

## For developers

The camera's firmware gets a small loader (620 bytes) that runs a launcher from the card. Apps are written in C and run inside the camera. No app is loaded at
power-on.

| | |
|---|---|
| [Write an app](docs/APPS.md) | How to build one, starting from the [hello](apps/hello/hello.c) example |
| [How it works](docs/TECHNICAL.md) | Firmware patch, loader, memory and the focus peaking algorithm |
| [Installation details](docs/INSTALL.md#technical-details) | Patch command, SHA-256, files on the card and how apps are loaded |
| [Tests](tests/README.md) | In the emulator and on a PC |
| [Camera logs](docs/camera-tests) | Unedited files written by a real D3300 |

This repository contains no Nikon firmware, original or modified. If you try it on your camera, please open an issue, whether it works or not.

## Other cameras

| Camera | Firmware | |
|---|---|---|
| Nikon D600 | C 1.04 | [classic-lantern-d600](https://github.com/ClassicLantern/classic-lantern-d600) |
| **Nikon D3300** | **1.02** | **you are here** |
| Nikon D700 | A 1.04 / B 1.03 | [classic-lantern-d700](https://github.com/ClassicLantern/classic-lantern-d700) |

**Never use the files of one camera on another.**

## Credits and license

Classic Lantern is an independent project, not affiliated with or supported by Nikon. It is inspired by [Magic Lantern](https://www.magiclantern.fm/),
WonderLantern and the [NikonHacker](https://nikonhacker.com/) community. It was possible thanks to
[nikon-firmware-tools](https://github.com/simeonpilgrim/nikon-firmware-tools) (Simeon Pilgrim), for the firmware format and Nikon Patch;
[nikon-d3300-firmware-tools](https://github.com/iampaulc/nikon-d3300-firmware-tools), for the decompilation of the 1.02 firmware; and
[Unicorn](https://www.unicorn-engine.org/) and [Capstone](https://www.capstone-engine.org/), for the emulator and the disassembler.

GPL-3.0-or-later, see [LICENSE](LICENSE). Nikon, D3300 and other names are trademarks of their respective owners.
