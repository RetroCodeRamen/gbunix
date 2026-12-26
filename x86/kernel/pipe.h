#ifndef TANUX_PIPE_H
#define TANUX_PIPE_H

#include <stdint.h>

/*
 * The one byte stream of a `writer | foreground` pipeline, as on the Game
 * Boy (docs/STREAMS.md, kernel/streams.py): 64 bytes, one binding at a
 * time, endpoints owned by PID until that process ends.
 */
#define PIPE_BYTES  64u
#define PIPE_BROKEN (-0x7FFF)       /* no reader: the caller must end */
#define PIPE_BROKEN_STATUS 141u     /* its exit status (128 + SIGPIPE) */

int pipe_busy(void);
void pipe_open(uint32_t writer, uint32_t reader);
/* PID ended: detach it and wake the other end. */
void pipe_release(uint32_t pid);

/* BUF is a user pointer of the calling process; both may block. */
int32_t pipe_read(uint32_t buf, uint32_t count);
int32_t pipe_write(uint32_t buf, uint32_t count);

#endif
