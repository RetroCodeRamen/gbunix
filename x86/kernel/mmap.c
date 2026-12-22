#include "mmap.h"
#include "pmm.h"

#include <stdint.h>

static struct boot_mmap live_map;
static int live_ready;

static int add_overflow_u32(uint32_t a, uint32_t b, uint32_t *out)
{
    uint32_t sum = a + b;
    if (sum < a)
        return 1;
    *out = sum;
    return 0;
}

static int entry_range(const struct e820_entry *e, uint32_t *start, uint32_t *end)
{
    uint64_t base = ((uint64_t)e->base_hi << 32) | e->base_lo;
    uint64_t len = ((uint64_t)e->len_hi << 32) | e->len_lo;
    uint64_t limit = base + len;

    if (limit < base)
        return -1; /* malformed 64-bit E820 wrap */
    if (len == 0 || base >= PMM_MAX_PHYS)
        return 1; /* valid interval outside the managed window */
    *start = (uint32_t)base;
    *end = limit > PMM_MAX_PHYS ? PMM_MAX_PHYS : (uint32_t)limit;
    return 0;
}

int mmap_validate_table(const struct e820_entry *entries, uint32_t count,
                        uint32_t entry_bytes)
{
    uint32_t i;

    if (entries == 0)
        return -1;
    if (entry_bytes != 20u && entry_bytes != 24u)
        return -1;
    if (count > BOOT_MMAP_MAX)
        return -1;

    for (i = 0; i < count; i++) {
        uint32_t start;
        uint32_t end;
        int rc = entry_range(&entries[i], &start, &end);

        if (rc < 0)
            return -1;
        if (entries[i].type == 0)
            return -1;
        (void)start;
    }
    return 0;
}

int mmap_page_usable(const struct e820_entry *entries, uint32_t count,
                     uint32_t page_base)
{
    uint32_t i;
    uint32_t page_end;
    int covered = 0;

    if (entries == 0 || count > BOOT_MMAP_MAX || (page_base & (4096u - 1u)) != 0)
        return 0;
    if (add_overflow_u32(page_base, 4096u, &page_end))
        return 0;

    for (i = 0; i < count; i++) {
        uint32_t start;
        uint32_t end;
        int rc = entry_range(&entries[i], &start, &end);

        if (rc < 0)
            return 0;
        if (rc > 0)
            continue;

        if (entries[i].type == E820_USABLE) {
            if ((entries[i].acpi & 1u) && start <= page_base && end >= page_end)
                covered = 1;
        } else if (start < page_end && end > page_base) {
            return 0;
        }
    }
    return covered;
}

static void copy_from_boot(void)
{
    const volatile struct boot_mmap *src =
        (const volatile struct boot_mmap *)BOOT_MMAP_ADDR;
    uint32_t i;
    uint32_t count;

    live_map.magic = src->magic;
    live_map.flags = src->flags;
    live_map.count = src->count;
    live_map.int12_kb = src->int12_kb;
    live_map.entry_bytes = src->entry_bytes;
    live_map.reserved0 = 0;
    live_map.reserved1 = 0;
    live_map.reserved2 = 0;

    count = src->count;
    if (count > BOOT_MMAP_MAX)
        count = BOOT_MMAP_MAX;
    for (i = 0; i < count; i++) {
        live_map.entries[i].base_lo = src->entries[i].base_lo;
        live_map.entries[i].base_hi = src->entries[i].base_hi;
        live_map.entries[i].len_lo = src->entries[i].len_lo;
        live_map.entries[i].len_hi = src->entries[i].len_hi;
        live_map.entries[i].type = src->entries[i].type;
        live_map.entries[i].acpi = src->entries[i].acpi;
    }
    for (; i < BOOT_MMAP_MAX; i++) {
        live_map.entries[i].base_lo = 0;
        live_map.entries[i].base_hi = 0;
        live_map.entries[i].len_lo = 0;
        live_map.entries[i].len_hi = 0;
        live_map.entries[i].type = 0;
        live_map.entries[i].acpi = 0;
    }
}

int mmap_init(void)
{
    live_ready = 0;
    copy_from_boot();

    if (live_map.magic != BOOT_MMAP_MAGIC)
        return -1;
    if (live_map.count > BOOT_MMAP_MAX)
        return -1;

    if (live_map.flags & BOOT_MMAP_FLAG_E820) {
        if (live_map.count == 0)
            return -1;
        if (mmap_validate_table(live_map.entries, live_map.count,
                                live_map.entry_bytes) != 0)
            return -1;
    } else {
        live_map.count = 0;
    }

    live_ready = 1;
    return 0;
}

int mmap_e820_ok(void)
{
    return live_ready && (live_map.flags & BOOT_MMAP_FLAG_E820) &&
           live_map.count > 0;
}

uint32_t mmap_entry_count(void)
{
    return live_ready ? live_map.count : 0;
}

uint32_t mmap_int12_kb(void)
{
    return live_ready ? live_map.int12_kb : 0;
}

uint32_t mmap_flags(void)
{
    return live_ready ? live_map.flags : 0;
}

const struct e820_entry *mmap_entries(void)
{
    return live_ready ? live_map.entries : 0;
}

int mmap_selftest(void)
{
    struct e820_entry table[4];
    uint32_t i;

    for (i = 0; i < 4; i++) {
        table[i].base_lo = 0;
        table[i].base_hi = 0;
        table[i].len_lo = 0;
        table[i].len_hi = 0;
        table[i].type = 0;
        table[i].acpi = 1;
    }

    /* Malformed: type 0, short record size, and 64-bit overflow. */
    table[0].base_lo = 0x00100000u;
    table[0].len_lo = 0x00100000u;
    table[0].type = 0;
    if (mmap_validate_table(table, 1, 24) == 0)
        return -1;

    table[0].type = E820_USABLE;
    if (mmap_validate_table(table, 1, 16) == 0)
        return -1;

    table[0].base_hi = 0xFFFFFFFFu;
    table[0].base_lo = 0xFFFFF000u;
    table[0].len_lo = 0x00002000u;
    if (mmap_validate_table(table, 1, 24) == 0)
        return -1;

    /* Usable region with a reserved overlap: the overlapped page is unusable. */
    table[0].base_hi = 0;
    table[0].base_lo = 0x00100000u;
    table[0].len_lo = 0x00100000u;
    table[0].type = E820_USABLE;
    table[1].base_lo = 0x00180000u;
    table[1].len_lo = 0x00010000u;
    table[1].type = E820_RESERVED;
    if (mmap_validate_table(table, 2, 24) != 0)
        return -1;
    if (!mmap_page_usable(table, 2, 0x00101000u))
        return -1;
    if (mmap_page_usable(table, 2, 0x00180000u))
        return -1;
    if (mmap_page_usable(table, 2, 0x0018F000u))
        return -1;
    if (mmap_page_usable(table, 2, 0x00200000u))
        return -1;

    /* A valid reserved region ending at 4 GiB must not veto low RAM. */
    table[2].base_lo = 0xFFFC0000u;
    table[2].len_lo = 0x00040000u;
    table[2].type = E820_RESERVED;
    table[3].base_hi = 1;
    table[3].len_lo = 4096;
    table[3].type = E820_RESERVED;
    if (mmap_validate_table(table, 4, 24) != 0 ||
        !mmap_page_usable(table, 4, 0x00101000u))
        return -1;
    table[0].acpi = 0;
    if (mmap_page_usable(table, 4, 0x00101000u))
        return -1;

    return 0;
}
