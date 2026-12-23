/* BIOS boot sector for TanuX PC P1/P1c/P3a.
 * Real mode at 0x7C00: load the bounded stage2 window from a 1.44 MiB
 * floppy image, then jump to stage2. Stage2 loads the kernel and the
 * read-only ramdisk, collects E820, enables A20, and enters protected mode.
 *
 * Image layout:
 *   LBA 0          stage1, 512 bytes
 *   LBA 1-8        stage2, 8 sectors at 0x00008000
 *   LBA 9-168      kernel load window, 160 sectors at 0x00010000
 *   LBA 169        ramdisk, loaded by stage2 at 0x00040000
 *   LBA 828-835    splash stage, loaded by stage2 at 0x00006000
 *   LBA 836-883    splash RLE payload, loaded by stage2 at 0x00010000
 */
    .code16
    .global _start

    .equ STAGE2_LOAD_SEG, 0x0800
    .equ STAGE2_LBA_START, 1
    .equ STAGE2_SECTORS, 8
    .equ STAGE2_ENTRY, 0x00008000
    .equ BOOT_DRIVE_ADDR, 0x0500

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
    .ascii  "TANUX PC   "
    .ascii  "FAT12   "

start:
    cli
    cld
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %ss
    movw    $0x7C00, %sp
    sti
    movb    %dl, boot_drive
    movb    %dl, BOOT_DRIVE_ADDR

    movw    $msg_boot, %si
    call    print

    movw    $STAGE2_LOAD_SEG, load_seg
    movw    $STAGE2_LBA_START, load_lba
    movw    $STAGE2_SECTORS, load_count
    call    load_sectors

    ljmp    $0x0000, $STAGE2_ENTRY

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

/* Load load_count sectors from load_lba to load_seg:0000. */
load_sectors:
    movw    load_seg, %ax
    movw    %ax, %es
    xorw    %bx, %bx
    movw    load_lba, %si
    movw    load_count, %di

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

boot_drive:
    .byte   0
retry:
    .word   0
load_seg:
    .word   0
load_lba:
    .word   0
load_count:
    .word   0
msg_boot:
    .asciz  "TanuX PC boot\r\n"
msg_disk:
    .asciz  "disk error\r\n"
