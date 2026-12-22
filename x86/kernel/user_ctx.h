#ifndef TANUX_USER_CTX_H
#define TANUX_USER_CTX_H

#include <stdint.h>

/*
 * P2d: one bounded disposable user context. Owns exactly two PMM pages
 * (code + stack), validates entry/stack ranges, and cleans up on explicit
 * exit or ring-3 fault. Sequential reuse is allowed only after cleanup.
 * Not a process table, scheduler, app loader, or public syscall ABI.
 * Vector 0x30 remains an armed diagnostic gate only.
 */

#define USER_CTX_OK           0
#define USER_CTX_EXIT         0
#define USER_CTX_FAULT        1
#define USER_CTX_ERR         -1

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
 * or USER_CTX_ERR on setup/validation failure.
 */
int user_ctx_run(void);

/* Revoke user bits, free owned pages, restore supervisor maps. Idempotent. */
int user_ctx_cleanup(void);

/* Armed handlers. Trap returning 0 resumes ring 3; exit/fault do not return. */
int user_ctx_on_trap(void);
int user_ctx_on_fault(uint32_t vector, uint32_t error);

/*
 * Boot demo: ownership, range reject, live second-create reject, exit,
 * cleanup isolation, sequential second context, kernel-read fault,
 * relaunch after fault, and free-page leak check.
 */
int user_ctx_demo_run(void);

#endif
