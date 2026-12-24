/* Spawn a grandchild, leave it unwaited, then fault. */
#include "process.h"
#include "stdio.h"

int main(int argc, char **argv)
{
    volatile int *p = (volatile int *)0;
    int pid;

    (void)argc;
    (void)argv;

    pid = spawn("echo");
    printf("orphan: spawn %d\n", pid);
    if (pid < 0)
        return 1;
    return *p;
}
