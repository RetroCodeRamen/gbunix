#include "pipe.h"
#include "sched.h"
#include "syscall.h"
#include "user_ctx.h"

#include <stdint.h>

static uint8_t ring[PIPE_BYTES];
static uint32_t head;
static uint32_t used;
static uint32_t writer; /* PID, or 0 once that end is gone */
static uint32_t reader;

int pipe_busy(void)
{
    return (writer | reader) != 0;
}

void pipe_open(uint32_t w, uint32_t r)
{
    writer = w;
    reader = r;
    used = 0;
}

void pipe_release(uint32_t pid)
{
    if (pid == writer) {
        writer = 0;
        user_proc_unblock(reader);
    }
    if (pid == reader) {
        reader = 0;
        user_proc_unblock(writer);
    }
}

/*
 * The kernel is not preempted, so a check and the block that follows it
 * cannot miss a wake. The range is checked once: only the calling process
 * could change its own pages, and its pages are mapped whenever it runs.
 */
int32_t pipe_read(uint32_t buf, uint32_t count)
{
    uint8_t *dst = (uint8_t *)(uintptr_t)buf;
    uint32_t n = 0;

    if (!user_ctx_owned_range(buf, count))
        return -SYS_EFAULT;
    /* The first stage without `<` does not own the terminal, so its
     * input is at its end at once (docs/STREAMS.md). */
    if (user_ident_pid() != reader)
        return 0;
    while (count != 0 && used == 0 && writer != 0)
        sched_block();
    while (n < count && used != 0) {
        dst[n++] = ring[head % PIPE_BYTES];
        head++;
        used--;
    }
    user_proc_unblock(writer);
    return (int32_t)n;
}

int32_t pipe_write(uint32_t buf, uint32_t count)
{
    const uint8_t *src = (const uint8_t *)(uintptr_t)buf;
    uint32_t n;

    if (!user_ctx_owned_range(buf, count))
        return -SYS_EFAULT;
    for (n = 0; n < count; n++) {
        while (used == PIPE_BYTES && reader != 0)
            sched_block();
        if (reader == 0)
            return PIPE_BROKEN;
        ring[(head + used) % PIPE_BYTES] = src[n];
        used++;
        user_proc_unblock(reader);
    }
    return (int32_t)n;
}
