#include "canvas.h"
#include "cpu.h"
#include "gdt.h"
#include "idt.h"
#include "paging.h"
#include "pipe.h"
#include "pmm.h"
#include "serial.h"
#include "syscall.h"
#include "term.h"
#include "overlay.h"
#include "sched.h"
#include "user_ctx.h"
#include "user_probe.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memset(void *dst, int c, size_t n);
void *memcpy(void *dst, const void *src, size_t n);

int user_ctx_cleanup(void);
static int loaded_va_mapped(uint32_t virt);
static int free_owned_pages(void);
static int retire_after_run(int result);

/* Shared with isr.S / user_probe: pusha + vector/error + hardware frame. */
struct isr_frame {
    uint32_t edi, esi, ebp, esp_dummy;
    uint32_t ebx, edx, ecx, eax;
    uint32_t vector;
    uint32_t error;
    uint32_t eip;
    uint32_t cs;
    uint32_t eflags;
    uint32_t user_esp;
    uint32_t user_ss;
};

extern struct isr_frame *isr_frame_ptr;
extern void user_probe_enter(uint32_t user_eip, uint32_t user_esp);
extern void user_probe_resume_kernel(void);
extern uint32_t probe_kern_esp;
extern uint32_t probe_kern_eip;

#define CTX_IDLE    0
#define CTX_READY   1
#define CTX_RUNNING 2

#define CTX_MODE_NONE 0
#define CTX_MODE_DIAG 1
#define CTX_MODE_LOAD 2

/*
 * One process record in BSS. Fields stay packed under the 64-byte budget.
 * PID is a logical identity, not a page address. Generation is a session
 * stamp that never repeats; 0xFFFFFFFF means the stamp space is exhausted.
 */
struct user_proc_rec {
    uint16_t pid;
    uint16_t parent;
    uint32_t generation;
    int16_t exit_status;
    uint8_t state;
    uint8_t held;
};

_Static_assert(sizeof(struct user_proc_rec) <= 64u,
               "process record exceeds 64 static bytes");

/*
 * One 8-slot descriptor table in BSS. Ownership is PID + generation, never
 * a page address. fd 0 stdin, fd 1 stdout, fd 2 stderr, fds 3–7 closed
 * until a public open. P2f diagnostic I/O still uses integer tokens.
 */
struct user_fd_table {
    uint32_t generation;
    uint16_t pid;
    uint8_t installed;
    uint8_t open_count;
    uint8_t kind[USER_FD_SLOTS];
    uint8_t file_index[USER_FD_SLOTS];
    uint8_t writable[USER_FD_SLOTS];
    uint32_t offset[USER_FD_SLOTS];
    uint32_t size[USER_FD_SLOTS];
};

_Static_assert(sizeof(struct user_fd_table) <= 96u,
               "descriptor table exceeds 96 static bytes");

/*
 * P3e: USER_PROC_SLOTS held user identities in BSS. PID 1 is the kernel
 * session and is not a table slot. Zombies stay held until collect. Only
 * one slot is mapped at the fixed user VAs at a time.
 */
struct user_proc_slot {
    struct user_proc_rec ident;
    struct user_fd_table fds;
    int ctx_state;
    int ctx_mode;
    int ctx_entry_ok;
    int ctx_stack_ok;
    int ctx_exit_status;
    int mapped;
    uint32_t ctx_code;
    uint32_t ctx_stack;
    uint32_t ctx_entry;
    uint32_t ctx_esp;
    uint32_t load_virt[USER_CTX_LOAD_PAGES];
    uint32_t load_phys[USER_CTX_LOAD_PAGES];
    unsigned load_n;
    uint32_t load_img0;
    uint32_t load_img1;
    uint32_t load_stk0;
    uint32_t load_stk1;
    uint8_t fd_ring3_wrote;
    char cwd[USER_CWD_BYTES];
    char name[USER_NAME_BYTES];
    int stream_out;
    uint32_t kern_esp;
    uint32_t wake_tick;
    uint16_t wait_pid;
    uint8_t started;
    uint8_t staged;
    uint8_t sigstate; /* M4a: pending bits 0-1, catch bits 4-5 */
};

_Static_assert(sizeof(((struct user_proc_slot *)0)->cwd) == USER_CWD_BYTES,
               "CWD slot is not 38 bytes");
_Static_assert(USER_PROC_SLOTS * USER_CWD_BYTES <= 190u,
               "CWD storage exceeds 190 static BSS bytes");

static int ctx_state;
static int ctx_mode;
static uint32_t ctx_code;
static uint32_t ctx_stack;
static uint32_t ctx_entry;
static uint32_t ctx_esp;
static int ctx_entry_ok;
static int ctx_stack_ok;
static volatile int ctx_result;
static int ctx_exit_status;
static uint32_t load_virt[USER_CTX_LOAD_PAGES];
static uint32_t load_phys[USER_CTX_LOAD_PAGES];
static unsigned load_n;
static uint32_t load_img0;
static uint32_t load_img1;
static uint32_t load_stk0;
static uint32_t load_stk1;
static struct user_proc_rec ident;
static struct user_fd_table fds;
static int stream_out_fd = -1;
static uint8_t fd_ring3_wrote;
static struct user_proc_slot slots[USER_PROC_SLOTS];
static uint8_t proc_kstack[USER_PROC_SLOTS][USER_PROC_KSTACK_BYTES]
    __attribute__((aligned(16)));
static int cur_slot = -1;
static uint32_t next_generation;
static uint32_t next_pid = 2;

static uint32_t slot_kstack_top(int idx)
{
    uint32_t top;

    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    top = (uint32_t)(uintptr_t)&proc_kstack[idx][USER_PROC_KSTACK_BYTES];
    return top & ~0xFu;
}

#define FD_TOKEN_STDOUT 5911u
#define FD_TOKEN_STDERR 5912u
#define FD_TOKEN_RING3  5913u

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void both_put_hex32(uint32_t value)
{
    static const char hex[] = "0123456789abcdef";
    char buf[9];
    int i;

    for (i = 7; i >= 0; i--)
        buf[7 - i] = hex[(value >> (i * 4)) & 0xFu];
    buf[8] = 0;
    vga_puts(buf);
    serial_puts(buf);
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

static int demo_fail(const char *msg, int cleanup)
{
    both_puts(msg);
    if (cleanup)
        user_ctx_cleanup();
    return USER_CTX_ERR;
}

static uint32_t saved_sel(const struct isr_frame *f, int index)
{
    return ((const uint32_t *)(const void *)f)[-index];
}

static int user_segments_ok(const struct isr_frame *f)
{
    return saved_sel(f, 1) == GDT_USER_DS &&
           saved_sel(f, 2) == GDT_USER_DS &&
           saved_sel(f, 3) == GDT_USER_DS &&
           saved_sel(f, 4) == GDT_USER_DS;
}

static int eip_in_code(uint32_t eip)
{
    if (ctx_mode == CTX_MODE_LOAD)
        return load_img1 > load_img0 && eip >= load_img0 && eip < load_img1;
    return ctx_code != 0 && eip >= ctx_code && eip < ctx_code + PMM_PAGE_SIZE;
}

static int esp_in_stack(uint32_t esp)
{
    /* Top-of-page ESP is valid; the first byte of the page is the low bound. */
    if (ctx_mode == CTX_MODE_LOAD)
        return load_stk1 > load_stk0 && esp > load_stk0 && esp <= load_stk1;
    return ctx_stack != 0 && esp > ctx_stack &&
           esp <= ctx_stack + PMM_PAGE_SIZE;
}

static int load_owns_page(uint32_t page)
{
    unsigned i;

    for (i = 0; i < load_n; i++) {
        if (load_virt[i] == page)
            return 1;
    }
    return 0;
}

static int frame_ring3_ok(const struct isr_frame *f)
{
    if (f == 0 || ctx_state != CTX_RUNNING)
        return 0;
    if (f->cs != GDT_USER_CS || (f->cs & 3u) != 3u)
        return 0;
    if (f->user_ss != GDT_USER_DS || (f->user_ss & 3u) != 3u)
        return 0;
    if (!user_segments_ok(f))
        return 0;
    if (!eip_in_code(f->eip) || !esp_in_stack(f->user_esp))
        return 0;
    return 1;
}

#define VGA_TEXT_PAGE 0x000B8000u
#define BOOT_MMAP_PAGE 0x00005000u

static int supervisor_mapped(uint32_t virt)
{
    uint32_t pte;

    if (paging_probe(virt, &pte) == 0)
        return 0;
    return (pte & PTE_USER) == 0;
}

static int kernel_maps_isolated(void)
{
    extern char _kernel_start;
    uint32_t k0;

    if (paging_probe(0, 0) != 0)
        return 0;
    k0 = (uint32_t)(uintptr_t)&_kernel_start & ~(PMM_PAGE_SIZE - 1u);
    if (!supervisor_mapped(k0))
        return 0;
    if (!supervisor_mapped(VGA_TEXT_PAGE))
        return 0;
    if (!supervisor_mapped(BOOT_MMAP_PAGE))
        return 0;
    if (!supervisor_mapped(paging_cr3()))
        return 0;
    return 1;
}

static int owned_pages_ok(void)
{
    uint32_t pte;
    unsigned i;

    if (ctx_mode == CTX_MODE_LOAD) {
        if (load_n == 0)
            return 0;
        for (i = 0; i < load_n; i++) {
            if (!pmm_is_allocated(load_phys[i]))
                return 0;
            if (paging_probe(load_virt[i], &pte) == 0 || (pte & PTE_USER) == 0)
                return 0;
            if ((pte & ~(PMM_PAGE_SIZE - 1u)) != load_phys[i])
                return 0;
        }
        if (!kernel_maps_isolated())
            return 0;
        return 1;
    }

    if (!pmm_is_allocated(ctx_code) || !pmm_is_allocated(ctx_stack))
        return 0;
    if (ctx_code == ctx_stack)
        return 0;
    if (paging_probe(ctx_code, &pte) == 0 || (pte & PTE_USER) == 0)
        return 0;
    if (paging_probe(ctx_stack, &pte) == 0 || (pte & PTE_USER) == 0)
        return 0;
    if (!kernel_maps_isolated())
        return 0;
    return 1;
}

static int maps_revoked_ok(uint32_t code, uint32_t stack)
{
    uint32_t pte;

    if (pmm_is_allocated(code) || pmm_is_allocated(stack))
        return 0;
    if (paging_probe(code, &pte) == 0 || (pte & PTE_USER) != 0)
        return 0;
    if (paging_probe(stack, &pte) == 0 || (pte & PTE_USER) != 0)
        return 0;
    if (!kernel_maps_isolated())
        return 0;
    return 1;
}

static int retired_page_ok(uint32_t old, uint32_t new_code, uint32_t new_stack)
{
    uint32_t pte;

    if (old == 0)
        return 0;
    if (old == new_code || old == new_stack) {
        if (!pmm_is_allocated(old))
            return 0;
        if (paging_probe(old, &pte) == 0 || (pte & PTE_USER) == 0)
            return 0;
        return 1;
    }
    if (pmm_is_allocated(old))
        return 0;
    if (paging_probe(old, &pte) == 0 || (pte & PTE_USER) != 0)
        return 0;
    return 1;
}

static void fd_close_all(void)
{
    unsigned fd;
    int slots_ov[USER_FD_SLOTS];
    unsigned n = 0;

    for (fd = 0; fd < USER_FD_SLOTS; fd++) {
        if (fds.kind[fd] == USER_FD_OVFILE)
            slots_ov[n++] = (int)fds.file_index[fd];
    }
    memset(&fds, 0, sizeof fds);
    while (n > 0) {
        n--;
        overlay_note_close(slots_ov[n]);
    }
    stream_out_fd = -1;
}

static void fd_install(void)
{
    unsigned i;

    memset(&fds, 0, sizeof fds);
    fds.pid = ident.pid;
    fds.generation = ident.generation;
    fds.kind[0] = (uint8_t)USER_FD_STDIN;
    fds.kind[1] = (uint8_t)USER_FD_STDOUT;
    fds.kind[2] = (uint8_t)USER_FD_STDERR;
    for (i = 3; i < USER_FD_SLOTS; i++)
        fds.kind[i] = (uint8_t)USER_FD_CLOSED;
    fds.open_count = 3;
    fds.installed = 1;
    fd_ring3_wrote = 0;
    stream_out_fd = -1;
}

/* Not ended: ready, running, sleeping, waiting or blocked. */
int user_ident_live_state(int state)
{
    return state != 0 && state != USER_IDENT_EXITED &&
           state != USER_IDENT_FAULTED;
}

static int ident_is_live(void)
{
    return ident.held && user_ident_live_state(ident.state);
}

static int fd_owned_live(void)
{
    if (!ident_is_live() || !fds.installed)
        return 0;
    if (fds.pid != ident.pid || fds.generation != ident.generation)
        return 0;
    return 1;
}

static void fd_emit_token(uint32_t token)
{
    both_putu32(token);
    both_puts("\n");
}

static void ident_clear_held(void)
{
    ident.pid = 0;
    ident.parent = 0;
    ident.generation = 0;
    ident.exit_status = -1;
    ident.state = 0;
    ident.held = 0;
    fd_close_all();
}

static int slot_index_pid(uint32_t pid)
{
    unsigned i;

    if (pid == 0)
        return -1;
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (slots[i].ident.held && slots[i].ident.pid == (uint16_t)pid)
            return (int)i;
    }
    return -1;
}

