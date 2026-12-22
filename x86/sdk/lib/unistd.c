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
}
