#include "canvas.h"
#include "cpu.h"
#include "gdt.h"
#include "io.h"
#include "pit.h"
#include "power.h"
#include "sched.h"
#include "serial.h"
#include "syscall.h"
#include "user_ctx.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

extern void sched_switch(uint32_t *old_esp, uint32_t new_esp);
extern void sched_enter_user(void);
extern uint32_t user_sched_entry(void);
extern uint32_t user_sched_esp(void);

static int session_on;
static uint32_t session_root;
static uint32_t session_kern_esp;
static int session_result;
static uint32_t quantum_left;
static int rr_last = -1;

static void sched_panic(const char *why)
{
    cpu_cli();
    serial_puts("exc: fatal ");
    serial_puts(why);
    serial_puts("\n");
    canvas_hide();
    vga_puts("exc: fatal ");
    vga_puts(why);
    vga_puts("\n");
    serial_puts("SMOKE:FAIL\n");
    vga_puts("SMOKE:FAIL\n");
    outb(0xF4, 0x11);
    for (;;)
        cpu_hlt();
}

static int slot_runnable(int idx)
{
    int state;

    if (idx < 0 || !user_proc_held_at(idx))
        return 0;
    if (user_proc_staged_at(idx))
        return 0;
    state = user_proc_state_at(idx);
    return state == USER_IDENT_READY || state == USER_IDENT_RUNNING;
}

static int pick_next(int skip_cur)
{
    int start;
    int i;
    int idx;
    int cur = user_proc_cur_index();

    start = rr_last;
    if (start < 0)
        start = cur;
    for (i = 1; i <= (int)USER_PROC_SLOTS; i++) {
        idx = start + i;
        if (idx >= (int)USER_PROC_SLOTS)
            idx -= (int)USER_PROC_SLOTS;
        if (skip_cur && idx == cur)
            continue;
        if (slot_runnable(idx))
            return idx;
    }
    if (!skip_cur && cur >= 0 && slot_runnable(cur))
        return cur;
    return -1;
}

static void prepare_first_stack(int idx)
{
    uint32_t top;
    uint32_t *sp;

    top = user_proc_kstack_top_index(idx);
    sp = (uint32_t *)(uintptr_t)top;
    *--sp = (uint32_t)(uintptr_t)sched_enter_user;
    *--sp = 0; /* ebp */
    *--sp = 0; /* ebx */
    *--sp = 0; /* esi */
    *--sp = 0; /* edi */
    user_proc_set_kern_esp(idx, (uint32_t)(uintptr_t)sp);
    user_proc_set_started(idx, 1);
}

static void dispatch_index(int idx, uint32_t *from_esp)
{
    uint32_t pid;
    uint32_t next_esp;
    int resume_here;

    if (idx < 0)
        return;
    /*
     * A lone sleeper (or a child of a waiting parent) wakes with no
     * other runnable identity. The scheduler is still on that slot's
     * live kernel stack, so the saved kern_esp is stale. Switching
     * onto it would pop a previous frame and fault in ring 0.
     * First entry still switches from session_kern_esp.
     */
    resume_here = (idx == user_proc_cur_index() &&
                   from_esp != 0 &&
                   from_esp == user_proc_kern_esp_ptr(idx) &&
                   user_proc_started_at(idx));
    pid = user_proc_pid_at(idx);
    if (pid == 0 || user_ctx_activate_pid(pid) != 0)
        sched_panic("sched-activate");
    gdt_set_tss_esp0(user_proc_kstack_top_index(idx));
    user_ctx_mark_running();
    if (!user_proc_started_at(idx))
        prepare_first_stack(idx);
    next_esp = user_proc_kern_esp_at(idx);
    rr_last = idx;
    quantum_left = SCHED_QUANTUM_TICKS;
    if (resume_here)
        return;
    sched_switch(from_esp, next_esp);
}

static void schedule_from(uint32_t *from_esp, int skip_cur)
{
    int next;

    for (;;) {
        next = pick_next(skip_cur);
        if (next >= 0) {
            dispatch_index(next, from_esp);
            return;
        }
        cpu_sti();
        cpu_hlt();
        cpu_cli();
        skip_cur = 0;
    }
}

int sched_active(void)
{
    return session_on;
}

int sched_run_loaded(void)
{
    int idx;

    if (!user_ctx_is_loaded() || !user_ident_held())
        return USER_CTX_ERR;
    if (user_ctx_sched_begin() != USER_CTX_OK)
        return USER_CTX_ERR;
    idx = user_proc_cur_index();
    if (idx < 0)
        return USER_CTX_ERR;

    session_on = 1;
    session_root = user_ident_pid();
    session_result = USER_CTX_ERR;
    quantum_left = SCHED_QUANTUM_TICKS;
    rr_last = idx;
    user_proc_set_started(idx, 0);
    user_ctx_mark_ready();
    cpu_cli();
    dispatch_index(idx, &session_kern_esp);
    cpu_cli();
    gdt_set_tss_esp0(gdt_tss_esp0());
    session_on = 0;
    return session_result;
}

