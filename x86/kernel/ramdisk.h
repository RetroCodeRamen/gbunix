#ifndef TANUX_RAMDISK_H
#define TANUX_RAMDISK_H

#include <stdint.h>

/*
 * P3a read-only ramdisk. Stage2 leaves the packed image in conventional
 * memory and a boot-info block next to the E820 map. Keep these values in
 * sync with boot/stage2.S, tools/mkramdisk.py, and docs/RAMDISK.md.
 */
#define BOOT_RAMDISK_ADDR       0x00005400u
#define BOOT_RAMDISK_MAGIC      0x314B4452u /* 'RDK1' little-endian */
#define RAMDISK_LOAD_PHYS       0x00040000u
#define RAMDISK_MAX_BYTES       262144u
#define RAMDISK_LOAD_PAGES      (RAMDISK_MAX_BYTES / 4096u)

#define RAMDISK_MAGIC           0x31445254u /* 'TRD1' little-endian */
#define RAMDISK_VERSION         1u
#define RAMDISK_HEADER_BYTES    32u
#define RAMDISK_DIRENT_BYTES    32u
#define RAMDISK_NAME_MAX        15u
#define RAMDISK_MAX_FILES       48u
#define RAMDISK_CAT_MAX         1024u

struct boot_ramdisk {
    uint32_t magic;
    uint32_t phys;
    uint32_t bytes;
    uint32_t status;
    uint32_t lba;
} __attribute__((packed));

struct ramdisk_header {
    uint32_t magic;
    uint16_t version;
    uint16_t file_count;
    uint32_t dir_offset;
    uint32_t image_bytes;
    uint32_t flags;
    uint32_t reserved;
    uint32_t reserved2;
    uint32_t reserved3;
} __attribute__((packed));

struct ramdisk_dirent {
    char name[16];
    uint32_t offset;
    uint32_t length;
    uint32_t crc32;
    uint32_t reserved;
} __attribute__((packed));

int ramdisk_init(void);
int ramdisk_ready(void);
uint32_t ramdisk_file_count(void);
uint32_t ramdisk_image_bytes(void);
uint32_t ramdisk_page_count(void);
uint32_t ramdisk_free_before(void);
uint32_t ramdisk_free_after(void);

/* Directory walk: index 0 .. file_count-1. Returns 0 on success. */
int ramdisk_stat(uint32_t index, char *name_out, unsigned name_cap,
                 uint32_t *size_out);

/* Copy at most cap-1 payload bytes of NAME into out, always NUL-terminated
 * when cap > 0. Returns payload length copied, or -1 if missing/unavailable.
 * *truncated is set when the file is longer than cap-1. */
int ramdisk_read(const char *name, char *out, unsigned cap, int *truncated);

/* P3b: raw file bytes for the public read syscall. Returns copied count or -1. */
int ramdisk_pread(uint32_t index, uint32_t offset, void *dst, uint32_t n);

/* P3c: resolve a ramdisk basename. Returns 0 on success. */
int ramdisk_lookup(const char *name, uint32_t *index_out, uint32_t *size_out);

#endif
