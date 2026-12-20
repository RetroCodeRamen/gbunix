#ifndef GB_STREAMS_H
#define GB_STREAMS_H
/* Prepare both stages without executing either; bind commits them.
 * foreground = 0 for producer, 1 for terminal-owning final stage.
 * Cancel and reap staged children on failure; -1 for unused raw descriptors. */
#define spawn_stage ((int (*)(const char *,const char *,int))0x3135u)
/* Ordinary non-terminal spawn (immediately runnable, not for binding). */
#define spawn_writer ((int (*)(const char *,const char *))0x30ffu)
#define stream_bind ((int (*)(int,int,int,int))0x3102u)
/* Returns visible ID >= start, -1 end, -2 bad directory. Supply 13 bytes.
 * Directory -1 reads one path component and returns parent, start=255 CWD. */
#define dir_next ((int (*)(int,int,char *))0x3105u)
/* Borrowed file redirection handle only. Never close it. */
#define stream_output_fd ((int (*)(void))0x3108u)
#endif
