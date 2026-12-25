/* Kernel stack switch for the TanuX PC scheduler. */
    .code32
    .section .text

    .global sched_switch
    .global sched_enter_user

    .extern user_sched_entry
    .extern user_sched_esp

/* void sched_switch(uint32_t *old_esp, uint32_t new_esp); */
sched_switch:
    pushl   %ebp
    pushl   %ebx
    pushl   %esi
    pushl   %edi
    movl    20(%esp), %eax
    movl    %esp, (%eax)
    movl    24(%esp), %esp
    popl    %edi
    popl    %esi
    popl    %ebx
    popl    %ebp
    ret

/* First dispatch of a loaded process: iret to its entry with IF set.
 * %eax, %ecx and %edx are caller-clobbered in i386 cdecl, so the entry
 * is kept on the stack across call user_sched_esp, never in a register
 * (x86/tests/abi.sh checks this). */
sched_enter_user:
    call    user_sched_entry
    pushl   %eax
    call    user_sched_esp
    popl    %edx
    pushl   $0x23
    pushl   %eax
    pushfl
    orl     $0x200, (%esp)
    pushl   $0x1B
    pushl   %edx
    movw    $0x23, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %fs
    movw    %ax, %gs
    xorl    %eax, %eax
    xorl    %ecx, %ecx
    xorl    %edx, %edx
    iret

    .section .note.GNU-stack,"",@progbits
