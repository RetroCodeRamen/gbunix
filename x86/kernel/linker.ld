/* Flat 32-bit kernel loaded by the boot sector at 0x00010000. */
ENTRY(_start)

PHDRS
{
    rx PT_LOAD FLAGS(5); /* R-E */
    rw PT_LOAD FLAGS(6); /* RW- */
}

SECTIONS
{
    . = 0x00010000;
    _kernel_start = .;

    .text : {
        *(.text.entry)
        *(.text*)
    } :rx

    .rodata : { *(.rodata*) } :rx

    .data : { *(.data*) } :rw

    .bss : {
        _bss_start = .;
        *(.bss*)
        *(COMMON)
        _bss_end = .;
    } :rw

    . = ALIGN(16);
    . += 16384;
    _stack_top = .;
    _kernel_end = .;

    /* VGA scrollback cells live at 0x90000, outside this image. */
    ASSERT(_kernel_end <= 0x40000, "kernel overlaps ramdisk load window")

    /DISCARD/ : {
        *(.comment)
        *(.note*)
        *(.eh_frame)
    }
}
