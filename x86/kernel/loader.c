#include "loader.h"
#include "ns.h"
#include "sched.h"
#include "overlay.h"
#include "paging.h"
#include "pmm.h"
#include "power.h"
#include "ramdisk.h"
#include "serial.h"
#include "syscall.h"
#include "user_ctx.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);

#define ARG_MAX SYS_SPAWN_ARGV_MAX
#define ARG_STORE_BYTES (ARG_MAX * SYS_SPAWN_PATH_MAX)

static uint32_t map_virt[USER_CTX_LOAD_PAGES];
static uint32_t map_phys[USER_CTX_LOAD_PAGES];
static unsigned map_n;
static char arg_store[ARG_STORE_BYTES];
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

static int parse_argv_list(const char *name, char *const *argv, unsigned argc,
                           unsigned *parsed_out)
{
    unsigned i;
    unsigned n = 0;
    unsigned outc = 0;

    if (parsed_out)
        *parsed_out = 0;
    arg_store[0] = 0;
    if (argc == 0 || argv == 0 || argv[0] == 0) {
        if (parsed_out)
            *parsed_out = parse_args(name, 0);
        return 0;
    }
    if (argc > ARG_MAX)
        return -SYS_EINVAL;
    for (i = 0; i < argc; i++) {
        const char *s = argv[i] ? argv[i] : "";

        arg_ptr[outc] = arg_store + n;
        while (*s) {
            if (n + 1u >= sizeof arg_store)
                return -SYS_ENAMETOOLONG;
            arg_store[n++] = *s++;
        }
        if (n >= sizeof arg_store)
            return -SYS_ENAMETOOLONG;
        arg_store[n++] = 0;
        outc++;
    }
    arg_ptr[outc] = 0;
    if (parsed_out)
        *parsed_out = outc;
    return 0;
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

static int read_overlay_file(const char *canon, uint32_t offset, uint8_t *dst,
                             uint32_t n)
{
    int rc;

    if (canon == 0 || dst == 0)
        return -1;
    rc = overlay_pread(canon, offset, dst, n);
    if (rc < 0 || (uint32_t)rc != n)
        return -1;
    return 0;
}

static int loader_map_bytes(uint32_t size, int from_overlay, uint32_t index,
                            const char *canon, uint32_t *entry_out,
                            uint32_t *pages_out)
{
    uint8_t hdr[GBX_I386_HDR];
    uint32_t payload;
    uint32_t bss;
    uint32_t entry;
    uint32_t image;
    uint32_t pages;
    uint32_t i;
    uint32_t copied;
    int rc;

    if (size < 4u)
        return -SYS_EINVAL;
    if (from_overlay)
        rc = read_overlay_file(canon, 0, hdr, 4u);
    else
        rc = read_file(index, 0, hdr, 4u);
    if (rc != 0)
        return -SYS_EINVAL;
    if (hdr[0] != (uint8_t)GBX_I386_MAGIC0 ||
        hdr[1] != (uint8_t)GBX_I386_MAGIC1 ||
        hdr[2] != (uint8_t)GBX_I386_MAGIC2)
        return -SYS_EINVAL;
    if (hdr[3] == (uint8_t)GBX_SM83_ABI)
        return -SYS_EINVAL;
    if (size < GBX_I386_HDR)
        return -SYS_EINVAL;
    if (from_overlay)
        rc = read_overlay_file(canon, 0, hdr, GBX_I386_HDR);
    else
        rc = read_file(index, 0, hdr, GBX_I386_HDR);
    if (rc != 0)
        return -SYS_EINVAL;
    if (hdr[3] != (uint8_t)GBX_I386_ABI || hdr[4] != (uint8_t)GBX_ARCH_I386)
        return -SYS_EINVAL;
    if (hdr[5] != 0 || rd16(hdr + 6) != 0)
        return -SYS_EINVAL;

    payload = rd32(hdr + 8);
    bss = rd32(hdr + 12);
    entry = rd32(hdr + 16);
    if (payload == 0 || payload > USER_IMAGE_MAX || bss > USER_IMAGE_MAX)
        return -SYS_EINVAL;
    if (payload + bss < payload || payload + bss > USER_IMAGE_MAX)
        return -SYS_EINVAL;
    if (size > GBX_I386_HDR + USER_IMAGE_MAX)
        return -SYS_EINVAL;
    if (size != GBX_I386_HDR + payload)
        return -SYS_EINVAL;
    if (entry >= payload)
        return -SYS_EINVAL;

    image = payload + bss;
    pages = (image + (PMM_PAGE_SIZE - 1u)) / PMM_PAGE_SIZE;
    if (pages == 0 || pages + (USER_STACK_BYTES / PMM_PAGE_SIZE) > USER_CTX_LOAD_PAGES)
        return -SYS_EINVAL;

    for (i = 0; i < pages; i++) {
        if (add_page(USER_IMAGE_BASE + i * PMM_PAGE_SIZE) != 0) {
            release_maps();
            return -SYS_ENOMEM;
        }
    }
    for (i = 0; i < USER_STACK_BYTES / PMM_PAGE_SIZE; i++) {
        if (add_page(USER_STACK_BASE + i * PMM_PAGE_SIZE) != 0) {
            release_maps();
            return -SYS_ENOMEM;
        }
    }

    copied = 0;
    while (copied < payload) {
        uint32_t chunk = payload - copied;
        uint8_t *dst = phys_of(USER_IMAGE_BASE + copied);
        if (dst == 0) {
            release_maps();
            return -SYS_EFAULT;
        }
        if (chunk > PMM_PAGE_SIZE - ((USER_IMAGE_BASE + copied) & (PMM_PAGE_SIZE - 1u)))
            chunk = PMM_PAGE_SIZE - ((USER_IMAGE_BASE + copied) & (PMM_PAGE_SIZE - 1u));
        if (from_overlay)
            rc = read_overlay_file(canon, GBX_I386_HDR + copied, dst, chunk);
        else
            rc = read_file(index, GBX_I386_HDR + copied, dst, chunk);
        if (rc != 0) {
            release_maps();
            return -SYS_EINVAL;
        }
        copied += chunk;
    }

    if (entry_out)
        *entry_out = entry;
    if (pages_out)
        *pages_out = pages;
    return 0;
}

static int loader_map_image(const char *name, uint32_t *entry_out, uint32_t *pages_out)
{
    uint32_t index;
    uint32_t size;

    map_n = 0;
    if (name == 0 || name[0] == 0)
        return -SYS_EINVAL;
    if (!ramdisk_ready())
        return -SYS_ENOENT;
    if (ramdisk_lookup(name, &index, &size) != 0)
        return -SYS_ENOENT;
    return loader_map_bytes(size, 0, index, 0, entry_out, pages_out);
}

static int loader_map_spawn(const char *canon, uint32_t *entry_out,
                            uint32_t *pages_out)
{
    uint32_t index;
    uint32_t size;

    map_n = 0;
    if (canon == 0 || canon[0] == 0)
        return -SYS_EINVAL;
    if (!ramdisk_ready())
        return -SYS_ENOENT;
    /* ns_file maps a renamed factory directory back to the packed
     * path and returns 0xFFFFFFFF for a live overlay image. */
    if (ns_file(canon, &index, &size) != 0)
        return -SYS_ENOENT;
    if (index == 0xFFFFFFFFu)
        return loader_map_bytes(size, 1, 0, canon, entry_out, pages_out);
    return loader_map_bytes(size, 0, index, 0, entry_out, pages_out);
}

int loader_spawn(const char *name, char *const *argv, unsigned argc, int *pid_out)
{
    char packed[NS_NAME_MAX + 1u];
    char image[NS_PATH_MAX];
    const char *base;
    uint32_t parent;
    uint32_t entry;
    uint32_t pages;
    unsigned parsed;
    uint32_t esp;
    int rc;
    int pid;

    if (pid_out)
        *pid_out = 0;
    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    parent = user_proc_current_pid();
    if (parent < 2u)
        return -SYS_EPERM;
    if (user_proc_held_count() >= (int)USER_PROC_SLOTS)
        return -SYS_EAGAIN;

    rc = ns_spawn(user_cwd(), name, packed, image);
    if (rc != 0)
        return -rc;
    base = packed;
    if (base[0] == 0 || image[0] == 0)
        return -SYS_EINVAL;

    if (user_ctx_detach_current() != 0)
        return -SYS_EPERM;

    rc = loader_map_spawn(image, &entry, &pages);
    if (rc != 0) {
        user_ctx_attach_pid(parent);
        return rc;
    }

    rc = parse_argv_list(base, argv, argc, &parsed);
    if (rc != 0 || build_stack(parsed, &esp) != 0) {
        release_maps();
        user_ctx_attach_pid(parent);
        return rc != 0 ? rc : -SYS_EINVAL;
    }

    if (user_ctx_bind_child(map_virt, map_phys, map_n,
                            USER_IMAGE_BASE, pages * PMM_PAGE_SIZE,
                            USER_STACK_BASE, USER_STACK_BYTES, parent) != 0) {
        release_maps();
        user_ctx_attach_pid(parent);
        return -SYS_EAGAIN;
    }
    map_n = 0;
    pid = (int)user_ident_pid();
    (void)user_proc_set_name(base);

    if (user_ctx_set_entry(USER_IMAGE_BASE + entry) != 0 ||
        user_ctx_set_stack(esp) != 0) {
        user_ctx_cleanup();
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        user_ctx_attach_pid(parent);
        return -SYS_EINVAL;
    }

    if (user_ctx_detach_current() != 0 || user_ctx_attach_pid(parent) != 0)
        return -SYS_EPERM;
    if (pid_out)
        *pid_out = pid;
    return 0;
}

int loader_wait(int pid, int *status_out)
{
    if (sched_active())
        return sched_wait_child(pid, status_out);

    uint32_t parent;
    int state;
    int status;
    uint32_t gen;
    int rc;

    if (status_out)
        *status_out = 0;
    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    if (pid < 2)
        return -SYS_ECHILD;
    parent = user_proc_current_pid();
    state = user_proc_child_state(parent, (uint32_t)pid);
    if (state == 0)
        return -SYS_ECHILD;
    gen = user_proc_child_generation(parent, (uint32_t)pid);

    if (state == USER_IDENT_EXITED || state == USER_IDENT_FAULTED) {
        status = user_proc_child_status(parent, (uint32_t)pid);
        /* Faulted children skip SYS_EXIT; reap any READY descendants. */
        user_proc_reap_children((uint32_t)pid);
        if (user_ctx_load_pid(parent) != 0)
            return -SYS_EPERM;
        if (user_ctx_remap_keep() != 0)
            return -SYS_EPERM;
        if (user_ident_collect((uint32_t)pid, gen) != 0)
            return -SYS_ECHILD;
        if (status_out)
            *status_out = status;
        return 0;
    }
    if (state != USER_IDENT_READY)
        return -SYS_ECHILD;

    if (user_ctx_detach_current() != 0)
        return -SYS_EPERM;
    if (user_ctx_attach_pid((uint32_t)pid) != 0) {
        user_ctx_attach_pid(parent);
        return -SYS_ECHILD;
    }

    rc = user_ctx_run_public();
    status = user_ident_exit_status();
    if (rc != USER_CTX_EXIT && rc != USER_CTX_FAULT)
        status = USER_IDENT_STATUS_FAULT;

    /* Child is a zombie; restore the parent before collect. */
    if (user_ctx_load_pid(parent) != 0)
        return -SYS_EPERM;
    if (user_ctx_remap_keep() != 0)
        return -SYS_EPERM;
    /* A faulted child never ran SYS_EXIT, so unwaited READY
     * descendants would otherwise keep their pages and slots. */
    user_proc_reap_children((uint32_t)pid);
    if (user_ctx_load_pid(parent) != 0)
        return -SYS_EPERM;
    if (user_ctx_remap_keep() != 0)
        return -SYS_EPERM;
    if (user_ident_collect((uint32_t)pid, gen) != 0)
        return -SYS_ECHILD;
    if (status_out)
        *status_out = status;
    return 0;
}

static int loader_start_gsh(int require_pid2)
{
    uint32_t index;
    uint32_t size;
    uint32_t entry;
    uint32_t pages;
    uint32_t esp;
    unsigned argc;
    int rc;
    int status;

    if (require_pid2)
        both_puts("gsh: boot PID 2\n");
    else
        both_puts("gsh: relaunch\n");
    both_puts("gsh: free_before ");
    both_putu32(pmm_free_count());
    both_puts("\n");
    if (!ramdisk_ready()) {
        both_puts("gsh: ramdisk unavailable\n");
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    if (ramdisk_lookup("gsh", &index, &size) != 0) {
        both_puts("gsh: missing\n");
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    (void)index;
    (void)size;

    map_n = 0;
    rc = loader_map_image("gsh", &entry, &pages);
    if (rc != 0) {
        both_puts("gsh: load failed\n");
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    argc = parse_args("gsh", 0);
    if (build_stack(argc, &esp) != 0) {
        both_puts("gsh: load failed\n");
        release_maps();
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    if (user_ctx_bind_loaded(map_virt, map_phys, map_n,
                             USER_IMAGE_BASE, pages * PMM_PAGE_SIZE,
                             USER_STACK_BASE, USER_STACK_BYTES) != 0) {
        both_puts("gsh: load failed\n");
        release_maps();
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    map_n = 0;
    (void)user_proc_set_name("gsh");
    /* C-009c: the session shell starts in /home, as on the Game Boy.
     * The kernel fallback shell and its `run` children keep /. */
    (void)user_cwd_set("/home");
    if (require_pid2 && user_ident_pid() != 2u) {
        both_puts("gsh: load failed\n");
        user_ctx_cleanup();
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }
    power_set_gsh_pid(user_ident_pid());
    if (user_ctx_set_entry(USER_IMAGE_BASE + entry) != 0 ||
        user_ctx_set_stack(esp) != 0) {
        both_puts("gsh: load failed\n");
        user_ctx_cleanup();
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        power_clear_gsh_pid();
        both_puts("gsh: fallback to kernel shell\n");
        return -1;
    }

    rc = user_ctx_run_public();
    status = user_ident_exit_status();
    if (rc == USER_CTX_FAULT) {
        both_puts("gsh: faulted\n");
    } else if (rc == USER_CTX_EXIT) {
        both_puts("gsh: exit status ");
        both_putu32((uint32_t)status);
        both_puts("\n");
    } else {
        both_puts("gsh: run failed\n");
    }
    if (user_ident_held())
        user_proc_reap_children(user_ident_pid());
    if (user_ctx_cleanup() != 0 ||
        (user_ident_held() &&
         user_ident_collect(user_ident_pid(), user_ident_generation()) != 0)) {
        both_puts("gsh: cleanup failed\n");
    }
    power_clear_gsh_pid();
    both_puts("gsh: fallback to kernel shell\n");
    both_puts("gsh: free_after ");
    both_putu32(pmm_free_count());
    both_puts("\n");
    return 0;
}

int loader_boot_gsh(void)
{
    return loader_start_gsh(1);
}

int loader_relaunch_gsh(void)
{
    return loader_start_gsh(0);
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
    (void)user_proc_set_name(name);
    if (name[0] == 'g' && name[1] == 's' && name[2] == 'h' && name[3] == 0)
        power_set_gsh_pid(user_ident_pid());

    if (user_ctx_set_entry(USER_IMAGE_BASE + entry) != 0 ||
        user_ctx_set_stack(esp) != 0) {
        both_puts("loader: bad entry or stack\n");
        user_ctx_cleanup();
        if (user_ident_held())
            user_ident_collect(user_ident_pid(), user_ident_generation());
        power_clear_gsh_pid();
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
    if (user_ident_held())
        user_proc_reap_children(user_ident_pid());
    if (user_ctx_cleanup() != 0 ||
        (user_ident_held() &&
         user_ident_collect(user_ident_pid(), user_ident_generation()) != 0)) {
        both_puts("loader: cleanup failed\n");
    }
    power_clear_gsh_pid();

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
