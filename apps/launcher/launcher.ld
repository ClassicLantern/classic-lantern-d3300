/* Package run by the loader: loaded at 0x124C0000, 32-byte header first. */
ENTRY(launcher_main)
SECTIONS { . = 0x124C0000 + 32; .text : { *(.text*) *(.rodata*) } .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) }
 . = ALIGN(4); pkg_end = .; /DISCARD/ : { *(.ARM*) *(.comment) *(.note*) } ASSERT(pkg_end <= 0x124C4000, "the launcher is larger than 16 KB") }
