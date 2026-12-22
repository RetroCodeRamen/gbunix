#ifndef TANUX_SYS_H
#define TANUX_SYS_H

/* Private i386 syscall numbers matching x86/docs/ABI-X86.md / P3b. */

#define TANUX_SYS_EXIT     1
#define TANUX_SYS_READ     2
#define TANUX_SYS_WRITE    3
#define TANUX_SYS_OPEN     4
#define TANUX_SYS_CLOSE    5
#define TANUX_SYS_READDIR  6
#define TANUX_SYS_GETPID   7
#define TANUX_SYS_SPAWN    8
#define TANUX_SYS_WAIT     9

int tanux_syscall3(int nr, int a, int b, int c);
void tanux_exit(int status);

#endif
