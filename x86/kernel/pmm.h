#ifndef TANUX_PMM_H
#define TANUX_PMM_H

#include <stdint.h>

#define PMM_PAGE_SIZE   4096u
#define PMM_MIN_PHYS    0x00100000u
#define PMM_MAX_PHYS    0x04000000u /* 64 MiB bounded window */

int pmm_init(void);
uint32_t pmm_free_count(void);
uint32_t pmm_managed_pages(void);
int pmm_is_managed(uint32_t page_addr);
int pmm_is_allocated(uint32_t page_addr);
void *pmm_alloc(void);
int pmm_free(void *page);
int pmm_selftest(void);

#endif
