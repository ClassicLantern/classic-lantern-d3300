/* Linker script for apps. mkapp.py passes APP_BASE: every app needs its own place in the free RAM. */
SECTIONS { . = APP_BASE; .text : { KEEP(*(.head)) *(.text*) *(.rodata*) } .data : { *(.data*) . = ALIGN(4); } app_file_end = .;
 .bss (NOLOAD) : { *(.bss*) *(COMMON) . = ALIGN(32); } app_end = .;
 /DISCARD/ : { *(.ARM*) *(.comment) *(.note*) } ASSERT(app_end <= 0x124FF000, "the app does not fit in the free RAM") }
