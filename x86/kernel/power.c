#include "canvas.h"
#include "cpu.h"
#include "fdc.h"
#include "io.h"
#include "kbd.h"
#include "palette.h"
#include "power.h"
#include "save.h"
#include "serial.h"
#include "user_ctx.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

#define KBD_STATUS 0x64
#define KBD_CMD    0x64
#define CF9_PORT   0xCF9
#define PIIX_PM1A  0x604
#define QEMU_DEBUG_EXIT 0xF4
#define COM1_LSR   0x3FD

extern char power_rm_blob[];
extern char power_rm_blob_end[];

void *memcpy(void *dst, const void *src, size_t n);

struct boot_power {
    uint32_t magic;
    uint32_t flags;
    uint16_t apm_ver;
    uint16_t apm_flags;
    uint16_t apm32_cs;
    uint16_t apm32_cslen;
    uint32_t apm32_eip;
    uint16_t apm_ds;
    uint16_t apm_dslen;
    uint16_t apm16_cs;
    uint16_t reserved;
} __attribute__((packed));

static struct boot_power live_power;
static power_hook_fn hooks[POWER_HOOK_MAX];
static unsigned hook_n;
static uint32_t gsh_pid;
static int shutting_down;

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void kbd_wait_in(void)
{
    unsigned i;

    for (i = 0; i < 100000u; i++) {
        if ((inb(KBD_STATUS) & 0x02) == 0)
            return;
    }
}

static void serial_drain(void)
{
    unsigned i;

    for (i = 0; i < 100000u; i++) {
        if ((inb(COM1_LSR) & 0x40) != 0)
            return;
    }
}

static void publish_flags(void)
{
    struct boot_power *boot = (struct boot_power *)BOOT_POWER_ADDR;

    if (boot->magic == BOOT_POWER_MAGIC)
        boot->flags = live_power.flags;
}

static int run_hooks(void)
{
    unsigned i;
    int rc = 0;

    cpu_sti();
    for (i = 0; i < hook_n && rc == 0; i++)
        rc = hooks[i]();
    cpu_cli();
    both_puts(rc == 0 ? "power: shutdown hooks done\n"
                      : "power: shutdown stopped\n");
    return rc;
}

static void close_everything(void)
{
    /* Programs keep their identities: a failed save returns to them. */
    cpu_cli();
    kbd_drain();
    serial_drain();
}

static void triple_fault(void)
{
    struct {
        uint16_t limit;
        uint32_t base;
    } __attribute__((packed)) null_idt;

    null_idt.limit = 0;
    null_idt.base = 0;
    cpu_lidt(&null_idt);
    __asm__ volatile ("int $3");
    for (;;)
        cpu_hlt();
}

static void reboot_wait(void)
{
    unsigned i;

    for (i = 0; i < 100000u; i++)
        io_wait();
}

static void reboot_8042(void)
{
    kbd_wait_in();
    outb(KBD_CMD, 0xFE);
    reboot_wait();
}

static void reboot_cf9(void)
{
    outb(CF9_PORT, 0x02);
    io_wait();
    outb(CF9_PORT, 0x06);
    reboot_wait();
}

static void halt_forever(void)
{
    cpu_cli();
    for (;;)
        cpu_hlt();
}

static void show_safe_and_halt(void)
{
    const char *msg = "It's now safe to turn off your computer.";
    unsigned i;
    unsigned col;
    volatile uint16_t *vga = (volatile uint16_t *)0xB8000;

    vga_clear();
    serial_puts(msg);
    serial_puts("\n");
    col = (80u - 40u) / 2u;
    for (i = 0; msg[i]; i++)
        vga[12u * 80u + col + i] =
            (uint16_t)((uint8_t)msg[i] | ((uint16_t)TX_ATTR_TEXT << 8));
    halt_forever();
}

static void enter_real_poweroff(void)
{
    size_t n = (size_t)(power_rm_blob_end - power_rm_blob);
    void (*stub)(void) = (void (*)(void))POWER_RM_STUB;

    if (n == 0 || n > 4096u) {
        show_safe_and_halt();
        return;
    }
    memcpy((void *)POWER_RM_STUB, power_rm_blob, n);
    stub();
    show_safe_and_halt();
}

