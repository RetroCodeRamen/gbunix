/* Protected-mode interrupt stubs for TanuX i386.
 * Each stub pushes a dummy or real error code, the vector number,
 * then joins a common path that calls isr_dispatch.
 */
    .code32
    .section .text

    .extern isr_dispatch

    .macro ISR_NOERR num
    .align 4
isr_\num:
    pushl   $0
    pushl   $\num
    jmp     isr_common
    .endm

    .macro ISR_ERR num
    .align 4
isr_\num:
    pushl   $\num
    jmp     isr_common
    .endm

    ISR_NOERR 0
    ISR_NOERR 1
    ISR_NOERR 2
    ISR_NOERR 3
    ISR_NOERR 4
    ISR_NOERR 5
    ISR_NOERR 6
    ISR_NOERR 7
    ISR_ERR   8
    ISR_NOERR 9
    ISR_ERR   10
    ISR_ERR   11
    ISR_ERR   12
    ISR_ERR   13
    ISR_ERR   14
    ISR_NOERR 15
    ISR_NOERR 16
    ISR_ERR   17
    ISR_NOERR 18
    ISR_NOERR 19
    ISR_NOERR 20
    ISR_ERR   21
    ISR_NOERR 22
    ISR_NOERR 23
    ISR_NOERR 24
    ISR_NOERR 25
    ISR_NOERR 26
    ISR_NOERR 27
    ISR_NOERR 28
    ISR_ERR   29
    ISR_ERR   30
    ISR_NOERR 31

    .altmacro
    .macro ISR_IRQ num
    ISR_NOERR %num
    .endm

    .set i, 32
    .rept 224
    ISR_IRQ %i
    .set i, i + 1
    .endr

isr_common:
    pusha
    /* Frame pointer covers pusha + vector/error + hardware iret frame. */
    movl    %esp, isr_frame_ptr
    movl    32(%esp), %eax          /* vector, before segment saves */
    movl    36(%esp), %edx          /* error */
    /*
     * Save user (or prior) data selectors, then switch to kernel DS for C.
     * Required for privilege-changing returns to ring 3: iret restores
     * CS/SS/ESP/EFLAGS only; DS/ES/FS/GS must be restored explicitly.
     */
    pushl   %ds
    pushl   %es
    pushl   %fs
    pushl   %gs
    movw    $0x10, %cx
    movw    %cx, %ds
    movw    %cx, %es
    movw    %cx, %fs
    movw    %cx, %gs
    cld
    pushl   %edx
    pushl   %eax
    call    isr_dispatch
    addl    $8, %esp
    popl    %gs
    popl    %fs
    popl    %es
    popl    %ds
    popa
    addl    $8, %esp                /* discard vector + error */
    iret

    .section .rodata
    .align  4
    .global isr_stub_table
isr_stub_table:
    .macro STUB_ENTRY num
    .long   isr_\num
    .endm
    .macro STUB_ENTRY_ALT num
    STUB_ENTRY %num
    .endm

    .set i, 0
    .rept 256
    STUB_ENTRY_ALT %i
    .set i, i + 1
    .endr

    .section .bss
    .align  4
    .global isr_frame_ptr
isr_frame_ptr:
    .long   0

    .section .note.GNU-stack,"",@progbits
