#ifndef GB_X86_UNISTD_H
#define GB_X86_UNISTD_H

#include "gbunix.h"
#include "fcntl.h"

#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2

int gb_raw_open(const char *path);
int gb_raw_close(int fd);
int gb_raw_read(int fd, void *buf, unsigned int count);
int gb_raw_write(int fd, const void *buf, unsigned int count);
int gb_raw_resolve(const char *path);

int gb_rename(const char *oldpath, const char *newpath);
int gb_unlink(const char *path);
int gb_rmdir(const char *path);
int gb_restore(const char *path);
int chdir(const char *path);
int mkdir(const char *path);

int open(const char *path, int flags);
int close(int fd);
int read(int fd, void *buf, unsigned int count);
int write(int fd, const void *buf, unsigned int count);
void _exit(int status);

#endif
