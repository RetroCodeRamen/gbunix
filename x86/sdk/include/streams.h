#ifndef GB_X86_STREAMS_H
#define GB_X86_STREAMS_H

/* i386 shim: no stream redirection in this checkpoint. cat.c treats a
 * negative stream_output_fd() as console output through gb_putc.
 * static inline so ls.c and pwd.c, which include this header for
 * dir_next only, do not trip -Wunused-function under -Werror. */
static inline int stream_output_fd(void)
{
    return -1;
}

int dir_next(int dir, int start, char *entry);

#endif
