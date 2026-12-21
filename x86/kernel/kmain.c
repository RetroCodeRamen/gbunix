#include "cpu.h"
#include "idt.h"
#include "io.h"
#include "kbd.h"
#include "mmap.h"
#include "pic.h"
#include "pit.h"
#include "pmm.h"
#include "serial.h"
#include "vga.h"

#include <stdint.h>

#define QEMU_DEBUG_EXIT 0xF4
#define SMOKE_OK 0x10
#define SMOKE_FAIL 0x11
#define GREETING "TanuX PC 32-bit i386"
#define KBD_WAIT_TICKS 500u

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void u32_dec(uint32_t value, char *out)
{
    char tmp[11];
    unsigned n = 0;
    unsigned i;

    if (value == 0) {
        out[0] = '0';
        out[1] = 0;
        return;
    }
    while (value != 0) {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    out[n] = 0;
}

static void both_putu32(uint32_t value)
{
    char buf[11];
    u32_dec(value, buf);
    both_puts(buf);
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

static void smoke_fail(const char *why)
{
    cpu_cli();
    serial_puts("smoke-fail: ");
    serial_puts(why);
    serial_puts("\n");
    serial_puts("SMOKE:FAIL\n");
    vga_puts("SMOKE:FAIL\n");
    outb(QEMU_DEBUG_EXIT, SMOKE_FAIL);
    for (;;)
        cpu_hlt();
}

static int wait_smoke_keys(void)
{
    uint32_t start;
    unsigned got = 0;
    char keys[2];

    both_puts("kbd: wait\n");
    start = pit_ticks();
    while (got < 2) {
        int ch = kbd_getchar();
        if (ch >= 0) {
            keys[got++] = (char)ch;
            serial_puts("kbd: key ");
            serial_putc((char)ch);
            serial_puts("\n");
            vga_puts("kbd: key ");
            vga_putc((char)ch);
            vga_puts("\n");
        } else if ((pit_ticks() - start) > KBD_WAIT_TICKS) {
            return -1;
        } else {
            cpu_sti();
            cpu_hlt();
        }
    }
    if (kbd_drops() != 0)
        return -1;
    return (keys[0] == 'a' && keys[1] == 'b') ? 0 : -1;
}

void kernel_main(void)
{
    int serial_ok;
    char row0[81];
    uint32_t ticks;

    cpu_cli();
    serial_ok = serial_init();
    vga_init();

    both_puts(GREETING "\n");
    both_puts("boot: BIOS floppy -> protected mode\n");
    both_puts("gdt: flat kernel code/data selectors 0x08/0x10\n");
    both_puts("stack: kernel C entry reached\n");

    if (serial_ok == 0)
        both_puts("serial: COM1 16550A ready\n");
    else
        vga_puts("serial: COM1 unavailable\n");

    if (mmap_init() != 0)
        smoke_fail("mmap");
    if (mmap_e820_ok()) {
        both_puts("mmap: e820 entries ");
        both_putu32(mmap_entry_count());
        both_puts("\n");
    } else {
        both_puts("mmap: e820 unavailable, int12 kb ");
        both_putu32(mmap_int12_kb());
        both_puts("\n");
        both_puts("mmap: no allocatable pages above 1MiB\n");
    }

    if (pmm_init() != 0)
        smoke_fail("pmm");
    both_puts("pmm: free_pages ");
    both_putu32(pmm_free_count());
    both_puts(" max_phys 0x04000000\n");

    if (pmm_selftest() != 0)
        smoke_fail("pmm-selftest");
    both_puts("pmm: selftest ok\n");
    both_puts("pmm: free_pages ");
    both_putu32(pmm_free_count());
    both_puts("\n");

    idt_init();
    both_puts("idt: 256 protected-mode gates loaded\n");

    pic_init();
    both_puts("pic: remapped IRQ0-15 to 0x20-0x2F\n");

    pit_init();
    kbd_init();
    pic_unmask(0);
    pic_unmask(1);
    cpu_sti();
    both_puts("irq: PIT 100 Hz and PS/2 keyboard unmasked\n");

    pit_wait_ticks(5);
    ticks = pit_ticks();
    if (ticks < 5)
        smoke_fail("pit");
    both_puts("pit: ticks observed\n");

    if (wait_smoke_keys() != 0)
        smoke_fail("keyboard");
    both_puts("kbd: ab\n");

    idt_arm_breakpoint_test();
    both_puts("exc: raising breakpoint\n");
    __asm__ volatile ("int3");
    if (!idt_breakpoint_seen())
        smoke_fail("breakpoint");
    both_puts("exc: breakpoint handled\n");

    vga_copy_row(0, row0, sizeof row0);
    serial_puts("vga-row0: ");
    serial_puts(row0);
    serial_puts("\n");

    if (serial_ok == 0 && vga_row0_matches(GREETING)) {
        serial_puts("SMOKE:OK\n");
        vga_puts("SMOKE:OK\n");
        outb(QEMU_DEBUG_EXIT, SMOKE_OK);
    } else {
        smoke_fail("greeting");
    }

    for (;;) {
        cpu_sti();
        cpu_hlt();
    }
}