static int slot_find_free(void)
{
    unsigned i;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (!slots[i].ident.held)
            return (int)i;
    }
    return -1;
}

static int pid_held(uint32_t pid)
{
    return slot_index_pid(pid) >= 0;
}

static uint32_t alloc_pid(void)
{
    uint32_t start;
    uint32_t pid;

    if (next_pid < 2u)
        next_pid = 2u;
    start = next_pid;
    pid = start;
    for (;;) {
        if (!pid_held(pid) && pid != USER_IDENT_PID_KERNEL)
            {
                next_pid = pid + 1u;
                if (next_pid > 0x7FFFu || next_pid < 2u)
                    next_pid = 2u;
                return pid;
            }
        pid++;
        if (pid > 0x7FFFu || pid < 2u)
            pid = 2u;
        if (pid == start)
            return 0;
    }
}

static void slot_clear(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    memset(&slots[idx], 0, sizeof slots[idx]);
}

static void cwd_copy(char *dst, const char *src)
{
    unsigned i = 0;

    if (dst == 0)
        return;
    if (src == 0 || src[0] == 0)
        src = "/";
    while (src[i] && i + 1u < USER_CWD_BYTES) {
        dst[i] = src[i];
        i++;
    }
    dst[i] = 0;
}

static void cwd_init_slot(int idx, uint32_t parent)
{
    int pidx;

    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    if (parent >= 2u) {
        pidx = slot_index_pid(parent);
        if (pidx >= 0 && slots[pidx].cwd[0]) {
            cwd_copy(slots[idx].cwd, slots[pidx].cwd);
            return;
        }
    }
    cwd_copy(slots[idx].cwd, "/");
}

const char *user_cwd(void)
{
    if (cur_slot < 0 || (unsigned)cur_slot >= USER_PROC_SLOTS)
        return "/";
    if (!slots[cur_slot].ident.held || slots[cur_slot].cwd[0] == 0)
        return "/";
    return slots[cur_slot].cwd;
}

int user_cwd_set(const char *path)
{
    unsigned n = 0;

    if (cur_slot < 0 || path == 0 || path[0] != '/')
        return USER_CTX_ERR;
    while (path[n]) {
        if (n + 1u >= USER_CWD_BYTES)
            return USER_CTX_ERR;
        n++;
    }
    cwd_copy(slots[cur_slot].cwd, path);
    return USER_CTX_OK;
}

static int cwd_under(const char *cwd, const char *canon)
{
    unsigned n = 0;
    unsigned i = 0;

    if (cwd == 0 || canon == 0 || canon[0] == 0)
        return 0;
    while (canon[n])
        n++;
    while (canon[i]) {
        if (cwd[i] != canon[i])
            return 0;
        i++;
    }
    return cwd[n] == 0 || cwd[n] == '/';
}

int user_cwd_any_under(const char *canon)
{
    unsigned i;

    if (canon == 0)
        return 0;
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        const char *cwd;

        if (!slots[i].ident.held)
            continue;
        cwd = slots[i].cwd[0] ? slots[i].cwd : "/";
        if (cwd_under(cwd, canon))
            return 1;
    }
    if (cur_slot < 0 && cwd_under(user_cwd(), canon))
        return 1;
    return 0;
}

int user_cwd_rewrite_fits(const char *old_canon, const char *new_canon)
{
    unsigned i;
    unsigned old_n = 0;
    unsigned new_n = 0;

    if (old_canon == 0 || new_canon == 0)
        return 0;
    while (old_canon[old_n])
        old_n++;
    while (new_canon[new_n])
        new_n++;
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        const char *cwd;
        unsigned rest;

        if (!slots[i].ident.held)
            continue;
        cwd = slots[i].cwd[0] ? slots[i].cwd : "/";
        if (!cwd_under(cwd, old_canon))
            continue;
        rest = 0;
        while (cwd[old_n + rest])
            rest++;
        if (new_n + rest + 1u > USER_CWD_BYTES)
            return 0;
    }
    return 1;
}

int user_cwd_rewrite(const char *old_canon, const char *new_canon)
{
    unsigned i;
    unsigned old_n = 0;
    unsigned new_n = 0;

    if (!user_cwd_rewrite_fits(old_canon, new_canon))
        return USER_CTX_ERR;
    while (old_canon[old_n])
        old_n++;
    while (new_canon[new_n])
        new_n++;
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        char rebuilt[USER_CWD_BYTES];
        const char *cwd;
        unsigned rest;

        if (!slots[i].ident.held)
            continue;
        cwd = slots[i].cwd[0] ? slots[i].cwd : "/";
        if (!cwd_under(cwd, old_canon))
            continue;
        rest = 0;
        while (cwd[old_n + rest])
            rest++;
        memset(rebuilt, 0, sizeof rebuilt);
        memcpy(rebuilt, new_canon, new_n);
        memcpy(rebuilt + new_n, cwd + old_n, rest + 1u);
        cwd_copy(slots[i].cwd, rebuilt);
    }
    return USER_CTX_OK;
}

static void proc_save_working(int idx)
{
    struct user_proc_slot *s;
    unsigned i;

    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    s = &slots[idx];
    s->ident = ident;
    s->fds = fds;
    s->ctx_state = ctx_state;
    s->ctx_mode = ctx_mode;
    s->ctx_entry_ok = ctx_entry_ok;
    s->ctx_stack_ok = ctx_stack_ok;
    s->ctx_exit_status = ctx_exit_status;
    s->mapped = (ctx_mode == CTX_MODE_LOAD) ? (load_n != 0 && ctx_state != CTX_IDLE) : (ctx_code != 0);
    s->ctx_code = ctx_code;
    s->ctx_stack = ctx_stack;
    s->ctx_entry = ctx_entry;
    s->ctx_esp = ctx_esp;
    for (i = 0; i < USER_CTX_LOAD_PAGES; i++) {
        s->load_virt[i] = load_virt[i];
        s->load_phys[i] = load_phys[i];
    }
    s->load_n = load_n;
    s->load_img0 = load_img0;
    s->load_img1 = load_img1;
    s->load_stk0 = load_stk0;
    s->load_stk1 = load_stk1;
    s->fd_ring3_wrote = fd_ring3_wrote;
    s->stream_out = stream_out_fd;
}

static void proc_load_working(int idx)
{
    struct user_proc_slot *s;
    unsigned i;

    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    s = &slots[idx];
    ident = s->ident;
    fds = s->fds;
    ctx_state = s->ctx_state;
    ctx_mode = s->ctx_mode;
    ctx_entry_ok = s->ctx_entry_ok;
    ctx_stack_ok = s->ctx_stack_ok;
    ctx_exit_status = s->ctx_exit_status;
    ctx_code = s->ctx_code;
    ctx_stack = s->ctx_stack;
    ctx_entry = s->ctx_entry;
    ctx_esp = s->ctx_esp;
    for (i = 0; i < USER_CTX_LOAD_PAGES; i++) {
        load_virt[i] = s->load_virt[i];
        load_phys[i] = s->load_phys[i];
    }
    load_n = s->load_n;
    load_img0 = s->load_img0;
    load_img1 = s->load_img1;
    load_stk0 = s->load_stk0;
    load_stk1 = s->load_stk1;
    fd_ring3_wrote = s->fd_ring3_wrote;
    stream_out_fd = s->stream_out;
    cur_slot = idx;
}

static void working_clear_maps(void)
{
    unsigned i;

    ctx_state = CTX_IDLE;
    ctx_mode = CTX_MODE_NONE;
    ctx_code = 0;
    ctx_stack = 0;
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;
    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;
    for (i = 0; i < USER_CTX_LOAD_PAGES; i++) {
        load_virt[i] = 0;
        load_phys[i] = 0;
    }
    load_n = 0;
    load_img0 = 0;
    load_img1 = 0;
    load_stk0 = 0;
    load_stk1 = 0;
    ident_clear_held();
    cur_slot = -1;
}

