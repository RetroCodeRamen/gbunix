#include "canvas.h"
#include "cpu.h"
#include "display.h"
#include "event.h"
#include "gshsvc.h"
#include "input.h"
#include "kbd.h"
#include "store.h"
#include "ns.h"
#include "pmm.h"
#include "power.h"
#include "ramdisk.h"
#include "save.h"
#include "serial.h"
#include "loader.h"
#include "overlay.h"
#include "pit.h"
#include "sched.h"
#include "syscall.h"
#include "term.h"
#include "user_ctx.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);

#define STDIN_LINE_MAX 72u

static uint8_t stdin_line[STDIN_LINE_MAX];
static unsigned stdin_len;
static unsigned stdin_pos;

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void both_putc(char c)
{
    vga_putc(c);
    serial_putc(c);
}

static void both_putu32(uint32_t value)
{
    char tmp[11];
    char out[11];
    unsigned n = 0;
    unsigned i;

    if (value == 0) {
        both_puts("0");
        return;
    }
    while (value != 0) {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    out[n] = 0;
    both_puts(out);
}

static int32_t err(int code)
{
    return -(int32_t)code;
}

static int copy_path(uint32_t uptr, char *out)
{
    unsigned i;

    if (out == 0)
        return SYS_EFAULT;
    for (i = 0; i < SYS_PATH_MAX; i++) {
        uint8_t ch;

        if (uptr + i < uptr)
            return SYS_EFAULT;
        if (!user_ctx_owned_range(uptr + i, 1u))
            return SYS_EFAULT;
        if (user_ctx_copy_from_user(uptr + i, &ch, 1u) != 0)
            return SYS_EFAULT;
        out[i] = (char)ch;
        if (ch == 0)
            return i == 0 ? SYS_EINVAL : 0;
    }
    return SYS_ENAMETOOLONG;
}

static int canon_path(uint32_t uptr, char *canon)
{
    char path[SYS_PATH_MAX];
    int rc;

    rc = copy_path(uptr, path);
    if (rc != 0)
        return rc;
    return ns_canon(user_cwd(), path, canon);
}

static int copy_spawn_path(uint32_t uptr, char *out)
{
    unsigned i;

    if (out == 0)
        return SYS_EFAULT;
    for (i = 0; i < SYS_SPAWN_PATH_MAX; i++) {
        uint8_t ch;

        if (uptr + i < uptr)
            return SYS_EFAULT;
        if (!user_ctx_owned_range(uptr + i, 1u))
            return SYS_EFAULT;
        if (user_ctx_copy_from_user(uptr + i, &ch, 1u) != 0)
            return SYS_EFAULT;
        out[i] = (char)ch;
        if (ch == 0)
            return i == 0 ? SYS_EINVAL : 0;
    }
    return SYS_ENAMETOOLONG;
}

static char spawn_arg_store[SYS_SPAWN_ARGV_MAX][SYS_SPAWN_PATH_MAX];
static char *spawn_argv[SYS_SPAWN_ARGV_MAX + 1u];

static int copy_spawn_argv(uint32_t argv_ptr, unsigned *argc_out)
{
    unsigned argc = 0;

    if (argc_out)
        *argc_out = 0;
    if (argv_ptr == 0) {
        spawn_argv[0] = 0;
        return 0;
    }
    if (!user_ctx_owned_range(argv_ptr, 4u))
        return SYS_EFAULT;
    for (argc = 0; argc < SYS_SPAWN_ARGV_MAX; argc++) {
        uint32_t strp = 0;
        unsigned i;

        if (!user_ctx_owned_range(argv_ptr + argc * 4u, 4u))
            return SYS_EFAULT;
        if (user_ctx_copy_from_user(argv_ptr + argc * 4u, &strp, 4u) != 0)
            return SYS_EFAULT;
        if (strp == 0)
            break;
        for (i = 0; i < SYS_SPAWN_PATH_MAX; i++) {
            uint8_t ch;

            if (strp + i < strp)
                return SYS_EFAULT;
            if (!user_ctx_owned_range(strp + i, 1u))
                return SYS_EFAULT;
            if (user_ctx_copy_from_user(strp + i, &ch, 1u) != 0)
                return SYS_EFAULT;
            spawn_arg_store[argc][i] = (char)ch;
            if (ch == 0)
                break;
        }
        if (i == SYS_SPAWN_PATH_MAX)
            return SYS_ENAMETOOLONG;
        spawn_argv[argc] = spawn_arg_store[argc];
    }
    if (argc == SYS_SPAWN_ARGV_MAX) {
        uint32_t extra = 0;

        if (!user_ctx_owned_range(argv_ptr + argc * 4u, 4u))
            return SYS_EFAULT;
        if (user_ctx_copy_from_user(argv_ptr + argc * 4u, &extra, 4u) != 0)
            return SYS_EFAULT;
        if (extra != 0)
            return SYS_EINVAL;
    }
    spawn_argv[argc] = 0;
    if (argc_out)
        *argc_out = argc;
    return 0;
}

static int32_t sys_write_console(int fd, uint32_t buf, uint32_t count)
{
    uint8_t tmp[64];
    uint32_t done = 0;

    if (count > SYS_IO_MAX)
        return err(SYS_EFAULT);
    if (!user_ctx_owned_range(buf, count == 0 ? 1u : count))
        return err(SYS_EFAULT);
    if (count == 0)
        return 0;

    while (done < count) {
        uint32_t chunk = count - done;
        uint32_t i;

        if (chunk > sizeof tmp)
            chunk = (uint32_t)sizeof tmp;
        if (user_ctx_copy_from_user(buf + done, tmp, chunk) != 0)
            return err(SYS_EFAULT);
        for (i = 0; i < chunk; i++)
            both_putc((char)tmp[i]);
        done += chunk;
    }
    (void)fd;
    return (int32_t)count;
}

static int stdin_fill_line(void)
{
    stdin_len = 0;
    stdin_pos = 0;

    for (;;) {
        int ch;

        cpu_sti();
        power_poll();
        (void)kbd_sigint_take();
        vga_scroll_service();
        ch = kbd_getchar();
        if (ch < 0) {
            sched_cooperate();
            continue;
        }
        vga_scroll_live();
        cpu_cli();

        if (ch == 0x04) {
            /* Ctrl+D ends text input. Empty line is EOF. */
            return 0;
        }
        if (ch == '\b') {
            if (stdin_len > 0) {
                stdin_len--;
                both_putc('\b');
                both_putc(' ');
                both_putc('\b');
            }
            continue;
        }
        if (ch == '\n') {
            both_putc('\n');
            if (stdin_len < STDIN_LINE_MAX)
                stdin_line[stdin_len++] = (uint8_t)'\n';
            return 0;
        }
        if (ch < 32 || ch > 126)
            continue;
        if (stdin_len + 1u >= STDIN_LINE_MAX) {
            both_puts("\nsyscall: line too long\n");
            while (ch != '\n') {
                cpu_sti();
                power_poll();
                vga_scroll_service();
                ch = kbd_getchar();
                if (ch < 0)
                    sched_cooperate();
                else {
                    vga_scroll_live();
                    cpu_cli();
                }
            }
            stdin_len = 0;
            stdin_pos = 0;
            return 0;
        }
        stdin_line[stdin_len++] = (uint8_t)ch;
        both_putc((char)ch);
    }
}

static int32_t sys_read_stdin(uint32_t buf, uint32_t count)
{
    uint32_t n;

    if (count > SYS_IO_MAX)
        return err(SYS_EFAULT);
    if (!user_ctx_owned_range(buf, count == 0 ? 1u : count))
        return err(SYS_EFAULT);
    if (count == 0)
        return 0;

    if (stdin_pos >= stdin_len) {
        if (stdin_fill_line() != 0)
            return err(SYS_EINVAL);
    }
    n = stdin_len - stdin_pos;
    if (n > count)
        n = count;
    if (n == 0)
        return 0;
    if (user_ctx_copy_to_user(buf, stdin_line + stdin_pos, n) != 0)
        return err(SYS_EFAULT);
    stdin_pos += n;
    return (int32_t)n;
}

static int refresh_ov_fd_size(int fd, uint32_t index, uint32_t *size)
{
    uint32_t live = 0;

    if (!user_fd_is_overlay(fd))
        return 0;
    if (overlay_slot_size((int)index, &live) != 0)
        return -1;
    if (size)
        *size = live;
    return user_fd_file_set_size(fd, live) == USER_CTX_OK ? 0 : -1;
}

static int32_t sys_read_file(int fd, uint32_t buf, uint32_t count)
{
    uint8_t tmp[64];
    uint32_t done = 0;
    uint32_t index;
    uint32_t offset;
    uint32_t size;

    if (count > SYS_IO_MAX)
        return err(SYS_EFAULT);
    if (!user_ctx_owned_range(buf, count == 0 ? 1u : count))
        return err(SYS_EFAULT);
    if (count == 0)
        return 0;
    if (user_fd_file_info(fd, &index, &offset, &size) != 0)
        return err(SYS_EBADF);
    if (refresh_ov_fd_size(fd, index, &size) != 0)
        return err(SYS_EBADF);
    if (offset >= size)
        return 0;
    if (count > size - offset)
        count = size - offset;

    while (done < count) {
        uint32_t chunk = count - done;
        int got;

        if (chunk > sizeof tmp)
            chunk = (uint32_t)sizeof tmp;
        if (user_fd_is_overlay(fd))
            got = overlay_pread_slot((int)index, offset + done, tmp, chunk);
        else
            got = ramdisk_pread(index, offset + done, tmp, chunk);
        if (got < 0)
            return err(SYS_EBADF);
        if (got == 0)
            break;
        if (user_ctx_copy_to_user(buf + done, tmp, (uint32_t)got) != 0)
            return err(SYS_EFAULT);
        done += (uint32_t)got;
        if ((uint32_t)got < chunk)
            break;
    }
    if (user_fd_file_advance(fd, done) != 0)
        return err(SYS_EBADF);
    return (int32_t)done;
}

static int32_t sys_write_file(int fd, uint32_t buf, uint32_t count)
{
    uint8_t tmp[64];
    uint32_t done = 0;
    uint32_t index;
    uint32_t offset;
    uint32_t size;
    uint32_t new_size = 0;

    if (!user_fd_file_writable(fd) &&
        !(fd == 1 && user_fd_kind(1) == USER_FD_OVFILE))
        return err(SYS_EROFS);
    if (count > SYS_IO_MAX)
        return err(SYS_EFAULT);
    if (!user_ctx_owned_range(buf, count == 0 ? 1u : count))
        return err(SYS_EFAULT);
    if (count == 0)
        return 0;
    if (user_fd_file_info(fd, &index, &offset, &size) != 0)
        return err(SYS_EBADF);
    if (refresh_ov_fd_size(fd, index, &size) != 0)
        return err(SYS_EBADF);

    while (done < count) {
        uint32_t chunk = count - done;
        int rc;

        if (chunk > sizeof tmp)
            chunk = (uint32_t)sizeof tmp;
        if (user_ctx_copy_from_user(buf + done, tmp, chunk) != 0) {
            if (done == 0)
                return err(SYS_EFAULT);
            if (user_fd_file_set_size(fd, new_size) != 0 ||
                user_fd_file_advance(fd, done) != 0)
                return err(SYS_EBADF);
            user_fd_sync_redirect_pair(fd);
            return (int32_t)done;
        }
        rc = overlay_pwrite_slot((int)index, offset + done, tmp, chunk,
                                 &new_size);
        if (rc != 0) {
            if (done == 0)
                return err(rc);
            if (user_fd_file_set_size(fd, new_size) != 0 ||
                user_fd_file_advance(fd, done) != 0)
                return err(SYS_EBADF);
            user_fd_sync_redirect_pair(fd);
            return (int32_t)done;
        }
        done += chunk;
    }
    if (user_fd_file_set_size(fd, new_size) != 0)
        return err(SYS_EBADF);
    if (user_fd_file_advance(fd, done) != 0)
        return err(SYS_EBADF);
    user_fd_sync_redirect_pair(fd);
    return (int32_t)done;
}

static int32_t open_overlay_fd(int slot, int writable)
{
    uint32_t size = 0;
    int fd;

    if (overlay_slot_size(slot, &size) != 0)
        return err(SYS_EBADF);
    fd = user_fd_open_ov((uint32_t)slot, size, writable);
    if (fd < 0)
        return err(SYS_EMFILE);
    return fd;
}

static int32_t sys_readdir(uint32_t index, uint32_t buf, uint32_t namelen)
{
    char name[16];
    uint32_t size;
    unsigned n = 0;

    if (namelen == 0 || namelen > SYS_IO_MAX)
        return err(SYS_EFAULT);
    if (!user_ctx_owned_range(buf, namelen))
        return err(SYS_EFAULT);
    if (!ramdisk_ready())
        return err(SYS_ENOENT);
    if (index >= ramdisk_file_count())
        return 0;
    if (ramdisk_stat(index, name, sizeof name, &size) != 0)
        return err(SYS_ENOENT);
    (void)size;
    while (name[n])
        n++;
    if (n + 1u > namelen)
        return err(SYS_EINVAL);
    if (user_ctx_copy_to_user(buf, name, n + 1u) != 0)
        return err(SYS_EFAULT);
    return (int32_t)n;
}

int syscall_dispatch(uint32_t nr, uint32_t ebx, uint32_t ecx, uint32_t edx,
                     int32_t *eax_out, int *status_out)
{
    int32_t rc = err(SYS_ENOSYS);
    int kind;

    if (eax_out == 0)
        return SYSCALL_CONTINUED;
    if (status_out)
        *status_out = 0;

    if (!user_ctx_running() || !user_ident_held()) {
        *eax_out = err(SYS_EPERM);
        return SYSCALL_CONTINUED;
    }

    switch (nr) {
    case SYS_EXIT:
        if (user_ident_held())
            user_proc_reap_children(user_ident_pid());
        if (status_out)
            *status_out = (int)(ebx & 0xFFu);
        *eax_out = 0;
        return SYSCALL_EXITED;

    case SYS_GETPID:
        rc = (int32_t)user_ident_pid();
        break;

    case SYS_SPAWN: {
        char path[SYS_SPAWN_PATH_MAX];
        int prc;
        int pid = 0;
        unsigned argc = 0;

        prc = copy_spawn_path(ebx, path);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        prc = copy_spawn_argv(ecx, &argc);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        prc = loader_spawn(path, spawn_argv, argc, &pid);
        if (prc != 0) {
            rc = prc;
            break;
        }
        /* A foreground child may run before the caller reaches wait, so it
         * gets the screen now. No child, no change of screen. */
        if (edx != 0)
            canvas_release(user_ident_pid());
        rc = pid;
        break;
    }

    case SYS_WAIT: {
        int status = 0;
        int wrc;

        /* A foreground child gets the text screen, as on the Game Boy,
         * and may then show the canvas itself. */
        canvas_release(user_ident_pid());
        wrc = loader_wait((int)ebx, &status);

        if (wrc != 0)
            rc = wrc;
        else
            rc = status;
        break;
    }

    case SYS_READ:
        kind = user_fd_kind((unsigned)ebx);
        if ((int)ebx < 0 || (unsigned)ebx >= USER_FD_SLOTS ||
            kind == USER_FD_CLOSED) {
            rc = err(SYS_EBADF);
            break;
        }
        if (kind == USER_FD_STDIN)
            rc = sys_read_stdin(ecx, edx);
        else if (kind == USER_FD_FILE || kind == USER_FD_OVFILE)
            rc = sys_read_file((int)ebx, ecx, edx);
        else
            rc = err(SYS_EBADF);
        break;

    case SYS_WRITE:
        kind = user_fd_kind((unsigned)ebx);
        if ((int)ebx < 0 || (unsigned)ebx >= USER_FD_SLOTS ||
            kind == USER_FD_CLOSED) {
            rc = err(SYS_EBADF);
            break;
        }
        if (kind == USER_FD_STDOUT || kind == USER_FD_STDERR)
            rc = sys_write_console((int)ebx, ecx, edx);
        else if (kind == USER_FD_OVFILE)
            rc = sys_write_file((int)ebx, ecx, edx);
        else if (kind == USER_FD_FILE)
            rc = err(SYS_EROFS);
        else
            rc = err(SYS_EBADF);
        break;

    case SYS_OPEN: {
        char path[SYS_PATH_MAX];
        char canon[SYS_PATH_MAX];
        int prc;
        uint32_t index;
        uint32_t size;
        int fd;
        int oid;

        prc = copy_path(ebx, path);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        if (!ramdisk_ready()) {
            rc = err(SYS_ENOENT);
            break;
        }
        prc = ns_canon(user_cwd(), path, canon);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        if (ns_kind(canon) == NS_DIR) {
            rc = err(SYS_EISDIR);
            break;
        }
        oid = overlay_ready() ? overlay_id_of(canon) : -1;
        if (oid >= OV_ID_BASE) {
            rc = open_overlay_fd(oid - OV_ID_BASE, 0);
            break;
        }
        prc = ns_open(user_cwd(), path, &index, &size);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        fd = user_fd_open_file(index, size);
        if (fd < 0)
            rc = err(SYS_EMFILE);
        else
            rc = fd;
        break;
    }

    case SYS_CLOSE:
        if (user_fd_close((int)ebx) != 0)
            rc = err(SYS_EBADF);
        else
            rc = 0;
        break;

    case SYS_READDIR:
        rc = sys_readdir(ebx, ecx, edx);
        break;

    case SYS_YIELD:
        power_poll();
        rc = sched_yield();
        break;

    case SYS_PROC_NEXT:
        rc = user_proc_next_held(ebx);
        break;

    case SYS_PROC_INFO: {
        uint32_t parent = 0;
        uint32_t gen = 0;
        int state = 0;
        int status = 0;

        if (ebx == 0u) {
            if (ecx == 5u)
                rc = (int32_t)(pit_ticks() & 32767u);
            else if (ecx == 10u)
                rc = (int32_t)USER_PROC_SLOTS;
            else if (ecx == 11u)
                rc = user_proc_held_count();
            else if (ecx == 12u)
                rc = (int32_t)user_proc_epoch();
            else if (ecx == 14u) {
                uint32_t kb = pmm_free_count() * 4u;
                if (kb > 99u)
                    kb = 99u;
                rc = (int32_t)(kb << 10);
            }
            else
                rc = 0;
            break;
        }
        if (user_proc_held_info(ebx, &parent, &gen, &state, &status) != 0) {
            rc = -1;
            break;
        }
        if (ecx == 0u) {
            /* G-Shell treats 0 as done and any non-zero as live. */
            if (state == USER_IDENT_READY)
                rc = 3;
            else if (state == USER_IDENT_RUNNING)
                rc = 2;
            else if (state == USER_IDENT_WAITING)
                rc = 5;
            else if (state == USER_IDENT_SLEEPING)
                rc = 6;
            else
                rc = 0;
        } else if (ecx == 4u) {
            rc = status;
        } else if (ecx == 7u) {
            rc = (int32_t)parent;
        } else if (ecx == 8u) {
            rc = (int32_t)gen;
        } else if (ecx == 9u) {
            rc = (user_proc_can_kill(user_ident_pid(), ebx) &&
                  (state == USER_IDENT_READY || state == USER_IDENT_RUNNING ||
                   state == USER_IDENT_SLEEPING ||
                   state == USER_IDENT_WAITING))
                     ? 1
                     : 0;
        } else if (ecx == 16u) {
            rc = user_proc_signals(ebx);
        } else {
            rc = 0;
        }
        break;
    }

    case SYS_PROC_KILLGEN:
        if (user_proc_kill_gen(user_ident_pid(), ebx, ecx) != 0)
            rc = -1;
        else
            rc = 0;
        break;

    case SYS_CON_SESSION:
        rc = gsh_console_session(ebx);
        break;

    case SYS_CON_RESET:
        rc = gsh_console_reset();
        break;

    case SYS_CON_READLINE:
        rc = gsh_console_readline(ebx, ecx, edx);
        break;

    case SYS_CON_PWD:
        rc = gsh_console_pwd();
        break;

    case SYS_CON_LIST: {
        char path[SYS_PATH_MAX];
        int prc = copy_path(ebx, path);

        if (prc != 0)
            rc = err(prc);
        else
            rc = gsh_console_list(path);
        break;
    }

    case SYS_CHDIR: {
        char path[SYS_PATH_MAX];
        int prc = copy_path(ebx, path);

        if (prc != 0)
            rc = err(prc);
        else
            rc = gsh_chdir(path);
        break;
    }

    case SYS_MKDIR: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);

        if (prc != 0)
            rc = err(prc);
        else {
            prc = overlay_mkdir(canon);
            rc = prc ? err(prc) : 0;
        }
        break;
    }

    case SYS_UNLINK: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);

        if (prc != 0)
            rc = err(prc);
        else {
            prc = overlay_unlink(canon);
            rc = prc ? err(prc) : 0;
        }
        break;
    }

    case SYS_RMDIR: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);

        if (prc != 0) {
            rc = err(prc);
            break;
        }
        if (user_cwd_any_under(canon)) {
            rc = err(SYS_EPERM);
            break;
        }
        prc = overlay_rmdir(canon);
        rc = prc ? err(prc) : 0;
        break;
    }

    case SYS_RENAME: {
        char oldc[SYS_PATH_MAX];
        char newn[SYS_PATH_MAX];
        int prc = canon_path(ebx, oldc);

        if (prc != 0) {
            rc = err(prc);
            break;
        }
        prc = copy_path(ecx, newn);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        prc = overlay_rename(oldc, newn);
        rc = prc ? err(prc) : 0;
        break;
    }

    case SYS_RESTORE: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);

        if (prc != 0)
            rc = err(prc);
        else {
            prc = overlay_restore(canon);
            rc = prc ? err(prc) : 0;
        }
        break;
    }

    case SYS_INIT_SWITCH:
        rc = err(SYS_EPERM);
        break;

    case SYS_SWAP_POLICY:
        /* Automatic backing is not implemented; previous mode stays off. */
        (void)ebx;
        rc = 0;
        break;

    case SYS_TERM_CLEAR:
        rc = term_clear();
        break;

    case SYS_TERM_CELL:
        rc = term_cell(ebx, ecx, edx);
        break;

    case SYS_TERM_REFRESH:
        rc = term_refresh();
        break;

    case SYS_TERM_KEY:
        rc = term_key();
        break;

    case SYS_TERM_POLL:
        rc = term_poll();
        break;

    case SYS_TERM_ROWCOLOR:
        rc = term_rowcolor(ebx, ecx);
        break;

    case SYS_TERM_GETCHAR:
        rc = term_getchar(ebx);
        break;

    case SYS_PROC_NAMECHAR:
        rc = user_proc_namechar(ebx, ecx);
        break;

    case SYS_PROC_SNAP: {
        uint32_t parent = 0;
        uint32_t gen = 0;
        int state = 0;
        char name[USER_NAME_BYTES];
        uint8_t blob[32];
        unsigned i;

        if (edx < 32u || !user_ctx_owned_range(ecx, 32u)) {
            rc = err(SYS_EFAULT);
            break;
        }
        if (user_proc_snapshot(ebx, &parent, &gen, &state, name, sizeof name) != 0) {
            rc = -1;
            break;
        }
        for (i = 0; i < 32u; i++)
            blob[i] = 0;
        blob[0] = (uint8_t)(ebx & 0xFFu);
        blob[1] = (uint8_t)((ebx >> 8) & 0xFFu);
        blob[2] = (uint8_t)((ebx >> 16) & 0xFFu);
        blob[3] = (uint8_t)((ebx >> 24) & 0xFFu);
        blob[4] = (uint8_t)(parent & 0xFFu);
        blob[5] = (uint8_t)((parent >> 8) & 0xFFu);
        blob[6] = (uint8_t)((parent >> 16) & 0xFFu);
        blob[7] = (uint8_t)((parent >> 24) & 0xFFu);
        /* GBC-shaped state: 2 running, 3 ready, 0 exited/faulted. */
        {
            uint32_t gbc_state = 0;

            if (state == USER_IDENT_RUNNING)
                gbc_state = 2u;
            else if (state == USER_IDENT_READY)
                gbc_state = 3u;
            else if (state == USER_IDENT_WAITING)
                gbc_state = 5u;
            else if (state == USER_IDENT_SLEEPING)
                gbc_state = 6u;
            blob[8] = (uint8_t)(gbc_state & 0xFFu);
            blob[9] = (uint8_t)((gbc_state >> 8) & 0xFFu);
            blob[10] = (uint8_t)((gbc_state >> 16) & 0xFFu);
            blob[11] = (uint8_t)((gbc_state >> 24) & 0xFFu);
        }
        blob[12] = (uint8_t)(gen & 0xFFu);
        blob[13] = (uint8_t)((gen >> 8) & 0xFFu);
        blob[14] = (uint8_t)((gen >> 16) & 0xFFu);
        blob[15] = (uint8_t)((gen >> 24) & 0xFFu);
        for (i = 0; i < USER_NAME_BYTES; i++)
            blob[16u + i] = (uint8_t)name[i];
        if (user_ctx_copy_to_user(ecx, blob, 32u) != 0)
            rc = err(SYS_EFAULT);
        else
            rc = 0;
        break;
    }

    case SYS_SLEEP:
        rc = sched_sleep(ebx);
        break;

    case SYS_RESOLVE: {
        char path[SYS_PATH_MAX];
        int prc = copy_path(ebx, path);

        if (prc != 0)
            rc = err(prc);
        else
            rc = ns_resolve_id(user_cwd(), path);
        break;
    }

    case SYS_DIR_NEXT: {
        char entry[13];
        int nrc;

        if (!user_ctx_owned_range(edx, 13u)) {
            rc = err(SYS_EFAULT);
            break;
        }
        nrc = ns_dir_next(user_cwd(), (int)ebx, (int)ecx, entry);
        if (nrc >= 0 && user_ctx_copy_to_user(edx, entry, 13u) != 0)
            rc = err(SYS_EFAULT);
        else
            rc = nrc;
        break;
    }

    case SYS_MEM_INFO:
        if (ebx < 8u)
            rc = (ebx == 0u) ? 1 : 0;
        else
            rc = 0;
        break;

    case SYS_CREATE: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);
        int slot;

        if (prc != 0) {
            rc = err(prc);
            break;
        }
        slot = overlay_create(canon);
        if (slot < 0)
            rc = err(-slot);
        else
            rc = open_overlay_fd(slot, 1);
        break;
    }

    case SYS_OPENWRITE: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);
        int slot;

        if (prc != 0) {
            rc = err(prc);
            break;
        }
        slot = overlay_openwrite(canon, ecx ? 1 : 0);
        if (slot < 0)
            rc = err(-slot);
        else
            rc = open_overlay_fd(slot, 1);
        break;
    }

    case SYS_SEEK: {
        uint32_t index;
        uint32_t offset;
        uint32_t size;

        if (user_fd_file_info((int)ebx, &index, &offset, &size) != 0) {
            rc = err(SYS_EBADF);
            break;
        }
        if (refresh_ov_fd_size((int)ebx, index, &size) != 0) {
            rc = err(SYS_EBADF);
            break;
        }
        if (ecx > size) {
            rc = err(SYS_EINVAL);
            break;
        }
        if (user_fd_file_set_offset((int)ebx, ecx) != 0)
            rc = err(SYS_EBADF);
        else {
            user_fd_sync_redirect_pair((int)ebx);
            rc = 0;
        }
        break;
    }

    case SYS_END: {
        uint32_t index;
        uint32_t offset;
        uint32_t size;

        if (user_fd_file_info((int)ebx, &index, &offset, &size) != 0) {
            rc = err(SYS_EBADF);
            break;
        }
        if (refresh_ov_fd_size((int)ebx, index, &size) != 0) {
            rc = err(SYS_EBADF);
            break;
        }
        if (user_fd_file_set_offset((int)ebx, size) != 0)
            rc = err(SYS_EBADF);
        else {
            user_fd_sync_redirect_pair((int)ebx);
            rc = 0;
        }
        break;
    }

    case SYS_TRUNCATE: {
        uint32_t index;
        uint32_t offset;
        uint32_t size;
        uint32_t new_size = 0;
        int trc;

        if (!user_fd_is_overlay((int)ebx) || !user_fd_file_writable((int)ebx)) {
            rc = err(SYS_EROFS);
            break;
        }
        if (user_fd_file_info((int)ebx, &index, &offset, &size) != 0) {
            rc = err(SYS_EBADF);
            break;
        }
        trc = overlay_truncate_slot((int)index, &new_size);
        if (trc != 0) {
            rc = err(trc);
            break;
        }
        if (user_fd_file_set_size((int)ebx, new_size) != 0 ||
            user_fd_file_set_offset((int)ebx, 0) != 0)
            rc = err(SYS_EBADF);
        else {
            user_fd_sync_redirect_pair((int)ebx);
            rc = 0;
        }
        break;
    }

    case SYS_CANWRITE: {
        char canon[SYS_PATH_MAX];
        int prc = canon_path(ebx, canon);
        int cw;

        if (prc != 0) {
            rc = -1;
            break;
        }
        cw = overlay_canwrite(canon);
        rc = cw;
        break;
    }

    case SYS_REPLACE: {
        uint8_t blob[20];
        uint32_t path_ptr;
        uint32_t data_ptr;
        uint32_t len;
        uint32_t exp_ptr;
        uint32_t exp_len;
        char canon[SYS_PATH_MAX];
        static uint8_t data[OV_REPLACE_MAX];
        static uint8_t expected[OV_REPLACE_MAX];
        int prc;
        int rrc;

        if (!user_ctx_owned_range(ebx, 20u) ||
            user_ctx_copy_from_user(ebx, blob, 20u) != 0) {
            rc = -1;
            break;
        }
        path_ptr = (uint32_t)blob[0] | ((uint32_t)blob[1] << 8) |
                   ((uint32_t)blob[2] << 16) | ((uint32_t)blob[3] << 24);
        data_ptr = (uint32_t)blob[4] | ((uint32_t)blob[5] << 8) |
                   ((uint32_t)blob[6] << 16) | ((uint32_t)blob[7] << 24);
        len = (uint32_t)blob[8] | ((uint32_t)blob[9] << 8) |
              ((uint32_t)blob[10] << 16) | ((uint32_t)blob[11] << 24);
        exp_ptr = (uint32_t)blob[12] | ((uint32_t)blob[13] << 8) |
                  ((uint32_t)blob[14] << 16) | ((uint32_t)blob[15] << 24);
        exp_len = (uint32_t)blob[16] | ((uint32_t)blob[17] << 8) |
                  ((uint32_t)blob[18] << 16) | ((uint32_t)blob[19] << 24);
        prc = canon_path(path_ptr, canon);
        if (prc != 0) {
            rc = -1;
            break;
        }
        if (len > OV_REPLACE_MAX) {
            rc = -1;
            break;
        }
        if (exp_len != OV_ABSENT && exp_len != OV_ANY &&
            exp_len > OV_REPLACE_MAX) {
            rc = -1;
            break;
        }
        if (len > 0) {
            if (!user_ctx_owned_range(data_ptr, len) ||
                user_ctx_copy_from_user(data_ptr, data, len) != 0) {
                rc = -1;
                break;
            }
        }
        if (exp_len <= OV_REPLACE_MAX && exp_len > 0) {
            if (!user_ctx_owned_range(exp_ptr, exp_len) ||
                user_ctx_copy_from_user(exp_ptr, expected, exp_len) != 0) {
                rc = -1;
                break;
            }
        }
        rrc = overlay_replace_if(canon, data, len, expected, exp_len);
        rc = rrc;
        break;
    }

    case SYS_STREAM_BIND: {
        uint8_t blob[16];
        int writer;
        int foreground;
        int in_fd;
        int out_fd;
        int child;

        if (!user_ctx_owned_range(ebx, 16u) ||
            user_ctx_copy_from_user(ebx, blob, 16u) != 0) {
            rc = err(SYS_EFAULT);
            break;
        }
        writer = (int)((uint32_t)blob[0] | ((uint32_t)blob[1] << 8) |
                       ((uint32_t)blob[2] << 16) | ((uint32_t)blob[3] << 24));
        foreground = (int)((uint32_t)blob[4] | ((uint32_t)blob[5] << 8) |
                           ((uint32_t)blob[6] << 16) | ((uint32_t)blob[7] << 24));
        in_fd = (int)((uint32_t)blob[8] | ((uint32_t)blob[9] << 8) |
                      ((uint32_t)blob[10] << 16) | ((uint32_t)blob[11] << 24));
        out_fd = (int)((uint32_t)blob[12] | ((uint32_t)blob[13] << 8) |
                       ((uint32_t)blob[14] << 16) | ((uint32_t)blob[15] << 24));
        if (writer != 0) {
            rc = err(SYS_EINVAL);
            break;
        }
        child = foreground;
        if (child < 2 ||
            user_proc_child_state(user_ident_pid(), (uint32_t)child) !=
                USER_IDENT_READY) {
            rc = err(SYS_EINVAL);
            break;
        }
        if (user_fd_bind_redirect((uint32_t)child, in_fd, out_fd) != 0)
            rc = err(SYS_EINVAL);
        else {
            sched_clear_staged((uint32_t)child);
            rc = 0;
        }
        break;
    }

    case SYS_STREAM_OUT:
        rc = user_fd_stream_out();
        break;

    case SYS_SPAWN_STAGE: {
        char path[SYS_SPAWN_PATH_MAX];
        int prc;
        int pid = 0;
        unsigned argc = 0;

        prc = copy_spawn_path(ebx, path);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        prc = copy_spawn_argv(ecx, &argc);
        if (prc != 0) {
            rc = err(prc);
            break;
        }
        (void)edx;
        prc = loader_spawn(path, spawn_argv, argc, &pid);
        if (prc != 0)
            rc = prc;
        else {
            sched_mark_staged((uint32_t)pid);
            rc = pid;
        }
        break;
    }

    case SYS_REBOOT:
        if (!power_gsh_allowed()) {
            rc = err(SYS_EPERM);
            break;
        }
        rc = power_reboot();
        break;

    case SYS_POWEROFF:
        if (!power_gsh_allowed()) {
            rc = err(SYS_EPERM);
            break;
        }
        rc = power_off();
        break;

    case SYS_PROC_SIGNAL:
        rc = user_proc_signal(user_ident_pid(), ebx, ecx, edx);
        break;

    case SYS_DISPLAY:
        rc = display_info(ebx);
        break;

    case SYS_INPUT:
        rc = input_info(ebx);
        break;

    case SYS_STORE:
        rc = store_info(ebx);
        break;

    case SYS_CONSOLE_SIZE:
        rc = console_size(ebx);
        break;

    case SYS_GFX_TILES:
        rc = canvas_tiles(ebx, ecx, edx);
        break;

    case SYS_GFX_ROW:
        rc = canvas_row(ebx, ecx);
        break;

    case SYS_GFX_SHOW:
        rc = canvas_show(ebx);
        break;

    case SYS_INPUT_READ:
        rc = event_read(ebx, ecx);
        break;

    default:
        rc = err(SYS_ENOSYS);
        break;
    }

    save_touch();
    if (rc == err(SYS_EBADF))
        both_puts("syscall: ebadf\n");
    if (rc == err(SYS_EFAULT))
        both_puts("syscall: efault\n");
    *eax_out = rc;
    return SYSCALL_CONTINUED;
}

