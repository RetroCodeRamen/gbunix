#include "cpu.h"
#include "gdt.h"
#include "idt.h"
#include "paging.h"
#include "pmm.h"
#include "serial.h"
#include "user_probe.h"
#include "vga.h"

#include <stdint.h>

/* pusha layout followed by vector/error and the hardware interrupt frame. */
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

void user_probe_enter(uint32_t user_eip, uint32_t user_esp);
void user_probe_resume_kernel(void) __attribute__((noreturn));

#define CANARY_ESI 0x11111111u
#define CANARY_EDI 0x22222222u
#define CANARY_EBP 0x33333333u
#define CANARY_ECX 0x44444444u
#define CANARY_EDX 0x55555555u
#define COUNTER_OFF 0x200u

static uint32_t user_code_phys;
static uint32_t user_stack_phys;
static uint32_t terminal_eip_expect;
static volatile int probe_armed;
static volatile int probe_passed;
static volatile int probe_seen;
static volatile int ident_served;
static volatile int unknown_served;
static volatile int ring3_resumed;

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

/* Saved selectors sit immediately below the pusha frame (see isr.S). */
static uint32_t saved_ds(const struct isr_frame *f)
{
    return ((const uint32_t *)(const void *)f)[-1];
}

static uint32_t saved_es(const struct isr_frame *f)
{
    return ((const uint32_t *)(const void *)f)[-2];
}

static uint32_t saved_fs(const struct isr_frame *f)
{
    return ((const uint32_t *)(const void *)f)[-3];
}

static uint32_t saved_gs(const struct isr_frame *f)
{
    return ((const uint32_t *)(const void *)f)[-4];
}

static int user_segments_ok(const struct isr_frame *f)
{
    if (saved_ds(f) != GDT_USER_DS)
        return 0;
    if (saved_es(f) != GDT_USER_DS)
        return 0;
    if (saved_fs(f) != GDT_USER_DS)
        return 0;
    if (saved_gs(f) != GDT_USER_DS)
        return 0;
    return 1;
}

static int frame_ring3_ok(const struct isr_frame *f, uint32_t expect_eip)
{
    if (f == 0)
        return 0;
    if (f->vector != USER_PROBE_VECTOR)
        return 0;
    if (f->cs != GDT_USER_CS || (f->cs & 3u) != 3u)
        return 0;
    if (f->user_ss != GDT_USER_DS || (f->user_ss & 3u) != 3u)
        return 0;
    if (!user_segments_ok(f))
        return 0;
    if (f->eip != expect_eip)
        return 0;
    if (f->user_esp <= user_stack_phys ||
        f->user_esp > user_stack_phys + PMM_PAGE_SIZE)
        return 0;
    if (f->eip < user_code_phys ||
        f->eip >= user_code_phys + PMM_PAGE_SIZE)
        return 0;
    return 1;
}

static int canaries_ok(const struct isr_frame *f)
{
    return f->esi == CANARY_ESI &&
           f->edi == CANARY_EDI &&
           f->ebp == CANARY_EBP &&
           f->ecx == CANARY_ECX &&
           f->edx == CANARY_EDX;
}

static unsigned emit_cmp_reg_imm(uint8_t *page, unsigned off, uint8_t modrm,
                                 uint32_t imm)
{
    /* cmp r32, imm32 with opcode 81 /7 */
    off = emit8(page, off, 0x81);
    off = emit8(page, off, modrm);
    return emit32(page, off, imm);
}

