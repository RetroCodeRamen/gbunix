/* Freestanding i386 crt0 for TanuX C SDK images. Entry offset 0.
 * Saves argc/argv for gb_startup_arg, calls main, then SYS_EXIT. */
    .code32
    .section .text.crt0, "ax"
    .global _start
    .extern main
    .extern gb_saved_argc
    .extern gb_saved_argv

_start:
    movl    (%esp), %eax
    leal    4(%esp), %edx
    movl    %eax, gb_saved_argc
    movl    %edx, gb_saved_argv
    pushl   %edx
    pushl   %eax
    call    main
    addl    $8, %esp
    movl    %eax, %ebx
    movl    $1, %eax
    int     $0x80
    hlt

    .section .note.GNU-stack, "", @progbits
