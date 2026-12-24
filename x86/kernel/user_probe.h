#ifndef TANUX_USER_PROBE_H
#define TANUX_USER_PROBE_H

#include <stdint.h>

/* Software interrupt used only by the bounded ring-3 diagnostic. */
#define USER_PROBE_VECTOR 0x30u

/* Magic placed in EAX by the user stub for the terminal kernel-return path. */
#define USER_PROBE_MAGIC 0x55534552u /* 'USER' */

/*
 * Internal diagnostic ops for the P2c returning path. Not a public syscall
 * ABI and not a stable numbering contract — scoped to the armed probe only.
 * No pointer arguments: integer tokens only.
 */
#define USER_DIAG_OP_IDENT     1u
#define USER_DIAG_RESULT_IDENT 0x31524554u /* 'TER1' */
#define USER_DIAG_TOKEN_IDENT  0x0000A5A5u
#define USER_DIAG_OP_UNKNOWN   0x9ABCDEF0u
#define USER_DIAG_ERR_UNKNOWN  0xE2D10001u

/*
 * Controlled ring-3 probe: isolated user pages, one returning diagnostic
 * service (with explicit unknown-op error), then the existing terminal trap
 * back to kernel. Not a process model, scheduler, app loader, or public ABI.
 */
int user_probe_run(void);
int user_probe_ok(void);

/*
 * Armed probe handler. Returns 0 after a returning service (iret to ring 3).
 * Terminal exit does not return. Returns -1 if the gate was not armed.
 */
int user_probe_on_trap(void);

#endif
