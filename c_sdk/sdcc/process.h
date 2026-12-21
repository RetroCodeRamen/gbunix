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
/* V11 M3 prototype: explicit SRAM-backed suspension (docs/M3-BACKING-DEVELOPMENT.md).
   proc_swap(pid, generation, op) copies a live, non-root, unsegmented,
   lease-free process image to ephemeral GBUFS backing and frees its WRAM
   (PROC_SUSPEND), or copies it back to the same bank and address
   (PROC_RESUME). Same permission as proc_kill_gen. Never automatic; never
   the caller, the terminal owner or its ancestors. Suspended processes do
   not survive a reboot or group teardown. proc_info(pid,PROC_STATE) is 7. */
#define proc_swap ((int (*)(int,int,int))0x3138u)
#define PROC_SUSPEND 1
#define PROC_RESUME 2
#define proc_suspend(p,g) proc_swap((p),(g),PROC_SUSPEND)
#define proc_resume(p,g) proc_swap((p),(g),PROC_RESUME)
#define SWAP_INVALID (-1)     /* bad op, or outside a task group */
#define SWAP_NOPROC (-2)      /* no such PID/generation */
#define SWAP_DENIED (-3)      /* kill policy refuses (root, self, unrelated) */
#define SWAP_UNSUPPORTED (-4) /* segments, leases, terminal owner/ancestor, staged */
#define SWAP_BUSY (-5)        /* already in that state, or volume write-blocked */
#define SWAP_NOSPACE (-6)     /* too few free GBUFS blocks (4 are always kept) */
#define SWAP_ADDRINUSE (-7)   /* original bank/address now occupied: retry later */
#define SWAP_WRITEFAIL (-8)   /* backing verify failed; process left resident */
#define SWAP_LOST (-9)        /* backing invalid; process terminated (status 139) */
#define PROC_STATE_SUSPENDED 7
#define PROC_BACKING 14        /* backing blocks held, 0 if resident */
#define PROC_IMAGE 15          /* suspended image bytes, 0 if resident */
#define PROC_SYS_BACKING 17    /* GBUFS blocks currently held as backing */
#define PROC_SYS_SUSPENDED 18  /* suspended processes */
/* V11 M3b, experimental (docs/M3B-AUTOMATIC-BACKING.md): opt-in automatic
   policy for the current task group. Session root only; off by default and
   at every group start. When on, a spawn that finds no free extent may
   auto-suspend one eligible process whose removal makes the new image fit;
   auto-suspended processes are restored to their original range when it is
   free, at yield/sleep_ticks/recv_wait/waitpid. Explicit suspensions are
   never auto-resumed. Returns the previous mode (0/1) or SWAP_INVALID /
   SWAP_DENIED. G-Shell exposes it as `swap [on|off]` (V11 M3c,
   docs/M3C-BACKING-INTEGRATION.md). */
#define PROC_SWAP_POLICY 3
#define proc_swap_policy(on) proc_swap(0,(on),PROC_SWAP_POLICY)
/* V11 M4a (docs/M4A-SIGNALS.md): generation-checked signals. No handler is
   ever called by the kernel. proc_signal(pid, generation, sig) checks PID
   and generation against the same process and the proc_kill_gen authority
   (never PID 1 or the caller). sig 0 only probes. Default actions end the
   process with status 128+sig: SIGINT 130, SIGKILL 137, SIGTERM 143.
   SIGINT and SIGTERM can be caught: the kernel then only records them, and
   the process reads them with sig_pending() when it chooses. The same
   signal arriving again while still pending takes its default action;
   SIGKILL is never caught. Start+Select sends SIGINT to the terminal owner.
   Catch masks and pending bits start empty in every new process. */
#define proc_signal ((int (*)(int,int,int))0x313bu)
#define SIGINT 2
#define SIGKILL 9
#define SIGTERM 15
#define SIGF_INT 1               /* mask/pending bit for SIGINT */
#define SIGF_TERM 2              /* mask/pending bit for SIGTERM */
#define SIG_CATCH 0x40
#define SIG_PENDING 0x41
#define sig_catch(mask) proc_signal(0,(mask),SIG_CATCH)  /* previous mask */
#define sig_pending() proc_signal(0,0,SIG_PENDING)       /* read and clear */
#define SIG_INVALID (-1)         /* unknown signal/op/mask, or outside a group */
#define SIG_NOPROC (-2)          /* no such PID/generation */
#define SIG_DENIED (-3)          /* kill policy refuses (root, self, unrelated) */
#define SIG_EXITED (-4)          /* identity held, but the process already ended */
#define PROC_SIGNALS 16          /* pending (bits 0-1) | caught (bits 4-5), 0 once exited */
#define PROC_SIGNALS_WAITING 0x80 /* bit 7: blocked in sig_wait (ABI 6) */
/* System-call ABI 6 (docs/ABI.md): stable logical IDs, extended services
   reached through the numbered gate. sig_wait(ticks), ID 108: sleep until
   a caught signal is pending or `ticks` (1..255) timer ticks pass; returns
   the pending mask (not cleared, read it with sig_pending) or 0 on timeout;
   SIG_INVALID outside a group, for bad ticks, or if nothing is caught.
   A signal recorded while waiting wakes the caller at once. sys_abi(field),
   ID 107: SYS_ABI_VERSION 6, SYS_ABI_DIRECT 106, SYS_ABI_FIRST_EXT 107,
   SYS_ABI_LIMIT (one past the highest ID this kernel dispatches),
   SYS_ABI_CAPACITY 235; -1 otherwise. An undispatched ID returns GB_ENOSYS. */
#include "gbsys.h"
#endif
