/* Flat 32-bit kernel loaded by the boot sector at 0x00010000. */
ENTRY(_start)

SECTIONS
{
    . = 0x00010000;
    _kernel_start = .;

    .text : {
        *(.text.entry)
        *(.text*)
    }

    .rodata : { *(.rodata*) }

    .data : { *(.data*) }

    .bss : {
        _bss_start = .;
        *(.bss*)
        *(COMMON)
        _bss_end = .;
    }

    . = ALIGN(16);
    . += 16384;
    _stack_top = .;
    _kernel_end = .;

    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame) }
}
