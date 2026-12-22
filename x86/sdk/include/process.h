#ifndef GBUNIX_X86_PROCESS_H
#define GBUNIX_X86_PROCESS_H

/* i386 mappings of the G-Shell process.h surface.
 * Jump-table addresses are not used. Failures collapse toward the GBC
 * C boundary: spawn/spawn_fg keep -2 for a missing name and -4 for no
 * memory. Table full is -1, not SPAWN_NODESC. waitpid and getpid use -1. */

int getpid(void);
int yield(void);
int spawn(const char *path);
int spawn_fg(const char *path, const char *args);
int waitpid(int pid);
int proc_next(int after);
int proc_info(int pid, int field);
int proc_kill_gen(int pid, int generation);
int proc_swap(int pid, int generation, int op);

#define SPAWN_NOTFOUND (-2)
#define SPAWN_NODESC (-3)
#define SPAWN_NOMEM (-4)
#define SPAWN_FRAGMENTED (-5)

#define PROC_STATE 0
#define PROC_DISPATCHES 1
#define PROC_FDS 2
#define PROC_MAIL 3
#define PROC_EXIT 4
#define PROC_TICKS 5
#define PROC_PERSISTENT 6
#define PROC_PARENT 7
#define PROC_GENERATION 8
#define PROC_CAN_KILL 9
#define PROC_STATE_SUSPENDED 7

#define PROC_SWAP_POLICY 3
#define proc_swap_policy(on) proc_swap(0, (on), PROC_SWAP_POLICY)

#endif
