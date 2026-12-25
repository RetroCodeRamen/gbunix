#include "store.h"
#include "ns.h"
#include "overlay.h"
#include "ramdisk.h"
#include "save.h"
#include "syscall.h"

#include <stdint.h>

#define CONF_MAX 63u

static unsigned st_mode = STORE_MODE_FAST;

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

static int parse_mode_line(const char *line, unsigned n, unsigned *mode_out)
{
    if (n != 9u)
        return -1;
    if (line[0] != 'm' || line[1] != 'o' || line[2] != 'd' || line[3] != 'e' ||
        line[4] != '=')
        return -1;
    if (line[5] == 'f' && line[6] == 'a' && line[7] == 's' && line[8] == 't') {
        *mode_out = STORE_MODE_FAST;
        return 0;
    }
    if (line[5] == 'l' && line[6] == 'i' && line[7] == 'v' && line[8] == 'e') {
        *mode_out = STORE_MODE_LIVE;
        return 0;
    }
    return -1;
}

static int parse_store_conf(const char *buf, unsigned n, unsigned *mode_out)
{
    unsigned i = 0;
    unsigned start;
    unsigned line_n;
    unsigned got = 0;
    unsigned mode = STORE_MODE_FAST;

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
        if (parse_mode_line(buf + start, line_n, &mode) != 0)
            return -1;
        got = 1;
    }
    if (got == 0)
        return -1;
    *mode_out = mode;
    return 0;
}

static int load_store_conf(char *buf, unsigned cap, unsigned *n_out)
{
    uint32_t size = 0;
    uint32_t index = 0;
    int got;

    if (!ramdisk_ready() || buf == 0 || cap == 0 || n_out == 0)
        return -1;
    if (ns_kind("/etc/store.conf") != NS_FILE)
        return -1;
    if (overlay_ready() && overlay_has_file("/etc/store.conf")) {
        if (overlay_file_size("/etc/store.conf", &size) != 0)
            return -1;
        if (size == 0 || size > cap)
            return -1;
        got = overlay_pread("/etc/store.conf", 0, buf, size);
        if (got < 0 || (uint32_t)got != size)
            return -1;
        *n_out = (unsigned)size;
        return 0;
    }
    if (ns_ramdisk_file("/etc/store.conf", &index, &size) != 0)
        return -1;
    if (size == 0 || size > cap)
        return -1;
    got = ramdisk_pread(index, 0, buf, size);
    if (got < 0 || (uint32_t)got != size)
        return -1;
    *n_out = (unsigned)size;
    return 0;
}

void store_reload(void)
{
    char buf[CONF_MAX];
    unsigned n = 0;
    unsigned mode = STORE_MODE_FAST;

    st_mode = STORE_MODE_FAST;
    if (load_store_conf(buf, sizeof buf, &n) != 0)
        return;
    if (parse_store_conf(buf, n, &mode) != 0)
        return;
    st_mode = mode;
}

void store_init(void)
{
    store_reload();
}

unsigned store_mode(void)
{
    return st_mode;
}

int store_info(uint32_t field)
{
    store_reload();
    switch (field) {
    case STORE_FIELD_MODE:
        return (int)st_mode;
    case STORE_FIELD_CHANGED:
        return save_changed();
    default:
        return -SYS_EINVAL;
    }
}