static void working_hide(void)
{
    unsigned i;

    ctx_state = CTX_IDLE;
    ctx_mode = CTX_MODE_NONE;
    ctx_code = 0;
    ctx_stack = 0;
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;
    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;
    for (i = 0; i < USER_CTX_LOAD_PAGES; i++) {
        load_virt[i] = 0;
        load_phys[i] = 0;
    }
    load_n = 0;
    load_img0 = 0;
    load_img1 = 0;
    load_stk0 = 0;
    load_stk1 = 0;
    ident.pid = 0;
    ident.parent = 0;
    ident.generation = 0;
    ident.exit_status = -1;
    ident.state = 0;
    ident.held = 0;
    memset(&fds, 0, sizeof fds);
    stream_out_fd = -1;
    fd_ring3_wrote = 0;
    cur_slot = -1;
}

static int ident_stamp_create(uint32_t pid, uint32_t parent)
{
    int idx;

    if (next_generation == 0xFFFFFFFFu)
        return USER_CTX_ERR;
    idx = slot_find_free();
    if (idx < 0)
        return USER_CTX_ERR;
    if (pid == 0 || pid_held(pid))
        return USER_CTX_ERR;
    next_generation++;
    ident.pid = (uint16_t)pid;
    ident.parent = (uint16_t)parent;
    ident.generation = next_generation;
    ident.exit_status = -1;
    ident.state = (uint8_t)USER_IDENT_READY;
    ident.held = 1;
    fd_install();
    cur_slot = idx;
    cwd_init_slot(idx, parent);
    slots[idx].name[0] = 0;
    slots[idx].kern_esp = 0;
    slots[idx].wake_tick = 0;
    slots[idx].wait_pid = 0;
    slots[idx].started = 0;
    slots[idx].staged = 0;
    slots[idx].sigstate = 0;
    proc_save_working(idx);
    return USER_CTX_OK;
}

static void ident_mark_running(void)
{
    /* First dispatch of a spawned child loads CTX_READY. Syscalls
     * require CTX_RUNNING, so a dispatch must arm the context. */
    if (ctx_mode == CTX_MODE_LOAD)
        ctx_state = CTX_RUNNING;
    if (ident.held)
        ident.state = (uint8_t)USER_IDENT_RUNNING;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
}

static void ident_mark_terminal(int result)
{
    if (!ident.held)
        return;
    /* Every end passes here: exit, fault, kill and a parent's end. */
    canvas_release(ident.pid);
    pipe_release(ident.pid);
    if (result == USER_CTX_FAULT || result == USER_CTX_ERR) {
        ident.state = (uint8_t)USER_IDENT_FAULTED;
        ident.exit_status = (int16_t)USER_IDENT_STATUS_FAULT;
        return;
    }
    ident.state = (uint8_t)USER_IDENT_EXITED;
    ident.exit_status = (int16_t)ctx_exit_status;
}

int user_ctx_alive(void)
{
    return ctx_state != CTX_IDLE || ctx_code != 0 || ctx_stack != 0 ||
           load_n != 0;
}

int user_ctx_running(void)
{
    return ctx_state == CTX_RUNNING;
}

uint32_t user_ctx_code_page(void)
{
    return ctx_code;
}

uint32_t user_ctx_stack_page(void)
{
    return ctx_stack;
}

int user_ident_held(void)
{
    return ident.held != 0;
}

uint32_t user_ident_pid(void)
{
    return ident.held ? ident.pid : 0;
}

uint32_t user_ident_parent(void)
{
    return ident.held ? ident.parent : 0;
}

uint32_t user_ident_generation(void)
{
    return ident.held ? ident.generation : 0;
}

int user_ident_state(void)
{
    return ident.held ? ident.state : 0;
}

int user_ident_exit_status(void)
{
    return ident.held ? ident.exit_status : -1;
}

int user_ident_collect(uint32_t pid, uint32_t generation)
{
    int idx = slot_index_pid(pid);
    struct user_proc_slot *s;

    if (idx < 0)
        return USER_CTX_ERR;
    s = &slots[idx];
    if (generation != s->ident.generation)
        return USER_CTX_ERR;
    if (s->ident.state != USER_IDENT_EXITED &&
        s->ident.state != USER_IDENT_FAULTED)
        return USER_CTX_ERR;
    if (s->load_n != 0 || s->ctx_code != 0 || s->ctx_stack != 0)
        return USER_CTX_ERR;
    if (s->fds.open_count != 0 || s->fds.installed)
        return USER_CTX_ERR;
    if (ident.held && ident.pid == (uint16_t)pid) {
        if (ctx_code != 0 || ctx_stack != 0 || load_n != 0 ||
            ctx_state != CTX_IDLE)
            return USER_CTX_ERR;
        ident_clear_held();
        cur_slot = -1;
    }
    slot_clear(idx);
    return USER_CTX_OK;
}

int user_proc_live_count(void)
{
    unsigned i;
    int n = 0;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (slots[i].ident.held && user_ident_live_state(slots[i].ident.state))
            n++;
    }
    return n;
}

int user_proc_held_count(void)
{
    unsigned i;
    int n = 0;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (slots[i].ident.held)
            n++;
    }
    return n;
}

uint32_t user_proc_current_pid(void)
{
    return ident.held ? ident.pid : 0;
}

int user_ctx_save_current(void)
{
    if (!ident.held || cur_slot < 0)
        return USER_CTX_ERR;
    proc_save_working(cur_slot);
    return USER_CTX_OK;
}

int user_ctx_unmap_keep(void)
{
    unsigned i;
    int rc = USER_CTX_OK;

    if (ctx_mode != CTX_MODE_LOAD)
        return USER_CTX_ERR;
    for (i = 0; i < load_n; i++) {
        if (load_virt[i] != 0 && loaded_va_mapped(load_virt[i]) &&
            paging_unmap_user(load_virt[i]) != 0)
            rc = USER_CTX_ERR;
    }
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return rc;
}

int user_ctx_remap_keep(void)
{
    unsigned i;

    if (ctx_mode != CTX_MODE_LOAD || load_n == 0)
        return USER_CTX_ERR;
    for (i = 0; i < load_n; i++) {
        if (load_virt[i] == 0 || load_phys[i] == 0)
            return USER_CTX_ERR;
        if (!loaded_va_mapped(load_virt[i]) &&
            paging_map_user(load_virt[i], load_phys[i]) != 0)
            return USER_CTX_ERR;
    }
    if (!owned_pages_ok())
        return USER_CTX_ERR;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return USER_CTX_OK;
}

int user_ctx_load_pid(uint32_t pid)
{
    int idx = slot_index_pid(pid);

    if (idx < 0)
        return USER_CTX_ERR;
    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    proc_load_working(idx);
    return USER_CTX_OK;
}

int user_proc_child_state(uint32_t parent_pid, uint32_t child_pid)
{
    int idx = slot_index_pid(child_pid);

    if (idx < 0 || slots[idx].ident.parent != (uint16_t)parent_pid)
        return 0;
    return slots[idx].ident.state;
}

int user_proc_child_status(uint32_t parent_pid, uint32_t child_pid)
{
    int idx = slot_index_pid(child_pid);

    if (idx < 0 || slots[idx].ident.parent != (uint16_t)parent_pid)
        return -1;
    return slots[idx].ident.exit_status;
}

uint32_t user_proc_child_generation(uint32_t parent_pid, uint32_t child_pid)
{
    int idx = slot_index_pid(child_pid);

    if (idx < 0 || slots[idx].ident.parent != (uint16_t)parent_pid)
        return 0;
    return slots[idx].ident.generation;
}

int user_proc_next_held(uint32_t after)
{
    unsigned i;
    uint32_t best = 0;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        uint32_t pid;

        if (!slots[i].ident.held)
            continue;
        pid = slots[i].ident.pid;
        if (pid > after && (best == 0 || pid < best))
            best = pid;
    }
    return best ? (int)best : -1;
}

int user_proc_set_name(const char *name)
{
    unsigned i = 0;

    if (cur_slot < 0 || (unsigned)cur_slot >= USER_PROC_SLOTS)
        return USER_CTX_ERR;
    if (name == 0)
        name = "";
    while (name[i] && i + 1u < USER_NAME_BYTES) {
        slots[cur_slot].name[i] = name[i];
        i++;
    }
    slots[cur_slot].name[i] = 0;
    return USER_CTX_OK;
}

int user_proc_namechar(uint32_t pid, uint32_t index)
{
    int idx;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    idx = slot_index_pid(pid);
    if (idx < 0)
        return -1;
    if (index >= USER_NAME_BYTES)
        return 0;
    return (unsigned char)slots[idx].name[index];
}

int user_proc_snapshot(uint32_t pid, uint32_t *parent_out, uint32_t *gen_out,
                       int *state_out, char *name_out, unsigned name_cap)
{
    int idx;
    unsigned i;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    idx = slot_index_pid(pid);
    if (idx < 0)
        return -1;
    if (parent_out)
        *parent_out = slots[idx].ident.parent;
    if (gen_out)
        *gen_out = slots[idx].ident.generation;
    if (state_out)
        *state_out = slots[idx].ident.state;
    if (name_out && name_cap) {
        for (i = 0; i + 1u < name_cap && slots[idx].name[i]; i++)
            name_out[i] = slots[idx].name[i];
        name_out[i] = 0;
    }
    return 0;
}

uint32_t user_proc_epoch(void)
{
    return next_generation;
}

int user_proc_held_info(uint32_t pid, uint32_t *parent_out, uint32_t *gen_out,
                        int *state_out, int *status_out)
{
    int idx;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    idx = slot_index_pid(pid);
    if (idx < 0)
        return -1;
    if (parent_out)
        *parent_out = slots[idx].ident.parent;
    if (gen_out)
        *gen_out = slots[idx].ident.generation;
    if (state_out)
        *state_out = slots[idx].ident.state;
    if (status_out)
        *status_out = slots[idx].ident.exit_status;
    return 0;
}

static uint32_t slot_parent_of(uint32_t pid)
{
    int idx = slot_index_pid(pid);

    if (idx < 0)
        return 0;
    return slots[idx].ident.parent;
}

int user_proc_can_kill(uint32_t caller, uint32_t pid)
{
    uint32_t tparent;
    uint32_t cparent;
    int pidx;

    if (caller < 2u || pid < 2u || pid == caller)
        return 0;
    if (slot_index_pid(pid) < 0 || slot_index_pid(caller) < 0)
        return 0;
    tparent = slot_parent_of(pid);
    if (tparent == caller)
        return 1;
    cparent = slot_parent_of(caller);
    /* Any direct child of kernel PID 1 is treated as session root:
     * G-Shell, or a program started with kernel-shell `run`. */
    if (cparent == USER_IDENT_PID_KERNEL)
        return 1;
    /* Sibling jobs of a PID-1 child. Terminal ownership is not tracked yet. */
    if (cparent >= 2u && tparent == cparent) {
        pidx = slot_index_pid(cparent);
        if (pidx >= 0 && slots[pidx].ident.parent == USER_IDENT_PID_KERNEL)
            return 1;
    }
    return 0;
}

