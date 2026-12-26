/* P3e spawn/wait probe. Uses the i386 process.h mappings. */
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

static void put_status(const char *label, int status)
{
    printf("%s %d\n", label, status);
}

/*
 * Wait and prove this parent resumed with its own PID, callee-saved
 * registers, ESP, and a stack canary. Nested wait uses the same check
 * in nest.c. A reused trap stack would clobber these values.
 *
 * Each snapshot stores EBX/ESI/EDI/EBP/ESP directly to a memory struct
 * through EAX. The wait int 0x80 sits in that same sequence so C code
 * cannot reuse those registers between the capture and the syscall.
 * EBX is saved across the wait because the syscall argument occupies
 * it; the kernel still has to restore the trap-time EBX and ESP.
 */
static int wait_resume(int pid, int me, const char *who)
{
    volatile unsigned canary = 0xC0DE5151u;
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

    if (canary != 0xC0DE5151u || getpid() != me ||
        before.ebx != after.ebx || before.esi != after.esi ||
        before.edi != after.edi || before.ebp != after.ebp ||
        before.esp != after.esp) {
        printf("%s: parent resume failed pid %d esp 0x%x\n", who, getpid(),
               after.esp);
        return -2;
    }
    printf("%s: parent resume pid %d esp 0x%x ebx 0x%x esi 0x%x edi 0x%x ebp 0x%x\n",
           who, me, after.esp, after.ebx, after.esi, after.edi, after.ebp);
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
    printf("spawn: pid %d\n", me);
    if (me < 2)
        return 1;

    pid = spawn_fg("echo", "p3e");
    if (pid < 0) {
        puts("spawn: echo failed");
        return 1;
    }
    rc = wait_resume(pid, me, "spawn");
    put_status("spawn: echo status", rc);
    if (rc != 0)
        return 1;

    pid = spawn_fg("cat", "motd.txt");
    if (pid < 0) {
        puts("spawn: cat failed");
        return 1;
    }
    rc = wait_resume(pid, me, "spawn");
    put_status("spawn: cat status", rc);
    if (rc != 0)
        return 1;

    pid = spawn("nest");
    if (pid < 0) {
        puts("spawn: nest failed");
        return 1;
    }
    rc = wait_resume(pid, me, "spawn");
    put_status("spawn: nest status", rc);
    if (rc != 0)
        return 1;

    pid = spawn("fault");
    if (pid < 0) {
        puts("spawn: fault launch failed");
        return 1;
    }
    rc = wait_resume(pid, me, "spawn");
    put_status("spawn: fault status", rc);
    if (rc != 255)
        return 1;

    pid = spawn("orphan");
    if (pid < 0) {
        puts("spawn: orphan launch failed");
        return 1;
    }
    rc = wait_resume(pid, me, "spawn");
    put_status("spawn: orphan status", rc);
    if (rc != 255)
        return 1;

    /* After a faulting child that left a grandchild, all five
     * slots must be usable: this parent plus four READY children. */
    {
        int slot1 = spawn("echo");
        int slot2 = spawn("echo");
        int slot3 = spawn("echo");
        int slot4 = spawn("echo");

        if (slot1 < 0 || slot2 < 0 || slot3 < 0 || slot4 < 0) {
            puts("spawn: slot leak");
            return 1;
        }
        rc = wait_resume(slot1, me, "spawn");
        if (rc != 0)
            return 1;
        rc = wait_resume(slot2, me, "spawn");
        if (rc != 0)
            return 1;
        rc = wait_resume(slot3, me, "spawn");
        if (rc != 0)
            return 1;
        rc = wait_resume(slot4, me, "spawn");
        if (rc != 0)
            return 1;
        puts("spawn: slots ok");
    }

    puts("spawn: ok");
    return 0;
}
