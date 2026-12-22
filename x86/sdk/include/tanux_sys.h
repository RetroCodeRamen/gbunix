#ifndef TANUX_SYS_H
#define TANUX_SYS_H

/* Private i386 syscall numbers matching x86/docs/ABI-X86.md / P3b-P3f. */

#define TANUX_SYS_EXIT         1
#define TANUX_SYS_READ         2
#define TANUX_SYS_WRITE        3
#define TANUX_SYS_OPEN         4
#define TANUX_SYS_CLOSE        5
#define TANUX_SYS_READDIR      6
#define TANUX_SYS_GETPID       7
#define TANUX_SYS_SPAWN        8
#define TANUX_SYS_WAIT         9
#define TANUX_SYS_YIELD        10
#define TANUX_SYS_PROC_NEXT    11
#define TANUX_SYS_PROC_INFO    12
#define TANUX_SYS_PROC_KILLGEN 13
#define TANUX_SYS_CON_SESSION  14
#define TANUX_SYS_CON_RESET    15
#define TANUX_SYS_CON_READLINE 16
#define TANUX_SYS_CON_PWD      17
#define TANUX_SYS_CON_LIST     18
#define TANUX_SYS_CHDIR        19
#define TANUX_SYS_MKDIR        20
#define TANUX_SYS_UNLINK       21
#define TANUX_SYS_RMDIR        22
#define TANUX_SYS_RENAME       23
#define TANUX_SYS_RESTORE      24
#define TANUX_SYS_INIT_SWITCH  25
#define TANUX_SYS_SWAP_POLICY  26

int tanux_syscall3(int nr, int a, int b, int c);
void tanux_exit(int status);

#endif