static unsigned emit8(uint8_t *page, unsigned off, uint8_t b)
{
    page[off] = b;
    return off + 1u;
}

static unsigned emit32(uint8_t *page, unsigned off, uint32_t value)
{
    page[off] = (uint8_t)(value & 0xFFu);
    page[off + 1u] = (uint8_t)((value >> 8) & 0xFFu);
    page[off + 2u] = (uint8_t)((value >> 16) & 0xFFu);
    page[off + 3u] = (uint8_t)((value >> 24) & 0xFFu);
    return off + 4u;
}

static unsigned emit_mov_eax(uint8_t *page, unsigned off, uint32_t value)
{
    off = emit8(page, off, 0xB8);
    return emit32(page, off, value);
}

static unsigned emit_mov_ebx(uint8_t *page, unsigned off, uint32_t value)
{
    off = emit8(page, off, 0xBB);
    return emit32(page, off, value);
}

static unsigned emit_mov_ecx(uint8_t *page, unsigned off, uint32_t value)
{
    off = emit8(page, off, 0xB9);
    return emit32(page, off, value);
}

static unsigned emit_mov_edx(uint8_t *page, unsigned off, uint32_t value)
{
    off = emit8(page, off, 0xBA);
    return emit32(page, off, value);
}

static unsigned emit_int80(uint8_t *page, unsigned off)
{
    off = emit8(page, off, 0xCD);
    return emit8(page, off, (uint8_t)SYS_VECTOR);
}