static void wake_waiters_of(uint32_t pid)
{
    unsigned i;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (!slots[i].ident.held)
            continue;
        if (slots[i].ident.state != USER_IDENT_WAITING)
            continue;
        if (slots[i].wait_pid != (uint16_t)pid)
            continue;
        slots[i].ident.state = (uint8_t)USER_IDENT_READY;
        slots[i].wait_pid = 0;
        if (ident.held && cur_slot == (int)i)
            ident.state = (uint8_t)USER_IDENT_READY;
    }
}

static int proc_terminate_gen(uint32_t caller, uint32_t pid, uint32_t generation,
                              int status)
{
    int idx;

    if (!user_proc_can_kill(caller, pid))
        return -1;
    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    idx = slot_index_pid(pid);
    if (idx < 0)
        return -1;
    if (slots[idx].ident.generation != generation)
        return -1;
    if (!user_ident_live_state(slots[idx].ident.state))
        return -1;
    if (user_proc_current_pid() != caller)
        return -1;
    if (user_ctx_detach_current() != 0)
        return -1;
    user_proc_reap_children(pid);
    if (user_ctx_attach_pid(pid) != 0) {
        if (pid_held(caller))
            user_ctx_attach_pid(caller);
        return -1;
    }
    ctx_exit_status = status;
    if (user_ctx_cleanup() != 0) {
        if (pid_held(caller))
            user_ctx_attach_pid(caller);
        return -1;
    }
    slots[idx].sigstate = 0;
    wake_waiters_of(pid);
    if (pid_held(caller) && user_ctx_attach_pid(caller) != 0)
        return -1;
    return 0;
}

int user_proc_kill_gen(uint32_t caller, uint32_t pid, uint32_t generation)
{
    return proc_terminate_gen(caller, pid, generation, USER_IDENT_STATUS_KILL);
}

int user_proc_signals(uint32_t pid)
{
    int idx;
    int state;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);
    idx = slot_index_pid(pid);
    if (idx < 0)
        return -1;
    state = slots[idx].ident.state;
    if (!user_ident_live_state(state))
        return 0;
    return slots[idx].sigstate;
}

int user_proc_signal(uint32_t caller, uint32_t pid, uint32_t generation,
                     uint32_t sig)
{
    int idx;
    int cidx;
    uint8_t bit;
    uint8_t caught;
    int status;

    if (caller < 2u)
        return USER_SIG_INVALID;

    if (pid == 0u) {
        cidx = slot_index_pid(caller);
        if (cidx < 0)
            return USER_SIG_INVALID;
        if (sig == USER_SIG_CATCH) {
            if (generation & ~(uint32_t)(USER_SIGF_INT | USER_SIGF_TERM))
                return USER_SIG_INVALID;
            caught = (uint8_t)((slots[cidx].sigstate >> 4) & 3u);
            slots[cidx].sigstate = (uint8_t)((slots[cidx].sigstate & 0x0fu) |
                                            ((generation & 3u) << 4));
            return caught;
        }
        if (sig == USER_SIG_PENDING) {
            caught = (uint8_t)(slots[cidx].sigstate & 3u);
            slots[cidx].sigstate = (uint8_t)(slots[cidx].sigstate & ~3u);
            return caught;
        }
        return USER_SIG_INVALID;
    }

    if (sig != 0u && sig != USER_SIGINT && sig != USER_SIGKILL &&
        sig != USER_SIGTERM)
        return USER_SIG_INVALID;
    idx = slot_index_pid(pid);
    if (idx < 0 || slots[idx].ident.generation != generation)
        return USER_SIG_NOPROC;
    if (!user_ident_live_state(slots[idx].ident.state))
        return USER_SIG_EXITED;
    if (!user_proc_can_kill(caller, pid))
        return USER_SIG_DENIED;
    if (sig == 0u)
        return 0;

    if (sig == USER_SIGKILL) {
        if (proc_terminate_gen(caller, pid, generation, 128 + USER_SIGKILL) != 0)
            return USER_SIG_DENIED;
        return 0;
    }

    bit = (sig == USER_SIGINT) ? (uint8_t)USER_SIGF_INT : (uint8_t)USER_SIGF_TERM;
    caught = (uint8_t)((slots[idx].sigstate >> 4) & 3u);
    if (caught & bit) {
        if ((slots[idx].sigstate & bit) == 0) {
            slots[idx].sigstate = (uint8_t)(slots[idx].sigstate | bit);
            return 0;
        }
    }
    status = 128 + (int)sig;
    if (proc_terminate_gen(caller, pid, generation, status) != 0)
        return USER_SIG_DENIED;
    return 0;
}

void user_proc_reap_children(uint32_t pid)
{
    unsigned i;

    if (ident.held && cur_slot >= 0)
        proc_save_working(cur_slot);

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        uint32_t cpid;
        uint32_t cgen;

        if (!slots[i].ident.held || slots[i].ident.parent != (uint16_t)pid)
            continue;
        cpid = slots[i].ident.pid;
        cgen = slots[i].ident.generation;
        user_proc_reap_children(cpid);
        proc_load_working((int)i);
        if (user_ident_live_state(ident.state)) {
            fd_close_all();
            free_owned_pages();
            ident_mark_terminal(USER_CTX_EXIT);
            proc_save_working((int)i);
        }
        user_ident_collect(cpid, cgen);
    }

    if (pid_held(pid))
        user_ctx_load_pid(pid);
    else
        working_clear_maps();
}

/* Detach the current working set after saving it. Physical pages stay owned. */
int user_ctx_detach_current(void)
{
    if (!ident.held || cur_slot < 0)
        return USER_CTX_ERR;
    if (ctx_mode == CTX_MODE_LOAD && user_ctx_unmap_keep() != 0)
        return USER_CTX_ERR;
    proc_save_working(cur_slot);
    working_clear_maps();
    return USER_CTX_OK;
}

int user_ctx_attach_pid(uint32_t pid)
{
    if (user_ctx_load_pid(pid) != 0)
        return USER_CTX_ERR;
    if (ctx_mode == CTX_MODE_LOAD && load_n != 0)
        return user_ctx_remap_keep();
    return USER_CTX_OK;
}

int user_fd_open_count(void)
{
    if (!ident.held)
        return 0;
    return fds.open_count;
}

uint32_t user_fd_owner_pid(void)
{
    return fds.installed ? fds.pid : 0;
}

uint32_t user_fd_owner_generation(void)
{
    return fds.installed ? fds.generation : 0;
}

int user_fd_kind(unsigned fd)
{
    if (!fds.installed || fd >= USER_FD_SLOTS)
        return USER_FD_CLOSED;
    return fds.kind[fd];
}

int user_fd_write(int fd, uint32_t token)
{
    uint8_t kind;

    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (token > USER_FD_TOKEN_MAX)
        return USER_CTX_ERR;
    kind = fds.kind[fd];
    if (kind != USER_FD_STDOUT && kind != USER_FD_STDERR)
        return USER_CTX_ERR;
    fd_emit_token(token);
    return USER_CTX_OK;
}

int user_fd_read(int fd)
{
    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] != USER_FD_STDIN)
        return USER_CTX_ERR;
    /* P2f diagnostic stdin remains EOF. Public read(0) is line-buffered. */
    return 0;
}

int user_ctx_owned_range(uint32_t ptr, uint32_t len)
{
    uint32_t last;
    uint32_t page;
    uint32_t last_page;
    uint32_t pte;

    if (ctx_state != CTX_RUNNING)
        return 0;
    if (ctx_mode == CTX_MODE_LOAD) {
        if (load_n == 0)
            return 0;
    } else if (ctx_code == 0 || ctx_stack == 0) {
        return 0;
    }
    if (ptr < PMM_PAGE_SIZE)
        return 0;
    if (len > SYS_IO_MAX)
        return 0;
    if (len == 0) {
        last = ptr;
    } else {
        if (ptr > 0xFFFFFFFFu - (len - 1u))
            return 0;
        last = ptr + len - 1u;
    }
    if (last < ptr || last < PMM_PAGE_SIZE)
        return 0;

    page = ptr & ~(PMM_PAGE_SIZE - 1u);
    last_page = last & ~(PMM_PAGE_SIZE - 1u);
    for (;;) {
        if (ctx_mode == CTX_MODE_LOAD) {
            if (!load_owns_page(page))
                return 0;
        } else if (page != ctx_code && page != ctx_stack) {
            return 0;
        }
        if (paging_probe(page, &pte) == 0 || (pte & PTE_USER) == 0)
            return 0;
        if (page == last_page)
            break;
        if (page > 0xFFFFFFFFu - PMM_PAGE_SIZE)
            return 0;
        page += PMM_PAGE_SIZE;
    }
    return 1;
}

int user_ctx_copy_from_user(uint32_t ptr, void *dst, uint32_t len)
{
    if (dst == 0)
        return USER_CTX_ERR;
    if (len == 0)
        return user_ctx_owned_range(ptr, 1u) ? USER_CTX_OK : USER_CTX_ERR;
    if (!user_ctx_owned_range(ptr, len))
        return USER_CTX_ERR;
    memcpy(dst, (const void *)(uintptr_t)ptr, len);
    return USER_CTX_OK;
}

int user_ctx_copy_to_user(uint32_t ptr, const void *src, uint32_t len)
{
    if (src == 0)
        return USER_CTX_ERR;
    if (len == 0)
        return user_ctx_owned_range(ptr, 1u) ? USER_CTX_OK : USER_CTX_ERR;
    if (!user_ctx_owned_range(ptr, len))
        return USER_CTX_ERR;
    memcpy((void *)(uintptr_t)ptr, src, len);
    return USER_CTX_OK;
}

int user_fd_open_file(uint32_t file_index, uint32_t size)
{
    unsigned fd;

    if (!fd_owned_live())
        return USER_CTX_ERR;
    for (fd = 3; fd < USER_FD_SLOTS; fd++) {
        if (fds.kind[fd] == USER_FD_CLOSED) {
            fds.kind[fd] = (uint8_t)USER_FD_FILE;
            fds.file_index[fd] = (uint8_t)file_index;
            fds.writable[fd] = 0;
            fds.offset[fd] = 0;
            fds.size[fd] = size;
            fds.open_count++;
            return (int)fd;
        }
    }
    return USER_CTX_ERR;
}

