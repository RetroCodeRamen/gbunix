/* TanuX PC P1c/P3a real-mode stage2, loaded at 0x8000.
 * Bounded 8-sector window. Loads the 176-sector kernel window at
 * 0x00010000 and the read-only ramdisk at 0x00040000 with INT 13h,
 * then, after the real-mode TanuX splash, collects a validated INT 15h
 * E820 map into 0x00005000, falls back to INT 12h conventional size on
 * failure, then enables A20 and enters 32-bit protected mode at
 * 0x00010000.
 *
 * Memory used here, none of which overlaps:
 *   0x00000500  boot drive byte left by stage1
 *   0x00005000  boot mmap block
 *   0x00005400  ramdisk boot-info block
 *   0x00005420  APM / power boot block
 *   0x00006000  splash stage, at most 8 sectors
 *   0x00007C00  stage1 / real-mode stack top
 *   0x00008000  this stub, 8 sectors
 *   0x00010000  splash payload during the splash; later kernel, 88 KiB
 *   0x00040000  ramdisk conventional load, at most 320 KiB
 */
    .code16
    .global _start

    .equ KERNEL_ENTRY, 0x00010000
    .equ KERNEL_LOAD_SEG, 0x1000
    .equ KERNEL_LBA_START, 9
    .equ KERNEL_SECTORS, 176
    .equ RAMDISK_LOAD_SEG, 0x4000
    .equ RAMDISK_LBA_START, 185
    .equ SPLASH_LOAD_SEG, 0x0600
    .equ SPLASH_LBA_START, 828
    .equ SPLASH_SECTORS, 8
    .equ SPLASH_DATA_SEG, 0x1000
    .equ SPLASH_DATA_LBA, 836
    .equ SPLASH_DATA_SECTORS, 48
    .equ SPLASH_ENTRY, 0x00006000
    .equ RAMDISK_MAX_BYTES, 327680
    .equ RAMDISK_MAX_SECTORS, 640
    .equ RAMDISK_MAGIC, 0x31445254
    .equ BOOT_DRIVE_ADDR, 0x0500
    .equ RDINFO_ADDR, 0x5400
    .equ RDINFO_MAGIC, 0x314B4452
    .equ MMAP_ADDR, 0x5000
    .equ MMAP_MAGIC, 0x314D4D50
    .equ MMAP_MAX, 32
    .equ MMAP_ENTRY, 24
    .equ FLAG_E820, 1
    .equ FLAG_INT12, 2
    .equ POWER_ADDR, 0x5420
    .equ POWER_MAGIC, 0x31525750
    .equ POWER_FLAG_APM, 1
    .equ POWER_FLAG_APM32, 2
    .equ POWER_FLAG_NOPOWER, 4
    .equ POWER_FLAG_QEMU, 8
    .equ POWER_FLAG_LBA, 884
    .equ POWER_FLAG_BYTE, 0xA5
    .equ POWER_QEMU_BYTE, 0x5A
    .equ POWER_SCRATCH_SEG, 0x0700

_start:
    cli
    cld
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %ss
    movw    $0x7C00, %sp
    movb    BOOT_DRIVE_ADDR, %al
    movb    %al, boot_drive
    sti

    call    load_splash
    call    run_splash
    call    collect_mmap
    call    detect_apm
    call    read_power_flag
    call    load_kernel
    call    load_ramdisk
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

/* Record APM from INT 15h AX=5300h and the 32-bit PM interface if
 * AX=5303h succeeds, then disconnect (5304h) so the BIOS is not left
 * with a connected interface this kernel never polls. Power-off later
 * returns to real mode because the BIOS ROM is outside the kernel
 * identity map. */
detect_apm:
    xorw    %ax, %ax
    movw    %ax, %es
    movw    $POWER_ADDR, %di
    movw    $16, %cx
    rep     stosw
    movl    $POWER_MAGIC, POWER_ADDR
    movl    $0, POWER_ADDR+4

    movw    $0x5300, %ax
    xorw    %bx, %bx
    int     $0x15
    jc      apm_done
    cmpw    $0x504D, %bx
    jne     apm_done
    movw    %ax, POWER_ADDR+8
    movw    %cx, POWER_ADDR+10
    orl     $POWER_FLAG_APM, POWER_ADDR+4

    movw    $0x5303, %ax
    xorw    %bx, %bx
    int     $0x15
    jc      apm_done
    /* 5303h: AX=32-bit CS, EBX=entry, CX=16-bit CS, DX=DS,
     * SI=32-bit CS length, DI=data segment length. */
    movw    %ax, POWER_ADDR+12
    movl    %ebx, POWER_ADDR+16
    movw    %si, POWER_ADDR+14
    movw    %dx, POWER_ADDR+20
    movw    %di, POWER_ADDR+22
    movw    %cx, POWER_ADDR+24
    orl     $POWER_FLAG_APM32, POWER_ADDR+4
    movw    $0x5304, %ax
    xorw    %bx, %bx
    int     $0x15
