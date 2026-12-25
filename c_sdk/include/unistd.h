#ifndef GB_UNISTD_H
#define GB_UNISTD_H
#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2
/* C-056: longest line in grep and uniq. This folder has no gbunix.h; keep
 * the value equal to c_sdk/sdcc/gbunix.h. */
#define GB_TEXT_LINE_MAX 128
int open(const char *path, int flags);
int close(int fd);
int read(int fd, char *buf, unsigned int count);
int write(int fd, const char *buf, unsigned int count);
int seek(int fd, unsigned int absolute_offset);
int truncate(int fd);
#endif
