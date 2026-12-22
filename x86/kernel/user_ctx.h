#ifndef TANUX_USER_CTX_H
#define TANUX_USER_CTX_H

#include <stdint.h>

/*
 * P2d/P2e: one bounded disposable user context plus one kernel-internal
 * process identity. Owns exactly two PMM pages (code + stack), validates
 * entry/stack ranges, and frees those pages immediately on explicit exit
 * or ring-3 fault. Identity (PID, generation, parent, state, exit status)
 * is retained until kernel collect. Not a process table, scheduler, app
 * loader, waitpid, or public syscall ABI. Vector 0x30 remains an armed
 * diagnostic gate only.
 */

#define USER_CTX_OK           0
#define USER_CTX_EXIT         0
#define USER_CTX_FAULT        1
#define USER_CTX_ERR         -1

#define USER_IDENT_PID_KERNEL 1u
#define USER_IDENT_PID_USER   2u

#define USER_IDENT_READY      1
#define USER_IDENT_RUNNING    2
#define USER_IDENT_EXITED     3
#define USER_IDENT_FAULTED    4

#define USER_IDENT_STATUS_OK    0
#define USER_IDENT_STATUS_FAULT 255 /* internal fault status, not a public signal */

int user_ctx_create(void);
int user_ctx_alive(void);
int user_ctx_running(void);

uint32_t user_ctx_code_page(void);
uint32_t user_ctx_stack_page(void);

/* Reject addresses outside the owned code/stack pages. */
int user_ctx_set_entry(uint32_t eip);
int user_ctx_set_stack(uint32_t esp);

/*
 * Enter ring 3 at the validated entry/stack. Returns USER_CTX_EXIT after
 * explicit diagnostic exit, USER_CTX_FAULT after a recovered ring-3 fault,
 * or USER_CTX_ERR on setup/validation failure. On exit or fault the two
 * user pages are freed before return; identity remains until collect.
 */
int user_ctx_run(void);

/* Revoke/free any remaining owned pages. Does not collect identity. Idempotent. */
int user_ctx_cleanup(void);

/* Kernel-internal identity. Queryable while held, including unreaped zombies. */
int user_ident_held(void);
uint32_t user_ident_pid(void);
uint32_t user_ident_parent(void);
uint32_t user_ident_generation(void);
int user_ident_state(void);
int user_ident_exit_status(void);

/*
 * Collect only matching PID+generation of an exited or faulted identity.
 * Rejects a missing identity, a stale generation, and a still-live context.
 */
int user_ident_collect(uint32_t pid, uint32_t generation);

/* Armed handlers. Trap returning 0 resumes ring 3; exit/fault do not return. */
int user_ctx_on_trap(void);
int user_ctx_on_fault(uint32_t vector, uint32_t error);

/*
 * Boot demo: P2d ownership/isolation/fault/cleanup plus P2e identity
 * lifecycle (PID 2, generation, parent 1, unreaped create reject,
 * stale collect reject, matching collect, fault status, free-page restore).
 */
int user_ctx_demo_run(void);

#endif
