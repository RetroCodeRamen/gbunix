#ifndef GB_X86_UNISTD_H
#define GB_X86_UNISTD_H

#include "gbunix.h"
#include "fcntl.h"

#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2

int gb_raw_open(const char *path);
int gb_raw_create(const char *path);
int gb_raw_openwrite(const char *path, unsigned int truncate);
int gb_raw_close(int fd);
int gb_raw_read(int fd, void *buf, unsigned int count);
int gb_raw_write(int fd, const void *buf, unsigned int count);
int gb_raw_seek(int fd, unsigned int offset);
int gb_raw_end(int fd);
int gb_raw_truncate(int fd);
int gb_raw_canwrite(const char *path);
int gb_raw_resolve(const char *path);
int gb_replace_if(const char *path, const void *data, unsigned int len,
                  const void *expected, unsigned int expected_len);

#define GB_REPLACE_MAX 224u
#define GB_ABSENT 0xffffu
#define GB_ANY 0xfffeu
#define gb_replace(path, data, len) gb_replace_if((path), (data), (len), 0, GB_ANY)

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
int seek(int fd, unsigned int offset);
int truncate(int fd);
void _exit(int status) __attribute__((noreturn));

#endif