void sched_on_tick(int from_user)
{
    unsigned i;
    uint32_t now = pit_ticks();
    int cur;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (!user_proc_held_at((int)i))
            continue;
        if (user_proc_state_at((int)i) != USER_IDENT_SLEEPING)
            continue;
        if ((int32_t)(now - user_proc_wake_at((int)i)) >= 0) {
            user_proc_wake_slot((int)i);
        }
    }

    if (!session_on || !from_user || !user_ctx_running())
        return;
    if (quantum_left > 0)
        quantum_left--;
    if (quantum_left != 0)
        return;
    cur = user_proc_cur_index();
    if (pick_next(1) < 0) {
        quantum_left = 0;
        return;
    }
    if (cur >= 0) {
        user_ctx_mark_ready();
        schedule_from(user_proc_kern_esp_ptr(cur), 1);
    }
}

void sched_after_terminal(void)
{
    uint32_t pid;
    unsigned i;

    if (!session_on)
        return;
    pid = user_ident_pid();
    session_result = user_ctx_exit_result();
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (!user_proc_held_at((int)i))
            continue;
        if (user_proc_state_at((int)i) != USER_IDENT_WAITING)
            continue;
        if (user_proc_waitpid_at((int)i) == pid)
            user_proc_wake_slot((int)i);
    }
    /*
     * GBC: terminating a parent cancels its dynamic descendants,
     * including a ring-3 fault that skipped SYS_EXIT. Reap every
     * terminal identity, not only the session root. Reap reloads
     * this zombie's working set so the next dispatch can hide it.
     */
    user_proc_reap_children(pid);
    if (user_proc_cur_index() < 0 || user_ident_pid() != pid)
        sched_panic("sched-reap");
    if (pid == session_root) {
        gdt_set_tss_esp0(gdt_tss_esp0());
        sched_switch(user_proc_kern_esp_ptr(user_proc_cur_index()),
                     session_kern_esp);
        return;
    }
    schedule_from(user_proc_kern_esp_ptr(user_proc_cur_index()), 1);
}

int sched_yield(void)
{
    int cur;

    if (!session_on || !user_ctx_running())
        return 0;
    if (pick_next(1) < 0)
        return 0;
    cur = user_proc_cur_index();
    user_ctx_mark_ready();
    schedule_from(user_proc_kern_esp_ptr(cur), 1);
    return 0;
}

int sched_sleep(uint32_t ticks)
{
    int cur;

    if (ticks < 1u || ticks > 255u)
        return -SYS_EINVAL;
    if (!session_on || !user_ctx_running()) {
        uint32_t start = pit_ticks();

        cpu_sti();
        while ((pit_ticks() - start) < ticks) {
            /* pit_on_irq also calls power_poll on every tick. */
            power_poll();
            cpu_sti();
            cpu_hlt();
        }
        return 0;
    }
    cur = user_proc_cur_index();
    user_proc_set_wake(cur, pit_ticks() + ticks);
    user_ctx_set_ident_state(USER_IDENT_SLEEPING);
    user_ctx_mark_ready_keep_ident();
    schedule_from(user_proc_kern_esp_ptr(cur), 1);
    return 0;
}

void sched_block(void)
{
    user_ctx_set_ident_state(USER_IDENT_BLOCKED);
    schedule_from(user_proc_kern_esp_ptr(user_proc_cur_index()), 1);
}

int sched_wait_child(int pid, int *status_out)
{
    uint32_t parent;
    int state;
    int status;
    uint32_t gen;
    int cur;

    if (status_out)
        *status_out = 0;
    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    if (pid < 2)
        return -SYS_ECHILD;
    parent = user_proc_current_pid();
    state = user_proc_child_state(parent, (uint32_t)pid);
    if (state == 0)
        return -SYS_ECHILD;
    gen = user_proc_child_generation(parent, (uint32_t)pid);

    if (state != USER_IDENT_EXITED && state != USER_IDENT_FAULTED) {
        if (user_proc_staged_pid((uint32_t)pid))
            return -SYS_ECHILD;
        cur = user_proc_cur_index();
        user_proc_set_waitpid(cur, (uint32_t)pid);
        user_ctx_set_ident_state(USER_IDENT_WAITING);
        user_ctx_mark_ready_keep_ident();
        schedule_from(user_proc_kern_esp_ptr(cur), 1);
        if (user_ctx_activate_pid(parent) != 0)
            return -SYS_EPERM;
        state = user_proc_child_state(parent, (uint32_t)pid);
    }

    if (state != USER_IDENT_EXITED && state != USER_IDENT_FAULTED)
        return -SYS_ECHILD;
    status = user_proc_child_status(parent, (uint32_t)pid);
    user_proc_reap_children((uint32_t)pid);
    if (user_ctx_activate_pid(parent) != 0)
        return -SYS_EPERM;
    if (user_ident_collect((uint32_t)pid, gen) != 0)
        return -SYS_ECHILD;
    if (status_out)
        *status_out = status;
    return 0;
}

void sched_cooperate(void)
{
    if (session_on && user_ctx_running() && pick_next(1) >= 0) {
        (void)sched_yield();
        return;
    }
    cpu_sti();
    cpu_hlt();
}

void sched_mark_staged(uint32_t pid)
{
    user_proc_set_staged_pid(pid, 1);
}