int user_fd_close(int fd)
{
    int ov_slot = -1;

    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] == USER_FD_CLOSED)
        return USER_CTX_ERR;
    if (fds.kind[fd] == USER_FD_OVFILE)
        ov_slot = (int)fds.file_index[fd];
    fds.kind[fd] = (uint8_t)USER_FD_CLOSED;
    fds.file_index[fd] = 0;
    fds.writable[fd] = 0;
    fds.offset[fd] = 0;
    fds.size[fd] = 0;
    if (fds.open_count > 0)
        fds.open_count--;
    if (ov_slot >= 0)
        overlay_note_close(ov_slot);
    if (fd == stream_out_fd)
        stream_out_fd = -1;
    return USER_CTX_OK;
}

int user_fd_file_info(int fd, uint32_t *index_out, uint32_t *offset_out,
                      uint32_t *size_out)
{
    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] != USER_FD_FILE && fds.kind[fd] != USER_FD_OVFILE)
        return USER_CTX_ERR;
    if (index_out)
        *index_out = fds.file_index[fd];
    if (offset_out)
        *offset_out = fds.offset[fd];
    if (size_out)
        *size_out = fds.size[fd];
    return USER_CTX_OK;
}

int user_fd_file_advance(int fd, uint32_t n)
{
    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] != USER_FD_FILE && fds.kind[fd] != USER_FD_OVFILE)
        return USER_CTX_ERR;
    if (fds.offset[fd] > fds.size[fd] || n > fds.size[fd] - fds.offset[fd])
        return USER_CTX_ERR;
    fds.offset[fd] += n;
    return USER_CTX_OK;
}

int user_fd_open_ov(uint32_t slot, uint32_t size, int writable)
{
    unsigned fd;

    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (slot > 255u)
        return USER_CTX_ERR;
    for (fd = 3; fd < USER_FD_SLOTS; fd++) {
        if (fds.kind[fd] == USER_FD_CLOSED) {
            fds.kind[fd] = (uint8_t)USER_FD_OVFILE;
            fds.file_index[fd] = (uint8_t)slot;
            fds.writable[fd] = writable ? 1u : 0u;
            fds.offset[fd] = 0;
            fds.size[fd] = size;
            fds.open_count++;
            return (int)fd;
        }
    }
    return USER_CTX_ERR;
}

int user_fd_file_writable(int fd)
{
    if (!fd_owned_live())
        return 0;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return 0;
    if (fds.kind[fd] != USER_FD_OVFILE)
        return 0;
    return fds.writable[fd] ? 1 : 0;
}

int user_fd_is_overlay(int fd)
{
    if (!fd_owned_live())
        return 0;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return 0;
    return fds.kind[fd] == USER_FD_OVFILE;
}

int user_fd_ov_slot_busy(int slot)
{
    unsigned i;
    unsigned fd;

    if (slot < 0)
        return 0;
    if (fds.installed) {
        for (fd = 0; fd < USER_FD_SLOTS; fd++) {
            if (fds.kind[fd] == USER_FD_OVFILE &&
                fds.file_index[fd] == (uint8_t)slot)
                return 1;
        }
    }
    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (!slots[i].fds.installed)
            continue;
        if (cur_slot >= 0 && (int)i == cur_slot)
            continue;
        for (fd = 0; fd < USER_FD_SLOTS; fd++) {
            if (slots[i].fds.kind[fd] == USER_FD_OVFILE &&
                slots[i].fds.file_index[fd] == (uint8_t)slot)
                return 1;
        }
    }
    return 0;
}

int user_fd_file_set_offset(int fd, uint32_t offset)
{
    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] != USER_FD_FILE && fds.kind[fd] != USER_FD_OVFILE)
        return USER_CTX_ERR;
    fds.offset[fd] = offset;
    return USER_CTX_OK;
}

int user_fd_file_set_size(int fd, uint32_t size)
{
    if (!fd_owned_live())
        return USER_CTX_ERR;
    if (fd < 0 || (unsigned)fd >= USER_FD_SLOTS)
        return USER_CTX_ERR;
    if (fds.kind[fd] != USER_FD_OVFILE)
        return USER_CTX_ERR;
    fds.size[fd] = size;
    return USER_CTX_OK;
}

int user_fd_stream_out(void)
{
    return stream_out_fd;
}

void user_fd_sync_redirect_pair(int fd)
{
    int other;
    uint32_t index;
    uint32_t offset;
    uint32_t size;
    uint32_t other_index;
    uint32_t other_offset;
    uint32_t other_size;

    if (!fd_owned_live())
        return;
    if (fd != 1 && fd != 3)
        return;
    other = (fd == 1) ? 3 : 1;
    if (fds.kind[fd] != USER_FD_OVFILE || fds.kind[other] != USER_FD_OVFILE)
        return;
    if (user_fd_file_info(fd, &index, &offset, &size) != 0)
        return;
    if (user_fd_file_info(other, &other_index, &other_offset, &other_size) != 0)
        return;
    if (index != other_index)
        return;
    fds.offset[other] = offset;
    fds.size[other] = size;
}

/* Slot of a staged child of the caller, or -1. */
static int staged_child_slot(uint32_t pid)
{
    int idx = pid <= 0x7FFFu ? slot_index_pid(pid) : -1;

    if (idx < 0 || !slots[idx].staged || slots[idx].ident.parent != ident.pid ||
        slots[idx].ident.state != USER_IDENT_READY)
        return -1;
    return idx;
}

/* Everything is checked first, so a refused binding changes nothing. */
int user_fd_bind(uint32_t writer, uint32_t child_pid, int in_fd, int out_fd)
{
    uint32_t in_index = 0;
    uint32_t in_off = 0;
    uint32_t in_size = 0;
    uint32_t out_index = 0;
    uint32_t out_off = 0;
    uint32_t out_size = 0;
    int in_kind = USER_FD_CLOSED;
    int out_kind = USER_FD_CLOSED;
    int out_wr = 0;
    int child_idx;
    int first_idx;

    if (!ident.held)
        return USER_CTX_ERR;
    child_idx = staged_child_slot(child_pid);
    first_idx = writer != 0 ? staged_child_slot(writer) : child_idx;
    if (child_idx < 0 || first_idx < 0)
        return USER_CTX_ERR;
    if (writer != 0 && (first_idx == child_idx || pipe_busy()))
        return USER_CTX_ERR;
    if (in_fd >= 3) {
        if (user_fd_file_info(in_fd, &in_index, &in_off, &in_size) != 0)
            return USER_CTX_ERR;
        in_kind = fds.kind[in_fd];
    }
    if (out_fd >= 3) {
        if (user_fd_file_info(out_fd, &out_index, &out_off, &out_size) != 0)
            return USER_CTX_ERR;
        if (!user_fd_file_writable(out_fd))
            return USER_CTX_ERR;
        out_kind = fds.kind[out_fd];
        out_wr = 1;
    }
    /* Mutate the staged children's saved tables. Leave the parent working
     * set. The pipe is descriptors 1 and 2 of the first stage and the input
     * of the last; `<` belongs to the first stage and `>` to the last. */
    if (writer != 0) {
        slots[first_idx].fds.kind[0] = (uint8_t)USER_FD_PIPE;
        slots[first_idx].fds.kind[1] = (uint8_t)USER_FD_PIPE;
        slots[first_idx].fds.kind[2] = (uint8_t)USER_FD_PIPE;
        slots[child_idx].fds.kind[0] = (uint8_t)USER_FD_PIPE;
        pipe_open(writer, child_pid);
    }
    if (in_kind == USER_FD_FILE || in_kind == USER_FD_OVFILE) {
        slots[first_idx].fds.kind[0] = (uint8_t)in_kind;
        slots[first_idx].fds.file_index[0] = (uint8_t)in_index;
        slots[first_idx].fds.writable[0] = 0;
        slots[first_idx].fds.offset[0] = in_off;
        slots[first_idx].fds.size[0] = in_size;
    }
    if (out_kind == USER_FD_OVFILE) {
        slots[child_idx].fds.kind[1] = (uint8_t)USER_FD_OVFILE;
        slots[child_idx].fds.file_index[1] = (uint8_t)out_index;
        slots[child_idx].fds.writable[1] = (uint8_t)out_wr;
        slots[child_idx].fds.offset[1] = out_off;
        slots[child_idx].fds.size[1] = out_size;
        if (slots[child_idx].fds.kind[3] == USER_FD_CLOSED)
            slots[child_idx].fds.open_count++;
        slots[child_idx].fds.kind[3] = (uint8_t)USER_FD_OVFILE;
        slots[child_idx].fds.file_index[3] = (uint8_t)out_index;
        slots[child_idx].fds.writable[3] = 1;
        slots[child_idx].fds.offset[3] = out_off;
        slots[child_idx].fds.size[3] = out_size;
        slots[child_idx].stream_out = 3;
    }
    slots[first_idx].staged = 0;
    slots[child_idx].staged = 0;
    return USER_CTX_OK;
}

static int release_owned_page(uint32_t *page)
{
    uint32_t phys = *page;

    if (phys == 0)
        return USER_CTX_OK;
    if (paging_revoke_user(phys) != 0)
        return USER_CTX_ERR;
    if (pmm_free((void *)(uintptr_t)phys) != 0)
        return USER_CTX_ERR;
    *page = 0;
    return USER_CTX_OK;
}

static int loaded_va_mapped(uint32_t virt)
{
    uint32_t pte;

    if (virt == 0)
        return 0;
    if (paging_probe(virt, &pte) == 0)
        return 0;
    return (pte & PTE_USER) != 0;
}

static int loaded_va_owned(uint32_t virt, uint32_t phys)
{
    uint32_t pte;

    if (virt == 0 || phys == 0)
        return 0;
    if (paging_probe(virt, &pte) == 0)
        return 0;
    if ((pte & PTE_USER) == 0)
        return 0;
    return (pte & ~(PMM_PAGE_SIZE - 1u)) == phys;
}

static int release_loaded_pages(void)
{
    unsigned i;
    int rc = USER_CTX_OK;

    for (i = 0; i < load_n; i++) {
        if (load_virt[i] != 0 && loaded_va_owned(load_virt[i], load_phys[i]) &&
            paging_unmap_user(load_virt[i]) != 0)
            rc = USER_CTX_ERR;
        if (load_phys[i] != 0 &&
            pmm_free((void *)(uintptr_t)load_phys[i]) != 0)
            rc = USER_CTX_ERR;
        load_virt[i] = 0;
        load_phys[i] = 0;
    }
    load_n = 0;
    load_img0 = 0;
    load_img1 = 0;
    load_stk0 = 0;
    load_stk1 = 0;
    return rc;
}

