#include "cpu.h"
#include "kbd.h"
#include "mmap.h"
#include "paging.h"
#include "pit.h"
#include "pmm.h"
#include "loader.h"
#include "power.h"
#include "ramdisk.h"
#include "serial.h"
#include "shell.h"
#include "vga.h"

#include <stdint.h>

#define SHELL_PROMPT "tanux> "
#define SHELL_LINE_MAX 72u
/* Contract C-027f P4/P6: line 1 is the public version from the top-level
 * VERSION file, line 2 the PC milestone from x86/MILESTONE (both passed in
 * by x86/Makefile). */
#if !defined(TANUX_VERSION) || !defined(TANUX_MILESTONE)
#error "TANUX_VERSION and TANUX_MILESTONE come from VERSION and x86/MILESTONE via x86/Makefile"
#endif
#define SHELL_VERSION "TanuX " TANUX_VERSION "\nPC " TANUX_MILESTONE " experimental"
#define SHELL_CAT_CAP 1025u

static void both_putc(char c)
{
    if (c == '\b') {
        vga_putc('\b');
        serial_putc('\b');
        serial_putc(' ');
        serial_putc('\b');
        return;
    }
    vga_putc(c);
    serial_putc(c);
}

static void both_puts(const char *s)
{
    while (*s)
        both_putc(*s++);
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

static int token_eq(const char *line, const char *cmd, const char **rest)
{
    while (*cmd) {
        if (*line != *cmd)
            return 0;
        line++;
        cmd++;
    }
    if (*line != 0 && *line != ' ')
        return 0;
    while (*line == ' ')
        line++;
    *rest = line;
    return 1;
}

static void cmd_help(void)
{
    both_puts("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown\n");
}

static void cmd_echo(const char *args)
{
    both_puts(args);
    both_puts("\n");
}

static void cmd_clear(void)
{
    vga_clear();
    serial_puts("\n");
}

static void cmd_mem(void)
{
    if (mmap_e820_ok()) {
        both_puts("mem: e820 entries ");
        both_putu32(mmap_entry_count());
        both_puts("\n");
        both_puts("mem: map available\n");
    } else {
        both_puts("mem: e820 unavailable\n");
        both_puts("mem: int12 kb ");
        both_putu32(mmap_int12_kb());
        both_puts("\n");
        both_puts("mem: map unavailable\n");
    }
    both_puts("mem: free_pages ");
    both_putu32(pmm_free_count());
    both_puts("\n");
    if (paging_enabled()) {
        both_puts("mem: paging on\n");
        both_puts("mem: page_tables ");
        both_putu32(paging_table_count());
        both_puts("\n");
        both_puts("mem: paging_overhead ");
        both_putu32(paging_overhead_pages());
        both_puts("\n");
    } else {
        both_puts("mem: paging off\n");
    }
}

static void cmd_uptime(void)
{
    both_puts("uptime: ticks ");
    both_putu32(pit_ticks());
    both_puts(" (100 Hz, uint32 wrap)\n");
}

static void cmd_version(void)
{
    both_puts(SHELL_VERSION "\n");
}

static void cmd_ls(void)
{
    uint32_t i;
    uint32_t n;
    char name[16];
    uint32_t size;

    if (!ramdisk_ready()) {
        both_puts("ls: ramdisk unavailable\n");
        return;
    }
    n = ramdisk_file_count();
    for (i = 0; i < n; i++) {
        if (ramdisk_stat(i, name, sizeof name, &size) != 0)
            continue;
        both_puts(name);
        both_puts(" ");
        both_putu32(size);
        both_puts("\n");
    }
}

static void cmd_run(const char *args)
{
    char name[16];
    unsigned n = 0;
    const char *rest = args;

    if (*args == 0) {
        both_puts("run: missing name\n");
        return;
    }
    while (*rest && *rest != ' ' && n < 15u)
        name[n++] = *rest++;
    name[n] = 0;
    if (*rest && *rest != ' ') {
        both_puts("run: bad name\n");
        return;
    }
    while (*rest == ' ')
        rest++;
    loader_run(name, rest);
}

static void cmd_cat(const char *name)
{
    char buf[SHELL_CAT_CAP];
    int n;
    int truncated = 0;
    int i;

    if (*name == 0) {
        both_puts("cat: missing name\n");
        return;
    }
    if (!ramdisk_ready()) {
        both_puts("cat: ramdisk unavailable\n");
        return;
    }
    n = ramdisk_read(name, buf, sizeof buf, &truncated);
    if (n < 0) {
        both_puts("cat: not found\n");
        return;
    }
    for (i = 0; i < n; i++) {
        char c = buf[i];
        if (c == '\n' || c == '\t' || (c >= 32 && c <= 126))
            both_putc(c);
        else
            both_putc('.');
    }
    if (n == 0 || buf[n - 1] != '\n')
        both_puts("\n");
    if (truncated)
        both_puts("cat: truncated\n");
}

static void dispatch(char *line)
{
    const char *args;

    while (*line == ' ')
        line++;
    if (*line == 0)
        return;

    if (token_eq(line, "help", &args)) {
        cmd_help();
        return;
    }
    if (token_eq(line, "echo", &args)) {
        cmd_echo(args);
        return;
    }
    if (token_eq(line, "clear", &args)) {
        if (*args == 0)
            cmd_clear();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "mem", &args)) {
        if (*args == 0)
            cmd_mem();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "uptime", &args)) {
        if (*args == 0)
            cmd_uptime();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "version", &args)) {
        if (*args == 0)
            cmd_version();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "ls", &args)) {
        if (*args == 0)
            cmd_ls();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "cat", &args)) {
        cmd_cat(args);
        return;
    }
    if (token_eq(line, "run", &args)) {
        cmd_run(args);
        return;
    }
    if (token_eq(line, "gsh", &args)) {
        if (*args == 0) {
            if (loader_relaunch_gsh() == 0)
                both_puts("Type gsh to return to G-Shell, or shutdown / reboot.\n");
        } else {
            both_puts("unknown command\n");
        }
        return;
    }
    if (token_eq(line, "reboot", &args)) {
        if (*args == 0)
            power_reboot();
        else
            both_puts("unknown command\n");
        return;
    }
    if (token_eq(line, "shutdown", &args)) {
        if (*args == 0)
            power_off();
        else
            both_puts("unknown command\n");
        return;
    }
    both_puts("unknown command\n");
}

