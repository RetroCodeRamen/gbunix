#ifndef GB_SHELL_PATH_H
#define GB_SHELL_PATH_H
#include <unistd.h>
#include <string.h>
/* i386 shim of c_sdk/sdcc/shell_path.h. Unchanged gsh.c includes this
 * header. Search order matches G-Shell: explicit path, then
 * /usr/local/bin, then /usr/bin. The kernel spawn path uses the ramdisk
 * basename, so a miss in /usr/local/bin still launches a packed name
 * from /usr/bin/NAME. */
static int shell_path(const char *cmd, char *path)
{
    const char *q = cmd;
    char *d = path;

    while (*q && *q != '/')
        ++q;
    if (*q) {
        while ((*d++ = *cmd++))
            ;
        return 1;
    }
    if (strlen(cmd) > 11)
        return 0;
    q = "/usr/local/bin/";
    while (*q)
        *d++ = *q++;
    q = cmd;
    while ((*d++ = *q++))
        ;
    if (gb_raw_resolve(path) >= 0)
        return 1;
    d = path;
    q = "/usr/bin/";
    while (*q)
        *d++ = *q++;
    while ((*d++ = *cmd++))
        ;
    return 1;
}
#endif
