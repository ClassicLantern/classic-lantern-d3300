#!/bin/sh
# Builds the loader. Needs arm-none-eabi-gcc and binutils in PATH.
set -e
cd "$(dirname "$0")"; mkdir -p build
arm-none-eabi-gcc -mcpu=cortex-a9 -mthumb -mgeneral-regs-only -Os -std=gnu11 -ffreestanding -fno-builtin -fno-common \
  -fno-tree-loop-distribute-patterns -Wall -Wextra -Werror -nostdlib -Wl,--build-id=none -I../sdk -T loader.ld -o build/loader.elf loader.c
arm-none-eabi-objcopy -O binary -j .text build/loader.elf build/loader.bin
ls -l build/loader.bin
