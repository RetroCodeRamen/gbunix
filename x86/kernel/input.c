#include "input.h"
#include "ns.h"
#include "overlay.h"
#include "ramdisk.h"
#include "syscall.h"

#include <stdint.h>

#define CONF_MAX 63u

static unsigned in_set = INPUT_SET_KEYBOARD;
static unsigned in_map = INPUT_MAP_BUTTONS;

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

static int parse_set_line(const char *line, unsigned n)
{
    if (n != 12u)
        return -1;
    if (line[0] != 's' || line[1] != 'e' || line[2] != 't' || line[3] != '=' ||
        line[4] != 'k' || line[5] != 'e' || line[6] != 'y' || line[7] != 'b' ||
        line[8] != 'o' || line[9] != 'a' || line[10] != 'r' || line[11] != 'd')
        return -1;
    return 0;
}

static int parse_input_conf(const char *buf, unsigned n)
{
    unsigned i = 0;
    unsigned start;
    unsigned line_n;
    unsigned got = 0;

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
        if (parse_set_line(buf + start, line_n) != 0)
            return -1;
        got = 1;
    }
    if (got == 0)
        return -1;
    return 0;
}

static int load_input_conf(char *buf, unsigned cap, unsigned *n_out)
{
    uint32_t size = 0;
    uint32_t index = 0;
    int got;

    if (!ramdisk_ready() || buf == 0 || cap == 0 || n_out == 0)
        return -1;
    if (ns_kind("/etc/input.conf") != NS_FILE)
        return -1;
    if (overlay_ready() && overlay_has_file("/etc/input.conf")) {
        if (overlay_file_size("/etc/input.conf", &size) != 0)
            return -1;
        if (size == 0 || size > cap)
            return -1;
        got = overlay_pread("/etc/input.conf", 0, buf, size);
        if (got < 0 || (uint32_t)got != size)
            return -1;
        *n_out = (unsigned)size;
        return 0;
    }
    if (ns_ramdisk_file("/etc/input.conf", &index, &size) != 0)
        return -1;
    if (size == 0 || size > cap)
        return -1;
    got = ramdisk_pread(index, 0, buf, size);
    if (got < 0 || (uint32_t)got != size)
        return -1;
    *n_out = (unsigned)size;
    return 0;
}

void input_reload(void)
{
    char buf[CONF_MAX];
    unsigned n = 0;

    in_set = INPUT_SET_KEYBOARD;
    in_map = INPUT_MAP_BUTTONS;
    if (load_input_conf(buf, sizeof buf, &n) != 0)
        return;
    if (parse_input_conf(buf, n) != 0)
        return;
    in_set = INPUT_SET_KEYBOARD;
}

void input_init(void)
{
    input_reload();
}

int input_info(uint32_t field)
{
    input_reload();
    switch (field) {
    case INPUT_FIELD_SET:
        return (int)in_set;
    case INPUT_FIELD_MAP:
        return (int)in_map;
    default:
        return -SYS_EINVAL;
    }
}
