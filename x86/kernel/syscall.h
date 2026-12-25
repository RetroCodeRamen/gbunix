#ifndef TANUX_SYSCALL_H
#define TANUX_SYSCALL_H

#include <stdint.h>

/*
 * P3b public x86 syscall ABI v0. Gate is int 0x80, DPL 3.
 * EAX = call number, EBX/ECX/EDX = args, EAX = result or negative error.
 * Vector 0x30 remains the armed diagnostic gate and is not this ABI.
 * See x86/docs/ABI-X86.md.
 */

#define SYS_VECTOR          0x80u

#define SYS_EXIT            1u
#define SYS_READ            2u
#define SYS_WRITE           3u
#define SYS_OPEN            4u
#define SYS_CLOSE           5u
#define SYS_READDIR         6u
#define SYS_GETPID          7u
#define SYS_SPAWN           8u
#define SYS_WAIT            9u
#define SYS_YIELD           10u
#define SYS_PROC_NEXT       11u
#define SYS_PROC_INFO       12u
#define SYS_PROC_KILLGEN    13u
#define SYS_CON_SESSION     14u
#define SYS_CON_RESET       15u
#define SYS_CON_READLINE    16u
#define SYS_CON_PWD         17u
#define SYS_CON_LIST        18u
#define SYS_CHDIR           19u
#define SYS_MKDIR           20u
#define SYS_UNLINK          21u
#define SYS_RMDIR           22u
#define SYS_RENAME          23u
#define SYS_RESTORE         24u
#define SYS_INIT_SWITCH     25u
#define SYS_SWAP_POLICY     26u
#define SYS_TERM_CLEAR      27u
#define SYS_TERM_CELL       28u
#define SYS_TERM_REFRESH    29u
#define SYS_TERM_KEY        30u
#define SYS_TERM_POLL       31u
#define SYS_TERM_ROWCOLOR   32u
#define SYS_TERM_GETCHAR    33u
#define SYS_PROC_NAMECHAR   34u
#define SYS_PROC_SNAP       35u
#define SYS_SLEEP           36u
#define SYS_RESOLVE         37u
#define SYS_DIR_NEXT        38u
#define SYS_MEM_INFO        39u
#define SYS_CREATE          40u
#define SYS_OPENWRITE       41u
#define SYS_SEEK            42u
#define SYS_END             43u
#define SYS_TRUNCATE        44u
#define SYS_CANWRITE        45u
#define SYS_REPLACE         46u
#define SYS_STREAM_BIND     47u
#define SYS_STREAM_OUT      48u
#define SYS_SPAWN_STAGE     49u
#define SYS_REBOOT          50u
#define SYS_POWEROFF        51u
#define SYS_PROC_SIGNAL     52u
#define SYS_DISPLAY         53u
#define SYS_INPUT           54u
#define SYS_STORE           55u
#define SYS_CONSOLE_SIZE    56u
#define SYS_GFX_TILES       57u
#define SYS_GFX_ROW         58u
#define SYS_GFX_SHOW        59u
#define SYS_INPUT_READ      60u

#define SYS_EPERM           1
#define SYS_ENOENT          2
#define SYS_EIO             5
#define SYS_EBADF           9
#define SYS_ECHILD          10
#define SYS_EAGAIN          11
#define SYS_ENOMEM          12
#define SYS_EFAULT          14
#define SYS_EINVAL          22
#define SYS_EMFILE          24
#define SYS_ENOSPC          28
#define SYS_EROFS           30
#define SYS_ENAMETOOLONG    36
#define SYS_ENOSYS          38
#define SYS_ENOTEMPTY       39
#define SYS_EEXIST          17
#define SYS_EBUSY           16
#define SYS_ENOTDIR         20
#define SYS_EISDIR          21

#define SYS_IO_MAX          4096u
#define SYS_PATH_MAX        38u
#define SYS_SPAWN_PATH_MAX  38u
#define SYS_SPAWN_ARGV_MAX  8u

#define SYSCALL_CONTINUED   0
#define SYSCALL_EXITED      1

/*
 * Dispatch one public call. Returns SYSCALL_CONTINUED with *eax_out set,
 * or SYSCALL_EXITED with *status_out set. Never faults the kernel on a
 * bad user pointer.
 */
int syscall_dispatch(uint32_t nr, uint32_t ebx, uint32_t ecx, uint32_t edx,
                     int32_t *eax_out, int *status_out);

/* Boot demo: ring-3 stub uses int 0x80, then shell continuity. */
int syscall_demo_run(void);

#endif
