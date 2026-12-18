#ifndef GB_STREAMS_H
#define GB_STREAMS_H
/* Launch a non-terminal producer, then spawn_fg the downstream process.
 * Bind before yielding. -1 for each inherited raw descriptor not needed. */
#define spawn_writer ((int (*)(const char *,const char *))0x30ffu)
#define stream_bind ((int (*)(int,int,int,int))0x3102u)
/* Returns visible ID >= start, -1 end, -2 bad directory. Supply 13 bytes.
 * Directory -1 reads one path component and returns parent, start=255 CWD. */
#define dir_next ((int (*)(int,int,char *))0x3105u)
/* Borrowed file redirection handle only. Never close it. */
#define stream_output_fd ((int (*)(void))0x3108u)
#endif
