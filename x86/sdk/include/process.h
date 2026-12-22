#ifndef GBUNIX_X86_PROCESS_H
#define GBUNIX_X86_PROCESS_H

/* i386 mappings of the G-Shell process.h spawn/wait/getpid surface.
 * Jump-table addresses are not used. Failures collapse toward the GBC
 * C boundary: spawn/spawn_fg keep -2 for a missing name and -4 for no
 * memory. Table full is -1, not SPAWN_NODESC. waitpid and getpid use -1. */

int getpid(void);
int spawn(const char *path);
int spawn_fg(const char *path, const char *args);
int waitpid(int pid);

#define SPAWN_NOTFOUND (-2)
#define SPAWN_NODESC (-3)
#define SPAWN_NOMEM (-4)

#endif