static void prompt(void)
{
    both_puts(SHELL_PROMPT);
}

static int read_line(char *buf, unsigned cap)
{
    unsigned len = 0;

    for (;;) {
        int ch;

        power_poll();
        vga_scroll_service();
        ch = kbd_getchar();
        if (ch < 0) {
            cpu_sti();
            cpu_hlt();
            continue;
        }
        vga_scroll_live();

        if (ch == '\n') {
            buf[len] = 0;
            both_putc('\n');
            return 0;
        }
        if (ch == '\b') {
            if (len > 0) {
                len--;
                both_putc('\b');
            }
            continue;
        }
        if (ch < 32 || ch > 126)
            continue;

        if (len + 1u >= cap) {
            both_puts("\nshell: line too long\n");
            /* Discard the entire overlong line, including any suffix. */
            while ((ch = kbd_getchar()) != '\n') {
                power_poll();
                vga_scroll_service();
                if (ch < 0) { cpu_sti(); cpu_hlt(); }
            }
            buf[0] = 0;
            return 1;
        }
        buf[len++] = (char)ch;
        both_putc((char)ch);
    }
}

void shell_run(int gsh_ran)
{
    char line[SHELL_LINE_MAX];

    both_puts("shell: ready\n");
    if (gsh_ran)
        both_puts("Type gsh to return to G-Shell, or shutdown / reboot.\n");
    for (;;) {
        prompt();
        if (read_line(line, sizeof line) != 0)
            continue;
        dispatch(line);
    }
}
