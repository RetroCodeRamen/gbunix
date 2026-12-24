#include "mmap.h"
#include "pmm.h"

#include <stdint.h>

#define PMM_MAX_PAGES     (PMM_MAX_PHYS / PMM_PAGE_SIZE)
#define PMM_BITMAP_BYTES  ((PMM_MAX_PAGES + 7u) / 8u)
#define PMM_FIRST_PAGE    (PMM_MIN_PHYS / PMM_PAGE_SIZE)

extern char _kernel_start;
extern char _kernel_end;

static uint8_t managed_bits[PMM_BITMAP_BYTES];
static uint8_t allocated_bits[PMM_BITMAP_BYTES];
static uint32_t free_pages;
static uint32_t alloc_hint;
static int pmm_ready;

static uint32_t kernel_start_addr(void)
{
    return (uint32_t)&_kernel_start;
}

static uint32_t kernel_end_addr(void)
{
    return (uint32_t)&_kernel_end;
}

static int range_overlap(uint32_t a0, uint32_t a1, uint32_t b0, uint32_t b1)
{
    return a0 < b1 && b0 < a1;
}

static int reserved_overlap(uint32_t page_base)
{
    uint32_t page_end = page_base + PMM_PAGE_SIZE;
    uint32_t k0 = kernel_start_addr();
    uint32_t k1 = kernel_end_addr();

    if (range_overlap(page_base, page_end, 0x00000000u, 0x00001000u))
        return 1;
    /* All conventional memory, including the EBDA regardless of its
     * address, is excluded by PMM_MIN_PHYS. Do not dereference the BDA. */
    if (page_base < PMM_MIN_PHYS)
        return 1;
    if (range_overlap(page_base, page_end, 0x000A0000u, 0x00100000u))
        return 1;
    if (range_overlap(page_base, page_end, BOOT_MMAP_ADDR,
                      BOOT_MMAP_ADDR + BOOT_MMAP_HDR +
                          BOOT_MMAP_MAX * BOOT_MMAP_ENTRY))
        return 1;
    if (range_overlap(page_base, page_end, 0x00007C00u, 0x00007E00u))
        return 1;
    if (range_overlap(page_base, page_end, 0x00008000u, 0x00009000u))
        return 1;
    if (range_overlap(page_base, page_end, 0x0009F000u, 0x000A0000u))
        return 1;
    if (k1 < k0)
        return 1;
    if (range_overlap(page_base, page_end, k0, k1))
        return 1;
    return 0;
}

static int bit_get(const uint8_t *bits, uint32_t index)
{
    return (bits[index >> 3] >> (index & 7u)) & 1;
}

static void bit_set(uint8_t *bits, uint32_t index)
{
    bits[index >> 3] |= (uint8_t)(1u << (index & 7u));
}

static void bit_clear(uint8_t *bits, uint32_t index)
{
    bits[index >> 3] &= (uint8_t)~(1u << (index & 7u));
}

static int page_index_ok(uint32_t addr, uint32_t *index)
{
    if ((addr & (PMM_PAGE_SIZE - 1u)) != 0)
        return 0;
    if (addr < PMM_MIN_PHYS || addr >= PMM_MAX_PHYS)
        return 0;
    *index = addr / PMM_PAGE_SIZE;
    return *index < PMM_MAX_PAGES;
}

int pmm_init(void)
{
    uint32_t i;
    const struct e820_entry *entries;
    uint32_t count;

    pmm_ready = 0;
    free_pages = 0;
    alloc_hint = PMM_FIRST_PAGE;
    for (i = 0; i < PMM_BITMAP_BYTES; i++) {
        managed_bits[i] = 0;
        allocated_bits[i] = 0;
    }

    if (!mmap_e820_ok()) {
        pmm_ready = 1;
        return 0;
    }

    entries = mmap_entries();
    count = mmap_entry_count();
    if (entries == 0)
        return -1;

    for (i = PMM_FIRST_PAGE; i < PMM_MAX_PAGES; i++) {
        uint32_t addr = i * PMM_PAGE_SIZE;

        if (!mmap_page_usable(entries, count, addr))
            continue;
        if (reserved_overlap(addr))
            continue;
        bit_set(managed_bits, i);
        free_pages++;
    }

    pmm_ready = 1;
    return 0;
}

uint32_t pmm_free_count(void)
{
    return pmm_ready ? free_pages : 0;
}

uint32_t pmm_managed_pages(void)
{
    return PMM_MAX_PAGES - PMM_FIRST_PAGE;
}

int pmm_is_managed(uint32_t page_addr)
{
    uint32_t index;

    if (!pmm_ready)
        return 0;
    if (!page_index_ok(page_addr, &index))
        return 0;
    return bit_get(managed_bits, index);
}

