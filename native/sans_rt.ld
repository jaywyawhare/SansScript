SECTIONS {
    . = 0x400078;
    .text : { *(.text*) }
    .rodata : { *(.rodata*) }
    .bss ALIGN(8) : { *(.bss*) }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
}
