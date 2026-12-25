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
 * P2a identity-map policy (supervisor by default, VA == PA):
 *   - boot memory-map page at BOOT_MMAP_ADDR
 *   - real-mode power-off stub page at 0x00006000
 *   - kernel image through stack (_kernel_start .. _kernel_end)
 *   - VGA text page at 0xB8000 and graphics window at 0xA0000 (64 KiB)
 *   - conventional ramdisk load window at 0x40000 (not PMM-owned)
 *   - VGA scrollback window at 0x90000 (64,000 bytes, not PMM-owned)
 *   - every PMM-managed page (allocator access after CR0.PG)
 * Page frame 0 is left not-present when safe. No PAE, no PSE, no invlpg.
 * P2b/P2d may temporarily set U/S on isolated user pages via paging_allow_user.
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

/*
 * P2b: mark an allocated, already-identity-mapped non-paging-structure page user-accessible.
 * Sets U/S on the PTE and on its PDE (required for CPL=3). Kernel PTEs in
 * the same table remain supervisor-only when their U/S bit stays clear.
 * Reloads CR3 for TLB coherence (no invlpg). Revoke clears the PTE U/S bit and the PDE bit when no user mapping remains.
 */
int paging_allow_user(uint32_t phys);
int paging_revoke_user(uint32_t phys);

/*
 * P3c: map a PMM-owned page at a non-identity user virtual address.
 * The identity mapping of phys stays supervisor. unmap clears only the
 * user VA; if that page table then has no present entries it is freed.
 */
int paging_map_user(uint32_t virt, uint32_t phys);
int paging_unmap_user(uint32_t virt);

#endif
