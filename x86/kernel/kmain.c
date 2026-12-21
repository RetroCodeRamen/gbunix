#include "io.h"
#include "serial.h"
#include "vga.h"

#include <stdint.h>

#define QEMU_DEBUG_EXIT 0xF4
#define SMOKE_OK 0x10
#define SMOKE_FAIL 0x11

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static int vga_row0_matches(const char *expect)
{
    char row[81];
    unsigned i;
    vga_copy_row(0, row, sizeof row);
    for (i = 0; expect[i]; i++) {
        if (row[i] != expect[i])
            return 0;
    }
    return row[i] == 0 || row[i] == ' ';
}

void kernel_main(void)
{
    int serial_ok;
    char row0[81];

    serial_ok = serial_init();
    vga_init();

    both_puts("GB/UNIX PC 32-bit i386\n");
    both_puts("boot: BIOS floppy -> protected mode\n");
    both_puts("gdt: flat kernel code/data selectors 0x08/0x10\n");
    both_puts("stack: kernel C entry reached\n");

    if (serial_ok == 0)
        both_puts("serial: COM1 16550A ready\n");
    else
        vga_puts("serial: COM1 unavailable\n");

    vga_copy_row(0, row0, sizeof row0);
    serial_puts("vga-row0: ");
    serial_puts(row0);
    serial_puts("\n");

    if (serial_ok == 0 && vga_row0_matches("GB/UNIX PC 32-bit i386")) {
        serial_puts("SMOKE:OK\n");
        vga_puts("SMOKE:OK\n");
        outb(QEMU_DEBUG_EXIT, SMOKE_OK);
    } else {
        serial_puts("SMOKE:FAIL\n");
        vga_puts("SMOKE:FAIL\n");
        outb(QEMU_DEBUG_EXIT, SMOKE_FAIL);
    }

    for (;;)
        __asm__ volatile ("cli; hlt");
}
