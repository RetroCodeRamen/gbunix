/* P2b/P2c controlled ring-3 entry and terminal kernel continuation resume. */
    .code32
    .section .text

    .global user_probe_enter
    .global user_probe_resume_kernel
    .extern probe_kern_esp
    .extern probe_kern_eip

/* void user_probe_enter(uint32_t user_eip, uint32_t user_esp);
 * cdecl at entry: 4(%esp)=user_eip, 8(%esp)=user_esp
 * Saves kernel ESP and a continuation label, then irets to ring 3
 * with IF clear. Resumes at the continuation via user_probe_resume_kernel.
 */
user_probe_enter:
    pushl   %ebp
    pushl   %ebx
    pushl   %esi
    pushl   %edi
    movl    %esp, probe_kern_esp
    movl    $user_probe_continue, probe_kern_eip

    movl    24(%esp), %eax           /* user_esp */
    movl    20(%esp), %edx           /* user_eip */

    pushl   $0x23                   /* user SS (RPL 3) */
    pushl   %eax                    /* user ESP */
    pushfl
    andl    $~0x200, (%esp)         /* clear IF */
    pushl   $0x1B                   /* user CS (RPL 3) */
    pushl   %edx                    /* user EIP */
    movw    $0x23, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %fs
    movw    %ax, %gs
    iret

user_probe_continue:
    popl    %edi
    popl    %esi
    popl    %ebx
    popl    %ebp
    ret

/* void user_probe_resume_kernel(void) — noreturn */
user_probe_resume_kernel:
    movl    probe_kern_esp, %esp
    jmp     *probe_kern_eip

    .section .bss
    .align  4
    .global probe_kern_esp
    .global probe_kern_eip
probe_kern_esp:
    .long   0
probe_kern_eip:
    .long   0

    .section .note.GNU-stack,"",@progbits
