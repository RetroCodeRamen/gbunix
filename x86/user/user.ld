/* Linked at the fixed TanuX i386 user image base. */
ENTRY(_start)

SECTIONS
{
    . = 0x08000000;
    .text : {
        KEEP(*(.text.crt0))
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
    /DISCARD/ : {
        *(.comment)
        *(.note*)
        *(.eh_frame)
    }
}
