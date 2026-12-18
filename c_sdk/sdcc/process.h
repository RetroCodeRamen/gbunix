#ifndef GBUNIX_PROCESS_H
#define GBUNIX_PROCESS_H
/* Four-slot cooperative groups. -1 means unavailable, empty, or peer live. */
#define getpid ((int (*)(void))0x3090u)
#define yield ((int (*)(void))0x308du)
#define send ((int (*)(int,int))0x3093u)
#define recv ((int (*)(void))0x3096u)
#define peer_status ((int (*)(void))0x3099u)
#define proc_info ((int (*)(int,int))0x309cu)
#define proc_kill ((int (*)(int))0x309fu)
/* Reject stale handles. Generations never repeat within a session. */
#define proc_kill_gen ((int (*)(int,int))0x30f6u)
#define storage_capacity ((int (*)(void))0x30d5u)
#define storage_used ((int (*)(void))0x30a2u)
#define poll_key ((int (*)(void))0x30a5u)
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
#define PROC_MAX 4
/* Foreground launch: -2 unresolved path, -1 other failure, positive PID. */
#define SPAWN_NOTFOUND (-2)
#define spawn_fg ((int (*)(const char *,const char *))0x30d8u)
#define spawn ((int (*)(const char *))0x30a8u)
#define recv_wait ((int (*)(void))0x30aeu)
/* Collect each child before reusing its slot, including killed children. */
#define waitpid ((int (*)(int))0x30b1u)
#define sleep_ticks ((int (*)(int))0x30b4u)
#define proc_namechar ((int (*)(int,int))0x30bau)
#endif