static unsigned emit_cmp_eax(uint8_t *page, unsigned off, uint32_t value)
{
    off = emit8(page, off, 0x3D);
    return emit32(page, off, value);
}

static unsigned emit_jne_patch(uint8_t *page, unsigned off, unsigned *patch)
{
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    *patch = off;
    return emit32(page, off, 0);
}

static unsigned emit_js_patch(uint8_t *page, unsigned off, unsigned *patch)
{
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x88);
    *patch = off;
    return emit32(page, off, 0);
}

static unsigned emit_jle_patch(uint8_t *page, unsigned off, unsigned *patch)
{
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x8E);
    *patch = off;
    return emit32(page, off, 0);
}

static void patch_rel32(uint8_t *page, unsigned at, unsigned target)
{
    uint32_t rel = (uint32_t)((int)target - (int)(at + 4u));
    page[at] = (uint8_t)(rel & 0xFFu);
    page[at + 1u] = (uint8_t)((rel >> 8) & 0xFFu);
    page[at + 2u] = (uint8_t)((rel >> 16) & 0xFFu);
    page[at + 3u] = (uint8_t)((rel >> 24) & 0xFFu);
}

static void write_syscall_stub(uint8_t *code, uint32_t code_phys,
                               uint32_t stack_phys)
{
    unsigned off = 0;
    unsigned fail_at;
    unsigned patches[24];
    unsigned n_patch = 0;
    unsigned j;
    uint32_t hello = code_phys + 0x300u;
    uint32_t path = code_phys + 0x310u;
    uint32_t fd_slot = stack_phys + 0x100u;
    uint32_t n_slot = stack_phys + 0x104u;
    uint32_t buf = stack_phys + 0x180u;
    static const char hello_s[] = "hello\n";
    static const char path_s[] = "motd.txt";

    memset(code, 0x90, PMM_PAGE_SIZE);
    memcpy(code + 0x300u, hello_s, sizeof hello_s);
    memcpy(code + 0x310u, path_s, sizeof path_s);

    /* write(1, "hello\n", 6) */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, hello);
    off = emit_mov_edx(code, off, 6u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, 6u);
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* open("motd.txt") */
    off = emit_mov_eax(code, off, SYS_OPEN);
    off = emit_mov_ebx(code, off, path);
    off = emit_int80(code, off);
    off = emit8(code, off, 0x85); /* test eax, eax */
    off = emit8(code, off, 0xC0);
    off = emit_js_patch(code, off, &patches[n_patch++]);
    off = emit8(code, off, 0xA3); /* mov [fd_slot], eax */
    off = emit32(code, off, fd_slot);

    /* read(fd, buf, 128) */
    off = emit_mov_eax(code, off, SYS_READ);
    off = emit8(code, off, 0x8B); /* mov ebx, [fd_slot] */
    off = emit8(code, off, 0x1D);
    off = emit32(code, off, fd_slot);
    off = emit_mov_ecx(code, off, buf);
    off = emit_mov_edx(code, off, 128u);
    off = emit_int80(code, off);
    off = emit8(code, off, 0x85);
    off = emit8(code, off, 0xC0);
    off = emit_jle_patch(code, off, &patches[n_patch++]);
    off = emit8(code, off, 0xA3);
    off = emit32(code, off, n_slot);

    /* write(1, buf, n) so motd appears on the console */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, buf);
    off = emit8(code, off, 0x8B); /* mov edx, [n_slot] */
    off = emit8(code, off, 0x15);
    off = emit32(code, off, n_slot);
    off = emit_int80(code, off);
    off = emit8(code, off, 0x3B); /* cmp eax, [n_slot] */
    off = emit8(code, off, 0x05);
    off = emit32(code, off, n_slot);
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* close(fd) */
    off = emit_mov_eax(code, off, SYS_CLOSE);
    off = emit8(code, off, 0x8B);
    off = emit8(code, off, 0x1D);
    off = emit32(code, off, fd_slot);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, 0u);
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* read(99, buf, 4) -> -EBADF */
    off = emit_mov_eax(code, off, SYS_READ);
    off = emit_mov_ebx(code, off, 99u);
    off = emit_mov_ecx(code, off, buf);
    off = emit_mov_edx(code, off, 4u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, (uint32_t)(-(int32_t)SYS_EBADF));
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* write(1, NULL, 4) -> -EFAULT, no kernel fault */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, 0u);
    off = emit_mov_edx(code, off, 4u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, (uint32_t)(-(int32_t)SYS_EFAULT));
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* write(1, kernel 0x00010000, 4) -> -EFAULT */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, 0x00010000u);
    off = emit_mov_edx(code, off, 4u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, (uint32_t)(-(int32_t)SYS_EFAULT));
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* wraparound length */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, buf);
    off = emit_mov_edx(code, off, 0xFFFFFFF0u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, (uint32_t)(-(int32_t)SYS_EFAULT));
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* overlong length */
    off = emit_mov_eax(code, off, SYS_WRITE);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_mov_ecx(code, off, buf);
    off = emit_mov_edx(code, off, 8193u);
    off = emit_int80(code, off);
    off = emit_cmp_eax(code, off, (uint32_t)(-(int32_t)SYS_EFAULT));
    off = emit_jne_patch(code, off, &patches[n_patch++]);

    /* exit(7) */
    off = emit_mov_eax(code, off, SYS_EXIT);
    off = emit_mov_ebx(code, off, 7u);
    off = emit_int80(code, off);
    off = emit8(code, off, 0xF4);

    fail_at = off;
    off = emit_mov_eax(code, off, SYS_EXIT);
    off = emit_mov_ebx(code, off, 1u);
    off = emit_int80(code, off);
    off = emit8(code, off, 0xF4);

    for (j = 0; j < n_patch; j++)
        patch_rel32(code, patches[j], fail_at);
    (void)off;
}

