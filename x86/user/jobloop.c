/* PC-only looping job and SIGKILL helper. Names stay off the GBC catalog.
 * No arguments: spin until killed. One argument: SIGKILL that PID.
 * G-Shell `kill PID` is the shared force-stop. The one-argument form
 * still takes the last process slot in the jobs test. */
#include "process.h"
#include "stdio.h"

static int parse_pid(const char *s)
{
    int v = 0;

    if (s == 0 || *s == 0)
        return -1;
    while (*s) {
        if (*s < '0' || *s > '9' || v > 3276)
            return -1;
        v = (v << 3) + (v << 1) + (*s++ - '0');
    }
    return v;
}

int main(int argc, char **argv)
{
    int pid;
    int gen;
    volatile unsigned n;

    if (argc >= 2 && argv[1]) {
        pid = parse_pid(argv[1]);
        if (pid < 2) {
            puts("jobloop: bad pid");
            return 1;
        }
        gen = proc_info(pid, PROC_GENERATION);
        /* Unavailable is -1. A 32-bit stamp may be negative after 2^31. */
        if (gen == -1) {
            puts("jobloop: no such job");
            return 1;
        }
        if (proc_signal(pid, gen, SIGKILL) != 0) {
            puts("jobloop: kill failed");
            return 1;
        }
        puts("jobloop: killed");
        return 0;
    }

    puts("jobloop: live");
    n = 0;
    for (;;) {
        volatile unsigned spin;

        for (spin = 0; spin < 200000u; spin++)
            ;
        yield();
        n++;
        if ((n % 20u) == 0)
            puts("jobloop: tick");
    }
}
