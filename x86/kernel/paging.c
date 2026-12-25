#include "cpu.h"
#include "mmap.h"
#include "paging.h"
#include "pmm.h"
#include "ramdisk.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

/* uintptr_t for linker symbol address checks in user-page helpers. */

extern char _kernel_start;
extern char _kernel_end;

void *memset(void *dst, int c, size_t n);

#define PTE_FLAGS_SUP_RW (PTE_PRESENT | PTE_RW)
#define PDE_FLAGS_SUP_RW (PTE_PRESENT | PTE_RW)
#define PAGE_MASK        (~(PMM_PAGE_SIZE - 1u))

#define PDE_COUNT 1024u
#define MAX_PAGE_TABLES 20u /* 64 MiB identity window plus user VA tables */

#define VGA_TEXT_PAGE 0x000B8000u
#define VGA_GFX_PHYS  0x000A0000u /* graphics window, vga12.c */
#define VGA_GFX_BYTES 0x00010000u

static uint32_t *page_dir;
static uint32_t page_dir_phys;
static uint32_t table_count;
static uint32_t overhead_pages;
static uint32_t free_before;
static uint32_t free_after;
static int paging_on;
static int paging_ready;

static uint32_t page_down(uint32_t addr)
{
    return addr & PAGE_MASK;
}

static uint32_t page_up(uint32_t addr)
{
    return (addr + (PMM_PAGE_SIZE - 1u)) & PAGE_MASK;
}

static uint32_t *alloc_zero_page(uint32_t *phys_out)
{
    void *page = pmm_alloc();
    uint32_t phys;

    if (page == 0)
        return 0;
    phys = (uint32_t)page;
    memset(page, 0, PMM_PAGE_SIZE);
    if (phys_out)
        *phys_out = phys;
    return (uint32_t *)page;
}

static uint32_t *ensure_page_table(uint32_t pde_index)
{
    uint32_t pde;
    uint32_t pt_phys;
    uint32_t *pt;

    if (pde_index >= PDE_COUNT)
        return 0;

    pde = page_dir[pde_index];
    if (pde & PTE_PRESENT) {
        if (pde & PTE_PS)
            return 0;
        return (uint32_t *)(pde & PAGE_MASK);
    }

    if (table_count >= MAX_PAGE_TABLES)
        return 0;
    pt = alloc_zero_page(&pt_phys);
    if (pt == 0)
        return 0;
    page_dir[pde_index] = (pt_phys & PAGE_MASK) | PDE_FLAGS_SUP_RW;
    table_count++;
    return pt;
}

static int map_identity_page(uint32_t phys)
{
    uint32_t pde_index;
    uint32_t pte_index;
    uint32_t *pt;
    uint32_t pte;

    if ((phys & (PMM_PAGE_SIZE - 1u)) != 0)
        return -1;

    pde_index = (phys >> 22) & 0x3FFu;
    pte_index = (phys >> 12) & 0x3FFu;
    pt = ensure_page_table(pde_index);
    if (pt == 0)
        return -1;

    pte = pt[pte_index];
    if (pte & PTE_PRESENT) {
        if ((pte & PAGE_MASK) != phys)
            return -1;
        if (pte & PTE_USER)
            return -1;
        return 0;
    }

    pt[pte_index] = (phys & PAGE_MASK) | PTE_FLAGS_SUP_RW;
    return 0;
}

static int map_identity_range(uint32_t start, uint32_t end)
{
    uint32_t addr;

    if (end < start)
        return -1;
    start = page_down(start);
    end = page_up(end);
    for (addr = start; addr < end; addr += PMM_PAGE_SIZE) {
        if (map_identity_page(addr) != 0)
            return -1;
    }
    return 0;
}

static void paging_enable_asm(uint32_t pd_phys)
{
    __asm__ volatile(
        "mov %0, %%cr3\n\t"
        "mov %%cr0, %%eax\n\t"
        "or $0x80000000, %%eax\n\t"
        "mov %%eax, %%cr0\n\t"
        "jmp 1f\n\t"
        "1:\n\t"
        :
        : "r"(pd_phys)
        : "eax", "cc", "memory");
}

