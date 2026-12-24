#include "gdt.h"

#include <stdint.h>

struct gdt_entry {
    uint16_t limit_lo;
    uint16_t base_lo;
    uint8_t  base_mid;
    uint8_t  access;
    uint8_t  granularity;
    uint8_t  base_hi;
} __attribute__((packed));

struct gdt_ptr {
    uint16_t limit;
    uint32_t base;
} __attribute__((packed));

/* Classic 386 TSS used only for ring-0 stack on privilege change. */
struct tss_entry {
    uint32_t prev_tss;
    uint32_t esp0;
    uint32_t ss0;
    uint32_t esp1;
    uint32_t ss1;
    uint32_t esp2;
    uint32_t ss2;
    uint32_t cr3;
    uint32_t eip;
    uint32_t eflags;
    uint32_t eax;
    uint32_t ecx;
    uint32_t edx;
    uint32_t ebx;
    uint32_t esp;
    uint32_t ebp;
    uint32_t esi;
    uint32_t edi;
    uint32_t es;
    uint32_t cs;
    uint32_t ss;
    uint32_t ds;
    uint32_t fs;
    uint32_t gs;
    uint32_t ldt;
    uint16_t trap;
    uint16_t iomap_base;
} __attribute__((packed));

#define GDT_ENTRIES 6

static struct gdt_entry gdt[GDT_ENTRIES];
static struct gdt_ptr gdtr;
static struct tss_entry tss;
static uint8_t tss_stack[4096] __attribute__((aligned(16)));
static uint32_t tss_esp0_top;

static void gdt_set(unsigned idx, uint32_t base, uint32_t limit,
                    uint8_t access, uint8_t gran)
{
    gdt[idx].limit_lo = (uint16_t)(limit & 0xFFFFu);
    gdt[idx].base_lo = (uint16_t)(base & 0xFFFFu);
    gdt[idx].base_mid = (uint8_t)((base >> 16) & 0xFFu);
    gdt[idx].access = access;
    gdt[idx].granularity = (uint8_t)((gran & 0xF0u) | ((limit >> 16) & 0x0Fu));
    gdt[idx].base_hi = (uint8_t)((base >> 24) & 0xFFu);
}

static void gdt_load_asm(const struct gdt_ptr *ptr)
{
    __asm__ volatile(
        "lgdt (%0)\n\t"
        "mov $0x10, %%ax\n\t"
        "mov %%ax, %%ds\n\t"
        "mov %%ax, %%es\n\t"
        "mov %%ax, %%fs\n\t"
        "mov %%ax, %%gs\n\t"
        "mov %%ax, %%ss\n\t"
        "ljmp $0x08, $1f\n\t"
        "1:\n\t"
        :
        : "r"(ptr)
        : "ax", "memory");
}

static void tss_load(uint16_t selector)
{
    __asm__ volatile("ltr %0" : : "r"(selector) : "memory");
}

int gdt_init(void)
{
    uint32_t tss_base;
    uint32_t tss_limit;

    tss_esp0_top = (uint32_t)(uintptr_t)&tss_stack[sizeof tss_stack];
    tss_esp0_top &= ~0xFu; /* 16-byte aligned */

    gdt_set(0, 0, 0, 0, 0);
    /* Kernel code/data: flat 4 GiB, DPL 0 (same selectors as stage2/entry). */
    gdt_set(1, 0, 0xFFFFF, 0x9A, 0xCF);
    gdt_set(2, 0, 0xFFFFF, 0x92, 0xCF);
    /* User code/data: flat 4 GiB, DPL 3. */
    gdt_set(3, 0, 0xFFFFF, 0xFA, 0xCF);
    gdt_set(4, 0, 0xFFFFF, 0xF2, 0xCF);

    /* Zero TSS; only SS0/ESP0 are required for interrupt privilege change. */
    {
        uint8_t *p = (uint8_t *)&tss;
        unsigned i;
        for (i = 0; i < sizeof tss; i++)
            p[i] = 0;
    }
    tss.ss0 = GDT_KERNEL_DS;
    tss.esp0 = tss_esp0_top;
    tss.iomap_base = (uint16_t)sizeof(tss);

    tss_base = (uint32_t)(uintptr_t)&tss;
    tss_limit = (uint32_t)sizeof(tss) - 1u;
    /* Available 32-bit TSS, DPL 0, byte granularity. */
    gdt_set(5, tss_base, tss_limit, 0x89, 0x00);

    gdtr.limit = (uint16_t)(sizeof gdt - 1u);
    gdtr.base = (uint32_t)(uintptr_t)gdt;
    gdt_load_asm(&gdtr);
    tss_load((uint16_t)GDT_TSS_SEL);
    return 0;
}

uint32_t gdt_tss_esp0(void)
{
    return tss_esp0_top;
}

uint32_t gdt_tss_esp0_current(void)
{
    return tss.esp0;
}

void gdt_set_tss_esp0(uint32_t esp0)
{
    tss.esp0 = esp0;
}
