#include "process.h"
#include "tanux_sys.h"

static int map_spawn_error(int rc)
{
    if (rc == -2)
        return SPAWN_NOTFOUND;
    if (rc == -11) /* EAGAIN: process table full (C-004b) */
        return SPAWN_NODESC;
    if (rc == -12)
        return SPAWN_NOMEM;
    if (rc < 0)
        return -1;
    return rc;
}

int getpid(void)
{
    int rc = tanux_syscall3(TANUX_SYS_GETPID, 0, 0, 0);

    return rc < 0 ? -1 : rc;
}

int spawn(const char *path)
{
    char *argv[2];
    int rc;

    if (path == 0)
        return -1;
    argv[0] = (char *)path;
    argv[1] = 0;
    rc = tanux_syscall3(TANUX_SYS_SPAWN, (int)(unsigned long)path,
                        (int)(unsigned long)argv, 0);
    return map_spawn_error(rc);
}

int spawn_fg(const char *path, const char *args)
{
    char store[72];
    char *argv[9];
    unsigned argc = 0;
    unsigned n = 0;
    int rc;

    if (path == 0)
        return -1;
    argv[argc++] = (char *)path;
    if (args) {
        while (*args == ' ')
            args++;
        while (*args && argc < 8u) {
            argv[argc++] = store + n;
            while (*args && *args != ' ') {
                if (n + 1u >= sizeof store)
                    return -1;
                store[n++] = *args++;
            }
            if (n >= sizeof store)
                return -1;
            store[n++] = 0;
            while (*args == ' ')
                args++;
        }
        if (*args)
            return -1;
    }
    argv[argc] = 0;
    rc = tanux_syscall3(TANUX_SYS_SPAWN, (int)(unsigned long)path,
                        (int)(unsigned long)argv, 1); /* foreground */
    if (rc == -2)
        return SPAWN_NOTFOUND;
    return map_spawn_error(rc);
}

int spawn_stage(const char *path, const char *args, int foreground)
{
    char store[72];
    char *argv[9];
    unsigned argc = 0;
    unsigned n = 0;
    int rc;

    (void)foreground;
    if (path == 0)
        return -1;
    argv[argc++] = (char *)path;
    if (args) {
        while (*args == ' ')
            args++;
        while (*args && argc < 8u) {
            argv[argc++] = store + n;
            while (*args && *args != ' ') {
                if (n + 1u >= sizeof store)
                    return -1;
                store[n++] = *args++;
            }
            if (n >= sizeof store)
                return -1;
            store[n++] = 0;
            while (*args == ' ')
                args++;
        }
        if (*args)
            return -1;
    }
    argv[argc] = 0;
    rc = tanux_syscall3(TANUX_SYS_SPAWN_STAGE, (int)(unsigned long)path,
                        (int)(unsigned long)argv, foreground);
    return map_spawn_error(rc);
}

int proc_kill(int pid)
{
    int gen;

    if (pid < 2)
        return -1;
    gen = proc_info(pid, PROC_GENERATION);
    if (gen < 0)
        return -1;
    return proc_kill_gen(pid, gen);
}

int waitpid(int pid)
{
    int rc = tanux_syscall3(TANUX_SYS_WAIT, pid, 0, 0);

    return rc < 0 ? -1 : rc;
}

int yield(void)
{
    int rc = tanux_syscall3(TANUX_SYS_YIELD, 0, 0, 0);

    return rc < 0 ? -1 : 0;
}

int proc_next(int after)
{
    return tanux_syscall3(TANUX_SYS_PROC_NEXT, after, 0, 0);
}

int proc_info(int pid, int field)
{
    return tanux_syscall3(TANUX_SYS_PROC_INFO, pid, field, 0);
}

int proc_kill_gen(int pid, int generation)
{
    int rc = tanux_syscall3(TANUX_SYS_PROC_KILLGEN, pid, generation, 0);

    return rc < 0 ? -1 : 0;
}

int proc_signal(int pid, int generation, int sig)
{
    return tanux_syscall3(TANUX_SYS_PROC_SIGNAL, pid, generation, sig);
}

/* Mailbox IPC is not in this slice. Packed procdemo sources still link. */
int send(int pid, int value)
{
    (void)pid;
    (void)value;
    return -1;
}

int recv(void)
{
    return -1;
}

int recv_wait(void)
{
    return -1;
}

int peer_status(void)
{
    return -1;
}

int proc_swap(int pid, int generation, int op)
{
    if (op == PROC_SWAP_POLICY)
        return tanux_syscall3(TANUX_SYS_SWAP_POLICY, generation, 0, 0);
    (void)pid;
    return -1;
}

int poll_key(void)
{
    int rc = tanux_syscall3(TANUX_SYS_TERM_POLL, 0, 0, 0);

    return rc < 0 ? -1 : rc;
}

int sleep_ticks(int ticks)
{
    int rc = tanux_syscall3(TANUX_SYS_SLEEP, ticks, 0, 0);

    return rc < 0 ? -1 : 0;
}

int proc_namechar(int pid, int index)
{
    return tanux_syscall3(TANUX_SYS_PROC_NAMECHAR, pid, index, 0);
}

int proc_snap(int pid, void *buf, unsigned int len)
{
    int rc;

    if (buf == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_PROC_SNAP, pid, (int)(unsigned long)buf,
                        (int)len);
    return rc < 0 ? -1 : 0;
}
