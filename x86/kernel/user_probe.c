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

static uint32_t user_code_phys;
static uint32_t user_stack_phys;
static volatile int probe_armed;
static volatile int probe_passed;
static volatile int probe_seen;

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

static void write_user_stub(uint8_t *page)
{
    unsigned i;

    for (i = 0; i < PMM_PAGE_SIZE; i++)
        page[i] = 0x90;

    /* mov $USER_PROBE_MAGIC, %eax ; int $0x30 ; hlt */
    page[0] = 0xB8;
    page[1] = (uint8_t)(USER_PROBE_MAGIC & 0xFFu);
    page[2] = (uint8_t)((USER_PROBE_MAGIC >> 8) & 0xFFu);
    page[3] = (uint8_t)((USER_PROBE_MAGIC >> 16) & 0xFFu);
    page[4] = (uint8_t)((USER_PROBE_MAGIC >> 24) & 0xFFu);
    page[5] = 0xCD;
    page[6] = (uint8_t)USER_PROBE_VECTOR;
    page[7] = 0xF4;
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

static int capture_ok(const struct isr_frame *f)
{
    if (f == 0)
        return 0;
    if (f->vector != USER_PROBE_VECTOR)
        return 0;
    if (f->eax != USER_PROBE_MAGIC)
        return 0;
    if (f->cs != GDT_USER_CS)
        return 0;
    if ((f->cs & 3u) != 3u)
        return 0;
    if (f->user_ss != GDT_USER_DS)
        return 0;
    if ((f->user_ss & 3u) != 3u)
        return 0;
    /* INT saves the address immediately after its two-byte opcode. */
    if (f->eip != user_code_phys + 7u)
        return 0;
    if (f->user_esp <= user_stack_phys ||
        f->user_esp > user_stack_phys + PMM_PAGE_SIZE)
        return 0;
    return 1;
}

void user_probe_on_trap(void)
{
    struct isr_frame *f = isr_frame_ptr;

    if (!probe_armed)
        return;
    probe_seen = 1;
    probe_passed = capture_ok(f) ? 1 : 0;
    probe_armed = 0;
    user_probe_resume_kernel();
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
    user_code_phys = 0;
    user_stack_phys = 0;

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

    /* Resumed here from user_probe_on_trap. */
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

    both_puts("user: probe ok (descriptor+ring3 diagnostic only)\n");
    probe_passed = 1;
    return 0;
}

int user_probe_ok(void)
{
    return probe_passed && probe_seen;
}