apm_done:
    ret

read_power_flag:
    movw    $POWER_SCRATCH_SEG, load_seg
    movw    $POWER_FLAG_LBA, load_lba
    movw    $1, load_count
    call    load_sectors
    jc      flag_done
    movw    $POWER_SCRATCH_SEG, %ax
    movw    %ax, %es
    movb    %es:0, %al
    movb    %es:1, %ah
    xorw    %bx, %bx
    movw    %bx, %es
    cmpb    $POWER_FLAG_BYTE, %al
    jne     flag_qemu
    orl     $POWER_FLAG_NOPOWER, POWER_ADDR+4
flag_qemu:
    cmpb    $POWER_QEMU_BYTE, %ah
    jne     flag_done
    orl     $POWER_FLAG_QEMU, POWER_ADDR+4
flag_done:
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

load_splash:
    movw    $SPLASH_LOAD_SEG, load_seg
    movw    $SPLASH_LBA_START, load_lba
    movw    $SPLASH_SECTORS, load_count
    call    load_sectors
    jc      splash_disk_error
    movw    $SPLASH_DATA_SEG, load_seg
    movw    $SPLASH_DATA_LBA, load_lba
    movw    $SPLASH_DATA_SECTORS, load_count
    call    load_sectors
    jc      splash_disk_error
    ret

splash_disk_error:
    movw    $msg_sdisk, %si
    call    print
    jmp     halt16

run_splash:
    lcall   *splash_far
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    sti
    ret

load_kernel:
    movw    $KERNEL_LOAD_SEG, load_seg
    movw    $KERNEL_LBA_START, load_lba
    movw    $KERNEL_SECTORS, load_count
    call    load_sectors
    jc      kernel_disk_error
    ret

kernel_disk_error:
    movw    $msg_kdisk, %si
    call    print
halt16:
    cli
    hlt
    jmp     halt16

load_ramdisk:
    /* Default: ramdisk unavailable. Kernel still continues to the shell. */
    movl    $0, rd_bytes
    movw    $1, rd_status

    movw    $RAMDISK_LOAD_SEG, load_seg
    movw    $RAMDISK_LBA_START, load_lba
    movw    $1, load_count
    call    load_sectors
    jc      ramdisk_info

    /* Header image_bytes is at offset 12 of the first ramdisk sector. */
    movw    $RAMDISK_LOAD_SEG, %ax
    movw    %ax, %es
    /* mov eax, %es:12  (16-bit address size, 32-bit operand) */
    .byte   0x66, 0x26, 0xA1, 0x0C, 0x00
    xorw    %bx, %bx
    movw    %bx, %es
    movl    %eax, rd_bytes

    testl   %eax, %eax
    jz      ramdisk_info
    cmpl    $RAMDISK_MAX_BYTES, %eax
    ja      ramdisk_too_big

    addl    $511, %eax
    shrl    $9, %eax
    cmpw    $1, %ax
    jbe     ramdisk_loaded
    cmpw    $RAMDISK_MAX_SECTORS, %ax
    ja      ramdisk_too_big

    decw    %ax
    movw    %ax, load_count
    movw    $RAMDISK_LOAD_SEG, %ax
    movw    %ax, load_seg
    addw    $32, load_seg          /* +512 bytes = +0x20 paragraphs */
    movw    $RAMDISK_LBA_START+1, load_lba
    call    load_sectors
    jc      ramdisk_fail
ramdisk_loaded:
    movw    $0, rd_status
    jmp     ramdisk_info

ramdisk_too_big:
ramdisk_fail:
    movl    $0, rd_bytes
    movw    $1, rd_status

ramdisk_info:
    xorw    %ax, %ax
    movw    %ax, %es
    movl    $RDINFO_MAGIC, RDINFO_ADDR
    movl    $0x00040000, RDINFO_ADDR+4
    movl    rd_bytes, %eax
    movl    %eax, RDINFO_ADDR+8
    movzwl  rd_status, %eax
    movl    %eax, RDINFO_ADDR+12
    movl    $RAMDISK_LBA_START, RDINFO_ADDR+16
    ret

/* Load load_count sectors from load_lba to load_seg:0000.
 * Carry set on failure. Does not halt. */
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
    movw    %si, %ax
    xorw    %dx, %dx
    movw    $18, %cx
    divw    %cx
    movb    %dl, %cl
    incb    %cl
    xorw    %dx, %dx
    pushw   %cx
    movw    $2, %cx
    divw    %cx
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
    jz      load_fail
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
    clc
    ret

load_fail:
    xorw    %ax, %ax
    movw    %ax, %es
    stc
    ret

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
    movl    $0x0009F000, %esp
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
rd_bytes:
    .long   0
rd_status:
    .word   0
msg_kdisk:
    .asciz  "kernel disk error\r\n"
msg_sdisk:
    .asciz  "splash disk error\r\n"
splash_far:
    .word   SPLASH_ENTRY
    .word   0x0000
