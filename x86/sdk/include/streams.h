#ifndef GB_X86_STREAMS_H
#define GB_X86_STREAMS_H

/* i386 shim of GBC streams.h. spawn_stage leaves the child staged until
 * stream_bind; stream_bind installs file redirects before that run.
 * A non-zero writer is rejected until pipes exist.
 * cat.c treats a negative stream_output_fd() as console output. */
int spawn_stage(const char *path, const char *args, int foreground);
int stream_bind(int writer, int foreground, int input, int output);
int stream_output_fd(void);
int dir_next(int dir, int start, char *entry);

#endif