static void write_user_stub(uint8_t *page)
{
    unsigned off = 0;
    unsigned i;
    unsigned fail_at;
    unsigned after_terminal_int;
    uint32_t counter_addr = user_code_phys + COUNTER_OFF;
    unsigned patch_jne[12];
    unsigned n_jne = 0;
    unsigned j;

    for (i = 0; i < PMM_PAGE_SIZE; i++)
        page[i] = 0x90;

    /* mov dword [counter], 0 */
    off = emit8(page, off, 0xC7);
    off = emit8(page, off, 0x05);
    off = emit32(page, off, counter_addr);
    off = emit32(page, off, 0);

    /* Canaries in callee-preserved and scratch regs (integer only). */
    off = emit8(page, off, 0xBE); /* mov esi, imm32 */
    off = emit32(page, off, CANARY_ESI);
    off = emit8(page, off, 0xBF);
    off = emit32(page, off, CANARY_EDI);
    off = emit8(page, off, 0xBD);
    off = emit32(page, off, CANARY_EBP);
    off = emit8(page, off, 0xB9);
    off = emit32(page, off, CANARY_ECX);
    off = emit8(page, off, 0xBA);
    off = emit32(page, off, CANARY_EDX);

    /* Returning IDENT service. */
    off = emit8(page, off, 0xB8);
    off = emit32(page, off, USER_DIAG_OP_IDENT);
    off = emit8(page, off, 0xBB);
    off = emit32(page, off, USER_DIAG_TOKEN_IDENT);
    off = emit8(page, off, 0xCD);
    off = emit8(page, off, (uint8_t)USER_PROBE_VECTOR);

    off = emit8(page, off, 0x3D); /* cmp eax, RESULT */
    off = emit32(page, off, USER_DIAG_RESULT_IDENT);
    off = emit8(page, off, 0x0F); /* jne near */
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFB, USER_DIAG_TOKEN_IDENT); /* ebx */
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFE, CANARY_ESI);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFF, CANARY_EDI);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFD, CANARY_EBP);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xF9, CANARY_ECX);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFA, CANARY_EDX);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    /* add dword [counter], 1 — proves user code ran after iret */
    off = emit8(page, off, 0x83);
    off = emit8(page, off, 0x05);
    off = emit32(page, off, counter_addr);
    off = emit8(page, off, 0x01);

    /* Unknown diagnostic op must return explicit error. */
    off = emit8(page, off, 0xB8);
    off = emit32(page, off, USER_DIAG_OP_UNKNOWN);
    off = emit8(page, off, 0xBB);
    off = emit32(page, off, 0x0000BEEFu);
    off = emit8(page, off, 0xCD);
    off = emit8(page, off, (uint8_t)USER_PROBE_VECTOR);

    off = emit8(page, off, 0x3D);
    off = emit32(page, off, USER_DIAG_ERR_UNKNOWN);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFB, 0x0000BEEFu);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFE, CANARY_ESI);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFF, CANARY_EDI);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    off = emit_cmp_reg_imm(page, off, 0xFD, CANARY_EBP);
    off = emit8(page, off, 0x0F);
    off = emit8(page, off, 0x85);
    patch_jne[n_jne++] = off;
    off = emit32(page, off, 0);

    /* add dword [counter], 1 */
    off = emit8(page, off, 0x83);
    off = emit8(page, off, 0x05);
    off = emit32(page, off, counter_addr);
    off = emit8(page, off, 0x01);

    /* Existing terminal kernel-return path. */
    off = emit8(page, off, 0xB8);
    off = emit32(page, off, USER_PROBE_MAGIC);
    off = emit8(page, off, 0xCD);
    off = emit8(page, off, (uint8_t)USER_PROBE_VECTOR);
    after_terminal_int = off;
    terminal_eip_expect = user_code_phys + after_terminal_int;
    off = emit8(page, off, 0xF4); /* hlt */

    /*
     * Validation failure: take the terminal path with USER magic so the
     * kernel resumes, then capture_terminal_ok rejects (counter/flags).
     */
    fail_at = off;
    off = emit8(page, off, 0xB8);
    off = emit32(page, off, USER_PROBE_MAGIC);
    off = emit8(page, off, 0xCD);
    off = emit8(page, off, (uint8_t)USER_PROBE_VECTOR);
    off = emit8(page, off, 0xF4);

    for (j = 0; j < n_jne; j++) {
        unsigned at = patch_jne[j];
        uint32_t rel = (uint32_t)((int)fail_at - (int)(at + 4u));
        page[at] = (uint8_t)(rel & 0xFFu);
        page[at + 1u] = (uint8_t)((rel >> 8) & 0xFFu);
        page[at + 2u] = (uint8_t)((rel >> 16) & 0xFFu);
        page[at + 3u] = (uint8_t)((rel >> 24) & 0xFFu);
    }
}

static int verify_permissions(void)
{
    uint32_t pte;
    extern char _kernel_start;
    uint32_t k0;

    if (paging_probe(0, 0) != 0)
        return -1;
    if (paging_probe(user_code_phys, &pte) == 0)
        return -1;
    if ((pte & PTE_USER) == 0 || (pte & PTE_PRESENT) == 0)
        return -1;
    if (paging_probe(user_stack_phys, &pte) == 0)
        return -1;
    if ((pte & PTE_USER) == 0)
        return -1;

    k0 = (uint32_t)(uintptr_t)&_kernel_start & ~(PMM_PAGE_SIZE - 1u);
    if (paging_probe(k0, &pte) == 0)
        return -1;
    if (pte & PTE_USER)
        return -1;
    return 0;
}

static int capture_terminal_ok(const struct isr_frame *f)
{
    uint32_t counter;

    if (!frame_ring3_ok(f, terminal_eip_expect))
        return 0;
    if (f->eax != USER_PROBE_MAGIC)
        return 0;
    if (!canaries_ok(f))
        return 0;
    if (!ident_served || !unknown_served || !ring3_resumed)
        return 0;
    counter = *(volatile uint32_t *)(uintptr_t)(user_code_phys + COUNTER_OFF);
    if (counter != 2u)
        return 0;
    return 1;
}

static int serve_returning(struct isr_frame *f)
{
    uint32_t op = f->eax;

    if (!frame_ring3_ok(f, f->eip))
        return -1;
    if (!canaries_ok(f))
        return -1;

    if (op == USER_DIAG_OP_IDENT) {
        /* Integer token only — no pointer arguments. */
        if (f->ebx != USER_DIAG_TOKEN_IDENT || f->ebx > 0xFFFFu)
            return -1;
        f->eax = USER_DIAG_RESULT_IDENT;
        ident_served = 1;
        ring3_resumed = 1;
        return 0;
    }

    /*
     * Any other non-terminal op is unknown: return an explicit error in EAX
     * and preserve the rest of the frame. Not a public errno ABI.
     */
    f->eax = USER_DIAG_ERR_UNKNOWN;
    unknown_served = 1;
    ring3_resumed = 1;
    return 0;
}

