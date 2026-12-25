#!/bin/sh
# Builds the loader and all apps, and refreshes the ready-to-copy card/ folder.
# Needs arm-none-eabi-gcc, binutils and Python 3 in PATH.
set -e
cd "$(dirname "$0")"
loader/build.sh
mkdir -p card/D3300MOD card/APPS/PEAKING card/APPS/RAW14 card/LOGS
python3 sdk/mkapp.py card/D3300MOD/D3300APP.BIN apps/launcher/launcher.c --launcher
python3 sdk/mkapp.py card/APPS/PEAKING/PEAKING.BIN apps/peaking/peaking.c --base 0x124E0000
cp apps/peaking/PEAKING.TXT card/APPS/PEAKING/PEAKING.TXT
# experimental: it is on the card but APPS.TXT does not load it
python3 sdk/mkapp.py card/APPS/RAW14/RAW14.BIN apps/raw14/raw14.c --base 0x124F4800 --opt=-Os
cp apps/raw14/RAW14.TXT card/APPS/RAW14/RAW14.TXT
# hello is an example: not installed by default
python3 sdk/mkapp.py apps/hello/HELLO.BIN apps/hello/hello.c
( cd card && find D3300MOD APPS LOGS -type f | LC_ALL=C sort | xargs sha256sum > SHA256SUMS.txt )
cat card/SHA256SUMS.txt
