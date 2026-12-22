#ifndef TANUX_USER_PROBE_H
#define TANUX_USER_PROBE_H

#include <stdint.h>

/* Software interrupt used only by the bounded P2b ring-3 diagnostic. */
#define USER_PROBE_VECTOR 0x30u

/* Magic placed in EAX by the user stub before the intentional trap. */
#define USER_PROBE_MAGIC 0x55534552u /* 'USER' */

/*
 * Single controlled ring-3 probe: isolated user pages, intentional trap,
 * verified interrupt frame, then resume in kernel. Not a process model,
 * scheduler, app loader, or general syscall ABI.
 */
int user_probe_run(void);
int user_probe_ok(void);

/* Returns only for an unarmed trap, which the dispatcher rejects. */
void user_probe_on_trap(void);

#endif