int paging_probe(uint32_t virt, uint32_t *pte_out)
{
    uint32_t pde;
    uint32_t pte;
    uint32_t *pt;

    if (!paging_ready || page_dir == 0)
        return 0;

    pde = page_dir[(virt >> 22) & 0x3FFu];
    if ((pde & PTE_PRESENT) == 0)
        return 0;
    if (pde & PTE_PS)
        return 0;

    pt = (uint32_t *)(pde & PAGE_MASK);
    pte = pt[(virt >> 12) & 0x3FFu];
    if ((pte & PTE_PRESENT) == 0)
        return 0;
    if (pte_out)
        *pte_out = pte;
    return 1;
}

int paging_init(void)
{
    uint32_t i;
    uint32_t k0;
    uint32_t k1;
    uint32_t addr;

    paging_on = 0;
    paging_ready = 0;
    page_dir = 0;
    page_dir_phys = 0;
    table_count = 0;
    overhead_pages = 0;
    free_after = 0;

    free_before = pmm_free_count();
    if (free_before == 0)
        return -1;

    page_dir = alloc_zero_page(&page_dir_phys);
    if (page_dir == 0)
        return -1;

    /* Boot memory-map page left by stage2. */
    if (map_identity_page(page_down(BOOT_MMAP_ADDR)) != 0)
        return -1;
    /* Real-mode power-off stub is copied to 0x6000 before the drop. */
    if (map_identity_page(0x00006000u) != 0)
        return -1;

    k0 = (uint32_t)&_kernel_start;
    k1 = (uint32_t)&_kernel_end;
    if (k1 <= k0)
        return -1;
    if (map_identity_range(k0, k1) != 0)
        return -1;

    if (map_identity_page(VGA_TEXT_PAGE) != 0)
        return -1;
    if (map_identity_range(VGA_GFX_PHYS, VGA_GFX_PHYS + VGA_GFX_BYTES) != 0)
        return -1;

    /* Stage2 leaves the ramdisk in conventional memory. Map that window so
     * the kernel can validate it after CR0.PG. These pages are not PMM-owned. */
    if (map_identity_range(RAMDISK_LOAD_PHYS,
                           RAMDISK_LOAD_PHYS + RAMDISK_MAX_BYTES) != 0)
        return -1;

    /* 400-line VGA scrollback sits after the 320 KiB ramdisk window. Not PMM-owned. */
    if (map_identity_range(VGA_SB_PHYS, VGA_SB_PHYS + VGA_SB_BYTES) != 0)
        return -1;

    /* Every managed frame stays reachable after CR0.PG. */
    for (i = 0; i < pmm_managed_pages(); i++) {
        addr = PMM_MIN_PHYS + i * PMM_PAGE_SIZE;
        if (addr >= PMM_MAX_PHYS)
            break;
        if (!pmm_is_managed(addr))
            continue;
        if (map_identity_page(addr) != 0)
            return -1;
    }

    /* Page directory is a managed frame; ensure it remains mapped. */
    if (map_identity_page(page_dir_phys) != 0)
        return -1;

    overhead_pages = 1u + table_count;
    free_after = pmm_free_count();
    if (free_before < overhead_pages)
        return -1;
    if (free_after + overhead_pages != free_before)
        return -1;

    paging_enable_asm(page_dir_phys);
    paging_on = 1;
    paging_ready = 1;

    if ((cpu_read_cr0() & CR0_PG) == 0)
        return -1;
    if (cpu_read_cr3() != page_dir_phys)
        return -1;

    return 0;
}

