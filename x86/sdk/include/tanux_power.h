#ifndef TANUX_POWER_SDK_H
#define TANUX_POWER_SDK_H

/* PC-only power calls. See x86/docs/ABI-X86.md sys_reboot / sys_poweroff.
 * Allowed for the G-Shell session process tree. Success does not return.
 * Failure returns -1 (C-004b). */

int tanux_reboot(void);
int tanux_poweroff(void);

#endif
