#include "loader.h"
#include "paging.h"
#include "pmm.h"
#include "ramdisk.h"
#include "serial.h"
#include "user_ctx.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);

#define ARG_MAX 8u

static uint32_t map_virt[USER_CTX_LOAD_PAGES];
static uint32_t map_phys[USER_CTX_LOAD_PAGES];
static unsigned map_n;
static char arg_store[72];
static char *arg_ptr[ARG_MAX + 1u];

static void both_puts(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void both_putu32(uint32_t value)
{
    char tmp[11];
    char out[11];
    unsigned n = 0;
    unsigned i;

    if (value == 0) {
        both_puts("0");
        return;
    }
    while (value != 0) {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    out[n] = 0;
    both_puts(out);
}

static uint16_t rd16(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void release_maps(void)
{
    unsigned i;

    for (i = 0; i < map_n; i++) {
        if (map_virt[i] != 0)
            paging_unmap_user(map_virt[i]);
        if (map_phys[i] != 0)
            pmm_free((void *)(uintptr_t)map_phys[i]);
        map_virt[i] = 0;
        map_phys[i] = 0;
    }
    map_n = 0;
}

static uint8_t *phys_of(uint32_t user)
{
    unsigned i;
    uint32_t page = user & ~(PMM_PAGE_SIZE - 1u);

    for (i = 0; i < map_n; i++) {
        if (map_virt[i] == page)
            return (uint8_t *)(uintptr_t)map_phys[i] + (user - page);
    }
    return 0;
}

static int add_page(uint32_t virt)
{
    void *page;

    if (map_n >= USER_CTX_LOAD_PAGES)
        return -1;
    page = pmm_alloc();
    if (page == 0)
        return -1;
    memset(page, 0, PMM_PAGE_SIZE);
    if (paging_map_user(virt, (uint32_t)(uintptr_t)page) != 0) {
        pmm_free(page);
        return -1;
    }
    map_virt[map_n] = virt;
    map_phys[map_n] = (uint32_t)(uintptr_t)page;
    map_n++;
    return 0;
}

static unsigned parse_args(const char *name, const char *args)
{
    unsigned argc = 0;
    unsigned n = 0;
    const char *s;

    arg_store[n] = 0;
    s = name;
    arg_ptr[argc] = arg_store + n;
    while (*s && n + 1u < sizeof arg_store) {
        arg_store[n++] = *s++;
    }
    arg_store[n++] = 0;
    argc++;

    if (args) {
        while (*args == ' ')
            args++;
        while (*args && argc < ARG_MAX) {
            arg_ptr[argc] = arg_store + n;
            while (*args && *args != ' ' && n + 1u < sizeof arg_store)
                arg_store[n++] = *args++;
            arg_store[n++] = 0;
            argc++;
            while (*args == ' ')
                args++;
        }
    }
    arg_ptr[argc] = 0;
    return argc;
}

static int copy_user_bytes(uint32_t user, const void *src, uint32_t n)
{
    const uint8_t *s = (const uint8_t *)src;
    uint32_t i;

    for (i = 0; i < n; i++) {
        uint8_t *dst = phys_of(user + i);
        if (dst == 0)
            return -1;
        *dst = s[i];
    }
    return 0;
}

static int build_stack(unsigned argc, uint32_t *esp_out)
{
    uint32_t sp;
    uint32_t str_addr[ARG_MAX];
    unsigned i;
    unsigned len;
    uint32_t words;
    uint32_t frame;

    sp = USER_STACK_BASE + USER_STACK_BYTES;
    for (i = 0; i < argc; i++) {
        len = 0;
        while (arg_ptr[i][len])
            len++;
        len++;
        if (sp < USER_STACK_BASE + len)
            return -1;
        sp -= len;
        if (copy_user_bytes(sp, arg_ptr[i], len) != 0)
            return -1;
        str_addr[i] = sp;
    }

    words = 1u + argc + 1u; /* argc, argv[0..argc-1], NULL */
    frame = words * 4u;
    sp &= ~3u;
    if (sp < USER_STACK_BASE + frame)
        return -1;
    sp -= frame;
    sp &= ~0xFu;
    if (sp <= USER_STACK_BASE)
        return -1;

    {
        uint32_t argc32 = argc;
        if (copy_user_bytes(sp, &argc32, 4u) != 0)
            return -1;
    }
    for (i = 0; i < argc; i++) {
        if (copy_user_bytes(sp + 4u + i * 4u, &str_addr[i], 4u) != 0)
            return -1;
    }
    {
        uint32_t zero = 0;
        if (copy_user_bytes(sp + 4u + argc * 4u, &zero, 4u) != 0)
            return -1;
    }
    *esp_out = sp;
    return 0;
}

static int read_file(uint32_t index, uint32_t offset, uint8_t *dst, uint32_t n)
{
    uint32_t got = 0;

    while (got < n) {
        int rc = ramdisk_pread(index, offset + got, dst + got, n - got);
        if (rc <= 0)
            return -1;
        got += (uint32_t)rc;
    }
    return 0;
}

int loader_run(const char *name, const char *args)
{
    uint32_t free_before;
    uint32_t index;
    uint32_t size;
    uint8_t hdr[GBX_I386_HDR];
    uint32_t payload;
    uint32_t bss;
    uint32_t entry;
    uint32_t image;
    uint32_t pages;
    uint32_t i;
    uint32_t copied;
    uint32_t argc;
    uint32_t esp;
    int rc;
    int status;

    free_before = pmm_free_count();
    both_puts("loader: free_before ");
    both_putu32(free_before);
    both_puts("\n");

    map_n = 0;
    if (name == 0 || name[0] == 0) {
        both_puts("loader: missing name\n");
        goto done_reject;
    }
    if (!ramdisk_ready()) {
        both_puts("loader: ramdisk unavailable\n");
        goto done_reject;
    }
    if (ramdisk_lookup(name, &index, &size) != 0) {
        both_puts("loader: not found\n");
        goto done_reject;
    }
    if (size < 4u) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (read_file(index, 0, hdr, 4u) != 0) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (hdr[0] != (uint8_t)GBX_I386_MAGIC0 ||
        hdr[1] != (uint8_t)GBX_I386_MAGIC1 ||
        hdr[2] != (uint8_t)GBX_I386_MAGIC2) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (size < 4u) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (hdr[3] == (uint8_t)GBX_SM83_ABI) {
        both_puts("loader: SM83 GBX rejected\n");
        goto done_reject;
    }
    if (size < GBX_I386_HDR) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (read_file(index, 0, hdr, GBX_I386_HDR) != 0) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (hdr[3] != (uint8_t)GBX_I386_ABI || hdr[4] != (uint8_t)GBX_ARCH_I386) {
        both_puts("loader: wrong architecture\n");
        goto done_reject;
    }
    if (hdr[5] != 0 || rd16(hdr + 6) != 0) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }

    payload = rd32(hdr + 8);
    bss = rd32(hdr + 12);
    entry = rd32(hdr + 16);
    if (payload == 0 || payload > USER_IMAGE_MAX || bss > USER_IMAGE_MAX) {
        both_puts("loader: oversized\n");
        goto done_reject;
    }
    if (payload + bss < payload || payload + bss > USER_IMAGE_MAX) {
        both_puts("loader: oversized\n");
        goto done_reject;
    }
    if (size > GBX_I386_HDR + USER_IMAGE_MAX) {
        both_puts("loader: oversized\n");
        goto done_reject;
    }
    if (size != GBX_I386_HDR + payload) {
        both_puts("loader: bad header\n");
        goto done_reject;
    }
    if (entry >= payload) {
        both_puts("loader: bad entry\n");
        goto done_reject;
    }

    image = payload + bss;
    pages = (image + (PMM_PAGE_SIZE - 1u)) / PMM_PAGE_SIZE;
    if (pages == 0 || pages + (USER_STACK_BYTES / PMM_PAGE_SIZE) > USER_CTX_LOAD_PAGES) {
        both_puts("loader: oversized\n");
        goto done_reject;
    }

    for (i = 0; i < pages; i++) {
        if (add_page(USER_IMAGE_BASE + i * PMM_PAGE_SIZE) != 0) {
            both_puts("loader: no memory\n");
            release_maps();
            goto done_reject;
        }
    }
    for (i = 0; i < USER_STACK_BYTES / PMM_PAGE_SIZE; i++) {
        if (add_page(USER_STACK_BASE + i * PMM_PAGE_SIZE) != 0) {
            both_puts("loader: no memory\n");
            release_maps();
            goto done_reject;
        }
    }

    copied = 0;
    while (copied < payload) {
        uint32_t chunk = payload - copied;
        uint8_t *dst = phys_of(USER_IMAGE_BASE + copied);
        if (dst == 0) {
            both_puts("loader: map failed\n");
            release_maps();
            goto done_reject;
        }
        if (chunk > PMM_PAGE_SIZE - ((USER_IMAGE_BASE + copied) & (PMM_PAGE_SIZE - 1u)))
            chunk = PMM_PAGE_SIZE - ((USER_IMAGE_BASE + copied) & (PMM_PAGE_SIZE - 1u));
        if (read_file(index, GBX_I386_HDR + copied, dst, chunk) != 0) {
            both_puts("loader: read failed\n");
            release_maps();
            goto done_reject;
        }
        copied += chunk;
    }
    /* BSS and page padding were zeroed at allocation. */

    argc = parse_args(name, args);
    if (build_stack((unsigned)argc, &esp) != 0) {
        both_puts("loader: stack setup failed\n");
        release_maps();
        goto done_reject;
    }

    if (user_ctx_bind_loaded(map_virt, map_phys, map_n,
                             USER_IMAGE_BASE, pages * PMM_PAGE_SIZE,
                             USER_STACK_BASE, USER_STACK_BYTES) != 0) {
        both_puts("loader: identity busy\n");
        release_maps();
        goto done_reject;
    }
    map_n = 0; /* context now owns the pages */

    if (user_ctx_set_entry(USER_IMAGE_BASE + entry) != 0 ||
        user_ctx_set_stack(esp) != 0) {
        both_puts("loader: bad entry or stack\n");
        user_ctx_cleanup();
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        goto done_reject;
    }

    both_puts("loader: entering ");
    both_puts(name);
    both_puts("\n");
    rc = user_ctx_run_public();
    status = user_ident_exit_status();
    if (rc == USER_CTX_FAULT) {
        both_puts("loader: fault recovered\n");
    } else if (rc == USER_CTX_EXIT) {
        both_puts("loader: exit status ");
        both_putu32((uint32_t)status);
        both_puts("\n");
    } else {
        both_puts("loader: run failed\n");
    }
    if (user_ctx_cleanup() != 0 ||
        (user_ident_held() &&
         user_ident_collect(user_ident_pid(), user_ident_generation()) != 0)) {
        both_puts("loader: cleanup failed\n");
    }

    both_puts("loader: free_after ");
    both_putu32(pmm_free_count());
    both_puts("\n");
    return rc == USER_CTX_EXIT || rc == USER_CTX_FAULT ? 0 : -1;

done_reject:
    both_puts("loader: free_after ");
    both_putu32(pmm_free_count());
    both_puts("\n");
    return -1;
}