int user_probe_on_trap(void)
{
    struct isr_frame *f = isr_frame_ptr;

    if (!probe_armed)
        return -1;

    if (f == 0)
        return -1;

    /* Terminal exit retains the P2b kernel-resume path (does not return). */
    if (f->eax == USER_PROBE_MAGIC) {
        probe_seen = 1;
        probe_passed = capture_terminal_ok(f) ? 1 : 0;
        probe_armed = 0;
        user_probe_resume_kernel();
    }

    if (serve_returning(f) != 0) {
        probe_seen = 1;
        probe_passed = 0;
        probe_armed = 0;
        user_probe_resume_kernel();
    }

    /* Returning path: fall through to isr_common iret back to ring 3. */
    return 0;
}

int user_probe_run(void)
{
    void *code_page;
    void *stack_page;
    uint32_t user_esp;
    uint32_t free_before;
    uint32_t free_after;
    uint32_t pte;

    probe_passed = 0;
    probe_seen = 0;
    probe_armed = 0;
    ident_served = 0;
    unknown_served = 0;
    ring3_resumed = 0;
    user_code_phys = 0;
    user_stack_phys = 0;
    terminal_eip_expect = 0;

    both_puts("user: installing isolated probe pages\n");

    free_before = pmm_free_count();
    code_page = pmm_alloc();
    stack_page = pmm_alloc();
    if (code_page == 0 || stack_page == 0) {
        if (code_page)
            pmm_free(code_page);
        if (stack_page)
            pmm_free(stack_page);
        both_puts("user: alloc failed\n");
        return -1;
    }

    user_code_phys = (uint32_t)(uintptr_t)code_page;
    user_stack_phys = (uint32_t)(uintptr_t)stack_page;

    write_user_stub((uint8_t *)code_page);
    *(volatile uint32_t *)user_stack_phys = 0x53544B55u; /* 'UKTS' */
    user_esp = user_stack_phys + PMM_PAGE_SIZE;
    user_esp &= ~0xFu;

    if (paging_allow_user(user_code_phys) != 0 ||
        paging_allow_user(user_stack_phys) != 0) {
        both_puts("user: map failed\n");
        paging_revoke_user(user_code_phys);
        paging_revoke_user(user_stack_phys);
        pmm_free(code_page);
        pmm_free(stack_page);
        return -1;
    }

    if (verify_permissions() != 0) {
        both_puts("user: permission check failed\n");
        paging_revoke_user(user_code_phys);
        paging_revoke_user(user_stack_phys);
        pmm_free(code_page);
        pmm_free(stack_page);
        return -1;
    }

    both_puts("user: code 0x");
    both_put_hex32(user_code_phys);
    both_puts(" stack 0x");
    both_put_hex32(user_stack_phys);
    both_puts("\n");
    both_puts("user: entering ring 3 probe\n");

    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 1);
    probe_armed = 1;
    user_probe_enter(user_code_phys, user_esp);

    /* Resumed here from terminal user_probe_on_trap path. */
    cpu_cli();
    idt_set_user_gate(USER_PROBE_VECTOR, 0);
    isr_frame_ptr = 0;

    if (!probe_seen || !probe_passed) {
        both_puts("user: probe trap failed\n");
        paging_revoke_user(user_code_phys);
        paging_revoke_user(user_stack_phys);
        pmm_free(code_page);
        pmm_free(stack_page);
        return -1;
    }

    both_puts("user: returning service ok\n");
    both_puts("user: unknown op error ok\n");
    both_puts("user: ring3 resume confirmed\n");
    both_puts("user: trap returned to kernel\n");
    both_puts("user: frame cs=0x");
    both_put_hex32(GDT_USER_CS);
    both_puts(" ss=0x");
    both_put_hex32(GDT_USER_DS);
    both_puts(" magic ok\n");

    if (paging_revoke_user(user_code_phys) != 0 ||
        paging_revoke_user(user_stack_phys) != 0)
        return -1;
    if (pmm_free(code_page) != 0 || pmm_free(stack_page) != 0) {
        both_puts("user: free failed\n");
        return -1;
    }

    free_after = pmm_free_count();
    if (free_after != free_before) {
        both_puts("user: free-page leak\n");
        return -1;
    }

    if (paging_probe(0, 0) != 0)
        return -1;
    if (paging_probe(user_code_phys, &pte) == 0)
        return -1;
    if (pte & PTE_USER)
        return -1;
    if (!paging_probe(user_stack_phys, &pte) || (pte & PTE_USER))
        return -1;

    both_puts("user: probe ok (returning+terminal ring3 diagnostic only)\n");
    probe_passed = 1;
    return 0;
}

int user_probe_ok(void)
{
    return probe_passed && probe_seen && ident_served && unknown_served &&
           ring3_resumed;
}
