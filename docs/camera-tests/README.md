# Camera test logs

Unedited log files written by a real Nikon D3300 (firmware 1.02) to its card. Only the file names of the
development logs were changed.

| Folder | What it is |
|---|---|
| [release-1.0](release-1.0) | the firmware patch and the binaries of this repository, loaded with the i button |
| [raw14](raw14) | the 14-bit RAW app |
| [development](development) | test apps used before the patch was flashed; their messages are in Spanish |

## release-1.0

- `LAUNCHER.TXT`: `started from the i button`, `APPS/PEAKING: loaded`, `apps running: 1`.
- `D3300PK.TXT`: written at the moment of loading, before any Live View image, so all counters are 0. It
  shows that the settings file was read. A log with timings is still missing.

## development

The button hook was tried from RAM, with a temporary app, before writing anything to flash.

- `1-BUTTONS.TXT`: a list of button changes (`BOTON` = number, `ESTADO` = state, `TRAS` = steps of about
  10 ms). Button 10 stays pressed for 278 steps: the i button, held for 3 seconds. Button 0 is the
  shutter.
- `2-REHEARSAL-INFO.TXT`: event 21 (0x15) reaches the information screen and the apps are loaded
  (`CARGAS 2` = two loads). The second press, in Live View, does not reach that screen.
- `3-REHEARSAL-LIVEVIEW.TXT`: with the second hook, event 21 reaches the Live View screen.
