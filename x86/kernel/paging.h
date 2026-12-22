#ifndef TANUX_PAGING_H
#define TANUX_PAGING_H

#include <stdint.h>

/* Classic 4 KiB i386 PTE/PDE flags. PS must stay clear (no PSE). */
#define PTE_PRESENT 0x001u
#define PTE_RW      0x002u
#define PTE_USER    0x004u
#define PTE_PS      0x080u

#define CR0_PG      0x80000000u

/*
 * P2a identity-map policy (supervisor-only, VA == PA):
 *   - boot memory-map page at BOOT_MMAP_ADDR
 *   - kernel image through stack (_kernel_start .. _kernel_end)
 *   - VGA text page at 0xB8000
 *   - every PMM-managed page (allocator access after CR0.PG)
 * Page frame 0 is left not-present when safe. No PAE, no PSE, no invlpg.
 */
int paging_init(void);
int paging_selftest(void);

int paging_enabled(void);
uint32_t paging_cr3(void);
uint32_t paging_table_count(void);
uint32_t paging_overhead_pages(void);
uint32_t paging_free_before(void);
uint32_t paging_free_after(void);

/* Bounded walk: returns 1 if present, fills *pte_out when non-NULL. */
int paging_probe(uint32_t virt, uint32_t *pte_out);

#endif
