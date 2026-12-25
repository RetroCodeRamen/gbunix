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
#define TANUX_SYS_TERM_CLEAR   27
#define TANUX_SYS_TERM_CELL    28
#define TANUX_SYS_TERM_REFRESH 29
#define TANUX_SYS_TERM_KEY     30
#define TANUX_SYS_TERM_POLL    31
#define TANUX_SYS_TERM_ROWCOLOR 32
#define TANUX_SYS_TERM_GETCHAR 33
#define TANUX_SYS_PROC_NAMECHAR 34
#define TANUX_SYS_PROC_SNAP    35
#define TANUX_SYS_SLEEP        36
#define TANUX_SYS_RESOLVE      37
#define TANUX_SYS_DIR_NEXT     38
#define TANUX_SYS_MEM_INFO     39
#define TANUX_SYS_CREATE       40
#define TANUX_SYS_OPENWRITE    41
#define TANUX_SYS_SEEK         42
#define TANUX_SYS_END          43
#define TANUX_SYS_TRUNCATE     44
#define TANUX_SYS_CANWRITE     45
#define TANUX_SYS_REPLACE      46
#define TANUX_SYS_STREAM_BIND  47
#define TANUX_SYS_STREAM_OUT   48
#define TANUX_SYS_SPAWN_STAGE  49
#define TANUX_SYS_REBOOT       50
#define TANUX_SYS_POWEROFF     51
#define TANUX_SYS_PROC_SIGNAL  52
#define TANUX_SYS_DISPLAY      53
#define TANUX_SYS_INPUT        54
#define TANUX_SYS_STORE        55
#define TANUX_SYS_CONSOLE_SIZE 56
#define TANUX_SYS_GFX_TILES    57
#define TANUX_SYS_GFX_ROW      58
#define TANUX_SYS_GFX_SHOW     59
#define TANUX_SYS_INPUT_READ   60

int tanux_syscall3(int nr, int a, int b, int c);
void tanux_exit(int status);

#endif
