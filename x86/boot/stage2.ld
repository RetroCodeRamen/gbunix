/* Bounded real-mode stage2 linked at 0x8000. Makefile caps the binary at 8 sectors. */
OUTPUT_FORMAT(elf32-i386)
ENTRY(_start)

SECTIONS
{
    . = 0x8000;
    .text : { *(.text) *(.rodata) *(.data) }

    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame) }
}
