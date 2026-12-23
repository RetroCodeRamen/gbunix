/* Real-mode power-off stub. Linked as a blob and copied to 0x6000.
 * Entered in 32-bit protected mode at 0x6000 after paging is still on;
 * paging_init identity-maps that page. The stub disables paging, drops
 * to real mode, tries APM, then QEMU PIIX4 0x604 and isa-debug-exit
 * only when the boot flag says QEMU methods are allowed, then prints
 * the safe-to-turn-off message and halts.
 */
    .section .rodata
    .code32
    .global power_rm_blob
    .global power_rm_blob_end

    .equ STUB, 0x00006000

power_rm_blob:
stub_start:
    cli
    movl    %cr0, %eax
    andl    $0x7FFFFFFF, %eax
    movl    %eax, %cr0
    lgdt    STUB + (stub_gdt_desc - stub_start)
    ljmpl   $0x08, $STUB + (stub_pm16 - stub_start)

    .code16
stub_pm16:
    movw    $0x10, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %ss
    movl    %cr0, %eax
    andl    $0xFFFFFFFE, %eax
    movl    %eax, %cr0
    ljmp    $0, $STUB + (stub_real - stub_start)

stub_real:
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    %ax, %ss
    movw    $0x7C00, %sp
    lidt    STUB + (stub_rm_idt - stub_start)

    /* Restore the BIOS PIC vectors so INT 15h can run in real mode. */
    movb    $0x11, %al
    outb    %al, $0x20
    outb    %al, $0x80
    outb    %al, $0xA0
    outb    %al, $0x80
    movb    $0x08, %al
    outb    %al, $0x21
    outb    %al, $0x80
    movb    $0x70, %al
    outb    %al, $0xA1
    outb    %al, $0x80
    movb    $0x04, %al
    outb    %al, $0x21
    outb    %al, $0x80
    movb    $0x02, %al
    outb    %al, $0xA1
    outb    %al, $0x80
    movb    $0x01, %al
    outb    %al, $0x21
    outb    %al, $0x80
    outb    %al, $0xA1
    outb    %al, $0x80
    movb    $0xFF, %al
    outb    %al, $0x21
    outb    %al, $0xA1

    /* APM installation check, then real-mode connect and power off.
     * Stage2 may already have connected the 32-bit interface; disconnect
     * first so the real-mode connect can succeed. */
    movw    $0x5300, %ax
    xorw    %bx, %bx
    int     $0x15
    jc      after_apm
    cmpw    $0x504D, %bx
    jne     after_apm
    movw    $0x5304, %ax
    xorw    %bx, %bx
    int     $0x15
    movw    $0x5301, %ax
    xorw    %bx, %bx
    int     $0x15
    movw    $0x530E, %ax
    xorw    %bx, %bx
    movw    $0x0102, %cx
    int     $0x15
    movw    $0x5308, %ax
    movw    $0x0001, %bx
    movw    $0x0001, %cx
    int     $0x15
    movw    $0x5307, %ax
    movw    $0x0001, %bx
    movw    $0x0003, %cx
    int     $0x15

after_apm:
    /* PM1a 0x604 and isa-debug-exit 0xF4 are QEMU/test only. */
    movl    0x5424, %eax
    testl   $4, %eax
    jnz     fallback_msg
    testl   $8, %eax
    jz      fallback_msg

    movw    $0x2000, %ax
    movw    $0x0604, %dx
    outw    %ax, %dx

    movw    $0x00F4, %dx
    movb    $0x00, %al
    outb    %al, %dx

fallback_msg:

    /* Fallback message, centered on VGA row 12, also COM1. */
    movw    $0xB800, %ax
    movw    %ax, %es
    xorw    %di, %di
    movw    $2000, %cx
    movw    $0x0720, %ax
    rep     stosw
    movw    $(12 * 80 + 20), %di
    shlw    $1, %di
    movw    $STUB + (stub_msg - stub_start), %si
    movb    $0x07, %ah
print_vga:
    lodsb
    testb   %al, %al
    jz      print_serial_setup
    stosw
    jmp     print_vga

print_serial_setup:
    movw    $STUB + (stub_msg - stub_start), %si
print_serial:
    lodsb
    testb   %al, %al
    jz      serial_nl
    movb    %al, %ah
wait_thre:
    movw    $0x3FD, %dx
    inb     %dx, %al
    testb   $0x20, %al
    jz      wait_thre
    movw    $0x3F8, %dx
    movb    %ah, %al
    outb    %al, %dx
    jmp     print_serial
serial_nl:
    movw    $0x3FD, %dx
wait_nl:
    inb     %dx, %al
    testb   $0x20, %al
    jz      wait_nl
    movw    $0x3F8, %dx
    movb    $'\n', %al
    outb    %al, %dx

halt_off:
    cli
    hlt
    jmp     halt_off

    .align  8
stub_gdt:
    .quad   0x0000000000000000
    .quad   0x00009A000000FFFF     /* 16-bit code, base 0 */
    .quad   0x000092000000FFFF     /* 16-bit data, base 0 */
stub_gdt_desc:
    .word   stub_gdt_desc - stub_gdt - 1
    .long   STUB + (stub_gdt - stub_start)

    .align  4
stub_rm_idt:
    .word   0x03FF
    .long   0

stub_msg:
    .asciz  "It's now safe to turn off your computer."

power_rm_blob_end:
