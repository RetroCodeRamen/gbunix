    .section .text.entry
    .code32
    .global _start
    .extern kernel_main
    .extern _bss_start
    .extern _bss_end
    .extern _stack_top

_start:
    cli
    lgdt    gdt_desc
    movw    $0x10, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %fs
    movw    %ax, %gs
    movw    %ax, %ss
    movl    $_stack_top, %esp
    andl    $0xFFFFFFF0, %esp

    cld
    movl    $_bss_start, %edi
    movl    $_bss_end, %ecx
    subl    %edi, %ecx
    xorl    %eax, %eax
    rep     stosb

    call    kernel_main

halt:
    cli
    hlt
    jmp     halt

    .align  8
gdt:
    .quad   0x0000000000000000
    .quad   0x00CF9A000000FFFF
    .quad   0x00CF92000000FFFF
gdt_desc:
    .word   gdt_desc - gdt - 1
    .long   gdt

    .section .note.GNU-stack,"",@progbits
