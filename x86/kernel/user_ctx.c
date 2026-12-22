#include "cpu.h"
#include "gdt.h"
#include "idt.h"
#include "paging.h"
#include "pmm.h"
#include "serial.h"
#include "user_ctx.h"
#include "user_probe.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memset(void *dst, int c, size_t n);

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

#define CTX_IDLE    0
#define CTX_READY   1
#define CTX_RUNNING 2

/*
 * One process record in BSS. Fields stay packed under the 64-byte budget.
 * PID is a logical identity, not a page address. Generation is a session
 * stamp that never repeats; 0xFFFFFFFF means the stamp space is exhausted.
 */
struct user_proc_rec {
    uint16_t pid;
    uint16_t parent;
    uint32_t generation;
    uint32_t next_generation;
    int16_t exit_status;
    uint8_t state;
    uint8_t held;
};

_Static_assert(sizeof(struct user_proc_rec) <= 64u,
               "process record exceeds 64 static bytes");

static int ctx_state;
static uint32_t ctx_code;
static uint32_t ctx_stack;
static uint32_t ctx_entry;
static uint32_t ctx_esp;
static int ctx_entry_ok;
static int ctx_stack_ok;
static volatile int ctx_result;
static struct user_proc_rec ident;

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
    return ctx_code != 0 && eip >= ctx_code && eip < ctx_code + PMM_PAGE_SIZE;
}

static int esp_in_stack(uint32_t esp)
{
    /* Top-of-page ESP is valid; the first byte of the page is the low bound. */
    return ctx_stack != 0 && esp > ctx_stack &&
           esp <= ctx_stack + PMM_PAGE_SIZE;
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

static void ident_clear_held(void)
{
    ident.pid = 0;
    ident.parent = 0;
    ident.generation = 0;
    ident.exit_status = -1;
    ident.state = 0;
    ident.held = 0;
}

static int ident_stamp_create(void)
{
    if (ident.next_generation == 0xFFFFFFFFu)
        return USER_CTX_ERR;
    ident.next_generation++;
    ident.pid = (uint16_t)USER_IDENT_PID_USER;
    ident.parent = (uint16_t)USER_IDENT_PID_KERNEL;
    ident.generation = ident.next_generation;
    ident.exit_status = -1;
    ident.state = (uint8_t)USER_IDENT_READY;
    ident.held = 1;
    return USER_CTX_OK;
}

static void ident_mark_running(void)
{
    if (ident.held)
        ident.state = (uint8_t)USER_IDENT_RUNNING;
}

static void ident_mark_terminal(int result)
{
    if (!ident.held)
        return;
    if (result == USER_CTX_FAULT || result == USER_CTX_ERR) {
        ident.state = (uint8_t)USER_IDENT_FAULTED;
        ident.exit_status = (int16_t)USER_IDENT_STATUS_FAULT;
        return;
    }
    ident.state = (uint8_t)USER_IDENT_EXITED;
    ident.exit_status = (int16_t)USER_IDENT_STATUS_OK;
}

int user_ctx_alive(void)
{
    return ctx_state != CTX_IDLE || ctx_code != 0 || ctx_stack != 0;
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
    if (!ident.held)
        return USER_CTX_ERR;
    if (pid != ident.pid || generation != ident.generation)
        return USER_CTX_ERR;
    if (ident.state != USER_IDENT_EXITED && ident.state != USER_IDENT_FAULTED)
        return USER_CTX_ERR;
    if (ctx_code != 0 || ctx_stack != 0 || ctx_state != CTX_IDLE)
        return USER_CTX_ERR;
    ident_clear_held();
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

static int free_owned_pages(void)
{
    uint32_t code = ctx_code;
    uint32_t stack = ctx_stack;
    int rc = USER_CTX_OK;

    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    isr_frame_ptr = 0;
    ctx_state = CTX_IDLE;
    ctx_entry = 0;
    ctx_esp = 0;
    ctx_entry_ok = 0;
    ctx_stack_ok = 0;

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

    /* Live context or unreaped identity: refuse without replacing PID 2. */
    if (user_ctx_alive() || ident.held)
        return USER_CTX_ERR;
    if (ident.next_generation == 0xFFFFFFFFu)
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

    if (paging_allow_user(ctx_code) != 0 || paging_allow_user(ctx_stack) != 0) {
        paging_revoke_user(ctx_code);
        paging_revoke_user(ctx_stack);
        pmm_free(code_page);
        pmm_free(stack_page);
        ctx_code = 0;
        ctx_stack = 0;
        return USER_CTX_ERR;
    }

    ctx_state = CTX_READY;
    if (!owned_pages_ok()) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (ident_stamp_create() != 0) {
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    return USER_CTX_OK;
}

int user_ctx_set_entry(uint32_t eip)
{
    if (ctx_state != CTX_READY)
        return USER_CTX_ERR;
    if (!eip_in_code(eip))
        return USER_CTX_ERR;
    ctx_entry = eip;
    ctx_entry_ok = 1;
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
    return USER_CTX_OK;
}

int user_ctx_cleanup(void)
{
    int was_live;
    int rc;

    if (ctx_state == CTX_IDLE && ctx_code == 0 && ctx_stack == 0)
        return USER_CTX_OK;

    was_live = ident.held &&
               (ident.state == USER_IDENT_READY ||
                ident.state == USER_IDENT_RUNNING);
    rc = free_owned_pages();
    if (was_live)
        ident_mark_terminal(USER_CTX_EXIT);
    return rc;
}

static void finish_to_kernel(int result)
{
    ctx_result = result;
    ctx_state = CTX_READY;
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    user_probe_resume_kernel();
}

int user_ctx_on_trap(void)
{
    struct isr_frame *f = isr_frame_ptr;

    if (ctx_state != CTX_RUNNING)
        return USER_CTX_ERR;
    if (f == 0 || f->vector != USER_PROBE_VECTOR)
        return USER_CTX_ERR;

    /* Explicit exit only. No public syscall numbering or returning ABI. */
    if (f->eax == USER_PROBE_MAGIC && frame_ring3_ok(f)) {
        finish_to_kernel(USER_CTX_EXIT);
    }

    finish_to_kernel(USER_CTX_ERR);
    return USER_CTX_ERR;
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

    rc = free_owned_pages();
    ident_mark_terminal(result);
    return rc;
}

int user_ctx_run(void)
{
    int rc;

    if (ctx_state != CTX_READY || !ctx_entry_ok || !ctx_stack_ok)
        return USER_CTX_ERR;
    if (!owned_pages_ok())
        return USER_CTX_ERR;

    ctx_result = USER_CTX_ERR;
    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 1);
    ctx_state = CTX_RUNNING;
    ident_mark_running();
    user_probe_enter(ctx_entry, ctx_esp);

    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    isr_frame_ptr = 0;
    if (ctx_state == CTX_RUNNING)
        ctx_result = USER_CTX_ERR;
    rc = ctx_result;
    if (retire_after_run(rc) != 0)
        return USER_CTX_ERR;
    return rc;
}

static void write_exit_stub(uint8_t *page)
{
    unsigned off = 0;

    memset(page, 0x90, PMM_PAGE_SIZE);
    page[off++] = 0xB8; /* mov eax, USER magic */
    page[off++] = (uint8_t)(USER_PROBE_MAGIC & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 8) & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 16) & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 24) & 0xFFu);
    page[off++] = 0xCD;
    page[off++] = (uint8_t)USER_PROBE_VECTOR;
    page[off++] = 0xF4;
}