static int free_owned_pages(void)
{
    uint32_t code = ctx_code;
    uint32_t stack = ctx_stack;
    int mode = ctx_mode;
    int rc = USER_CTX_OK;

    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    isr_frame_ptr = 0;
    ctx_state = CTX_IDLE;
    ctx_mode = CTX_MODE_NONE;
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;

    if (mode == CTX_MODE_LOAD)
        return release_loaded_pages();

    /* Always attempt both pages so one revoke/free failure cannot leak the other. */
    if (release_owned_page(&ctx_code) != 0)
        rc = USER_CTX_ERR;
    if (release_owned_page(&ctx_stack) != 0)
        rc = USER_CTX_ERR;
    if (ctx_code != 0 || ctx_stack != 0)
        return USER_CTX_ERR;
    if (code != 0 && stack != 0 && !maps_revoked_ok(code, stack))
        return USER_CTX_ERR;
    return rc;
}

int user_ctx_create(void)
{
    void *code_page;
    void *stack_page;

    /* Live context or unreaped PID 2: refuse without replacing the identity. */
    if (user_ctx_alive() || ident.held || pid_held(USER_IDENT_PID_USER))
        return USER_CTX_ERR;
    if (next_generation == 0xFFFFFFFFu)
        return USER_CTX_ERR;
    if (slot_find_free() < 0)
        return USER_CTX_ERR;

    code_page = pmm_alloc();
    stack_page = pmm_alloc();
    if (code_page == 0 || stack_page == 0) {
        if (code_page)
            pmm_free(code_page);
        if (stack_page)
            pmm_free(stack_page);
        return USER_CTX_ERR;
    }

    ctx_code = (uint32_t)(uintptr_t)code_page;
    ctx_stack = (uint32_t)(uintptr_t)stack_page;
    memset(code_page, 0x90, PMM_PAGE_SIZE);
    memset(stack_page, 0, PMM_PAGE_SIZE);
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;
    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;

    if (paging_allow_user(ctx_code) != 0 || paging_allow_user(ctx_stack) != 0) {
        paging_revoke_user(ctx_code);
        paging_revoke_user(ctx_stack);
        pmm_free(code_page);
        pmm_free(stack_page);
        ctx_code = 0;
        ctx_stack = 0;
        return USER_CTX_ERR;
    }

    ctx_mode = CTX_MODE_DIAG;
    ctx_state = CTX_READY;
    if (!owned_pages_ok()) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (ident_stamp_create(USER_IDENT_PID_USER, USER_IDENT_PID_KERNEL) != 0) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    return USER_CTX_OK;
}

int user_ctx_bind_child(const uint32_t *virt, const uint32_t *phys, unsigned n,
                        uint32_t image_base, uint32_t image_bytes,
                        uint32_t stack_base, uint32_t stack_bytes,
                        uint32_t parent_pid)
{
    unsigned i;
    uint32_t pid;

    if (user_ctx_alive() || ident.held)
        return USER_CTX_ERR;
    if (next_generation == 0xFFFFFFFFu)
        return USER_CTX_ERR;
    if (virt == 0 || phys == 0 || n == 0 || n > USER_CTX_LOAD_PAGES)
        return USER_CTX_ERR;
    if (image_bytes == 0 || stack_bytes < 16384u)
        return USER_CTX_ERR;
    if ((image_base & (PMM_PAGE_SIZE - 1u)) != 0 ||
        (stack_base & (PMM_PAGE_SIZE - 1u)) != 0)
        return USER_CTX_ERR;
    if (parent_pid == 0)
        parent_pid = USER_IDENT_PID_KERNEL;
    pid = alloc_pid();
    if (pid == 0)
        return USER_CTX_ERR;

    for (i = 0; i < n; i++) {
        load_virt[i] = virt[i];
        load_phys[i] = phys[i];
    }
    load_n = n;
    load_img0 = image_base;
    load_img1 = image_base + image_bytes;
    load_stk0 = stack_base;
    load_stk1 = stack_base + stack_bytes;
    ctx_code = 0;
    ctx_stack = 0;
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;
    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;
    ctx_mode = CTX_MODE_LOAD;
    ctx_state = CTX_READY;

    if (!owned_pages_ok() || ident_stamp_create(pid, parent_pid) != 0) {
        load_n = 0;
        ctx_mode = CTX_MODE_NONE;
        ctx_state = CTX_IDLE;
        if (ident.held && ident.state == USER_IDENT_READY)
            ident_clear_held();
        return USER_CTX_ERR;
    }
    return USER_CTX_OK;
}

int user_ctx_bind_loaded(const uint32_t *virt, const uint32_t *phys, unsigned n,
                         uint32_t image_base, uint32_t image_bytes,
                         uint32_t stack_base, uint32_t stack_bytes)
{
    return user_ctx_bind_child(virt, phys, n, image_base, image_bytes,
                               stack_base, stack_bytes, USER_IDENT_PID_KERNEL);
}

int user_ctx_set_entry(uint32_t eip)
{
    if (ctx_state != CTX_READY)
        return USER_CTX_ERR;
    if (!eip_in_code(eip))
        return USER_CTX_ERR;
    ctx_entry = eip;
    ctx_entry_ok = 1;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return USER_CTX_OK;
}

int user_ctx_set_stack(uint32_t esp)
{
    if (ctx_state != CTX_READY)
        return USER_CTX_ERR;
    if (!esp_in_stack(esp))
        return USER_CTX_ERR;
    ctx_esp = esp;
    ctx_stack_ok = 1;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return USER_CTX_OK;
}

int user_ctx_cleanup(void)
{
    int was_live;
    int rc;

    if (ctx_state == CTX_IDLE && ctx_code == 0 && ctx_stack == 0 && load_n == 0)
        return USER_CTX_OK;

    was_live = ident_is_live();
    /* GBC lifetime: close descriptors before the identity becomes a zombie. */
    if (was_live)
        fd_close_all();
    rc = free_owned_pages();
    if (was_live)
        ident_mark_terminal(USER_CTX_EXIT);
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return rc;
}

static void finish_to_kernel(int result)
{
    ctx_result = result;
    ctx_state = CTX_READY;
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    if (sched_active() && ctx_mode == CTX_MODE_LOAD) {
        if (retire_after_run(result) != 0)
            ctx_result = USER_CTX_ERR;
        sched_after_terminal();
        return;
    }
    user_probe_resume_kernel();
}

int user_ctx_on_trap(void)
{
    struct isr_frame *f = isr_frame_ptr;

    if (ctx_state != CTX_RUNNING)
        return USER_CTX_ERR;
    if (f == 0 || f->vector != USER_PROBE_VECTOR)
        return USER_CTX_ERR;

    /* Explicit exit. The 0x30 gate is diagnostic-only, not a public ABI. */
    if (f->eax == USER_PROBE_MAGIC && frame_ring3_ok(f)) {
        finish_to_kernel(USER_CTX_EXIT);
    }

    /*
     * Returning diagnostic: integer-token stdout/stderr write, then iret
     * to ring 3. Invalid fd/direction is rejected with no emit.
     */
    if (f->eax == USER_DIAG_OP_FD_WRITE && frame_ring3_ok(f)) {
        if (user_fd_write((int)f->ebx, f->ecx) == USER_CTX_OK) {
            f->eax = 1u;
            if (f->ecx == FD_TOKEN_RING3)
                fd_ring3_wrote = 1;
        } else {
            f->eax = (uint32_t)USER_CTX_ERR;
        }
        return 0;
    }

    finish_to_kernel(USER_CTX_ERR);
    return USER_CTX_ERR;
}

int user_ctx_on_syscall(void)
{
    struct isr_frame *f = isr_frame_ptr;
    int32_t eax = -SYS_ENOSYS;
    int status = 0;
    int disp;

    if (ctx_state != CTX_RUNNING)
        return USER_CTX_ERR;
    if (f == 0 || f->vector != SYS_VECTOR)
        return USER_CTX_ERR;
    if (!frame_ring3_ok(f)) {
        finish_to_kernel(USER_CTX_ERR);
        return USER_CTX_ERR;
    }

    disp = syscall_dispatch(f->eax, f->ebx, f->ecx, f->edx, &eax, &status);
    if (disp == SYSCALL_EXITED) {
        ctx_exit_status = status;
        finish_to_kernel(USER_CTX_EXIT);
        return USER_CTX_OK;
    }
    f->eax = (uint32_t)eax;
    return 0;
}

int user_ctx_on_fault(uint32_t vector, uint32_t error)
{
    struct isr_frame *f = isr_frame_ptr;

    (void)error;
    if (ctx_state != CTX_RUNNING)
        return USER_CTX_ERR;
    if (vector >= 32u)
        return USER_CTX_ERR;
    if (f == 0)
        return USER_CTX_ERR;
    /*
     * Recover any CPL=3 fault while this context is running. EIP/ESP may
     * already be outside the owned pages after a wild jump or exhausted
     * stack; the disposable context is discarded rather than panicking.
     */
    if (f->cs != GDT_USER_CS || (f->cs & 3u) != 3u)
        return USER_CTX_ERR;
    if (f->user_ss != GDT_USER_DS || (f->user_ss & 3u) != 3u)
        return USER_CTX_ERR;

    finish_to_kernel(USER_CTX_FAULT);
    return USER_CTX_ERR;
}

static int retire_after_run(int result)
{
    int rc;

    /* Close descriptors before pages free and before zombie publication. */
    canvas_release(ident.pid); /* first, or term_leave keeps the tile map */
    term_leave();
    fd_close_all();
    rc = free_owned_pages();
    ident_mark_terminal(result);
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
    return rc;
}

static int user_ctx_enter(int public_abi)
{
    int rc;
    uint32_t saved_esp;
    uint32_t saved_eip;
    uint32_t saved_tss;
    uint32_t child_tss;
    struct isr_frame *saved_frame;

    if (ctx_state != CTX_READY || !ctx_entry_ok || !ctx_stack_ok)
        return USER_CTX_ERR;
    if (!owned_pages_ok())
        return USER_CTX_ERR;
    child_tss = slot_kstack_top(cur_slot);
    if (child_tss == 0)
        return USER_CTX_ERR;

    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;
    cpu_cli();
    if (!public_abi)
        idt_set_user_gate(USER_PROBE_VECTOR, 1);
    ctx_state = CTX_RUNNING;
    ident_mark_running();
    saved_esp = probe_kern_esp;
    saved_eip = probe_kern_eip;
    saved_frame = isr_frame_ptr;
    saved_tss = gdt_tss_esp0_current();
    gdt_set_tss_esp0(child_tss);
    user_probe_enter(ctx_entry, ctx_esp);
    gdt_set_tss_esp0(saved_tss);
    probe_kern_esp = saved_esp;
    probe_kern_eip = saved_eip;
    isr_frame_ptr = saved_frame;

    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    isr_frame_ptr = saved_frame;
    if (ctx_state == CTX_RUNNING)
        ctx_result = USER_CTX_ERR;
    rc = ctx_result;
    if (retire_after_run(rc) != 0)
        return USER_CTX_ERR;
    return rc;
}

