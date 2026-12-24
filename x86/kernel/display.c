#include "display.h"
#include "ns.h"
#include "overlay.h"
#include "ramdisk.h"
#include "syscall.h"
#include "vga.h"

#include <stdint.h>

#define CONF_MAX 63u

static unsigned disp_scale = 3u;

static int printable_conf(const char *buf, unsigned n)
{
    unsigned i;

    for (i = 0; i < n; i++) {
        unsigned char ch = (unsigned char)buf[i];

        if (ch == '\n' || ch == '\r')
            continue;
        if (ch < 32u || ch > 126u)
            return 0;
    }
    return 1;
}

static int parse_scale_line(const char *line, unsigned n, unsigned *scale_out)
{
    if (n != 7u)
        return -1;
    if (line[0] != 's' || line[1] != 'c' || line[2] != 'a' || line[3] != 'l' ||
        line[4] != 'e' || line[5] != '=')
        return -1;
    if (line[6] == '2') {
        *scale_out = 2u;
        return 0;
    }
    if (line[6] == '3') {
        *scale_out = 3u;
        return 0;
    }
    return -1;
}

static int parse_screen_conf(const char *buf, unsigned n, unsigned *scale_out)
{
    unsigned i = 0;
    unsigned start;
    unsigned line_n;
    unsigned got = 0;
    unsigned scale = 3u;

    if (n == 0 || !printable_conf(buf, n))
        return -1;
    while (i < n) {
        start = i;
        while (i < n && buf[i] != '\n')
            i++;
        line_n = i - start;
        if (line_n > 0 && buf[start + line_n - 1u] == '\r')
            line_n--;
        if (i < n && buf[i] == '\n')
            i++;
        if (line_n == 0)
            return -1;
        if (got != 0)
            return -1;
        if (parse_scale_line(buf + start, line_n, &scale) != 0)
            return -1;
        got = 1;
    }
    if (got == 0)
        return -1;
    *scale_out = scale;
    return 0;
}

static int load_screen_conf(char *buf, unsigned cap, unsigned *n_out)
{
    uint32_t size = 0;
    uint32_t index = 0;
    int got;

    if (!ramdisk_ready() || buf == 0 || cap == 0 || n_out == 0)
        return -1;
    if (ns_kind("/etc/screen.conf") != NS_FILE)
        return -1;
    if (overlay_ready() && overlay_has_file("/etc/screen.conf")) {
        if (overlay_file_size("/etc/screen.conf", &size) != 0)
            return -1;
        if (size == 0 || size > cap)
            return -1;
        got = overlay_pread("/etc/screen.conf", 0, buf, size);
        if (got < 0 || (uint32_t)got != size)
            return -1;
        *n_out = (unsigned)size;
        return 0;
    }
    if (ns_ramdisk_file("/etc/screen.conf", &index, &size) != 0)
        return -1;
    if (size == 0 || size > cap)
        return -1;
    got = ramdisk_pread(index, 0, buf, size);
    if (got < 0 || (uint32_t)got != size)
        return -1;
    *n_out = (unsigned)size;
    return 0;
}

void display_reload(void)
{
    char buf[CONF_MAX];
    unsigned n = 0;
    unsigned scale = 3u;

    disp_scale = 3u;
    if (load_screen_conf(buf, sizeof buf, &n) != 0)
        return;
    if (parse_screen_conf(buf, n, &scale) != 0)
        return;
    disp_scale = scale;
}

void display_init(void)
{
    display_reload();
}

unsigned display_scale(void)
{
    return disp_scale;
}

int display_info(uint32_t field)
{
    display_reload();
    switch (field) {
    case DISP_FIELD_COLS:
        return (int)DISP_NATIVE_COLS;
    case DISP_FIELD_ROWS:
        return (int)DISP_NATIVE_ROWS;
    case DISP_FIELD_CANVAS_W:
        return (int)DISP_CANVAS_W;
    case DISP_FIELD_CANVAS_H:
        return (int)DISP_CANVAS_H;
    case DISP_FIELD_SCALE:
        return (int)disp_scale;
    case DISP_FIELD_CELL_COLS:
        return (int)DISP_CANVAS_COLS;
    case DISP_FIELD_CELL_ROWS:
        return (int)DISP_CANVAS_ROWS;
    default:
        return -SYS_EINVAL;
    }
}

/*
 * Live text console size for shared gb_console_size (C-039). G-Shell
 * and other console text always land on the native VGA text screen,
 * even while a GBC-cell app owns the picture, so these are the VGA
 * values. KEPT is the scrollback ring including the live screen.
 */
int console_size(uint32_t field)
{
    switch (field) {
    case CON_FIELD_COLS:
        return (int)DISP_NATIVE_COLS;
    case CON_FIELD_ROWS:
        return (int)DISP_NATIVE_ROWS;
    case CON_FIELD_KEPT:
        return (int)VGA_SB_LINES;
    default:
        return -SYS_EINVAL;
    }
}
