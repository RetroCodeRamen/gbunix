#ifndef GB_X86_STREAMS_H
#define GB_X86_STREAMS_H

/* i386 shim: no stream redirection in this checkpoint. cat.c treats a
 * negative stream_output_fd() as console output through gb_putc. */
static int stream_output_fd(void)
{
    return -1;
}

#endif
