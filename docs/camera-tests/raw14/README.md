# RAW14 logs

`LOGS/RAW14.TXT` as written by the camera before version 1.0, on 23 December 2026. Only the file names were changed.

| File | What happened |
|---|---|
| `1-CONTINUOUS.TXT` | Beta 4. Two bursts, 11 photos, no errors. The next photo always started 4–10 ms after the app allowed it again. |
| `2-HIGH-ISO-ERROR.TXT` | Beta 4. ISO 800 to 25600, one photo each: "Press shutter release button again" from ISO 6400 up (`not raised 3`, `camera errors seen 3`). The photos were complete. |
| `3-HIGH-ISO-FIXED.TXT` | Beta 5, the same code as version 1.0. 6 photos, including ISO 6400 and above, and a video: no errors. |

`shooting held … (line 1, free 1)`: 0 was expected for `line`. The app probably reads it before the camera has lowered it; not
checked.
