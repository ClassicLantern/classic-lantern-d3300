# Focus peaking (Classic Lantern D3300 app)

Marks, in Live View, the edges that are in focus. It measures how wide each edge transition is, not
just its contrast, so out-of-focus edges with strong contrast are not marked. In low light the
threshold adapts to the image noise. It is the same algorithm as in Classic Lantern D600.

## Install

The folder `APPS/PEAKING` with `PEAKING.BIN` and, optionally, `PEAKING.TXT`, and a line `PEAKING` in
`APPS/APPS.TXT`. Then turn the camera on, press **Lv** and hold **i** for about 3 seconds.

Peaking stays on until you turn the camera off. To switch it off or on, open MENU → SETUP MENU →
Image comment. Switching on reads `PEAKING.TXT` again.

## PEAKING.TXT

One line of text. Examples: `0`, `2 GREEN`, `0 B20 YELLOW`. Text after `#` is a comment.

| Value | Meaning |
|---|---|
| `0`, `1`, `2`, `3` | Sensitivity level: `0` fewest marks … `3` most marks. Default `0`. |
| `10` … `40` | Threshold base set directly (level 1 = 9, level 0 = 12). Higher = fewer marks. |
| `B0` … `B30` | Fix the strength of the low-light filter. `B0` = off. Without a `B` it is automatic. |
| `RED` `GREEN` `BLUE` `YELLOW` `CYAN` `MAGENTA` `WHITE` | Color of the marks. Default `RED`. Spanish names also work. |

## Log

`LOGS/D3300PK.TXT` is written when the app starts and each time the Image comment menu is opened. For
a log with useful numbers: load the app, use Live View for a while and then open Image comment.

## Performance

The analysis works in 8 slices per image, with a time budget of 8 ms when the CPU cycle counter gives
a usable value. On the camera tested so far it did not, and the app then analyses 3 slices per image,
so all marks are renewed every 3 images. If 15 images in a row take too long (more than about 70 ms
each), peaking switches itself off.

## Build

```
python3 sdk/mkapp.py PEAKING.BIN apps/peaking/peaking.c --base 0x124E0000
```

How the algorithm works: [peak.h](peak.h) and [docs/TECHNICAL.md](../../docs/TECHNICAL.md).