int user_ctx_run(void)
{
    return user_ctx_enter(0);
}

int user_ctx_run_public(void)
{
    if (ctx_mode == CTX_MODE_LOAD)
        return sched_run_loaded();
    return user_ctx_enter(1);
}

static void write_stub(uint8_t *page, const uint8_t *bytes, unsigned n)
{
    memset(page, 0x90, PMM_PAGE_SIZE);
    memcpy(page, bytes, n);
}

/* mov eax, USER; int 0x30; hlt */
static const uint8_t stub_exit[] = {
    0xB8, 0x52, 0x45, 0x53, 0x55, 0xCD, 0x30, 0xF4
};

/* mov eax, [0]; hlt — page 0 stays not-present */
static const uint8_t stub_fault[] = {
    0xA1, 0x00, 0x00, 0x00, 0x00, 0xF4
};

/* mov eax, [0x00010000]; USER exit if isolation failed */
static const uint8_t stub_kread[] = {
    0xA1, 0x00, 0x00, 0x01, 0x00,
    0xB8, 0x52, 0x45, 0x53, 0x55, 0xCD, 0x30, 0xF4
};

/*
 * Diagnostic stdout write then USER exit:
 * EAX=op, EBX=fd 1, ECX=5913; int 0x30; USER; int 0x30; hlt
 */
static const uint8_t stub_fd_exit[] = {
    0xB8, 0x02, 0x00, 0x00, 0x00,
    0xBB, 0x01, 0x00, 0x00, 0x00,
    0xB9, 0x19, 0x17, 0x00, 0x00,
    0xCD, 0x30,
    0xB8, 0x52, 0x45, 0x53, 0x55,
    0xCD, 0x30,
    0xF4
};

static int collect_held(void)
{
    return user_ident_collect(user_ident_pid(), user_ident_generation());
}

static int run_one(int fault)
{
    uint8_t *code;
    uint32_t esp;

    if (user_ctx_create() != 0)
        return USER_CTX_ERR;
    code = (uint8_t *)(uintptr_t)user_ctx_code_page();
    if (fault)
        write_stub(code, stub_fault, sizeof stub_fault);
    else
        write_stub(code, stub_exit, sizeof stub_exit);
    *(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() = 0x43545831u;

    if (user_ctx_set_entry(user_ctx_code_page()) != 0) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (!owned_pages_ok()) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    return user_ctx_run();
}

static int live_ident_ok(uint32_t expect_gen, int expect_state)
{
    if (!user_ident_held())
        return 0;
    if (user_ident_pid() != USER_IDENT_PID_USER)
        return 0;
    if (user_ident_parent() != USER_IDENT_PID_KERNEL)
        return 0;
    if (user_ident_generation() != expect_gen)
        return 0;
    if (user_ident_pid() == user_ctx_code_page() ||
        user_ident_pid() == user_ctx_stack_page())
        return 0;
    if (expect_state != 0 && user_ident_state() != expect_state)
        return 0;
    return 1;
}

static int live_fds_ok(uint32_t expect_gen)
{
    if (user_fd_owner_pid() != USER_IDENT_PID_USER)
        return 0;
    if (user_fd_owner_generation() != expect_gen)
        return 0;
    if (user_fd_open_count() != 3)
        return 0;
    if (user_fd_kind(0) != USER_FD_STDIN)
        return 0;
    if (user_fd_kind(1) != USER_FD_STDOUT)
        return 0;
    if (user_fd_kind(2) != USER_FD_STDERR)
        return 0;
    if (user_fd_kind(3) != USER_FD_CLOSED)
        return 0;
    return 1;
}

static int zombie_fds_closed(void)
{
    if (!user_ident_held())
        return 0;
    if (user_ctx_alive())
        return 0;
    if (user_fd_open_count() != 0)
        return 0;
    if (user_fd_owner_pid() != 0 || user_fd_owner_generation() != 0)
        return 0;
    return 1;
}

int user_ctx_demo_run(void)
{
    uint32_t free_before;
    uint32_t free_after;
    uint32_t code;
    uint32_t stack;
    uint32_t esp;
    uint32_t gen1;
    uint32_t gen_now;
    uint32_t pid_now;
    unsigned i;
    int rc;

    free_before = pmm_free_count();
    both_puts("uctx: creating bounded disposable context\n");

    if (user_ctx_create() != 0)
        return demo_fail("uctx: fail\n", 0);
    code = user_ctx_code_page();
    stack = user_ctx_stack_page();
    gen1 = user_ident_generation();
    both_puts("uctx: code 0x");
    both_put_hex32(code);
    both_puts(" stack 0x");
    both_put_hex32(stack);
    both_puts("\n");
    if (!pmm_is_allocated(code) || !pmm_is_allocated(stack))
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: memory owned\n");

    both_puts("ident: pid ");
    both_putu32(user_ident_pid());
    both_puts(" gen ");
    both_putu32(gen1);
    both_puts(" parent ");
    both_putu32(user_ident_parent());
    both_puts("\n");
    if (!live_ident_ok(gen1, USER_IDENT_READY) || gen1 == 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("ident: live queryable\n");

    if (!live_fds_ok(gen1))
        return demo_fail("uctx: fail\n", 1);
    both_puts("fd: pid 2 owns 0/1/2\n");

    both_puts("fd: live stdout write\n");
    if (user_fd_write(1, FD_TOKEN_STDOUT) != 0)
        return demo_fail("fd: live stdout write failed\n", 1);
    if (user_fd_write(2, FD_TOKEN_STDERR) != 0)
        return demo_fail("uctx: fail\n", 1);
    if (user_fd_read(0) != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("fd: stdin eof\n");

    if (user_fd_write(0, FD_TOKEN_STDOUT) == 0 ||
        user_fd_read(1) == 0 ||
        user_fd_read(2) == 0)
        return demo_fail("fd: invalid direction accepted\n", 1);
    both_puts("fd: invalid direction rejected\n");

    if (user_fd_write(3, FD_TOKEN_STDOUT) == 0 ||
        user_fd_read(3) == 0 ||
        user_fd_write(4, FD_TOKEN_STDOUT) == 0 ||
        user_fd_read(-1) == 0)
        return demo_fail("fd: invalid fd accepted\n", 1);
    both_puts("fd: invalid fd rejected\n");

    if (user_ctx_create() == 0)
        return demo_fail("uctx: second create accepted\n", 1);
    if (user_ctx_code_page() != code || user_ctx_stack_page() != stack)
        return demo_fail("uctx: fail\n", 1);
    if (!live_ident_ok(gen1, USER_IDENT_READY) || !live_fds_ok(gen1))
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: second create rejected\n");

    if (!owned_pages_ok())
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: live maps isolated\n");

    if (user_ctx_set_entry(0) == 0 ||
        user_ctx_set_entry(stack) == 0 ||
        user_ctx_set_entry(0x00010000u) == 0 ||
        user_ctx_set_entry(code + PMM_PAGE_SIZE) == 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: invalid entry rejected\n");

    if (user_ctx_set_stack(0) == 0 ||
        user_ctx_set_stack(stack) == 0 ||
        user_ctx_set_stack(code + 16u) == 0 ||
        user_ctx_set_stack(0x00090000u) == 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: invalid stack rejected\n");

    write_stub((uint8_t *)(uintptr_t)code, stub_fd_exit, sizeof stub_fd_exit);
    *(volatile uint32_t *)(uintptr_t)stack = 0x43545831u; /* 'CTX1' */
    if (user_ctx_set_entry(code) != 0)
        return demo_fail("uctx: fail\n", 1);
    esp = stack + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: entry/stack validated\n");

    both_puts("uctx: entering ring 3 (explicit exit)\n");
    rc = user_ctx_run();
    if (rc != USER_CTX_EXIT)
        return demo_fail("uctx: fail\n", 1);
    if (!fd_ring3_wrote)
        return demo_fail("uctx: fail\n", 0);
    both_puts("fd: ring3 stdout write\n");
    both_puts("uctx: explicit exit ok\n");

    if (pmm_is_allocated(code) || pmm_is_allocated(stack) || user_ctx_alive())
        return demo_fail("uctx: fail\n", 1);
    if (!live_ident_ok(gen1, USER_IDENT_EXITED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_OK)
        return demo_fail("uctx: fail\n", 0);
    if (!zombie_fds_closed())
        return demo_fail("fd: descriptors still open after exit\n", 0);
    both_puts("fd: closed on exit\n");
    both_puts("ident: exit status 0 after page free\n");

    if (user_fd_write(1, FD_TOKEN_STDOUT) == 0 || user_fd_read(0) == 0)
        return demo_fail("fd: zombie write accepted\n", 0);
    both_puts("fd: zombie write rejected\n");

    pid_now = user_ident_pid();
    gen_now = user_ident_generation();
    if (user_ctx_create() == 0)
        return demo_fail("ident: unreaped create accepted\n", 1);
    if (user_ident_pid() != pid_now || user_ident_generation() != gen_now ||
        user_ident_pid() != USER_IDENT_PID_USER || !zombie_fds_closed())
        return demo_fail("uctx: fail\n", 0);
    both_puts("ident: unreaped create rejected\n");

    if (user_ctx_cleanup() != 0)
        return demo_fail("uctx: fail\n", 0);
    if (user_ctx_cleanup() != 0)
        return demo_fail("uctx: fail\n", 0);
    both_puts("uctx: cleanup ok\n");
    both_puts("uctx: repeat cleanup ok\n");

    if (!maps_revoked_ok(code, stack) || user_ctx_alive())
        return demo_fail("uctx: fail\n", 0);
    both_puts("uctx: first maps revoked\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1 + 1u) == 0 ||
        user_ident_collect(USER_IDENT_PID_KERNEL, gen1) == 0)
        return demo_fail("ident: stale generation collect accepted\n", 0);
    if (!live_ident_ok(gen1, USER_IDENT_EXITED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_OK)
        return demo_fail("uctx: fail\n", 0);
    both_puts("ident: stale generation collect rejected\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1) != 0 || user_ident_held())
        return demo_fail("uctx: fail\n", 0);
    both_puts("ident: matching collect\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1) == 0)
        return demo_fail("ident: missing identity collect accepted\n", 0);
    both_puts("ident: missing identity collect rejected\n");

    if (user_fd_write(1, FD_TOKEN_STDOUT) == 0 || user_fd_read(0) == 0)
        return demo_fail("uctx: fail\n", 0);
    both_puts("fd: missing identity rejected\n");

    if (user_ctx_create() != 0)
        return demo_fail("uctx: fail\n", 0);
    gen_now = user_ident_generation();
    if (gen_now <= gen1 || !live_fds_ok(gen_now))
        return demo_fail("fd: later generation inherited table\n", 1);
    both_puts("fd: later generation fresh table\n");
    both_puts("ident: later generation ");
    both_putu32(gen_now);
    both_puts("\n");

    write_stub((uint8_t *)(uintptr_t)user_ctx_code_page(), stub_fault,
               sizeof stub_fault);
    *(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() = 0x43545831u;
    if (user_ctx_set_entry(user_ctx_code_page()) != 0)
        return demo_fail("uctx: fail\n", 1);
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: entering ring 3 (null read fault)\n");
    rc = user_ctx_run();
    if (rc != USER_CTX_FAULT)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: fault recovered\n");
    if (!live_ident_ok(gen_now, USER_IDENT_FAULTED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_FAULT ||
        user_ctx_alive())
        return demo_fail("uctx: fail\n", 1);
    if (!zombie_fds_closed())
        return demo_fail("uctx: fail\n", 0);
    both_puts("fd: fault closed descriptors\n");
    both_puts("ident: fault status ");
    both_putu32((uint32_t)user_ident_exit_status());
    both_puts(" retained\n");
    if (user_fd_write(1, FD_TOKEN_STDOUT) == 0)
        return demo_fail("uctx: fail\n", 0);
    if (user_ctx_cleanup() != 0)
        return demo_fail("uctx: fail\n", 0);
    both_puts("uctx: fault cleanup ok\n");
    if (collect_held() != 0)
        return demo_fail("uctx: fail\n", 0);
    both_puts("ident: fault collected\n");

    for (i = 0; i < 3u; i++) {
        rc = run_one(0);
        if (rc != USER_CTX_EXIT)
            return demo_fail("uctx: fail\n", 1);
        if (user_ctx_cleanup() != 0 || collect_held() != 0)
            return demo_fail("uctx: fail\n", 1);
    }
    both_puts("uctx: repeat cycles ok\n");

    if (user_ctx_create() != 0)
        return demo_fail("uctx: fail\n", 0);
    both_puts("uctx: second context created\n");
    if (!owned_pages_ok() ||
        !live_ident_ok(user_ident_generation(), USER_IDENT_READY) ||
        !live_fds_ok(user_ident_generation()))
        return demo_fail("uctx: fail\n", 1);
    if (*(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() != 0)
        return demo_fail("uctx: fail\n", 1);
    if (!retired_page_ok(code, user_ctx_code_page(), user_ctx_stack_page()) ||
        !retired_page_ok(stack, user_ctx_code_page(), user_ctx_stack_page()))
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: second context isolated\n");

    write_stub((uint8_t *)(uintptr_t)user_ctx_code_page(), stub_exit,
               sizeof stub_exit);
    *(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() = 0x43545831u;
    if (user_ctx_set_entry(user_ctx_code_page()) != 0)
        return demo_fail("uctx: fail\n", 1);
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0)
        return demo_fail("uctx: fail\n", 1);
    rc = user_ctx_run();
    if (rc != USER_CTX_EXIT || user_ctx_cleanup() != 0 || collect_held() != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: second context exit ok\n");

    if (user_ctx_create() != 0)
        return demo_fail("uctx: fail\n", 0);
    write_stub((uint8_t *)(uintptr_t)user_ctx_code_page(), stub_kread,
               sizeof stub_kread);
    if (user_ctx_set_entry(user_ctx_code_page()) != 0 ||
        !owned_pages_ok())
        return demo_fail("uctx: fail\n", 1);
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: entering ring 3 (kernel read)\n");
    rc = user_ctx_run();
    if (rc != USER_CTX_FAULT)
        return demo_fail("uctx: kernel read was not blocked\n", 1);
    both_puts("uctx: kernel read blocked\n");
    if (user_ident_state() != USER_IDENT_FAULTED ||
        user_ident_exit_status() != USER_IDENT_STATUS_FAULT)
        return demo_fail("uctx: fail\n", 1);
    if (user_ctx_cleanup() != 0 || collect_held() != 0)
        return demo_fail("uctx: fail\n", 0);

    rc = run_one(0);
    if (rc != USER_CTX_EXIT || user_ctx_cleanup() != 0 || collect_held() != 0)
        return demo_fail("uctx: fail\n", 1);
    both_puts("uctx: relaunch after fault ok\n");

    if (user_ident_held() || user_ctx_alive())
        return demo_fail("uctx: fail\n", 0);

    free_after = pmm_free_count();
    both_puts("uctx: free_pages ");
    both_putu32(free_after);
    both_puts("\n");
    if (free_after != free_before)
        return demo_fail("uctx: free-page leak\n", 0);

    both_puts("uctx: ok (bounded disposable user context only)\n");
    both_puts("ident: ok (one kernel-internal user identity only)\n");
    both_puts("fd: ok (kernel-internal console descriptors only)\n");
    return USER_CTX_OK;
}

int user_ctx_is_loaded(void)
{
    return ctx_mode == CTX_MODE_LOAD && ident.held;
}

int user_proc_cur_index(void)
{
    return cur_slot;
}

int user_proc_held_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return slots[idx].ident.held != 0;
}

uint32_t user_proc_pid_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS || !slots[idx].ident.held)
        return 0;
    return slots[idx].ident.pid;
}

int user_proc_state_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS || !slots[idx].ident.held)
        return 0;
    if (ident.held && cur_slot == idx)
        return ident.state;
    return slots[idx].ident.state;
}

int user_proc_staged_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS || !slots[idx].ident.held)
        return 0;
    return slots[idx].staged != 0;
}

int user_proc_staged_pid(uint32_t pid)
{
    int idx = slot_index_pid(pid);

    if (idx < 0)
        return 0;
    return slots[idx].staged != 0;
}

void user_proc_set_staged_pid(uint32_t pid, int staged)
{
    int idx = slot_index_pid(pid);

    if (idx < 0)
        return;
    slots[idx].staged = staged ? 1u : 0u;
}

uint32_t user_proc_kstack_top_index(int idx)
{
    return slot_kstack_top(idx);
}

uint32_t *user_proc_kern_esp_ptr(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return &slots[idx].kern_esp;
}

uint32_t user_proc_kern_esp_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return slots[idx].kern_esp;
}

void user_proc_set_kern_esp(int idx, uint32_t esp)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    slots[idx].kern_esp = esp;
}

int user_proc_started_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return slots[idx].started != 0;
}

void user_proc_set_started(int idx, int started)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    slots[idx].started = started ? 1u : 0u;
}

void user_proc_set_wake(int idx, uint32_t tick)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    slots[idx].wake_tick = tick;
}

uint32_t user_proc_wake_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return slots[idx].wake_tick;
}

