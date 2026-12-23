/* TanuX PC P3g real-mode boot splash, loaded by stage2 at 0x6000.
 * VGA mode 13h, branded palette, RLE artwork at 0x00010000, wait for
 * INT 16h or a COM1 byte, restore mode 03h, then far-return to stage2.
 *
 * DS stays 0 for this stub's labels. Payload fields are read through ES
 * or with DS temporarily set to 0x1000 while ES points at the destination.
 *
 * Memory used here:
 *   0x00006000  this stub, at most 8 sectors
 *   0x00007C00  real-mode stack top
 *   0x00008000  stage2
 *   0x00010000  splash payload, overwritten later by the kernel
 *   0x000A0000  mode 13h framebuffer
 */
    .code16
    .global _start

    .equ DATA_SEG, 0x1000
    .equ MAGIC_TXS1, 0x31535854
    .equ FB_SEG, 0xA000
    .equ COM1, 0x3F8
    .equ COM1_LSR, 0x3FD
    .equ PIXELS, 64000

_start:
    cli
    cld
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    sti

    call    serial_init

    movw    $DATA_SEG, %ax
    movw    %ax, %ds
    cmpl    $MAGIC_TXS1, 0
    jne     splash_bad
    cmpw    $320, 6
    jne     splash_bad
    cmpw    $200, 8
    jne     splash_bad
    movw    4, %ax
    xorw    %bx, %bx
    movw    %bx, %ds
    movw    %ax, pal_count
    cmpw    $1, %ax
    jb      splash_bad
    cmpw    $256, %ax
    ja      splash_bad

    movw    $0x0013, %ax
    int     $0x10

    call    set_palette
    call    draw_rle

    /* Print the wait line only after the frame is visible and INT 16h
     * / COM1 polling is about to start. Harnesses send the dismiss key
     * as soon as this line appears; an earlier print races VGA setup. */
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    $msg_wait, %si
    call    serial_print
    call    wait_dismiss

    movw    $0x0003, %ax
    int     $0x10

    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    $msg_cont, %si
    call    serial_print
    lret

splash_bad:
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    $0x0003, %ax
    int     $0x10
    movw    $msg_bad, %si
    call    serial_print
    lret

set_palette:
    movw    pal_count, %ax
    movw    %ax, %bx
    addw    %ax, %ax
    addw    %bx, %ax
    movw    %ax, %cx

    movw    $DATA_SEG, %ax
    movw    %ax, %ds
    xorw    %ax, %ax
    movw    %ax, %es
    movw    $16, %si
    movw    $pal_dac, %di
conv_pal:
    lodsb
    shrb    $2, %al
    stosb
    loop    conv_pal

    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    movw    pal_count, %cx
    xorw    %bx, %bx
    movw    $pal_dac, %dx
    movw    $0x1012, %ax
    int     $0x10
    ret

draw_rle:
    movw    pal_count, %ax
    movw    %ax, %bx
    addw    %ax, %ax
    addw    %bx, %ax
    addw    $16, %ax
    movw    %ax, %si

    movw    $DATA_SEG, %ax
    movw    %ax, %ds
    movw    $FB_SEG, %ax
    movw    %ax, %es
    xorw    %di, %di

    movw    $PIXELS, %bp
rle_loop:
    testw   %bp, %bp
    jz      rle_done
    lodsb
    testb   %al, %al
    jz      rle_done
    movb    %al, %cl
    xorb    %ch, %ch
    lodsb
    movb    %al, %ah
    cmpw    %bp, %cx
    jbe     rle_store
    movw    %bp, %cx
rle_store:
    subw    %cx, %bp
    movb    %ah, %al
    rep     stosb
    jmp     rle_loop
rle_done:
    xorw    %ax, %ax
    movw    %ax, %ds
    movw    %ax, %es
    ret

wait_dismiss:
    sti
wait_loop:
    movb    $0x01, %ah
    int     $0x16
    jnz     got_key

    cmpb    $0, serial_ok
    je      wait_loop
    movw    $COM1_LSR, %dx
    inb     %dx, %al
    cmpb    $0xFF, %al
    je      wait_loop
    testb   $0x01, %al
    jz      wait_loop
    movw    $COM1, %dx
    inb     %dx, %al
    ret

got_key:
    xorb    %ah, %ah
    int     $0x16
    ret

serial_init:
    movw    $COM1+1, %dx
    xorb    %al, %al
    outb    %al, %dx
    movw    $COM1+3, %dx
    movb    $0x80, %al
    outb    %al, %dx
    movw    $COM1, %dx
    movb    $0x01, %al
    outb    %al, %dx
    movw    $COM1+1, %dx
    xorb    %al, %al
    outb    %al, %dx
    movw    $COM1+3, %dx
    movb    $0x03, %al
    outb    %al, %dx
    movw    $COM1+2, %dx
    movb    $0xC7, %al
    outb    %al, %dx
    movw    $COM1+4, %dx
    movb    $0x0B, %al
    outb    %al, %dx

    movb    $0x1E, %al
    outb    %al, %dx
    movw    $COM1, %dx
    movb    $0xAE, %al
    outb    %al, %dx
    inb     %dx, %al
    cmpb    $0xAE, %al
    jne     serial_absent
    movw    $COM1+4, %dx
    movb    $0x0B, %al
    outb    %al, %dx
    movb    $1, serial_ok
    ret
serial_absent:
    movw    $COM1+4, %dx
    movb    $0x0B, %al
    outb    %al, %dx
    movb    $0, serial_ok
    ret

serial_print:
    cmpb    $0, serial_ok
    je      serial_print_done
serial_print_next:
    lodsb
    testb   %al, %al
    jz      serial_print_done
    movb    %al, %ah
    call    serial_putc
    jmp     serial_print_next
serial_print_done:
    ret

serial_putc:
    movw    $20000, %cx
serial_wait_thre:
    movw    $COM1_LSR, %dx
    inb     %dx, %al
    testb   $0x20, %al
    jnz     serial_thre_ok
    decw    %cx
    jnz     serial_wait_thre
    ret
serial_thre_ok:
    movw    $COM1, %dx
    movb    %ah, %al
    outb    %al, %dx
    ret

pal_count:
    .word   0
pal_bytes:
    .word   0
serial_ok:
    .byte   0
    .align  2
pal_dac:
    .space  768
msg_wait:
    .asciz  "TanuX splash: waiting for key\r\n"
msg_cont:
    .asciz  "TanuX splash: continue\r\n"
msg_bad:
    .asciz  "TanuX splash: bad payload\r\n"
