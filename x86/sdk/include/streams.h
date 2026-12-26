#ifndef GB_X86_STREAMS_H
#define GB_X86_STREAMS_H

/* i386 shim of GBC streams.h. spawn_stage leaves the child staged until
 * stream_bind, which connects WRITER to FOREGROUND with the pipe (writer 0:
 * one stage alone) and installs the file redirects before either runs.
 * cat.c treats a negative stream_output_fd() as console or pipe output. */
int spawn_stage(const char *path, const char *args, int foreground);
int stream_bind(int writer, int foreground, int input, int output);
int stream_output_fd(void);
int dir_next(int dir, int start, char *entry);

#endif