void user_proc_set_waitpid(int idx, uint32_t pid)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return;
    slots[idx].wait_pid = (uint16_t)pid;
}

uint32_t user_proc_waitpid_at(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS)
        return 0;
    return slots[idx].wait_pid;
}

void user_proc_wake_slot(int idx)
{
    if (idx < 0 || (unsigned)idx >= USER_PROC_SLOTS || !slots[idx].ident.held)
        return;
    if (slots[idx].ident.state != USER_IDENT_SLEEPING &&
        slots[idx].ident.state != USER_IDENT_WAITING &&
        slots[idx].ident.state != USER_IDENT_BLOCKED)
        return;
    slots[idx].ident.state = (uint8_t)USER_IDENT_READY;
    slots[idx].wait_pid = 0;
    if (ident.held && cur_slot == idx)
        ident.state = (uint8_t)USER_IDENT_READY;
}

void user_proc_unblock(uint32_t pid)
{
    int idx = slot_index_pid(pid);

    if (idx >= 0 && slots[idx].ident.state == USER_IDENT_BLOCKED)
        user_proc_wake_slot(idx);
}

int user_proc_any_waiting(void)
{
    unsigned i;

    for (i = 0; i < USER_PROC_SLOTS; i++) {
        if (slots[i].ident.held &&
            slots[i].ident.state == USER_IDENT_WAITING)
            return 1;
    }
    return 0;
}

void user_ctx_mark_running(void)
{
    ident_mark_running();
}

void user_ctx_mark_ready(void)
{
    if (ident.held &&
        (ident.state == USER_IDENT_RUNNING ||
         ident.state == USER_IDENT_READY))
        ident.state = (uint8_t)USER_IDENT_READY;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
}

void user_ctx_mark_ready_keep_ident(void)
{
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
}

void user_ctx_set_ident_state(int state)
{
    if (!ident.held)
        return;
    ident.state = (uint8_t)state;
    if (cur_slot >= 0)
        proc_save_working(cur_slot);
}

int user_ctx_activate_pid(uint32_t pid)
{
    int idx = slot_index_pid(pid);

    if (idx < 0)
        return USER_CTX_ERR;
    if (ident.held && cur_slot >= 0 && user_ident_pid() == pid) {
        if (ctx_mode == CTX_MODE_LOAD && load_n != 0 &&
            !loaded_va_mapped(load_virt[0]))
            return user_ctx_remap_keep();
        return USER_CTX_OK;
    }
    if (ident.held && cur_slot >= 0) {
        if (ctx_mode == CTX_MODE_LOAD && load_n != 0 &&
            user_ctx_unmap_keep() != 0)
            return USER_CTX_ERR;
        proc_save_working(cur_slot);
        working_hide();
    }
    proc_load_working(idx);
    if (ctx_mode == CTX_MODE_LOAD && load_n != 0)
        return user_ctx_remap_keep();
    return USER_CTX_ERR;
}

uint32_t user_sched_entry(void)
{
    return ctx_entry;
}

uint32_t user_sched_esp(void)
{
    return ctx_esp;
}

int user_ctx_exit_result(void)
{
    return ctx_result;
}

int user_ctx_sched_begin(void)
{
    if (ctx_mode != CTX_MODE_LOAD)
        return USER_CTX_ERR;
    if (ctx_state != CTX_READY || !ctx_entry_ok || !ctx_stack_ok)
        return USER_CTX_ERR;
    if (!owned_pages_ok())
        return USER_CTX_ERR;
    ctx_result = USER_CTX_ERR;
    ctx_exit_status = USER_IDENT_STATUS_OK;
    cpu_cli();
    ctx_state = CTX_RUNNING;
    ident_mark_running();
    return USER_CTX_OK;
}
