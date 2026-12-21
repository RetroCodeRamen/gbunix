/* TanuX PC P1c real-mode stage2, loaded at 0x8000.
 * Bounded 4-sector window. Collects a validated INT 15h E820 map into
 * 0x00005000, falls back to INT 12h conventional size on failure, then
 * enables A20 and enters 32-bit protected mode at 0x00010000.
 *
 * Memory used here, none of which overlaps:
 *   0x00005000  boot mmap block
 *   0x00007C00  stage1 / real-mode stack top
 *   0x00008000  this stub, 4 sectors
 *   0x00010000  kernel
 */
    .code16
    .global _start

    .equ KERNEL_ENTRY, 0x00010000
    .equ MMAP_ADDR, 0x5000
    .equ MMAP_MAGIC, 0x314D4D50
    .equ MMAP_MAX, 32
    .equ MMAP_ENTRY, 24
    .equ FLAG_E820, 1
    .equ FLAG_INT12, 2

_start:
    cli
    cld
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %ss
    movw    $0x7C00, %sp
    sti

    call    collect_mmap
    call    enable_a20

    cli
    lgdt    gdt_desc
    movl    %cr0, %eax
    orl     $1, %eax
    movl    %eax, %cr0
    ljmp    $0x08, $pm_entry

collect_mmap:
    movw    $MMAP_ADDR, %di
    movw    $400, %cx
    xorw    %ax, %ax
    rep     stosw

    movl    $MMAP_MAGIC, MMAP_ADDR
    call    collect_e820
    jnc     mmap_done

    /* Conservative fallback: INT 12h conventional KiB only. No RAM above
     * 1 MiB is assumed free when E820 is missing or invalid. */
    movl    $FLAG_INT12, MMAP_ADDR+4
    movl    $0, MMAP_ADDR+8
    movl    $24, MMAP_ADDR+16
    int     $0x12
    movw    %ax, %bx
    movzwl  %bx, %eax
    movl    %eax, MMAP_ADDR+12
mmap_done:
    ret

collect_e820:
    xorl    %ebx, %ebx
    movl    %ebx, e820_prev
    movw    $0, e820_count
    movw    $MMAP_ADDR+32, %di
    movw    $MMAP_MAX, e820_left
    movw    $0, e820_started

e820_loop:
    cmpw    $0, e820_left
    je      e820_overflow

    movl    $1, 20(%di)
    movl    $24, %ecx
    movl    $0x534D4150, %edx
    movl    $0x0000E820, %eax
    pushl   %edi
    int     $0x15
    popl    %edi
    jc      e820_carry

    cmpl    $0x534D4150, %eax
    jne     e820_bad
    cmpl    $20, %ecx
    jb      e820_bad
    cmpl    $24, %ecx
    ja      e820_bad
    cmpl    $20, %ecx
    jne     e820_have_acpi
    movl    $1, 20(%di)

e820_have_acpi:
    movw    $1, e820_started
    addw    $MMAP_ENTRY, %di
    incw    e820_count
    decw    e820_left

    testl   %ebx, %ebx
    jz      e820_ok
    cmpl    e820_prev, %ebx
    je      e820_bad
    movl    %ebx, e820_prev
    jmp     e820_loop

e820_carry:
    cmpw    $0, e820_started
    je      e820_bad
    /* Some BIOSes set carry on the terminating call after valid records. */
    jmp     e820_ok

e820_overflow:
e820_bad:
    stc
    ret

e820_ok:
    cmpw    $0, e820_count
    je      e820_bad
    movl    $FLAG_E820, MMAP_ADDR+4
    movzwl  e820_count, %eax
    movl    %eax, MMAP_ADDR+8
    movl    $0, MMAP_ADDR+12
    movl    $24, MMAP_ADDR+16
    clc
    ret

enable_a20:
    inb     $0x92, %al
    orb     $0x02, %al
    andb    $0xFE, %al
    outb    %al, $0x92

    call    wait_kbd
    movb    $0xAD, %al
    outb    %al, $0x64
    call    wait_kbd
    movb    $0xD0, %al
    outb    %al, $0x64
    call    wait_kbd_out
    inb     $0x60, %al
    pushw   %ax
    call    wait_kbd
    movb    $0xD1, %al
    outb    %al, $0x64
    call    wait_kbd
    popw    %ax
    orb     $0x02, %al
    outb    %al, $0x60
    call    wait_kbd
    movb    $0xAE, %al
    outb    %al, $0x64
    call    wait_kbd
    ret

wait_kbd:
    inb     $0x64, %al
    testb   $0x02, %al
    jnz     wait_kbd
    ret

wait_kbd_out:
    inb     $0x64, %al
    testb   $0x01, %al
    jz      wait_kbd_out
    ret

    .code32
pm_entry:
    movw    $0x10, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %fs
    movw    %ax, %gs
    movw    %ax, %ss
    movl    $0x00090000, %esp
    movl    $KERNEL_ENTRY, %eax
    jmpl    *%eax

    .code16
    .align  8
gdt:
    .quad   0x0000000000000000
    .quad   0x00CF9A000000FFFF     /* 0x08 kernel code, 32-bit, 4 GiB */
    .quad   0x00CF92000000FFFF     /* 0x10 kernel data, 32-bit, 4 GiB */
gdt_desc:
    .word   gdt_desc - gdt - 1
    .long   gdt

e820_prev:
    .long   0
e820_count:
    .word   0
e820_left:
    .word   0
e820_started:
    .word   0
