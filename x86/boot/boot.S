/* BIOS boot sector for GB/UNIX PC P1.
 * Real mode at 0x7C00: load the kernel from a 1.44 MiB floppy image,
 * enable A20, enter 32-bit protected mode, jump to 0x00010000.
 */
    .code16
    .global _start

    .equ KERNEL_LOAD_SEG, 0x1000
    .equ KERNEL_LBA_START, 1
    .equ KERNEL_SECTORS, 64
    .equ KERNEL_ENTRY, 0x00010000

_start:
    jmp     start
    nop

    /* FAT12 BPB so older BIOSes treat the image as a floppy. */
    .ascii  "GBUNIXPC"
    .word   512
    .byte   1
    .word   1
    .byte   2
    .word   224
    .word   2880
    .byte   0xF0
    .word   9
    .word   18
    .word   2
    .long   0
    .long   0
    .byte   0
    .byte   0
    .byte   0x29
    .long   0x20261221
    .ascii  "GBUNIX PC  "
    .ascii  "FAT12   "

start:
    cli
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %ss
    movw    $0x7C00, %sp
    sti
    movb    %dl, boot_drive

    movw    $msg_boot, %si
    call    print

    call    load_kernel
    call    enable_a20

    cli
    lgdt    gdt_desc
    movl    %cr0, %eax
    orl     $1, %eax
    movl    %eax, %cr0
    ljmp    $0x08, $pm_entry

print:
    lodsb
    testb   %al, %al
    jz      print_done
    movb    $0x0E, %ah
    movw    $0x0007, %bx
    int     $0x10
    jmp     print
print_done:
    ret

disk_error:
    movw    $msg_disk, %si
    call    print
halt16:
    cli
    hlt
    jmp     halt16

/* SI = current LBA, DI = remaining sectors, ES:BX = destination. */
load_kernel:
    movw    $KERNEL_LOAD_SEG, %ax
    movw    %ax, %es
    xorw    %bx, %bx
    movw    $KERNEL_LBA_START, %si
    movw    $KERNEL_SECTORS, %di

load_next:
    testw   %di, %di
    jz      load_done
    movw    $3, retry

try_read:
    /* LBA in SI -> CHS for 1.44 MiB floppy: 18 sectors, 2 heads. */
    movw    %si, %ax
    xorw    %dx, %dx
    movw    $18, %cx
    divw    %cx                 /* AX = LBA/18, DX = LBA%18 */
    movb    %dl, %cl
    incb    %cl                 /* sector 1-18 */
    xorw    %dx, %dx
    pushw   %cx
    movw    $2, %cx
    divw    %cx                 /* AX = cylinder, DX = head */
    popw    %cx
    movb    %al, %ch
    movb    %dl, %dh
    movb    boot_drive, %dl
    movb    $0x02, %ah
    movb    $0x01, %al
    pushw   %es
    pushw   %bx
    int     $0x13
    popw    %bx
    popw    %es
    jnc     read_ok

    decw    retry
    jz      disk_error
    xorw    %ax, %ax
    movb    boot_drive, %dl
    int     $0x13
    jmp     try_read

read_ok:
    addw    $512, %bx
    jnc     no_seg_bump
    movw    %es, %ax
    addw    $0x1000, %ax
    movw    %ax, %es
no_seg_bump:
    incw    %si
    decw    %di
    jmp     load_next

load_done:
    xorw    %ax, %ax
    movw    %ax, %es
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

boot_drive:
    .byte   0
retry:
    .word   0
msg_boot:
    .asciz  "GB/UNIX PC boot\r\n"
msg_disk:
    .asciz  "disk error\r\n"
