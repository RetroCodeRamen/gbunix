#ifndef GBUNIX_PROCESS_H
#define GBUNIX_PROCESS_H
/* Cooperative process groups. PIDs are logical 15-bit identities (root 1),
   independent of descriptor, memory bank or launch order; never assume they
   are small or contiguous. Enumerate with proc_next and confirm identity with
   PROC_GENERATION. -1 means unavailable, empty, or peer live. */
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
#define PROC_BANK 10      /* WRAM bank holding the executable, 0 once exited */
#define PROC_WAITPID 11   /* PID this process waits for, 0 if none */
#define PROC_BASE 12      /* executable address, 0 once exited (unsigned) */
#define PROC_BYTES 13     /* actual reserved WRAM bytes, 0 once exited */
/* proc_info(0, field): system accounting. */
#define PROC_SYS_IDLE 5
#define PROC_SYS_CAPACITY 10   /* descriptor storage limit of this build */
#define PROC_SYS_LIVE 11       /* descriptors currently held */
#define PROC_SYS_EPOCH 12      /* changes whenever the table changes */
#define PROC_SYS_FREE_BANKS 13 /* entirely unowned executable/workspace banks */
#define PROC_SYS_FREE_BYTES 14 /* free executable extent bytes in pool */
#define PROC_SYS_SWITCH_TICKS 16 /* sampled timer ticks pending at dispatch completion */
#define PROC_SYS_LARGEST 15    /* largest contiguous pool hole, in bytes */
/* Smallest held PID greater than `after` (live, blocked, zombie or not yet
   reused), or -1. Start with 0. Stable across concurrent exits/spawns. */
#define proc_next ((int (*)(int))0x3132u)
/* Spawn: positive PID, -2 unresolved path (spawn_fg), -3 no descriptor,
   -4 no free WRAM bank, -1 other failure. */
#define SPAWN_NOTFOUND (-2)
#define SPAWN_NODESC (-3)
#define SPAWN_NOMEM (-4)
#define SPAWN_FRAGMENTED (-5)
#define spawn_fg ((int (*)(const char *,const char *))0x30d8u)
#define spawn ((int (*)(const char *))0x30a8u)
#define recv_wait ((int (*)(void))0x30aeu)
/* Collect each child, including killed ones; its PID is held until then. */
#define waitpid ((int (*)(int))0x30b1u)
#define sleep_ticks ((int (*)(int))0x30b4u)
#define proc_namechar ((int (*)(int,int))0x30bau)
#endif
