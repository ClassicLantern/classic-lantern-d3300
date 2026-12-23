/* Free area at the end of the B firmware (all zeros in 1.02) */
SECTIONS { . = 0x916cfee0; .text : { KEEP(*(.text.entry)) *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM*) *(.comment) *(.note*) }
 .bad : { *(.data*) *(.bss*) *(COMMON) } ASSERT(SIZEOF(.bad) == 0, "the loader cannot have variables") }
