#include "unistd.h"
#include "tanux_sys.h"

static unsigned char gb_modes[8];

static int gb_valid(int fd)
{
    return fd >= 3 && fd <= 7 && gb_modes[fd];
}

int open(const char *path, int flags)
{
    int fd;
    int mode;

    if (path == 0)
        return -1;
    if (flags < 0 || (flags & ~31) || (flags & 3) == 3)
        return -1;
    mode = (flags & 3) == O_RDONLY ? 1 : ((flags & 3) == O_WRONLY ? 2 : 3);
    if ((flags & (O_TRUNC | O_APPEND | O_CREAT)) && !(mode & 2))
        return -1;
    if (mode & 2) {
        fd = gb_raw_canwrite(path);
        if (fd == 0 || (fd < 0 && !(flags & O_CREAT)))
            return -1;
        /* GBC open always uses gb_raw_openwrite; create-mode creates a
         * missing ordinary file. */
        fd = gb_raw_openwrite(path, !!(flags & O_TRUNC));
    } else {
        fd = gb_raw_open(path);
    }
    if (fd < 0)
        return -1;
    if ((flags & O_APPEND) && gb_raw_end(fd) < 0) {
        gb_raw_close(fd);
        return -1;
    }
    if (fd >= 3 && fd <= 7)
        gb_modes[fd] = (unsigned char)(mode | ((flags & O_APPEND) ? 4 : 0));
    return fd;
}

int close(int fd)
{
    int rc;

    rc = gb_raw_close(fd);
    if (fd >= 3 && fd <= 7)
        gb_modes[fd] = 0;
    return rc;
}

int read(int fd, void *buf, unsigned int count)
{
    return gb_raw_read(fd, buf, count);
}

int write(int fd, const void *buf, unsigned int count)
{
    if (fd >= 3 && fd <= 7 && gb_valid(fd) && (gb_modes[fd] & 4) && count &&
        gb_raw_end(fd) < 0)
        return -1;
    return gb_raw_write(fd, buf, count);
}

int seek(int fd, unsigned int offset)
{
    return gb_raw_seek(fd, offset);
}

int truncate(int fd)
{
    return gb_raw_truncate(fd);
}

int chdir(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_CHDIR, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

int mkdir(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_MKDIR, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

int gb_rename(const char *oldpath, const char *newpath)
{
    int rc;

    if (oldpath == 0 || newpath == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_RENAME, (int)(unsigned long)oldpath,
                        (int)(unsigned long)newpath, 0);
    return rc < 0 ? -1 : 0;
}

int gb_unlink(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_UNLINK, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

int gb_rmdir(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_RMDIR, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

int gb_restore(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_RESTORE, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

void _exit(int status)
{
    tanux_exit(status);
    for (;;)
        ;
}
