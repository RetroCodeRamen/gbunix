#include "pmm.h"
#include "ramdisk.h"
#include "serial.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);

#define RAMDISK_MAX_PAGES (RAMDISK_MAX_BYTES / PMM_PAGE_SIZE)

static uint32_t rd_pages[RAMDISK_MAX_PAGES];
static uint32_t rd_page_count;
static uint32_t rd_image_bytes;
static uint32_t rd_files;
static uint32_t rd_free_before;
static uint32_t rd_free_after;
static int rd_ready;
static const uint8_t *rd_image;

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void u32_dec(uint32_t value, char *out)
{
    char tmp[11];
    unsigned n = 0;
    unsigned i;

    if (value == 0) {
        out[0] = '0';
        out[1] = 0;
        return;
    }
    while (value != 0) {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    out[n] = 0;
}

static void both_putu32(uint32_t value)
{
    char buf[11];
    u32_dec(value, buf);
    both_puts(buf);
}

static uint32_t crc32_ieee(const uint8_t *data, uint32_t len)
{
    uint32_t crc = 0xFFFFFFFFu;
    uint32_t i;
    unsigned bit;

    for (i = 0; i < len; i++) {
        crc ^= data[i];
        for (bit = 0; bit < 8u; bit++) {
            uint32_t mask = (uint32_t)-(int32_t)(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

static int name_ok(const char *name)
{
    unsigned i;
    unsigned n = 0;

    if (name == 0 || name[0] == 0)
        return 0;
    for (i = 0; i < 16u; i++) {
        char c = name[i];
        if (c == 0) {
            n = i;
            break;
        }
        if (c < 33 || c > 126 || c == '/' || c == '\\')
            return 0;
    }
    if (i == 16u)
        return 0;
    return n > 0 && n <= RAMDISK_NAME_MAX;
}

static int name_eq(const char *a, const char *b)
{
    while (*a && *b) {
        if (*a != *b)
            return 0;
        a++;
        b++;
    }
    return *a == 0 && *b == 0;
}

static const struct ramdisk_dirent *dirent_at(const uint8_t *image,
                                              uint32_t index)
{
    uint32_t off = RAMDISK_HEADER_BYTES + index * RAMDISK_DIRENT_BYTES;
    return (const struct ramdisk_dirent *)(image + off);
}

static int ranges_overlap(uint32_t a0, uint32_t a1, uint32_t b0, uint32_t b1)
{
    return a0 < b1 && b0 < a1;
}

static int validate_image(const uint8_t *image, uint32_t loaded_bytes)
{
    const struct ramdisk_header *hdr;
    uint32_t i;
    uint32_t j;
    uint32_t dir_end;
    uint32_t crc;

    if (image == 0 || loaded_bytes < RAMDISK_HEADER_BYTES) {
        both_puts("ramdisk: short image\n");
        return -1;
    }

    hdr = (const struct ramdisk_header *)image;
    if (hdr->magic != RAMDISK_MAGIC) {
        both_puts("ramdisk: bad magic\n");
        return -1;
    }
    if (hdr->version != RAMDISK_VERSION) {
        both_puts("ramdisk: bad version\n");
        return -1;
    }
    if (hdr->file_count > RAMDISK_MAX_FILES) {
        both_puts("ramdisk: too many files\n");
        return -1;
    }
    if (hdr->dir_offset != RAMDISK_HEADER_BYTES) {
        both_puts("ramdisk: bad directory offset\n");
        return -1;
    }
    if (hdr->image_bytes < RAMDISK_HEADER_BYTES ||
        hdr->image_bytes > loaded_bytes ||
        hdr->image_bytes > RAMDISK_MAX_BYTES) {
        both_puts("ramdisk: bad image size\n");
        return -1;
    }

    dir_end = RAMDISK_HEADER_BYTES +
              (uint32_t)hdr->file_count * RAMDISK_DIRENT_BYTES;
    if (dir_end < RAMDISK_HEADER_BYTES || dir_end > hdr->image_bytes) {
        both_puts("ramdisk: directory overflow\n");
        return -1;
    }

    for (i = 0; i < hdr->file_count; i++) {
        const struct ramdisk_dirent *ent = dirent_at(image, i);
        uint32_t end;

        if (!name_ok(ent->name)) {
            both_puts("ramdisk: bad file name\n");
            return -1;
        }
        if (ent->offset < dir_end) {
            both_puts("ramdisk: file overlaps directory\n");
            return -1;
        }
        if (ent->length > hdr->image_bytes) {
            both_puts("ramdisk: bad file length\n");
            return -1;
        }
        end = ent->offset + ent->length;
        if (end < ent->offset || end > hdr->image_bytes) {
            both_puts("ramdisk: file extends past image\n");
            return -1;
        }
        for (j = 0; j < i; j++) {
            const struct ramdisk_dirent *prev = dirent_at(image, j);
            uint32_t prev_end = prev->offset + prev->length;
            if (name_eq(ent->name, prev->name)) {
                both_puts("ramdisk: duplicate file name\n");
                return -1;
            }
            if (ent->length != 0 && prev->length != 0 &&
                ranges_overlap(ent->offset, end, prev->offset, prev_end)) {
                both_puts("ramdisk: overlapping files\n");
                return -1;
            }
        }
        crc = crc32_ieee(image + ent->offset, ent->length);
        if (crc != ent->crc32) {
            both_puts("ramdisk: crc mismatch ");
            both_puts(ent->name);
            both_puts("\n");
            return -1;
        }
    }
    return 0;
}

static void release_owned_pages(void)
{
    uint32_t i;

    for (i = 0; i < rd_page_count; i++) {
        if (rd_pages[i] != 0)
            pmm_free((void *)rd_pages[i]);
        rd_pages[i] = 0;
    }
    rd_page_count = 0;
    rd_image = 0;
    rd_image_bytes = 0;
    rd_files = 0;
}

static int copy_to_pmm(const uint8_t *src, uint32_t bytes)
{
    uint32_t pages;
    uint32_t i;
    uint32_t copied = 0;

    pages = (bytes + (PMM_PAGE_SIZE - 1u)) / PMM_PAGE_SIZE;
    if (pages == 0 || pages > RAMDISK_MAX_PAGES)
        return -1;

    rd_page_count = 0;
    for (i = 0; i < pages; i++) {
        void *page = pmm_alloc();
        uint32_t chunk;

        if (page == 0) {
            rd_page_count = i;
            release_owned_pages();
            return -1;
        }
        rd_pages[i] = (uint32_t)page;
        rd_page_count = i + 1u;
        chunk = bytes - copied;
        if (chunk > PMM_PAGE_SIZE)
            chunk = PMM_PAGE_SIZE;
        memcpy(page, src + copied, chunk);
        if (chunk < PMM_PAGE_SIZE)
            memset((uint8_t *)page + chunk, 0, PMM_PAGE_SIZE - chunk);
        copied += chunk;
    }
    return 0;
}

static uint8_t image_byte(uint32_t off)
{
    uint32_t page = off / PMM_PAGE_SIZE;
    uint32_t inner = off % PMM_PAGE_SIZE;

    if (page >= rd_page_count || rd_pages[page] == 0)
        return 0;
    return ((const uint8_t *)rd_pages[page])[inner];
}

static void image_copy(uint32_t off, uint8_t *dst, uint32_t n)
{
    uint32_t i;
    for (i = 0; i < n; i++)
        dst[i] = image_byte(off + i);
}

static int find_file(const char *name, struct ramdisk_dirent *out)
{
    uint32_t i;
    uint8_t raw[RAMDISK_DIRENT_BYTES];

    if (!rd_ready || name == 0)
        return -1;
    for (i = 0; i < rd_files; i++) {
        image_copy(RAMDISK_HEADER_BYTES + i * RAMDISK_DIRENT_BYTES, raw,
                   RAMDISK_DIRENT_BYTES);
        memcpy(out, raw, RAMDISK_DIRENT_BYTES);
        if (name_eq(out->name, name))
            return 0;
    }
    return -1;
}

int ramdisk_init(void)
{
    const volatile struct boot_ramdisk *info =
        (const volatile struct boot_ramdisk *)BOOT_RAMDISK_ADDR;
    const uint8_t *src;
    struct ramdisk_header hdr;
    uint32_t loaded;
    uint32_t i;

    rd_ready = 0;
    rd_page_count = 0;
    rd_image_bytes = 0;
    rd_files = 0;
    rd_image = 0;
    rd_free_before = pmm_free_count();
    rd_free_after = rd_free_before;
    for (i = 0; i < RAMDISK_MAX_PAGES; i++)
        rd_pages[i] = 0;

    both_puts("ramdisk: free_before ");
    both_putu32(rd_free_before);
    both_puts("\n");

    if (info->magic != BOOT_RAMDISK_MAGIC) {
        both_puts("ramdisk: missing boot info\n");
        both_puts("ramdisk: disabled\n");
        rd_free_after = pmm_free_count();
        both_puts("ramdisk: pages 0\n");
        both_puts("ramdisk: free_after ");
        both_putu32(rd_free_after);
        both_puts("\n");
        return 0;
    }
    if (info->status != 0 || info->phys != RAMDISK_LOAD_PHYS ||
        info->bytes == 0 || info->bytes > RAMDISK_MAX_BYTES) {
        both_puts("ramdisk: stage2 load failed\n");
        both_puts("ramdisk: disabled\n");
        rd_free_after = pmm_free_count();
        both_puts("ramdisk: pages 0\n");
        both_puts("ramdisk: free_after ");
        both_putu32(rd_free_after);
        both_puts("\n");
        return 0;
    }

    src = (const uint8_t *)info->phys;
    loaded = info->bytes;
    both_puts("ramdisk: conventional ");
    both_putu32(loaded);
    both_puts(" bytes\n");

    if (validate_image(src, loaded) != 0) {
        both_puts("ramdisk: disabled\n");
        rd_free_after = pmm_free_count();
        both_puts("ramdisk: pages 0\n");
        both_puts("ramdisk: free_after ");
        both_putu32(rd_free_after);
        both_puts("\n");
        return 0;
    }

    memcpy(&hdr, src, sizeof hdr);
    if (copy_to_pmm(src, hdr.image_bytes) != 0) {
        both_puts("ramdisk: no pages for copy\n");
        both_puts("ramdisk: disabled\n");
        rd_free_after = pmm_free_count();
        both_puts("ramdisk: pages 0\n");
        both_puts("ramdisk: free_after ");
        both_putu32(rd_free_after);
        both_puts("\n");
        return 0;
    }
    rd_image = (const uint8_t *)rd_pages[0];

    /* Re-validate the high copy so a torn conventional image cannot stick. */
    for (i = 0; i < hdr.file_count; i++) {
        struct ramdisk_dirent ent;
        uint32_t crc = 0xFFFFFFFFu;
        uint32_t b;
        unsigned bit;
        uint8_t raw[RAMDISK_DIRENT_BYTES];

        image_copy(RAMDISK_HEADER_BYTES + i * RAMDISK_DIRENT_BYTES, raw,
                   RAMDISK_DIRENT_BYTES);
        memcpy(&ent, raw, sizeof ent);
        for (b = 0; b < ent.length; b++) {
            crc ^= image_byte(ent.offset + b);
            for (bit = 0; bit < 8u; bit++) {
                uint32_t mask = (uint32_t)-(int32_t)(crc & 1u);
                crc = (crc >> 1) ^ (0xEDB88320u & mask);
            }
        }
        crc ^= 0xFFFFFFFFu;
        if (crc != ent.crc32) {
            both_puts("ramdisk: crc mismatch ");
            both_puts(ent.name);
            both_puts("\n");
            release_owned_pages();
            both_puts("ramdisk: disabled\n");
            rd_free_after = pmm_free_count();
            both_puts("ramdisk: pages 0\n");
            both_puts("ramdisk: free_after ");
            both_putu32(rd_free_after);
            both_puts("\n");
            return 0;
        }
    }

    rd_image = (const uint8_t *)rd_pages[0];
    rd_image_bytes = hdr.image_bytes;
    rd_files = hdr.file_count;
    rd_ready = 1;
    rd_free_after = pmm_free_count();

    both_puts("ramdisk: files ");
    both_putu32(rd_files);
    both_puts("\n");
    both_puts("ramdisk: copied pages ");
    both_putu32(rd_page_count);
    both_puts("\n");
    both_puts("ramdisk: pages ");
    both_putu32(rd_page_count);
    both_puts("\n");
    both_puts("ramdisk: free_after ");
    both_putu32(rd_free_after);
    both_puts("\n");
    both_puts("ramdisk: ok\n");
    return 0;
}

int ramdisk_ready(void)
{
    return rd_ready;
}

uint32_t ramdisk_file_count(void)
{
    return rd_ready ? rd_files : 0;
}

uint32_t ramdisk_image_bytes(void)
{
    return rd_ready ? rd_image_bytes : 0;
}

uint32_t ramdisk_page_count(void)
{
    return rd_ready ? rd_page_count : 0;
}

uint32_t ramdisk_free_before(void)
{
    return rd_free_before;
}

uint32_t ramdisk_free_after(void)
{
    return rd_free_after;
}

int ramdisk_stat(uint32_t index, char *name_out, unsigned name_cap,
                 uint32_t *size_out)
{
    uint8_t raw[RAMDISK_DIRENT_BYTES];
    struct ramdisk_dirent ent;
    unsigned i;

    if (!rd_ready || index >= rd_files || name_out == 0 || name_cap == 0)
        return -1;
    image_copy(RAMDISK_HEADER_BYTES + index * RAMDISK_DIRENT_BYTES, raw,
               RAMDISK_DIRENT_BYTES);
    memcpy(&ent, raw, sizeof ent);
    for (i = 0; i + 1u < name_cap && i < 16u && ent.name[i]; i++)
        name_out[i] = ent.name[i];
    name_out[i] = 0;
    if (size_out)
        *size_out = ent.length;
    return 0;
}

int ramdisk_read(const char *name, char *out, unsigned cap, int *truncated)
{
    struct ramdisk_dirent ent;
    uint32_t n;
    uint32_t i;

    if (truncated)
        *truncated = 0;
    if (out && cap)
        out[0] = 0;
    if (!rd_ready)
        return -1;
    if (find_file(name, &ent) != 0)
        return -1;
    n = ent.length;
    if (cap == 0)
        return (int)n;
    if (n + 1u > cap) {
        n = cap - 1u;
        if (truncated)
            *truncated = 1;
    }
    if (n > RAMDISK_CAT_MAX) {
        n = RAMDISK_CAT_MAX;
        if (truncated)
            *truncated = 1;
    }
    for (i = 0; i < n; i++)
        out[i] = (char)image_byte(ent.offset + i);
    out[n] = 0;
    return (int)n;
}

int ramdisk_lookup(const char *name, uint32_t *index_out, uint32_t *size_out)
{
    struct ramdisk_dirent ent;
    uint32_t i;
    uint8_t raw[RAMDISK_DIRENT_BYTES];

    if (!rd_ready || name == 0)
        return -1;
    if (find_file(name, &ent) != 0)
        return -1;
    if (size_out)
        *size_out = ent.length;
    if (index_out) {
        for (i = 0; i < rd_files; i++) {
            image_copy(RAMDISK_HEADER_BYTES + i * RAMDISK_DIRENT_BYTES, raw,
                       RAMDISK_DIRENT_BYTES);
            memcpy(&ent, raw, sizeof ent);
            if (name_eq(ent.name, name)) {
                *index_out = i;
                return 0;
            }
        }
        return -1;
    }
    return 0;
}

int ramdisk_pread(uint32_t index, uint32_t offset, void *dst, uint32_t n)
{
    uint8_t raw[RAMDISK_DIRENT_BYTES];
    struct ramdisk_dirent ent;
    uint32_t i;
    uint32_t take;

    if (!rd_ready || dst == 0 || index >= rd_files)
        return -1;
    image_copy(RAMDISK_HEADER_BYTES + index * RAMDISK_DIRENT_BYTES, raw,
               RAMDISK_DIRENT_BYTES);
    memcpy(&ent, raw, sizeof ent);
    if (offset >= ent.length)
        return 0;
    take = ent.length - offset;
    if (take > n)
        take = n;
    for (i = 0; i < take; i++)
        ((uint8_t *)dst)[i] = image_byte(ent.offset + offset + i);
    return (int)take;
}
