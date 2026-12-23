#ifndef TANUX_LOADER_H
#define TANUX_LOADER_H

#include <stdint.h>

/*
 * P3c i386 program loader. Reads an architecture-tagged GBX image from
 * the ramdisk, maps it at a fixed user base, and runs it as the next
 * user PID. Boot G-Shell is PID 2; a later kernel-shell run keeps
 * counting up.
 * See x86/docs/ABI-X86.md.
 */

#define GBX_I386_MAGIC0     'G'
#define GBX_I386_MAGIC1     'B'
#define GBX_I386_MAGIC2     'X'
#define GBX_I386_ABI        1u
#define GBX_ARCH_SM83       0x53u
#define GBX_ARCH_I386       0x86u
#define GBX_I386_HDR        20u
#define GBX_SM83_ABI        5u

#define USER_IMAGE_BASE     0x08000000u
#define USER_IMAGE_MAX      65536u
#define USER_STACK_BASE     0x08010000u
#define USER_STACK_BYTES    16384u

/* Load and run NAME with optional argument text. Collects the identity afterwards. */
int loader_run(const char *name, const char *args);

/*
 * P3f: load /gsh as PID 2 after diagnostics. Prints why it cannot run or
 * why it returned, then the caller falls back to the kernel shell.
 * Returns 0 if gsh ran (even if it later exited), or -1 if it never started.
 */
int loader_boot_gsh(void);

/* Kernel-shell `gsh`: same loader path as boot, without requiring PID 2. */
int loader_relaunch_gsh(void);

/*
 * Load NAME as a child of the current user process. The child is runnable
 * at once unless it was created by spawn_stage. Overlay replacements and
 * whiteouts apply to the resolved path.
 * argv strings are kernel copies; argv[0] defaults to NAME.
 * Returns 0 and fills *pid_out, or a negative SYS_* error.
 */
int loader_spawn(const char *name, char *const *argv, unsigned argc, int *pid_out);

/*
 * Wait for a direct child. The parent stays blocked until the child
 * exits or faults. Collects the zombie and returns its status.
 */
int loader_wait(int pid, int *status_out);

#endif
