#include "unistd.h"
#include "tanux_sys.h"

int open(const char *path, int flags)
{
    if (flags != O_RDONLY)
        return -1;
    return gb_raw_open(path);
}

int close(int fd)
{
    return gb_raw_close(fd);
}

int read(int fd, void *buf, unsigned int count)
{
    return gb_raw_read(fd, buf, count);
}

int write(int fd, const void *buf, unsigned int count)
{
    return gb_raw_write(fd, buf, count);
}

void _exit(int status)
{
    tanux_exit(status);
}
