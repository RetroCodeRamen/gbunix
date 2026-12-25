#ifndef GBUNIX_X86_PROCESS_H
#define GBUNIX_X86_PROCESS_H

/* i386 mappings of the G-Shell process.h surface.
 * Jump-table addresses are not used. Failures collapse toward the GBC
 * C boundary: the spawn calls return -2 for a missing name, -3 for a full
 * process table and -4 for no memory (C-004b). waitpid and getpid use -1. */

int getpid(void);
int yield(void);
int spawn(const char *path);
int spawn_fg(const char *path, const char *args);
int spawn_stage(const char *path, const char *args, int foreground);
int waitpid(int pid);
int proc_kill(int pid);
int proc_next(int after);
int proc_info(int pid, int field);
int proc_kill_gen(int pid, int generation);
int proc_signal(int pid, int generation, int sig);
int send(int pid, int value);
int recv(void);
int recv_wait(void);
int peer_status(void);
int proc_swap(int pid, int generation, int op);
int poll_key(void);
int sleep_ticks(int ticks);
int proc_namechar(int pid, int index);
int proc_snap(int pid, void *buf, unsigned int len);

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
#define PROC_BANK 10
#define PROC_WAITPID 11
#define PROC_BASE 12
#define PROC_BYTES 13
#define PROC_SYS_IDLE 5
#define PROC_SYS_CAPACITY 10
#define PROC_SYS_LIVE 11
#define PROC_SYS_EPOCH 12
#define PROC_SYS_FREE_BYTES 14
#define PROC_SYS_SWITCH_TICKS 16
#define PROC_STATE_SUSPENDED 7

/* GBC names used by unchanged gbtop.c. PC proc_swap still has no SRAM
 * backing; PROC_SUSPEND and PROC_RESUME return -1. */
#define PROC_SUSPEND 1
#define PROC_RESUME 2
#define proc_suspend(p,g) proc_swap((p),(g),PROC_SUSPEND)
#define proc_resume(p,g) proc_swap((p),(g),PROC_RESUME)

#define PROC_SWAP_POLICY 3
#define proc_swap_policy(on) proc_swap(0, (on), PROC_SWAP_POLICY)

#define SIGINT 2
#define SIGKILL 9
#define SIGTERM 15
#define SIGF_INT 1
#define SIGF_TERM 2
#define SIG_CATCH 0x40
#define SIG_PENDING 0x41
#define sig_catch(mask) proc_signal(0, (mask), SIG_CATCH)
#define sig_pending() proc_signal(0, 0, SIG_PENDING)
#define SIG_INVALID (-1)
#define SIG_NOPROC (-2)
#define SIG_DENIED (-3)
#define SIG_EXITED (-4)
#define PROC_SIGNALS 16

#endif
