#ifndef TANUX_SCHED_H
#define TANUX_SCHED_H

#include <stdint.h>

/*
 * PIT-driven preemptive round-robin for loaded i386 programs.
 * Kernel code is not preempted. Yield, sleep, wait, and blocking
 * input waits follow GBC C-boundary results.
 */

#define SCHED_QUANTUM_TICKS 2u

int sched_active(void);
int sched_run_loaded(void);
void sched_on_tick(int from_user);
void sched_after_terminal(void);
int sched_yield(void);
int sched_sleep(uint32_t ticks);
int sched_wait_child(int pid, int *status_out);
void sched_cooperate(void);
/* Block the caller until user_proc_unblock (pipe.c). */
void sched_block(void);
void sched_mark_staged(uint32_t pid);

#endif