int paging_selftest(void)
{
    uint32_t pte;
    uint32_t k0;
    void *page;
    uint32_t start_free;
    uint32_t addr;

    if (!paging_ready || !paging_on)
        return -1;
    if ((cpu_read_cr0() & CR0_PG) == 0)
        return -1;
    if (cpu_read_cr3() != page_dir_phys)
        return -1;
    if (overhead_pages != 1u + table_count)
        return -1;
    if (pmm_free_count() != free_after)
        return -1;

    /* Page zero stays unmapped. */
    if (paging_probe(0, 0) != 0)
        return -1;

    k0 = page_down((uint32_t)&_kernel_start);
    if (paging_probe(k0, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != k0)
        return -1;
    if ((pte & PTE_PRESENT) == 0 || (pte & PTE_RW) == 0)
        return -1;
    if (pte & PTE_USER)
        return -1;
    if (pte & PTE_PS)
        return -1;

    if (paging_probe(VGA_TEXT_PAGE, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != VGA_TEXT_PAGE)
        return -1;
    if (pte & PTE_USER)
        return -1;

    if (paging_probe(VGA_SB_PHYS, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != VGA_SB_PHYS)
        return -1;
    if (pte & PTE_USER)
        return -1;
    addr = page_down(VGA_SB_PHYS + VGA_SB_BYTES - 1u);
    if (paging_probe(addr, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != addr)
        return -1;
    if (pte & PTE_USER)
        return -1;

    if (paging_probe(page_down(BOOT_MMAP_ADDR), &pte) == 0)
        return -1;

    if (paging_probe(page_dir_phys, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != page_dir_phys)
        return -1;

    start_free = pmm_free_count();
    page = pmm_alloc();
    if (page == 0)
        return -1;
    addr = (uint32_t)page;
    if (paging_probe(addr, &pte) == 0)
        return -1;
    if ((pte & PAGE_MASK) != addr)
        return -1;
    /* Touch the page through the identity mapping. */
    *(volatile uint32_t *)addr = 0x50414745u; /* 'PAGE' */
    if (*(volatile uint32_t *)addr != 0x50414745u)
        return -1;
    if (pmm_free(page) != 0)
        return -1;
    if (pmm_free_count() != start_free)
        return -1;
    if (pmm_free_count() != free_after)
        return -1;

    return 0;
}

int paging_enabled(void)
{
    return paging_on;
}

uint32_t paging_cr3(void)
{
    return page_dir_phys;
}

uint32_t paging_table_count(void)
{
    return table_count;
}

uint32_t paging_overhead_pages(void)
{
    return overhead_pages;
}

uint32_t paging_free_before(void)
{
    return free_before;
}

uint32_t paging_free_after(void)
{
    return free_after;
}

static void paging_reload_cr3(void)
{
    uint32_t cr3 = page_dir_phys;

    __asm__ volatile("mov %0, %%cr3" : : "r"(cr3) : "memory");
}

static int user_page_forbidden(uint32_t phys)
{
    uint32_t k0 = page_down((uint32_t)(uintptr_t)&_kernel_start);
    uint32_t k1 = page_up((uint32_t)(uintptr_t)&_kernel_end);
    unsigned i;

    if (phys == 0)
        return 1;
    if (phys >= k0 && phys < k1)
        return 1;
    if (phys == VGA_TEXT_PAGE)
        return 1;
    if (phys >= VGA_GFX_PHYS && phys < VGA_GFX_PHYS + VGA_GFX_BYTES)
        return 1;
    if (phys >= page_down(VGA_SB_PHYS) &&
        phys < page_up(VGA_SB_PHYS + VGA_SB_BYTES))
        return 1;
    if (phys == page_down(BOOT_MMAP_ADDR))
        return 1;
    if (phys == page_dir_phys)
        return 1;
    for (i = 0; i < 1024u; i++)
        if ((page_dir[i] & PTE_PRESENT) && (page_dir[i] & PAGE_MASK) == phys)
            return 1;
    return 0;
}

int paging_allow_user(uint32_t phys)
{
    uint32_t pde_index;
    uint32_t pte_index;
    uint32_t *pt;
    uint32_t pte;
    uint32_t pde;

    if (!paging_ready || !paging_on)
        return -1;
    if ((phys & (PMM_PAGE_SIZE - 1u)) != 0)
        return -1;
    if (user_page_forbidden(phys))
        return -1;
    if (!pmm_is_allocated(phys))
        return -1;

    pde_index = (phys >> 22) & 0x3FFu;
    pte_index = (phys >> 12) & 0x3FFu;
    pde = page_dir[pde_index];
    if ((pde & PTE_PRESENT) == 0 || (pde & PTE_PS) != 0)
        return -1;

    pt = (uint32_t *)(pde & PAGE_MASK);
    pte = pt[pte_index];
    if ((pte & PTE_PRESENT) == 0)
        return -1;
    if ((pte & PAGE_MASK) != phys)
        return -1;

    /* User walks require U/S=1 in both PDE and PTE. */
    page_dir[pde_index] = pde | PTE_USER;
    pt[pte_index] = (phys & PAGE_MASK) | PTE_PRESENT | PTE_RW | PTE_USER;
    paging_reload_cr3();
    return 0;
}

int paging_revoke_user(uint32_t phys)
{
    uint32_t pde_index;
    uint32_t pte_index;
    uint32_t *pt;
    uint32_t pte;
    uint32_t pde;

    if (!paging_ready || page_dir == 0)
        return -1;
    if ((phys & (PMM_PAGE_SIZE - 1u)) != 0)
        return -1;

    pde_index = (phys >> 22) & 0x3FFu;
    pte_index = (phys >> 12) & 0x3FFu;
    pde = page_dir[pde_index];
    if ((pde & PTE_PRESENT) == 0 || (pde & PTE_PS) != 0)
        return -1;

    pt = (uint32_t *)(pde & PAGE_MASK);
    pte = pt[pte_index];
    if ((pte & PTE_PRESENT) == 0)
        return -1;
    if ((pte & PAGE_MASK) != phys)
        return -1;

    pt[pte_index] = (phys & PAGE_MASK) | PTE_FLAGS_SUP_RW;
    for (pte_index = 0; pte_index < 1024u; pte_index++)
        if ((pt[pte_index] & (PTE_PRESENT | PTE_USER)) == (PTE_PRESENT | PTE_USER))
            break;
    if (pte_index == 1024u)
        page_dir[pde_index] &= ~PTE_USER;
    paging_reload_cr3();
    return 0;
}

int paging_map_user(uint32_t virt, uint32_t phys)
{
    uint32_t pde_index;
    uint32_t pte_index;
    uint32_t *pt;
    uint32_t pde;
    uint32_t existing;

    if (!paging_ready || !paging_on)
        return -1;
    if ((virt & (PMM_PAGE_SIZE - 1u)) != 0 || (phys & (PMM_PAGE_SIZE - 1u)) != 0)
        return -1;
    if (virt < PMM_PAGE_SIZE)
        return -1;
    if (user_page_forbidden(phys))
        return -1;
    if (!pmm_is_allocated(phys))
        return -1;
    if (paging_probe(virt, &existing) != 0)
        return -1;

    pde_index = (virt >> 22) & 0x3FFu;
    pte_index = (virt >> 12) & 0x3FFu;
    pt = ensure_page_table(pde_index);
    if (pt == 0)
        return -1;

    pde = page_dir[pde_index];
    page_dir[pde_index] = pde | PTE_USER;
    pt[pte_index] = (phys & PAGE_MASK) | PTE_PRESENT | PTE_RW | PTE_USER;
    paging_reload_cr3();
    return 0;
}

int paging_unmap_user(uint32_t virt)
{
    uint32_t pde_index;
    uint32_t pte_index;
    uint32_t *pt;
    uint32_t pte;
    uint32_t pde;
    uint32_t pt_phys;
    unsigned i;
    int any_present = 0;
    int any_user = 0;

    if (!paging_ready || page_dir == 0)
        return -1;
    if ((virt & (PMM_PAGE_SIZE - 1u)) != 0)
        return -1;

    pde_index = (virt >> 22) & 0x3FFu;
    pte_index = (virt >> 12) & 0x3FFu;
    pde = page_dir[pde_index];
    if ((pde & PTE_PRESENT) == 0 || (pde & PTE_PS) != 0)
        return -1;

    pt_phys = pde & PAGE_MASK;
    pt = (uint32_t *)pt_phys;
    pte = pt[pte_index];
    if ((pte & PTE_PRESENT) == 0 || (pte & PTE_USER) == 0)
        return -1;

    pt[pte_index] = 0;
    for (i = 0; i < 1024u; i++) {
        if (pt[i] & PTE_PRESENT)
            any_present = 1;
        if ((pt[i] & (PTE_PRESENT | PTE_USER)) == (PTE_PRESENT | PTE_USER))
            any_user = 1;
    }
    if (!any_user)
        page_dir[pde_index] &= ~PTE_USER;
    if (!any_present) {
        page_dir[pde_index] = 0;
        if (table_count > 0)
            table_count--;
        paging_reload_cr3();
        if (pmm_free((void *)(uintptr_t)pt_phys) != 0)
            return -1;
        return 0;
    }
    paging_reload_cr3();
    return 0;
}
