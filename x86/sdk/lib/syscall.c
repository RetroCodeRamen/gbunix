#include "tanux_sys.h"

int tanux_syscall3(int nr, int a, int b, int c)
{
    int rc;

    __asm__ volatile("int $0x80"
                     : "=a"(rc)
                     : "a"(nr), "b"(a), "c"(b), "d"(c)
                     : "memory");
    return rc;
}

void tanux_exit(int status)
{
    (void)tanux_syscall3(TANUX_SYS_EXIT, status, 0, 0);
    for (;;)
        __asm__ volatile("hlt");
}
