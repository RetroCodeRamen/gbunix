#ifndef GB_UNISTD_H
#define GB_UNISTD_H
#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2
/* C-056: GB_TEXT_LINE_MAX, longest line in grep and uniq. The path is
 * relative to this file, because host-C has no other include folder. */
#include "../sdcc/gblimits.h"
int open(const char *path, int flags);
int close(int fd);
int read(int fd, char *buf, unsigned int count);
int write(int fd, const char *buf, unsigned int count);
int seek(int fd, unsigned int absolute_offset);
int truncate(int fd);
#endif
