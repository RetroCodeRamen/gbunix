#ifndef TANUX_MMAP_H
#define TANUX_MMAP_H

#include <stdint.h>

/*
 * Boot-time memory map left by stage2 at BOOT_MMAP_ADDR.
 * Keep this layout in sync with boot/stage2.S and docs/BOOT.md.
 */
#define BOOT_MMAP_ADDR      0x00005000u
#define BOOT_MMAP_MAGIC     0x314D4D50u /* 'PMM1' little-endian */
#define BOOT_MMAP_MAX       32u
#define BOOT_MMAP_ENTRY     24u
#define BOOT_MMAP_HDR       32u

#define BOOT_MMAP_FLAG_E820  0x00000001u
#define BOOT_MMAP_FLAG_INT12 0x00000002u

#define E820_USABLE         1u
#define E820_RESERVED       2u
#define E820_ACPI_RECLAIM   3u
#define E820_ACPI_NVS       4u
#define E820_BAD            5u

struct e820_entry {
    uint32_t base_lo;
    uint32_t base_hi;
    uint32_t len_lo;
    uint32_t len_hi;
    uint32_t type;
    uint32_t acpi;
} __attribute__((packed));

struct boot_mmap {
    uint32_t magic;
    uint32_t flags;
    uint32_t count;
    uint32_t int12_kb;
    uint32_t entry_bytes;
    uint32_t reserved0;
    uint32_t reserved1;
    uint32_t reserved2;
    struct e820_entry entries[BOOT_MMAP_MAX];
} __attribute__((packed));

int mmap_init(void);
int mmap_e820_ok(void);
uint32_t mmap_entry_count(void);
uint32_t mmap_int12_kb(void);
uint32_t mmap_flags(void);
const struct e820_entry *mmap_entries(void);

int mmap_validate_table(const struct e820_entry *entries, uint32_t count,
                        uint32_t entry_bytes);
int mmap_page_usable(const struct e820_entry *entries, uint32_t count,
                     uint32_t page_base);
int mmap_selftest(void);

#endif
