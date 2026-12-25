#include "cpu.h"
#include "display.h"
#include "gdt.h"
#include "input.h"
#include "idt.h"
#include "io.h"
#include "kbd.h"
#include "mmap.h"
#include "mouse.h"
#include "paging.h"
#include "pic.h"
#include "pit.h"
#include "pmm.h"
#include "loader.h"
#include "overlay.h"
#include "power.h"
#include "ramdisk.h"
#include "save.h"
#include "serial.h"
#include "store.h"
#include "shell.h"
#include "syscall.h"
#include "user_ctx.h"
#include "user_probe.h"
#include "vga.h"

#include <stdint.h>

#define QEMU_DEBUG_EXIT 0xF4
#define SMOKE_FAIL 0x11
#define GREETING "TanuX PC 32-bit i386"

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

static void both_put_hex32(uint32_t value)
{
    static const char hex[] = "0123456789abcdef";
    char buf[9];
    int i;

    for (i = 7; i >= 0; i--) {
        buf[7 - i] = hex[(value >> (i * 4)) & 0xFu];
    }
    buf[8] = 0;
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

static void boot_fail(const char *why)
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

void kernel_main(void)
{
    int serial_ok;
    int rc_gsh;
    char row0[81];
    uint32_t ticks;
    int has_mouse;

    cpu_cli();
    serial_ok = serial_init();
    vga_init();

    both_puts(GREETING "\n");
    both_puts("boot: BIOS floppy -> protected mode\n");
    both_puts("gdt: early flat kernel code/data selectors 0x08/0x10\n");
    both_puts("stack: kernel C entry reached\n");

    if (serial_ok == 0)
        both_puts("serial: COM1 16550A ready\n");
    else
        vga_puts("serial: COM1 unavailable\n");

    if (mmap_init() != 0)
        boot_fail("mmap");
    power_init();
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
        boot_fail("pmm");
    both_puts("pmm: free_pages ");
    both_putu32(pmm_free_count());
    both_puts(" max_phys 0x04000000\n");

    if (pmm_selftest() != 0)
        boot_fail("pmm-selftest");
    both_puts("pmm: selftest ok\n");
    both_puts("pmm: free_pages ");
    both_putu32(pmm_free_count());
    both_puts("\n");

    both_puts("paging: identity map supervisor-only (no PSE/PAE)\n");
    if (paging_init() != 0)
        boot_fail("paging");
    both_puts("paging: cr3 0x");
    both_put_hex32(paging_cr3());
    both_puts(" tables ");
    both_putu32(paging_table_count());
    both_puts(" overhead_pages ");
    both_putu32(paging_overhead_pages());
    both_puts("\n");
    both_puts("paging: free_before ");
    both_putu32(paging_free_before());
    both_puts(" free_after ");
    both_putu32(paging_free_after());
    both_puts("\n");
    if (paging_selftest() != 0)
        boot_fail("paging-selftest");
    both_puts("paging: selftest ok\n");
    both_puts("paging: CR0.PG enabled\n");
    both_puts("pmm: free_pages ");
    both_putu32(pmm_free_count());
    both_puts("\n");

    if (gdt_init() != 0)
        boot_fail("gdt");
    both_puts("gdt: user selectors 0x1B/0x23 and TSS 0x28 loaded\n");
    both_puts("gdt: tss esp0 0x");
    both_put_hex32(gdt_tss_esp0());
    both_puts("\n");

    idt_init();
    both_puts("idt: 256 protected-mode gates loaded\n");
    both_puts("idt: int 0x80 syscall gate DPL3\n");

    pic_init();
    both_puts("pic: remapped IRQ0-15 to 0x20-0x2F\n");

    pit_init();
    kbd_init();
    has_mouse = mouse_init();
    pic_unmask(0);
    pic_unmask(1);
    if (has_mouse)
        pic_unmask(12);
    cpu_sti();
    both_puts("irq: PIT 100 Hz and PS/2 keyboard unmasked\n");

    pit_wait_ticks(5);
    ticks = pit_ticks();
    if (ticks < 5)
        boot_fail("pit");
    both_puts("pit: ticks observed\n");

    idt_arm_breakpoint_test();
    both_puts("exc: raising breakpoint\n");
    __asm__ volatile ("int3");
    if (!idt_breakpoint_seen())
        boot_fail("breakpoint");
    both_puts("exc: breakpoint handled\n");

    vga_copy_row(0, row0, sizeof row0);
    serial_puts("vga-row0: ");
    serial_puts(row0);
    serial_puts("\n");

    if (!vga_row0_matches(GREETING))
        boot_fail("greeting");

    power_announce();
    both_puts(has_mouse ? "mouse: PS/2 on IRQ12\n" : "mouse: none found\n");

    if (user_probe_run() != 0 || !user_probe_ok())
        boot_fail("user-probe");

    if (user_ctx_demo_run() != 0)
        boot_fail("user-ctx");

    /* Bad magic or CRC disables the ramdisk and still reaches the shell. */
    ramdisk_init();
    overlay_init();

    /* Before the saved files: the demo needs the packed motd.txt. */
    if (syscall_demo_run() != 0)
        boot_fail("syscall");

    save_init(); /* before the settings: /etc may hold saved files */
    display_init();
    input_init();
    store_init();
    if (store_mode() == STORE_MODE_LIVE)
        both_puts("store: live mode is not available yet; using fast\n");

    /* P3f: run packed G-Shell as PID 2. Missing, unloadable, or exited
     * gsh prints why and falls through to the retained kernel shell. */
    rc_gsh = loader_boot_gsh();

    /* Fallback path: interactive kernel shell. No debug-exit success code;
     * the QEMU harness terminates the owned emulator after transcript. */
    shell_run(rc_gsh == 0);
}
