/* Freestanding i386 crt0 for TanuX GBX-i386 images. Entry offset 0. */
    .code32
    .section .text.crt0, "ax"
    .global _start
    .extern main

_start:
    movl    (%esp), %eax
    leal    4(%esp), %edx
    pushl   %edx
    pushl   %eax
    call    main
    addl    $8, %esp
    movl    %eax, %ebx
    movl    $1, %eax
    int     $0x80
    hlt

    .section .note.GNU-stack, "", @progbits
