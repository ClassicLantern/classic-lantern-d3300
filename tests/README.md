# Tests

They run the **real firmware code** in an emulated Cortex-A9. You need your own copy of the official
firmware and the cipher tables; neither is included.

```
pip install unicorn
./build_all.sh
export D3300_FW=/path/to/D3300_0102.bin
export XORTABS=/folder/with/xortabs.py        # see loader/make_patch.py
python3 tests/test_loader.py                  # patch, i button, menu, launcher
python3 tests/test_peaking.py                 # focus peaking on the real display code
python3 tests/test_raw14.py                   # 14-bit RAW on the real code that prepares a photo
python3 tests/test_updater.py                 # the camera's own checks of the update file
```

They also need `gcc`, `arm-none-eabi-nm` and `arm-none-eabi-objdump`.

| File | What it is |
|---|---|
| `camera.py` | The simulated camera. Its first lines say what is real and what is simulated. |
| `native.c` | The focus peaking core on the PC; reference for the emulator test. |
| `gen_frame.py` | Makes a synthetic Live View image, half sharp and half out of focus. |
| `data/display_state.bin` | State of the display controller of a real D3300 in Live View (RAM `0x1031AA80`, 2560 bytes). |

**Passing the tests does not prove that something works on a camera.** The first focus peaking build
passed every test and painted nothing: the emulator used a cleaner format value than the real camera. That
is why the tests now use the state saved by a real one.