static void try_pm_poweroff(void)
{
    if (!power_qemu_methods())
        return;
    /* Protected-mode QEMU path if the real-mode stub returns. */
    outw(PIIX_PM1A, 0x2000);
    outb(QEMU_DEBUG_EXIT, 0x00);
}

void power_init(void)
{
    const struct boot_power *boot =
        (const struct boot_power *)BOOT_POWER_ADDR;
    unsigned i;
    const uint8_t *src = (const uint8_t *)boot;
    uint8_t *dst = (uint8_t *)&live_power;

    for (i = 0; i < sizeof live_power; i++)
        dst[i] = src[i];
    if (live_power.magic != BOOT_POWER_MAGIC) {
        live_power.magic = 0;
        live_power.flags = 0;
    }
    /* QEMU PM1a / isa-debug-exit stay off unless LBA 884 byte 1 is 0x5A. */
    publish_flags();
    hook_n = 0;
    gsh_pid = 0;
    shutting_down = 0;
}

/* Print APM status after the retained VGA row-0 greeting check.
 * Extra VGA lines before that check scroll the 80x25 console and
 * push "TanuX PC 32-bit i386" off row 0. */
void power_announce(void)
{
    if (live_power.flags & BOOT_POWER_FLAG_APM)
        both_puts("power: APM present\n");
    else
        both_puts("power: APM absent\n");
    if (live_power.flags & BOOT_POWER_FLAG_APM32)
        both_puts("power: APM 32-bit interface recorded\n");
    if (live_power.flags & BOOT_POWER_FLAG_NOPOWER)
        both_puts("power: methods disabled\n");
}

int power_hook_add(power_hook_fn fn)
{
    if (fn == 0 || hook_n >= POWER_HOOK_MAX)
        return -1;
    hooks[hook_n++] = fn;
    return 0;
}

int power_methods_disabled(void)
{
    return (live_power.flags & BOOT_POWER_FLAG_NOPOWER) != 0;
}

int power_qemu_methods(void)
{
    if (power_methods_disabled())
        return 0;
    return (live_power.flags & BOOT_POWER_FLAG_QEMU) != 0;
}

void power_set_gsh_pid(uint32_t pid)
{
    gsh_pid = pid;
}

void power_clear_gsh_pid(void)
{
    gsh_pid = 0;
}

int power_gsh_allowed(void)
{
    uint32_t pid;
    uint32_t parent;
    uint32_t gen;
    int state;
    unsigned hops;

    if (!user_ident_held() || gsh_pid == 0)
        return 0;
    pid = user_ident_pid();
    for (hops = 0; hops < 8u; hops++) {
        if (pid == gsh_pid)
            return 1;
        if (user_proc_snapshot(pid, &parent, &gen, &state, 0, 0) != 0)
            return 0;
        (void)gen;
        (void)state;
        if (parent <= 1u || parent == pid)
            return 0;
        pid = parent;
    }
    return 0;
}

/* One shutdown path: close, run persistence hooks, then reset or power off.
 * If a hook fails, everything goes on as before. */
static int power_shutdown(int poweroff)
{
    uint32_t flags = cpu_save_flags();
    int peek;
    int rc;

    if (shutting_down)
        halt_forever();
    shutting_down = 1;
    /* The messages below, and the BIOS, need text mode. */
    peek = canvas_peek(1);
    close_everything();
    rc = run_hooks();
    if (rc != 0) {
        if (peek) {
            fdc_delay(5000); /* time to read why */
            (void)canvas_peek(0);
        }
        shutting_down = 0;
        cpu_restore_flags(flags);
        return -rc;
    }
    if (!poweroff) {
        reboot_8042();
        reboot_cf9();
        triple_fault();
    }
    if (power_methods_disabled())
        show_safe_and_halt();
    if (live_power.flags & BOOT_POWER_FLAG_APM)
        enter_real_poweroff();
    try_pm_poweroff();
    show_safe_and_halt();
    return 0;
}

int power_reboot(void)
{
    return power_shutdown(0);
}

int power_off(void)
{
    return power_shutdown(1);
}

void power_poll(void)
{
    /* Called on timer ticks too, so also in the middle of a save. */
    if (shutting_down || save_busy())
        return;
    if (kbd_cad_take())
        (void)power_reboot();
}