static void write_fault_stub(uint8_t *page)
{
    unsigned off = 0;

    memset(page, 0x90, PMM_PAGE_SIZE);
    /* mov eax, [0] — page 0 stays not-present, so ring 3 takes #PF. */
    page[off++] = 0xA1;
    page[off++] = 0x00;
    page[off++] = 0x00;
    page[off++] = 0x00;
    page[off++] = 0x00;
    page[off++] = 0xF4;
}

static void write_kread_stub(uint8_t *page)
{
    unsigned off = 0;

    memset(page, 0x90, PMM_PAGE_SIZE);
    /*
     * mov eax, [0x00010000] — kernel text is supervisor. A successful
     * ring-3 read would mean isolation failed; the stub then takes the
     * explicit USER exit so the demo can reject that path.
     */
    page[off++] = 0xA1;
    page[off++] = 0x00;
    page[off++] = 0x00;
    page[off++] = 0x01;
    page[off++] = 0x00;
    page[off++] = 0xB8;
    page[off++] = (uint8_t)(USER_PROBE_MAGIC & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 8) & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 16) & 0xFFu);
    page[off++] = (uint8_t)((USER_PROBE_MAGIC >> 24) & 0xFFu);
    page[off++] = 0xCD;
    page[off++] = (uint8_t)USER_PROBE_VECTOR;
    page[off++] = 0xF4;
}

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
        write_fault_stub(code);
    else
        write_exit_stub(code);
    /* Dirty the live stack so a later sequential context can prove isolation. */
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

    if (user_ctx_create() != 0) {
        both_puts("uctx: create failed\n");
        return USER_CTX_ERR;
    }
    code = user_ctx_code_page();
    stack = user_ctx_stack_page();
    gen1 = user_ident_generation();
    both_puts("uctx: code 0x");
    both_put_hex32(code);
    both_puts(" stack 0x");
    both_put_hex32(stack);
    both_puts("\n");
    if (!pmm_is_allocated(code) || !pmm_is_allocated(stack)) {
        both_puts("uctx: ownership failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: memory owned\n");

    both_puts("ident: pid ");
    both_putu32(user_ident_pid());
    both_puts(" gen ");
    both_putu32(gen1);
    both_puts(" parent ");
    both_putu32(user_ident_parent());
    both_puts("\n");
    if (!live_ident_ok(gen1, USER_IDENT_READY) || gen1 == 0) {
        both_puts("ident: live query failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("ident: live queryable\n");

    if (user_ctx_create() == 0) {
        both_puts("uctx: second create accepted\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (user_ctx_code_page() != code || user_ctx_stack_page() != stack) {
        both_puts("uctx: live context overwritten\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (!live_ident_ok(gen1, USER_IDENT_READY)) {
        both_puts("ident: live identity replaced\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: second create rejected\n");

    if (!owned_pages_ok()) {
        both_puts("uctx: live isolation failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: live maps isolated\n");

    if (user_ctx_set_entry(0) == 0 ||
        user_ctx_set_entry(stack) == 0 ||
        user_ctx_set_entry(0x00010000u) == 0 ||
        user_ctx_set_entry(code + PMM_PAGE_SIZE) == 0) {
        both_puts("uctx: invalid entry accepted\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: invalid entry rejected\n");

    if (user_ctx_set_stack(0) == 0 ||
        user_ctx_set_stack(stack) == 0 ||
        user_ctx_set_stack(code + 16u) == 0 ||
        user_ctx_set_stack(0x00090000u) == 0) {
        both_puts("uctx: invalid stack accepted\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: invalid stack rejected\n");

    write_exit_stub((uint8_t *)(uintptr_t)code);
    *(volatile uint32_t *)(uintptr_t)stack = 0x43545831u; /* 'CTX1' */
    if (user_ctx_set_entry(code) != 0) {
        both_puts("uctx: entry validate failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    esp = stack + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0) {
        both_puts("uctx: stack validate failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: entry/stack validated\n");

    both_puts("uctx: entering ring 3 (explicit exit)\n");
    rc = user_ctx_run();
    if (rc != USER_CTX_EXIT) {
        both_puts("uctx: explicit exit failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: explicit exit ok\n");

    if (pmm_is_allocated(code) || pmm_is_allocated(stack) || user_ctx_alive()) {
        both_puts("ident: pages still live after exit\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (!live_ident_ok(gen1, USER_IDENT_EXITED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_OK) {
        both_puts("ident: exit status not retained\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: exit status 0 after page free\n");

    pid_now = user_ident_pid();
    gen_now = user_ident_generation();
    if (user_ctx_create() == 0) {
        both_puts("ident: unreaped create accepted\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (user_ident_pid() != pid_now || user_ident_generation() != gen_now ||
        user_ident_pid() != USER_IDENT_PID_USER) {
        both_puts("ident: unreaped identity replaced\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: unreaped create rejected\n");

    if (user_ctx_cleanup() != 0) {
        both_puts("uctx: cleanup failed\n");
        return USER_CTX_ERR;
    }
    if (user_ctx_cleanup() != 0) {
        both_puts("uctx: repeat cleanup failed\n");
        return USER_CTX_ERR;
    }
    both_puts("uctx: cleanup ok\n");
    both_puts("uctx: repeat cleanup ok\n");

    if (!maps_revoked_ok(code, stack) || user_ctx_alive()) {
        both_puts("uctx: first maps still live\n");
        return USER_CTX_ERR;
    }
    both_puts("uctx: first maps revoked\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1 + 1u) == 0 ||
        user_ident_collect(USER_IDENT_PID_KERNEL, gen1) == 0) {
        both_puts("ident: stale generation collect accepted\n");
        return USER_CTX_ERR;
    }
    if (!live_ident_ok(gen1, USER_IDENT_EXITED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_OK) {
        both_puts("ident: stale collect disturbed identity\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: stale generation collect rejected\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1) != 0 || user_ident_held()) {
        both_puts("ident: matching collect failed\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: matching collect\n");

    if (user_ident_collect(USER_IDENT_PID_USER, gen1) == 0) {
        both_puts("ident: missing identity collect accepted\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: missing identity collect rejected\n");

    both_puts("uctx: entering ring 3 (null read fault)\n");
    rc = run_one(1);
    if (rc != USER_CTX_FAULT) {
        both_puts("uctx: fault recovery failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: fault recovered\n");
    gen_now = user_ident_generation();
    if (gen_now <= gen1 || !live_ident_ok(gen_now, USER_IDENT_FAULTED) ||
        user_ident_exit_status() != USER_IDENT_STATUS_FAULT ||
        user_ctx_alive()) {
        both_puts("ident: fault status not retained\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("ident: later generation ");
    both_putu32(gen_now);
    both_puts("\n");
    both_puts("ident: fault status ");
    both_putu32((uint32_t)user_ident_exit_status());
    both_puts(" retained\n");
    if (user_ctx_cleanup() != 0) {
        both_puts("uctx: fault cleanup failed\n");
        return USER_CTX_ERR;
    }
    both_puts("uctx: fault cleanup ok\n");
    if (collect_held() != 0) {
        both_puts("ident: fault collect failed\n");
        return USER_CTX_ERR;
    }
    both_puts("ident: fault collected\n");

    for (i = 0; i < 3u; i++) {
        rc = run_one(0);
        if (rc != USER_CTX_EXIT) {
            both_puts("uctx: repeat cycle failed\n");
            user_ctx_cleanup();
            return USER_CTX_ERR;
        }
        if (user_ctx_cleanup() != 0 || collect_held() != 0) {
            both_puts("uctx: repeat cycle failed\n");
            user_ctx_cleanup();
            return USER_CTX_ERR;
        }
    }
    both_puts("uctx: repeat cycles ok\n");

    if (user_ctx_create() != 0) {
        both_puts("uctx: second context create failed\n");
        return USER_CTX_ERR;
    }
    both_puts("uctx: second context created\n");
    if (!owned_pages_ok() || !live_ident_ok(user_ident_generation(), USER_IDENT_READY)) {
        both_puts("uctx: second context isolation failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (*(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() != 0) {
        both_puts("uctx: second context inherited stack\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (!retired_page_ok(code, user_ctx_code_page(), user_ctx_stack_page()) ||
        !retired_page_ok(stack, user_ctx_code_page(), user_ctx_stack_page())) {
        both_puts("uctx: first pages still user after reuse\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: second context isolated\n");

    write_exit_stub((uint8_t *)(uintptr_t)user_ctx_code_page());
    *(volatile uint32_t *)(uintptr_t)user_ctx_stack_page() = 0x43545831u;
    if (user_ctx_set_entry(user_ctx_code_page()) != 0) {
        both_puts("uctx: second context entry failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0) {
        both_puts("uctx: second context stack failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    rc = user_ctx_run();
    if (rc != USER_CTX_EXIT || user_ctx_cleanup() != 0 || collect_held() != 0) {
        both_puts("uctx: second context exit failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: second context exit ok\n");

    if (user_ctx_create() != 0) {
        both_puts("uctx: kernel-read context create failed\n");
        return USER_CTX_ERR;
    }
    write_kread_stub((uint8_t *)(uintptr_t)user_ctx_code_page());
    if (user_ctx_set_entry(user_ctx_code_page()) != 0 ||
        !owned_pages_ok()) {
        both_puts("uctx: kernel-read setup failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    esp = user_ctx_stack_page() + PMM_PAGE_SIZE;
    esp &= ~0xFu;
    if (user_ctx_set_stack(esp) != 0) {
        both_puts("uctx: kernel-read stack failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: entering ring 3 (kernel read)\n");
    rc = user_ctx_run();
    if (rc != USER_CTX_FAULT) {
        both_puts("uctx: kernel read was not blocked\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: kernel read blocked\n");
    if (user_ident_state() != USER_IDENT_FAULTED ||
        user_ident_exit_status() != USER_IDENT_STATUS_FAULT) {
        both_puts("ident: kernel-read fault status missing\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    if (user_ctx_cleanup() != 0 || collect_held() != 0) {
        both_puts("uctx: kernel-read cleanup failed\n");
        return USER_CTX_ERR;
    }

    rc = run_one(0);
    if (rc != USER_CTX_EXIT || user_ctx_cleanup() != 0 || collect_held() != 0) {
        both_puts("uctx: relaunch after fault failed\n");
        user_ctx_cleanup();
        return USER_CTX_ERR;
    }
    both_puts("uctx: relaunch after fault ok\n");

    if (user_ident_held() || user_ctx_alive()) {
        both_puts("ident: identity still held at end\n");
        return USER_CTX_ERR;
    }

    free_after = pmm_free_count();
    both_puts("uctx: free_pages ");
    both_putu32(free_after);
    both_puts("\n");
    if (free_after != free_before) {
        both_puts("uctx: free-page leak\n");
        return USER_CTX_ERR;
    }

    both_puts("uctx: ok (bounded disposable user context only)\n");
    both_puts("ident: ok (one kernel-internal user identity only)\n");
    return USER_CTX_OK;
}