int syscall_demo_run(void)
{
    uint32_t free_before;
    uint32_t free_after;
    uint32_t code;
    uint32_t stack;
    uint32_t esp;
    int rc;
    int status;

    both_puts("syscall: int 0x80 DPL3 gate\n");
    if (!ramdisk_ready()) {
        both_puts("syscall: skipped (ramdisk unavailable)\n");
        return 0;
    }

    free_before = pmm_free_count();
    if (user_ctx_create() != 0) {
        both_puts("syscall: fail\n");
        return -1;
    }
    code = user_ctx_code_page();
    stack = user_ctx_stack_page();
    write_syscall_stub((uint8_t *)(uintptr_t)code, code, stack);
    if (user_ctx_set_entry(code) != 0) {
        user_ctx_cleanup();
        both_puts("syscall: fail\n");
        return -1;
    }
    esp = stack + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0) {
        user_ctx_cleanup();
        both_puts("syscall: fail\n");
        return -1;
    }

    both_puts("syscall: entering ring 3\n");
    rc = user_ctx_run_public();
    status = user_ident_exit_status();
    both_puts("syscall: exit status ");
    both_putu32((uint32_t)status);
    both_puts("\n");
    if (rc != USER_CTX_EXIT || status != 7) {
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        both_puts("syscall: fail\n");
        return -1;
    }
    if (user_ctx_cleanup() != 0 ||
        user_ident_collect(user_ident_pid(), user_ident_generation()) != 0) {
        both_puts("syscall: fail\n");
        return -1;
    }
    free_after = pmm_free_count();
    if (free_after != free_before) {
        both_puts("syscall: free-page leak\n");
        return -1;
    }
    both_puts("syscall: ok (public int 0x80 ABI v0)\n");
    return 0;
}