int pmm_is_allocated(uint32_t page_addr)
{
    uint32_t index;
    return pmm_ready && page_index_ok(page_addr, &index) &&
           bit_get(managed_bits, index) && bit_get(allocated_bits, index);
}

void *pmm_alloc(void)
{
    uint32_t i;

    if (!pmm_ready || free_pages == 0)
        return 0;

    i = alloc_hint;
    if (i < PMM_FIRST_PAGE || i >= PMM_MAX_PAGES)
        i = PMM_FIRST_PAGE;
    for (; i < PMM_MAX_PAGES; i++) {
        if (bit_get(managed_bits, i) && !bit_get(allocated_bits, i)) {
            bit_set(allocated_bits, i);
            free_pages--;
            alloc_hint = i + 1u;
            return (void *)(i * PMM_PAGE_SIZE);
        }
    }
    for (i = PMM_FIRST_PAGE; i < alloc_hint && i < PMM_MAX_PAGES; i++) {
        if (bit_get(managed_bits, i) && !bit_get(allocated_bits, i)) {
            bit_set(allocated_bits, i);
            free_pages--;
            alloc_hint = i + 1u;
            return (void *)(i * PMM_PAGE_SIZE);
        }
    }
    return 0;
}

int pmm_free(void *page)
{
    uint32_t addr = (uint32_t)page;
    uint32_t index;

    if (!pmm_ready)
        return -1;
    if (!page_index_ok(addr, &index))
        return -1;
    if (!bit_get(managed_bits, index) || !bit_get(allocated_bits, index))
        return -1;
    bit_clear(allocated_bits, index);
    free_pages++;
    if (index < alloc_hint)
        alloc_hint = index;
    return 0;
}

static int addr_is_reserved_example(uint32_t addr)
{
    if (addr < PMM_MIN_PHYS)
        return 1;
    if (addr >= PMM_MAX_PHYS)
        return 1;
    if (reserved_overlap(addr & ~(PMM_PAGE_SIZE - 1u)))
        return 1;
    return 0;
}

int pmm_selftest(void)
{
    uint32_t start_free;
    uint32_t got[32];
    uint32_t n = 0;
    uint32_t i;
    uint32_t j;
    uint32_t exhausted = 0;
    void *a;
    void *b;
    void *page;

    if (!pmm_ready)
        return -1;
    if (mmap_selftest() != 0)
        return -1;

    if (pmm_free((void *)0) == 0)
        return -1;
    if (pmm_free((void *)0x00010000u) == 0)
        return -1;
    if (pmm_free((void *)0x000B8000u) == 0)
        return -1;
    if (pmm_free((void *)0x00100001u) == 0)
        return -1;
    if (pmm_free((void *)PMM_MAX_PHYS) == 0)
        return -1;

    start_free = pmm_free_count();
    if (!mmap_e820_ok()) {
        if (start_free != 0)
            return -1;
        return pmm_alloc() == 0 ? 0 : -1;
    }
    if (start_free == 0)
        return -1;

    for (i = 0; i < 32; i++) {
        page = pmm_alloc();
        if (page == 0)
            return -1;
        got[n++] = (uint32_t)page;
        if (((uint32_t)page & (PMM_PAGE_SIZE - 1u)) != 0)
            return -1;
        if (addr_is_reserved_example((uint32_t)page))
            return -1;
    }
    for (i = 0; i < n; i++) {
        for (j = i + 1; j < n; j++) {
            if (got[i] == got[j])
                return -1;
        }
    }
    for (i = 0; i < n; i++) {
        if (pmm_free((void *)got[i]) != 0)
            return -1;
        if (pmm_free((void *)got[i]) == 0)
            return -1;
    }
    if (pmm_free_count() != start_free)
        return -1;

    a = pmm_alloc();
    if (a == 0 || pmm_free(a) != 0)
        return -1;
    b = pmm_alloc();
    if (b != a)
        return -1;
    if (pmm_free(b) != 0)
        return -1;
    if (pmm_free_count() != start_free)
        return -1;

    /* Exhaust without writing page contents; recover from the bitmap. */
    while ((page = pmm_alloc()) != 0) {
        if (addr_is_reserved_example((uint32_t)page))
            return -1;
        exhausted++;
        if (exhausted > start_free)
            return -1;
    }
    if (exhausted != start_free || pmm_free_count() != 0)
        return -1;
    if (pmm_alloc() != 0)
        return -1;

    for (i = PMM_FIRST_PAGE; i < PMM_MAX_PAGES; i++) {
        if (bit_get(allocated_bits, i)) {
            if (pmm_free((void *)(i * PMM_PAGE_SIZE)) != 0)
                return -1;
        }
    }
    if (pmm_free_count() != start_free)
        return -1;
    return 0;
}
