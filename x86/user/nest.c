/* Nested spawn until the four-slot process table is full. */
#include "process.h"
#include "stdio.h"
#include "tanux_sys.h"

struct resume_regs {
    unsigned ebx;
    unsigned esi;
    unsigned edi;
    unsigned ebp;
    unsigned esp;
};

static int wait_resume(int pid, int me)
{
    volatile unsigned canary = 0x5A5AC0DEu;
    struct resume_regs before;
    struct resume_regs after;
    struct resume_regs *afterp = &after;
    int wpid = pid;
    int rc;

    __asm__ volatile(
        "movl %%ebx, 0(%%eax)\n\t"
        "movl %%esi, 4(%%eax)\n\t"
        "movl %%edi, 8(%%eax)\n\t"
        "movl %%ebp, 12(%%eax)\n\t"
        "movl %%esp, 16(%%eax)\n\t"
        "pushl %%ebx\n\t"
        "movl %[nr], %%eax\n\t"
        "movl %[wpid], %%ebx\n\t"
        "xorl %%ecx, %%ecx\n\t"
        "xorl %%edx, %%edx\n\t"
        "int $0x80\n\t"
        "movl %%eax, %[rc]\n\t"
        "popl %%ebx\n\t"
        "movl %[afterp], %%eax\n\t"
        "movl %%ebx, 0(%%eax)\n\t"
        "movl %%esi, 4(%%eax)\n\t"
        "movl %%edi, 8(%%eax)\n\t"
        "movl %%ebp, 12(%%eax)\n\t"
        "movl %%esp, 16(%%eax)"
        : [rc] "=m"(rc)
        : "a"(&before),
          [afterp] "m"(afterp),
          [nr] "i"(TANUX_SYS_WAIT),
          [wpid] "m"(wpid)
        : "ebx", "ecx", "edx", "memory", "cc");

    if (rc < 0)
        rc = -1;

    if (canary != 0x5A5AC0DEu || getpid() != me ||
        before.ebx != after.ebx || before.esi != after.esi ||
        before.edi != after.edi || before.ebp != after.ebp ||
        before.esp != after.esp) {
        printf("nest: parent resume failed pid %d esp 0x%x\n", getpid(),
               after.esp);
        return -2;
    }
    printf("nest: parent resume pid %d esp 0x%x ebx 0x%x esi 0x%x edi 0x%x ebp 0x%x\n",
           me, after.esp, after.ebx, after.esi, after.edi, after.ebp);
    return rc;
}

int main(int argc, char **argv)
{
    int me;
    int pid;
    int rc;

    (void)argc;
    (void)argv;

    me = getpid();
    pid = spawn("nest");
    if (pid < 0) {
        printf("nest: depth rejected %d\n", pid);
        return 0;
    }
    rc = wait_resume(pid, me);
    if (rc != 0)
        return 1;
    return 0;
}
