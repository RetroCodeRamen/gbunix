#include "overlay.h"
#include "ns.h"
#include "pmm.h"
#include "ramdisk.h"
#include "syscall.h"
#include "user_ctx.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);
int memcmp(const void *a, const void *b, size_t n);

#define OV_MAX_PAGES (OV_MAX_DATA / PMM_PAGE_SIZE)
#define OV_NO_PAGE   0xFFFFu

struct ov_ent {
    uint8_t used;
    uint8_t kind;
    uint8_t orphan;
    uint16_t first;
    uint32_t size;
    char path[OV_PATH_MAX];
};

struct ov_page {
    uint32_t phys;
    uint16_t next;
    uint16_t used;
};

static struct ov_ent ents[OV_MAX_ENTRIES];
static struct ov_page pages[OV_MAX_PAGES];
static uint32_t ov_used;
static uint32_t ov_data;
static uint32_t ov_pages;
static uint32_t ov_changes;
static int ov_ready;

/* Same-parent factory directory bindings. Empty bind keeps the packed name. */
#define OV_FACTORY_DIRS 4
static const char *const factory_orig[OV_FACTORY_DIRS] = {
    "/usr", "/usr/bin", "/usr/local", "/usr/local/bin"
};
static char factory_bind[OV_FACTORY_DIRS][OV_NAME_MAX + 1u];

static int names_eq(const char *a, const char *b)
{
    if (a == 0 || b == 0)
        return 0;
    while (*a && *b) {
        if (*a != *b)
            return 0;
        a++;
        b++;
    }
    return *a == 0 && *b == 0;
}

static unsigned slen(const char *s)
{
    unsigned n = 0;

    if (s == 0)
        return 0;
    while (s[n])
        n++;
    return n;
}

static int copy_str(char *dst, unsigned cap, const char *src)
{
    unsigned n = 0;

    if (dst == 0 || cap == 0 || src == 0)
        return SYS_EINVAL;
    while (src[n]) {
        if (n + 1u >= cap)
            return SYS_ENAMETOOLONG;
        dst[n] = src[n];
        n++;
    }
    dst[n] = 0;
    return 0;
}

static const char *base_of(const char *canon)
{
    const char *base = canon;

    if (canon == 0)
        return 0;
    while (*canon) {
        if (*canon == '/')
            base = canon + 1;
        canon++;
    }
    return base;
}

static int parent_of(const char *canon, char *out)
{
    unsigned n;

    if (canon == 0 || canon[0] != '/' || names_eq(canon, "/"))
        return SYS_EINVAL;
    n = slen(canon);
    while (n > 1u && canon[n - 1u] != '/')
        n--;
    if (n > 1u)
        n--;
    if (n == 0)
        n = 1u;
    if (n + 1u > OV_PATH_MAX)
        return SYS_ENAMETOOLONG;
    memcpy(out, canon, n);
    out[n] = 0;
    if (out[0] != '/') {
        out[0] = '/';
        out[1] = 0;
    }
    return 0;
}

static int name_ok(const char *name)
{
    unsigned n = 0;

    if (name == 0 || name[0] == 0)
        return 0;
    if (names_eq(name, ".") || names_eq(name, ".."))
        return 0;
    while (name[n]) {
        unsigned char ch = (unsigned char)name[n];

        if (ch < 33u || ch > 126u || ch == '/' || ch == '\\')
            return 0;
        n++;
        if (n > OV_NAME_MAX)
            return 0;
    }
    return n > 0;
}

static int find_ent(const char *canon)
{
    unsigned i;

    if (canon == 0)
        return -1;
    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        if (ents[i].used && !ents[i].orphan && names_eq(ents[i].path, canon))
            return (int)i;
    }
    return -1;
}

static int alloc_ent(void)
{
    unsigned i;

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        if (!ents[i].used)
            return (int)i;
    }
    return -SYS_ENOSPC;
}

static uint32_t free_entries(void)
{
    return OV_MAX_ENTRIES - ov_used;
}

static int alloc_page(void)
{
    unsigned i;
    void *phys;

    for (i = 0; i < OV_MAX_PAGES; i++) {
        if (pages[i].used)
            continue;
        phys = pmm_alloc();
        if (phys == 0)
            return -SYS_ENOSPC;
        pages[i].phys = (uint32_t)(uintptr_t)phys;
        pages[i].next = OV_NO_PAGE;
        pages[i].used = 1;
        memset(phys, 0, PMM_PAGE_SIZE);
        ov_pages++;
        return (int)i;
    }
    return -SYS_ENOSPC;
}

static void free_page_chain(uint16_t first)
{
    while (first != OV_NO_PAGE && first < OV_MAX_PAGES) {
        uint16_t next = pages[first].next;

        if (pages[first].used) {
            if (pages[first].phys != 0)
                (void)pmm_free((void *)(uintptr_t)pages[first].phys);
            pages[first].phys = 0;
            pages[first].next = OV_NO_PAGE;
            pages[first].used = 0;
            if (ov_pages > 0)
                ov_pages--;
        }
        first = next;
    }
}

static uint8_t *page_ptr(uint16_t idx)
{
    if (idx >= OV_MAX_PAGES || !pages[idx].used || pages[idx].phys == 0)
        return 0;
    return (uint8_t *)(uintptr_t)pages[idx].phys;
}

static int ensure_pages(struct ov_ent *e, uint32_t need)
{
    uint32_t have = 0;
    uint16_t last = OV_NO_PAGE;
    uint16_t cur;

    if (e == 0)
        return SYS_EINVAL;
    if (need == 0)
        return 0;
    cur = e->first;
    while (cur != OV_NO_PAGE) {
        have += PMM_PAGE_SIZE;
        last = cur;
        cur = pages[cur].next;
    }
    {
        uint16_t orig_last = last;
        uint16_t orig_first = e->first;

        while (have < need) {
            int pg = alloc_page();

            if (pg < 0) {
                uint16_t extra;

                if (orig_last != OV_NO_PAGE) {
                    extra = pages[orig_last].next;
                    pages[orig_last].next = OV_NO_PAGE;
                } else {
                    extra = e->first;
                    e->first = orig_first;
                }
                if (extra != OV_NO_PAGE)
                    free_page_chain(extra);
                return -pg;
            }
            if (e->first == OV_NO_PAGE)
                e->first = (uint16_t)pg;
            else
                pages[last].next = (uint16_t)pg;
            last = (uint16_t)pg;
            have += PMM_PAGE_SIZE;
        }
    }
    return 0;
}

static int slot_rw(int slot, uint32_t offset, void *buf, uint32_t n, int writing)
{
    struct ov_ent *e;
    uint32_t done = 0;

    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used ||
        ents[slot].kind != OV_FILE)
        return -1;
    e = &ents[slot];
    if (writing && !e->orphan)
        ov_changes++;
    while (done < n) {
        uint32_t pos = offset + done;
        uint32_t page_i = pos / PMM_PAGE_SIZE;
        uint32_t page_off = pos % PMM_PAGE_SIZE;
        uint32_t chunk = PMM_PAGE_SIZE - page_off;
        uint16_t cur = e->first;
        uint32_t walk = 0;
        uint8_t *p;

        if (chunk > n - done)
            chunk = n - done;
        while (cur != OV_NO_PAGE && walk < page_i) {
            cur = pages[cur].next;
            walk++;
        }
        p = page_ptr(cur);
        if (p == 0)
            return -1;
        if (writing)
            memcpy(p + page_off, (const uint8_t *)buf + done, chunk);
        else
            memcpy((uint8_t *)buf + done, p + page_off, chunk);
        done += chunk;
    }
    return (int)done;
}

static int factory_index_of(const char *orig)
{
    unsigned i;

    if (orig == 0)
        return -1;
    for (i = 0; i < OV_FACTORY_DIRS; i++) {
        if (names_eq(orig, factory_orig[i]))
            return (int)i;
    }
    return -1;
}

static const char *factory_base(int idx)
{
    const char *p;
    const char *base;

    if (idx < 0 || idx >= OV_FACTORY_DIRS)
        return 0;
    if (factory_bind[idx][0])
        return factory_bind[idx];
    p = factory_orig[idx];
    base = p;
    while (*p) {
        if (*p == '/')
            base = p + 1;
        p++;
    }
    return base;
}

static int factory_parent_index(int idx)
{
    if (idx == 1 || idx == 2)
        return 0;
    if (idx == 3)
        return 2;
    return -1;
}

static int factory_current_path(int idx, char *out)
{
    char parent[OV_PATH_MAX];
    const char *base;
    unsigned n;
    unsigned i;
    int pidx;

    if (idx < 0 || idx >= OV_FACTORY_DIRS || out == 0)
        return -1;
    pidx = factory_parent_index(idx);
    if (pidx < 0) {
        parent[0] = '/';
        parent[1] = 0;
    } else if (factory_current_path(pidx, parent) != 0) {
        return -1;
    }
    base = factory_base(idx);
    if (base == 0)
        return -1;
    n = slen(parent);
    if (!(n == 1u && parent[0] == '/')) {
        if (n + 1u >= OV_PATH_MAX)
            return -1;
        parent[n++] = '/';
    }
    i = 0;
    while (base[i]) {
        if (n + 1u >= OV_PATH_MAX)
            return -1;
        parent[n++] = base[i++];
    }
    parent[n] = 0;
    return copy_str(out, OV_PATH_MAX, parent);
}

static int prefix_under(const char *path, const char *dir)
{
    unsigned n = 0;

    if (path == 0 || dir == 0)
        return 0;
    while (dir[n]) {
        if (path[n] != dir[n])
            return 0;
        n++;
    }
    return path[n] == 0 || path[n] == '/';
}

static int factory_hidden_idx(int idx)
{
    char current[OV_PATH_MAX];
    int pidx;
    int slot;

    if (idx < 0 || idx >= OV_FACTORY_DIRS)
        return 1;
    pidx = factory_parent_index(idx);
    if (pidx >= 0 && factory_hidden_idx(pidx))
        return 1;
    if (factory_current_path(idx, current) != 0)
        return 1;
    slot = find_ent(current);
    if (slot >= 0) {
        if (ents[slot].kind == OV_WHITEOUT)
            return 1;
        return ents[slot].kind != OV_DIR;
    }
    if (factory_bind[idx][0])
        return 1;
    slot = find_ent(factory_orig[idx]);
    if (slot >= 0 && ents[slot].kind == OV_WHITEOUT)
        return 1;
    return 0;
}

int overlay_map_factory(const char *visible, char *mapped, unsigned cap)
{
    int best = -1;
    unsigned best_n = 0;
    unsigned i;
    char current[OV_PATH_MAX];

    if (visible == 0 || mapped == 0 || cap == 0)
        return -1;
    if (!ov_ready) {
        return copy_str(mapped, cap, visible) == 0 ? 0 : -1;
    }
    /* A renamed or hidden factory directory keeps its identity at the
     * live name. The original path must stop resolving, including
     * children. Check that before an ancestor such as /usr can remap
     * /usr/local/... back onto the packed factory tree. */
    for (i = 0; i < OV_FACTORY_DIRS; i++) {
        if (factory_current_path((int)i, current) != 0)
            continue;
        if (prefix_under(visible, factory_orig[i]) &&
            (factory_hidden_idx((int)i) || !names_eq(current, factory_orig[i])))
            return -1;
        if (prefix_under(visible, current) && factory_hidden_idx((int)i))
            return -1;
    }
    for (i = 0; i < OV_FACTORY_DIRS; i++) {
        unsigned n;

        if (factory_hidden_idx((int)i))
            continue;
        if (factory_current_path((int)i, current) != 0)
            continue;
        if (!prefix_under(visible, current))
            continue;
        n = slen(current);
        if (n >= best_n) {
            best = (int)i;
            best_n = n;
        }
    }
    if (best >= 0) {
        unsigned rest = slen(visible) - best_n;

        if (slen(factory_orig[best]) + rest + 1u > cap)
            return -1;
        memcpy(mapped, factory_orig[best], slen(factory_orig[best]));
        memcpy(mapped + slen(factory_orig[best]), visible + best_n, rest + 1u);
        return 0;
    }
    return copy_str(mapped, cap, visible) == 0 ? 0 : -1;
}

int overlay_factory_current(const char *orig, char *out, unsigned cap)
{
    int idx = factory_index_of(orig);
    char current[OV_PATH_MAX];

    if (idx < 0 || factory_hidden_idx(idx))
        return -1;
    if (factory_current_path(idx, current) != 0)
        return -1;
    return copy_str(out, cap, current) == 0 ? 0 : -1;
}

int overlay_factory_visible(const char *orig)
{
    int idx = factory_index_of(orig);

    return idx >= 0 && !factory_hidden_idx(idx);
}

static int ramdisk_size_of(const char *canon, uint32_t *index_out,
                           uint32_t *size_out)
{
    char mapped[OV_PATH_MAX];

    if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
        return -1;
    return ns_ramdisk_file(mapped, index_out, size_out);
}

static int packed_kind(const char *canon)
{
    char mapped[OV_PATH_MAX];

    if (names_eq(canon, "/") || names_eq(canon, "/home") ||
        names_eq(canon, "/etc"))
        return ns_ramdisk_kind(canon);
    if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
        return NS_MISSING;
    return ns_ramdisk_kind(mapped);
}

/* True when canon names a packed ramdisk object that a whiteout must
 * keep hidden after the overlay entry at canon goes away. packed_kind()
 * alone misses one case: a user file created over a whited-out factory
 * directory (rmdir /usr/local/bin; copy x /usr/local/bin) makes
 * factory_hidden_idx() report the directory hidden, so the mapping
 * fails. The factory directory still owns that live name, so removing
 * the file must leave a whiteout, not silently re-expose the factory. */
static int packed_name(const char *canon)
{
    char current[OV_PATH_MAX];
    int kind = packed_kind(canon);
    int idx;
    int pidx;
    int slot;

    if (kind == NS_FILE || kind == NS_DIR)
        return 1;
    idx = factory_index_of(canon);
    if (idx < 0)
        return 0;
    pidx = factory_parent_index(idx);
    if (pidx >= 0 && factory_hidden_idx(pidx))
        return 0;
    if (factory_current_path(idx, current) != 0 || !names_eq(current, canon))
        return 0;
    slot = find_ent(canon);
    return slot >= 0 && !ents[slot].orphan && ents[slot].kind == OV_FILE;
}

static int synth_dir(const char *canon)
{
    return packed_kind(canon) == NS_DIR;
}

static int parent_is_dir(const char *canon)
{
    char parent[OV_PATH_MAX];
    int slot;
    int rc;

    rc = parent_of(canon, parent);
    if (rc != 0)
        return 0;
    slot = find_ent(parent);
    if (slot >= 0) {
        if (ents[slot].kind == OV_WHITEOUT)
            return 0;
        return ents[slot].kind == OV_DIR;
    }
    return synth_dir(parent);
}

static int visible_kind_base(const char *canon)
{
    int slot = find_ent(canon);

    if (slot >= 0) {
        if (ents[slot].kind == OV_WHITEOUT)
            return OV_NONE;
        return ents[slot].kind;
    }
    if (packed_kind(canon) == NS_DIR)
        return OV_DIR;
    if (packed_kind(canon) == NS_FILE)
        return OV_FILE;
    return OV_NONE;
}

static int copy_up(const char *canon)
{
    uint32_t index = 0;
    uint32_t size = 0;
    int slot;
    uint32_t off = 0;
    uint8_t tmp[64];

    if (find_ent(canon) >= 0)
        return find_ent(canon);
    if (ramdisk_size_of(canon, &index, &size) != 0)
        return -SYS_ENOENT;
    if (ov_data + size < ov_data || ov_data + size > OV_MAX_DATA)
        return -SYS_ENOSPC;
    slot = alloc_ent();
    if (slot < 0)
        return slot;
    memset(&ents[slot], 0, sizeof ents[slot]);
    if (copy_str(ents[slot].path, sizeof ents[slot].path, canon) != 0)
        return -SYS_ENAMETOOLONG;
    ents[slot].used = 1;
    ents[slot].kind = OV_FILE;
    ents[slot].first = OV_NO_PAGE;
    ents[slot].size = 0;
    ov_used++;
    ov_changes++;
    if (size > 0) {
        int rc = ensure_pages(&ents[slot], size);

        if (rc != 0) {
            free_page_chain(ents[slot].first);
            ents[slot].used = 0;
            ents[slot].first = OV_NO_PAGE;
            ov_used--;
            return -rc;
        }
        while (off < size) {
            uint32_t chunk = size - off;
            int got;

            if (chunk > sizeof tmp)
                chunk = (uint32_t)sizeof tmp;
            got = ramdisk_pread(index, off, tmp, chunk);
            if (got <= 0) {
                free_page_chain(ents[slot].first);
                ents[slot].used = 0;
                ents[slot].first = OV_NO_PAGE;
                ov_used--;
                return -SYS_EIO;
            }
            if (slot_rw(slot, off, tmp, (uint32_t)got, 1) < 0) {
                free_page_chain(ents[slot].first);
                ents[slot].used = 0;
                ents[slot].first = OV_NO_PAGE;
                ov_used--;
                return -SYS_EIO;
            }
            off += (uint32_t)got;
        }
        ents[slot].size = size;
        ov_data += size;
    }
    return slot;
}

static int make_empty_file(const char *canon)
{
    int slot;

    slot = alloc_ent();
    if (slot < 0)
        return slot;
    memset(&ents[slot], 0, sizeof ents[slot]);
    if (copy_str(ents[slot].path, sizeof ents[slot].path, canon) != 0)
        return -SYS_ENAMETOOLONG;
    ents[slot].used = 1;
    ents[slot].kind = OV_FILE;
    ents[slot].first = OV_NO_PAGE;
    ents[slot].size = 0;
    ov_used++;
    ov_changes++;
    return slot;
}

static void drop_slot(int slot)
{
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used)
        return;
    if (ents[slot].kind == OV_FILE) {
        if (ov_data >= ents[slot].size)
            ov_data -= ents[slot].size;
        else
            ov_data = 0;
        free_page_chain(ents[slot].first);
    }
    if (!ents[slot].orphan)
        ov_changes++;
    ents[slot].used = 0;
    ents[slot].kind = OV_NONE;
    ents[slot].orphan = 0;
    ents[slot].path[0] = 0;
    ents[slot].first = OV_NO_PAGE;
    ents[slot].size = 0;
    if (ov_used > 0)
        ov_used--;
}

static void retire_slot(int slot)
{
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used)
        return;
    if (user_fd_ov_slot_busy(slot)) {
        ents[slot].orphan = 1;
        ents[slot].path[0] = 0;
        ov_changes++;
        return;
    }
    drop_slot(slot);
}

void overlay_note_close(int slot)
{
    if (!ov_ready)
        return;
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used)
        return;
    if (!ents[slot].orphan)
        return;
    if (user_fd_ov_slot_busy(slot))
        return;
    drop_slot(slot);
}

static int install_whiteout(const char *canon)
{
    int slot = alloc_ent();

    if (slot < 0)
        return -slot;
    memset(&ents[slot], 0, sizeof ents[slot]);
    if (copy_str(ents[slot].path, sizeof ents[slot].path, canon) != 0)
        return SYS_ENAMETOOLONG;
    ents[slot].used = 1;
    ents[slot].kind = OV_WHITEOUT;
    ents[slot].first = OV_NO_PAGE;
    ov_used++;
    ov_changes++;
    return 0;
}

static int whiteout_path(const char *canon)
{
    int slot = find_ent(canon);

    if (slot >= 0) {
        if (packed_name(canon)) {
            if (user_fd_ov_slot_busy(slot)) {
                int rc;

                if (free_entries() < 1u)
                    return SYS_ENOSPC;
                rc = install_whiteout(canon);
                if (rc != 0)
                    return rc;
                retire_slot(slot);
                return 0;
            }
            if (ents[slot].kind == OV_FILE) {
                if (ov_data >= ents[slot].size)
                    ov_data -= ents[slot].size;
                else
                    ov_data = 0;
                free_page_chain(ents[slot].first);
            }
            ov_changes++;
            ents[slot].kind = OV_WHITEOUT;
            ents[slot].orphan = 0;
            ents[slot].first = OV_NO_PAGE;
            ents[slot].size = 0;
            return 0;
        }
        retire_slot(slot);
        return 0;
    }
    if (packed_kind(canon) != NS_FILE && packed_kind(canon) != NS_DIR)
        return SYS_ENOENT;
    return install_whiteout(canon);
}

static int dir_empty(const char *canon)
{
    unsigned i;
    unsigned nlen = slen(canon);

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        unsigned plen;

        if (!ents[i].used || ents[i].orphan || ents[i].kind == OV_WHITEOUT)
            continue;
        plen = slen(ents[i].path);
        if (plen <= nlen)
            continue;
        if (memcmp(ents[i].path, canon, nlen) != 0)
            continue;
        if (names_eq(canon, "/")) {
            if (ents[i].path[0] == '/' && ents[i].path[1] != 0)
                return 0;
        } else if (ents[i].path[nlen] == '/') {
            return 0;
        }
    }
    if (packed_kind(canon) == NS_DIR) {
        char mapped[OV_PATH_MAX];
        char current[OV_PATH_MAX];
        uint32_t fi;
        uint32_t nfiles;
        char fname[16];
        uint32_t size;

        if (names_eq(canon, "/"))
            return 0;
        if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
            return 1;
        if (names_eq(mapped, "/usr")) {
            if (overlay_factory_visible("/usr/bin") ||
                overlay_factory_visible("/usr/local"))
                return 0;
        } else if (names_eq(mapped, "/usr/local")) {
            if (overlay_factory_visible("/usr/local/bin"))
                return 0;
        } else if (names_eq(mapped, "/usr/bin")) {
            if (overlay_factory_current("/usr/bin", current, sizeof current) != 0)
                return 1;
            nfiles = ramdisk_file_count();
            for (fi = 0; fi < nfiles; fi++) {
                char child[OV_PATH_MAX];
                unsigned n;
                unsigned k = 0;

                if (ramdisk_stat(fi, fname, sizeof fname, &size) != 0)
                    continue;
                if (names_eq(fname, "README.TXT") || names_eq(fname, "motd.txt") ||
                    names_eq(fname, "MANUAL.TXT"))
                    continue;
                if (copy_str(child, sizeof child, current) != 0)
                    continue;
                n = slen(child);
                if (n + 1u >= OV_PATH_MAX)
                    continue;
                child[n++] = '/';
                while (fname[k] && n + 1u < OV_PATH_MAX)
                    child[n++] = fname[k++];
                child[n] = 0;
                if (!overlay_hidden(child))
                    return 0;
            }
        }
        (void)size;
    }
    return 1;
}

static int children_fit(const char *old_canon, const char *new_canon)
{
    unsigned i;
    unsigned old_n = slen(old_canon);
    unsigned new_n = slen(new_canon);

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        unsigned plen;
        unsigned rest;

        if (!ents[i].used || ents[i].orphan)
            continue;
        plen = slen(ents[i].path);
        if (plen <= old_n)
            continue;
        if (memcmp(ents[i].path, old_canon, old_n) != 0 ||
            ents[i].path[old_n] != '/')
            continue;
        rest = plen - old_n;
        if (new_n + rest >= OV_PATH_MAX)
            return 0;
    }
    {
        unsigned f;

        for (f = 0; f < OV_FACTORY_DIRS; f++) {
            char current[OV_PATH_MAX];
            unsigned plen;
            unsigned rest;

            if (factory_hidden_idx((int)f))
                continue;
            if (factory_current_path((int)f, current) != 0)
                continue;
            plen = slen(current);
            if (plen < old_n)
                continue;
            if (memcmp(current, old_canon, old_n) != 0)
                continue;
            if (plen > old_n && current[old_n] != '/')
                continue;
            rest = plen - old_n;
            if (new_n + rest >= OV_PATH_MAX)
                return 0;
        }
    }
    return 1;
}

static void rewrite_children(const char *old_canon, const char *new_canon)
{
    unsigned i;
    unsigned old_n = slen(old_canon);
    unsigned new_n = slen(new_canon);

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        char rebuilt[OV_PATH_MAX];
        unsigned plen;
        unsigned rest;

        if (!ents[i].used || ents[i].orphan)
            continue;
        plen = slen(ents[i].path);
        if (plen <= old_n)
            continue;
        if (memcmp(ents[i].path, old_canon, old_n) != 0 ||
            ents[i].path[old_n] != '/')
            continue;
        rest = plen - old_n;
        memcpy(rebuilt, new_canon, new_n);
        memcpy(rebuilt + new_n, ents[i].path + old_n, rest + 1u);
        copy_str(ents[i].path, sizeof ents[i].path, rebuilt);
    }
}

static int protected_dir(const char *canon)
{
    /* GBC protects root and the /home anchor. Other factory directories
     * may be renamed or removed when empty. PC /etc stays in this slice:
     * packed factory configs would not follow a rename without factory
     * directory bindings. */
    return names_eq(canon, "/") || names_eq(canon, "/home") ||
           names_eq(canon, "/etc");
}

/* /boot holds the build's version record and is read-only (C-027g). */
static int read_only(const char *canon)
{
    return prefix_under(canon, "/boot");
}

void overlay_init(void)
{
    memset(ents, 0, sizeof ents);
    memset(pages, 0, sizeof pages);
    ov_used = 0;
    ov_data = 0;
    ov_pages = 0;
    memset(factory_bind, 0, sizeof factory_bind);
    ov_ready = ramdisk_ready() ? 1 : 0;
}

int overlay_ready(void)
{
    return ov_ready;
}

uint32_t overlay_entry_count(void)
{
    return ov_used;
}

uint32_t overlay_data_bytes(void)
{
    return ov_data;
}

uint32_t overlay_page_count(void)
{
    return ov_pages;
}

int overlay_hidden(const char *canon)
{
    int slot = find_ent(canon);

    return slot >= 0 && ents[slot].kind == OV_WHITEOUT;
}

int overlay_kind(const char *canon)
{
    if (!ov_ready)
        return OV_NONE;
    return visible_kind_base(canon);
}

int overlay_has_file(const char *canon)
{
    int slot;

    if (!ov_ready)
        return 0;
    slot = find_ent(canon);
    return slot >= 0 && ents[slot].kind == OV_FILE;
}

int overlay_file_size(const char *canon, uint32_t *size_out)
{
    int slot = find_ent(canon);
    uint32_t index;
    uint32_t size;

    if (slot >= 0) {
        if (ents[slot].kind != OV_FILE)
            return -1;
        if (size_out)
            *size_out = ents[slot].size;
        return 0;
    }
    if (overlay_hidden(canon))
        return -1;
    if (ramdisk_size_of(canon, &index, &size) != 0)
        return -1;
    if (size_out)
        *size_out = size;
    return 0;
}

int overlay_pread(const char *canon, uint32_t offset, void *dst, uint32_t n)
{
    int slot = find_ent(canon);
    uint32_t index;
    uint32_t size;

    if (dst == 0)
        return -1;
    if (slot >= 0) {
        if (ents[slot].kind != OV_FILE)
            return -1;
        if (offset >= ents[slot].size)
            return 0;
        if (n > ents[slot].size - offset)
            n = ents[slot].size - offset;
        return slot_rw(slot, offset, dst, n, 0);
    }
    if (overlay_hidden(canon))
        return -1;
    if (ramdisk_size_of(canon, &index, &size) != 0)
        return -1;
    (void)size;
    return ramdisk_pread(index, offset, dst, n);
}

int overlay_list_children(const char *parent, ov_list_fn fn, void *ctx)
{
    unsigned i;
    unsigned nlen;

    if (parent == 0 || fn == 0)
        return SYS_EINVAL;
    nlen = slen(parent);
    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        const char *name;
        unsigned plen;

        if (!ents[i].used || ents[i].orphan || ents[i].kind == OV_WHITEOUT)
            continue;
        plen = slen(ents[i].path);
        if (names_eq(parent, "/")) {
            if (ents[i].path[0] != '/' || ents[i].path[1] == 0)
                continue;
            name = ents[i].path + 1;
            if (slen(name) == 0)
                continue;
            {
                unsigned k = 0;

                while (name[k] && name[k] != '/')
                    k++;
                if (name[k] == '/')
                    continue;
            }
        } else {
            if (plen <= nlen || memcmp(ents[i].path, parent, nlen) != 0 ||
                ents[i].path[nlen] != '/')
                continue;
            name = ents[i].path + nlen + 1u;
            if (name[0] == 0)
                continue;
            {
                unsigned k = 0;

                while (name[k] && name[k] != '/')
                    k++;
                if (name[k] == '/')
                    continue;
            }
        }
        {
            unsigned f;
            int factory_bind_dir = 0;

            if (ents[i].kind == OV_DIR) {
                for (f = 0; f < OV_FACTORY_DIRS; f++) {
                    char current[OV_PATH_MAX];

                    if (factory_current_path((int)f, current) == 0 &&
                        names_eq(ents[i].path, current)) {
                        factory_bind_dir = 1;
                        break;
                    }
                }
            }
            if (factory_bind_dir)
                continue;
        }
        fn(name, ents[i].kind == OV_FILE ? ents[i].size : 0,
           ents[i].kind == OV_DIR, ctx);
    }
    return 0;
}

int overlay_mkdir(const char *canon)
{
    const char *base;
    int slot;

    if (!ov_ready)
        return SYS_ENOENT;
    if (canon == 0 || canon[0] != '/')
        return SYS_EINVAL;
    if (read_only(canon))
        return SYS_EROFS;
    base = base_of(canon);
    if (!name_ok(base))
        return SYS_EINVAL;
    if (visible_kind_base(canon) != OV_NONE)
        return SYS_EEXIST;
    if (!parent_is_dir(canon))
        return SYS_ENOENT;
    slot = find_ent(canon);
    if (slot >= 0 && ents[slot].kind == OV_WHITEOUT) {
        if (user_fd_ov_slot_busy(slot))
            return SYS_EBUSY;
        ov_changes++;
        ents[slot].kind = OV_DIR;
        ents[slot].first = OV_NO_PAGE;
        ents[slot].size = 0;
        return 0;
    }
    slot = alloc_ent();
    if (slot < 0)
        return -slot;
    memset(&ents[slot], 0, sizeof ents[slot]);
    if (copy_str(ents[slot].path, sizeof ents[slot].path, canon) != 0)
        return SYS_ENAMETOOLONG;
    ents[slot].used = 1;
    ents[slot].kind = OV_DIR;
    ents[slot].first = OV_NO_PAGE;
    ov_used++;
    ov_changes++;
    return 0;
}

int overlay_unlink(const char *canon)
{
    int kind;

    if (!ov_ready)
        return SYS_ENOENT;
    if (read_only(canon))
        return SYS_EROFS;
    kind = visible_kind_base(canon);
    if (kind == OV_NONE)
        return SYS_ENOENT;
    if (kind == OV_DIR)
        return SYS_EISDIR;
    return whiteout_path(canon);
}

int overlay_rmdir(const char *canon)
{
    int kind;

    if (!ov_ready)
        return SYS_ENOENT;
    if (protected_dir(canon))
        return SYS_EPERM;
    if (read_only(canon))
        return SYS_EROFS;
    kind = visible_kind_base(canon);
    if (kind == OV_NONE)
        return SYS_ENOENT;
    if (kind != OV_DIR)
        return SYS_ENOTDIR;
    if (!dir_empty(canon))
        return SYS_ENOTEMPTY;
    return whiteout_path(canon);
}

int overlay_rename(const char *old_canon, const char *new_name)
{
    char dest[OV_PATH_MAX];
    char parent[OV_PATH_MAX];
    int slot;
    int kind;
    unsigned n;
    unsigned i;

    if (!ov_ready)
        return SYS_ENOENT;
    if (old_canon == 0 || new_name == 0 || !name_ok(new_name))
        return SYS_EINVAL;
    if (protected_dir(old_canon))
        return SYS_EPERM;
    if (read_only(old_canon))
        return SYS_EROFS;
    kind = visible_kind_base(old_canon);
    if (kind == OV_NONE)
        return SYS_ENOENT;
    if (parent_of(old_canon, parent) != 0)
        return SYS_EINVAL;
    if (copy_str(dest, sizeof dest, parent) != 0)
        return SYS_ENAMETOOLONG;
    n = slen(dest);
    if (!(n == 1u && dest[0] == '/')) {
        if (n + 1u >= OV_PATH_MAX)
            return SYS_ENAMETOOLONG;
        dest[n++] = '/';
    }
    i = 0;
    while (new_name[i]) {
        if (n + 1u >= OV_PATH_MAX)
            return SYS_ENAMETOOLONG;
        dest[n++] = new_name[i++];
    }
    dest[n] = 0;
    if (names_eq(old_canon, dest))
        return 0;
    if (visible_kind_base(dest) != OV_NONE)
        return SYS_EEXIST;
    if (kind == OV_DIR && !children_fit(old_canon, dest))
        return SYS_ENAMETOOLONG;
    if (kind == OV_DIR && !user_cwd_rewrite_fits(old_canon, dest))
        return SYS_ENAMETOOLONG;

    {
        int dest_slot = find_ent(dest);
        int dest_white = dest_slot >= 0 && ents[dest_slot].kind == OV_WHITEOUT;
        int packed_old = packed_name(old_canon);
        int need_up;
        int need_dir;
        int factory_idx;
        uint32_t free_now = free_entries();
        char mapped_old[OV_PATH_MAX];

        slot = find_ent(old_canon);
        need_up = slot < 0 && kind == OV_FILE &&
                  packed_kind(old_canon) == NS_FILE;
        need_dir = slot < 0 && kind == OV_DIR &&
                   packed_kind(old_canon) == NS_DIR;
        factory_idx = -1;
        if (overlay_map_factory(old_canon, mapped_old, sizeof mapped_old) == 0)
            factory_idx = factory_index_of(mapped_old);
        if (dest_white && user_fd_ov_slot_busy(dest_slot))
            return SYS_EBUSY;
        if ((need_up || need_dir) && free_now < 1u)
            return SYS_ENOSPC;
        if (packed_old && !dest_white &&
            free_now < ((need_up || need_dir) ? 2u : 1u))
            return SYS_ENOSPC;
        if (need_up) {
            int up = copy_up(old_canon);

            if (up < 0)
                return -up;
            slot = up;
        }
        if (need_dir) {
            slot = alloc_ent();
            if (slot < 0)
                return -slot;
            memset(&ents[slot], 0, sizeof ents[slot]);
            if (copy_str(ents[slot].path, sizeof ents[slot].path, old_canon) != 0) {
                ents[slot].used = 0;
                return SYS_ENAMETOOLONG;
            }
            ents[slot].used = 1;
            ents[slot].kind = OV_DIR;
            ents[slot].first = OV_NO_PAGE;
            ov_used++;
        }
        ov_changes++;
        if (dest_white)
            drop_slot(dest_slot);
        if (slot < 0 || ents[slot].kind == OV_WHITEOUT)
            return SYS_EPERM;
        if (copy_str(ents[slot].path, sizeof ents[slot].path, dest) != 0)
            return SYS_ENAMETOOLONG;
        if (ents[slot].kind == OV_DIR) {
            rewrite_children(old_canon, dest);
            (void)user_cwd_rewrite(old_canon, dest);
        }
        /* Whiteout the packed name while the factory binding still
         * exposes the old path. packed_kind() of that old path fails
         * after the bind moves, so the whiteout must land first. */
        if (packed_old) {
            int wrc = whiteout_path(old_canon);

            if (wrc != 0)
                return wrc;
        }
        if (factory_idx >= 0 && kind == OV_DIR) {
            const char *base = base_of(dest);

            if (copy_str(factory_bind[factory_idx],
                         sizeof factory_bind[factory_idx], base) != 0)
                return SYS_ENAMETOOLONG;
        }
        return 0;
    }
}

static int restore_path_busy(const char *canon)
{
    int slot = find_ent(canon);

    /* A whiteout is the hidden factory name. A live file or directory
     * means the original path was reused after rename or rmdir. */
    return slot >= 0 && ents[slot].kind != OV_WHITEOUT;
}

static int restore_children_collide(const char *current, const char *canon)
{
    unsigned i;
    unsigned old_n = slen(current);
    unsigned new_n = slen(canon);

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        char rebuilt[OV_PATH_MAX];
        unsigned plen;
        unsigned rest;

        if (!ents[i].used || ents[i].orphan)
            continue;
        plen = slen(ents[i].path);
        if (plen <= old_n)
            continue;
        if (memcmp(ents[i].path, current, old_n) != 0 ||
            ents[i].path[old_n] != '/')
            continue;
        rest = plen - old_n;
        if (new_n + rest >= OV_PATH_MAX)
            return SYS_ENAMETOOLONG;
        memcpy(rebuilt, canon, new_n);
        memcpy(rebuilt + new_n, ents[i].path + old_n, rest + 1u);
        if (find_ent(rebuilt) >= 0)
            return SYS_EEXIST;
    }
    return 0;
}

int overlay_restore(const char *canon)
{
    int slot = find_ent(canon);
    int factory_idx = factory_index_of(canon);
    char current[OV_PATH_MAX];

    if (!ov_ready)
        return SYS_ENOENT;
    if (factory_idx >= 0) {
        int had = 0;
        int renamed = 0;
        int crc;

        /* GBC restore rebinds the original path only when that name is
         * free. Never drop a reused file or directory, and never rewrite
         * children onto a path that is already occupied. */
        if (restore_path_busy(canon))
            return SYS_EEXIST;
        if (factory_current_path(factory_idx, current) == 0 &&
            !names_eq(current, canon)) {
            renamed = 1;
            if (!children_fit(current, canon))
                return SYS_ENAMETOOLONG;
            if (!user_cwd_rewrite_fits(current, canon))
                return SYS_ENAMETOOLONG;
            crc = restore_children_collide(current, canon);
            if (crc != 0)
                return crc;
        }
        if (renamed) {
            int cur_slot = find_ent(current);

            ov_changes++;
            rewrite_children(current, canon);
            (void)user_cwd_rewrite(current, canon);
            if (cur_slot >= 0)
                drop_slot(cur_slot);
            had = 1;
        }
        factory_bind[factory_idx][0] = 0;
        slot = find_ent(canon);
        if (slot >= 0 && ents[slot].kind == OV_WHITEOUT) {
            drop_slot(slot);
            had = 1;
        }
        return had ? 0 : SYS_ENOENT;
    }
    if (slot < 0)
        return SYS_ENOENT;
    if (packed_kind(canon) != NS_FILE && packed_kind(canon) != NS_DIR)
        return SYS_ENOENT;
    if (ents[slot].kind == OV_FILE)
        retire_slot(slot);
    else
        drop_slot(slot);
    return 0;
}

int overlay_create(const char *canon)
{
    const char *base;
    int slot;
    int kind;

    if (!ov_ready)
        return -SYS_ENOENT;
    if (canon == 0)
        return -SYS_EINVAL;
    if (read_only(canon))
        return -SYS_EROFS;
    base = base_of(canon);
    if (!name_ok(base))
        return -SYS_EINVAL;
    kind = visible_kind_base(canon);
    if (kind == OV_DIR)
        return -SYS_EISDIR;
    if (kind == OV_FILE) {
        slot = find_ent(canon);
        if (slot >= 0 && ents[slot].kind == OV_FILE)
            return slot;
        slot = copy_up(canon);
        return slot;
    }
    if (!parent_is_dir(canon))
        return -SYS_ENOENT;
    slot = find_ent(canon);
    if (slot >= 0 && ents[slot].kind == OV_WHITEOUT) {
        if (user_fd_ov_slot_busy(slot))
            return -SYS_EBUSY;
        ov_changes++;
        ents[slot].kind = OV_FILE;
        ents[slot].first = OV_NO_PAGE;
        ents[slot].size = 0;
        return slot;
    }
    return make_empty_file(canon);
}

int overlay_openwrite(const char *canon, int truncate)
{
    int slot;
    int kind;

    if (!ov_ready)
        return -SYS_ENOENT;
    if (read_only(canon))
        return -SYS_EROFS;
    kind = visible_kind_base(canon);
    if (kind == OV_DIR)
        return -SYS_EISDIR;
    if (kind == OV_NONE) {
        /* GBC sys_create_mode creates a missing ordinary file. */
        slot = overlay_create(canon);
        if (slot < 0)
            return slot;
        kind = OV_FILE;
    }
    if (kind != OV_FILE)
        return -SYS_ENOENT;
    slot = find_ent(canon);
    if (slot < 0 || ents[slot].kind != OV_FILE) {
        slot = copy_up(canon);
        if (slot < 0)
            return slot;
    }
    if (truncate) {
        int rc = overlay_truncate_slot(slot, 0);

        if (rc != 0)
            return -rc;
    }
    return slot;
}

int overlay_pwrite_slot(int slot, uint32_t offset, const void *src, uint32_t n,
                        uint32_t *size_out)
{
    struct ov_ent *e;
    uint32_t end;
    uint32_t grow;
    int rc;

    if (src == 0 && n != 0)
        return SYS_EFAULT;
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used ||
        ents[slot].kind != OV_FILE)
        return SYS_EBADF;
    e = &ents[slot];
    if (n == 0) {
        if (size_out)
            *size_out = e->size;
        return 0;
    }
    if (offset > e->size)
        return SYS_EINVAL;
    end = offset + n;
    if (end < offset)
        return SYS_EINVAL;
    grow = end > e->size ? end - e->size : 0;
    if (ov_data + grow < ov_data || ov_data + grow > OV_MAX_DATA)
        return SYS_ENOSPC;
    rc = ensure_pages(e, end);
    if (rc != 0)
        return rc;
    if (slot_rw(slot, offset, (void *)(uintptr_t)src, n, 1) < 0)
        return SYS_EIO;
    if (end > e->size) {
        ov_data += end - e->size;
        e->size = end;
    }
    if (size_out)
        *size_out = e->size;
    return 0;
}

int overlay_truncate_slot(int slot, uint32_t *size_out)
{
    struct ov_ent *e;

    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used ||
        ents[slot].kind != OV_FILE)
        return SYS_EBADF;
    e = &ents[slot];
    if (ov_data >= e->size)
        ov_data -= e->size;
    else
        ov_data = 0;
    free_page_chain(e->first);
    e->first = OV_NO_PAGE;
    if (e->size != 0 && !e->orphan)
        ov_changes++;
    e->size = 0;
    if (size_out)
        *size_out = 0;
    return 0;
}

int overlay_slot_size(int slot, uint32_t *size_out)
{
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used ||
        ents[slot].kind != OV_FILE)
        return SYS_EBADF;
    if (size_out)
        *size_out = ents[slot].size;
    return 0;
}

int overlay_pread_slot(int slot, uint32_t offset, void *dst, uint32_t n)
{
    if (slot < 0 || (unsigned)slot >= OV_MAX_ENTRIES || !ents[slot].used ||
        ents[slot].kind != OV_FILE)
        return -1;
    if (offset >= ents[slot].size)
        return 0;
    if (n > ents[slot].size - offset)
        n = ents[slot].size - offset;
    return slot_rw(slot, offset, dst, n, 0);
}

int overlay_canwrite(const char *canon)
{
    int kind = visible_kind_base(canon);

    if (kind == OV_NONE)
        return -1;
    if (kind == OV_DIR || read_only(canon))
        return 0;
    if (kind == OV_FILE)
        return 1;
    return 0;
}

static int chain_write(uint16_t first, uint32_t offset, const void *src,
                       uint32_t n)
{
    uint32_t done = 0;

    while (done < n) {
        uint32_t pos = offset + done;
        uint32_t page_i = pos / PMM_PAGE_SIZE;
        uint32_t page_off = pos % PMM_PAGE_SIZE;
        uint32_t chunk = PMM_PAGE_SIZE - page_off;
        uint16_t cur = first;
        uint32_t walk = 0;
        uint8_t *p;

        if (chunk > n - done)
            chunk = n - done;
        while (cur != OV_NO_PAGE && walk < page_i) {
            cur = pages[cur].next;
            walk++;
        }
        p = page_ptr(cur);
        if (p == 0)
            return -1;
        memcpy(p + page_off, (const uint8_t *)src + done, chunk);
        done += chunk;
    }
    return (int)done;
}

static int alloc_chain(uint32_t need, uint16_t *first_out)
{
    uint32_t have = 0;
    uint16_t first = OV_NO_PAGE;
    uint16_t last = OV_NO_PAGE;

    if (first_out)
        *first_out = OV_NO_PAGE;
    while (have < need) {
        int pg = alloc_page();

        if (pg < 0) {
            free_page_chain(first);
            return pg;
        }
        if (first == OV_NO_PAGE)
            first = (uint16_t)pg;
        else
            pages[last].next = (uint16_t)pg;
        last = (uint16_t)pg;
        have += PMM_PAGE_SIZE;
    }
    if (first_out)
        *first_out = first;
    return 0;
}

int overlay_replace_if(const char *canon, const void *data, uint32_t len,
                       const void *expected, uint32_t expected_len)
{
    static uint8_t cur[OV_REPLACE_MAX];
    uint32_t size = 0;
    uint16_t neu = OV_NO_PAGE;
    int slot;
    int kind;
    int missing;
    int created = 0;

    if (len > OV_REPLACE_MAX)
        return -1;
    if ((len > 0 && data == 0) || read_only(canon))
        return -1;
    kind = visible_kind_base(canon);
    missing = kind == OV_NONE;
    if (kind == OV_DIR)
        return -1;
    if (expected_len == OV_ABSENT) {
        if (!missing)
            return -3;
    } else if (expected_len != OV_ANY) {
        if (expected_len > OV_REPLACE_MAX)
            return -1;
        if (missing)
            return -3;
        if (overlay_file_size(canon, &size) != 0 || size != expected_len)
            return -3;
        if (size > 0) {
            if (expected == 0)
                return -1;
            if (overlay_pread(canon, 0, cur, size) != (int)size)
                return -1;
            if (memcmp(cur, expected, size) != 0)
                return -3;
        }
    }
    if (missing) {
        slot = overlay_create(canon);
        if (slot < 0)
            return slot == -SYS_ENOSPC ? -2 : -1;
        created = 1;
    } else {
        slot = overlay_openwrite(canon, 0);
        if (slot < 0)
            return slot == -SYS_ENOSPC ? -2 : -1;
    }
    if (overlay_slot_size(slot, &size) != 0) {
        if (created)
            (void)overlay_unlink(canon);
        return -1;
    }
    if (ov_data < size || ov_data - size > OV_MAX_DATA - len) {
        if (created)
            (void)overlay_unlink(canon);
        return -2;
    }
    if (len > 0) {
        int rc = alloc_chain(len, &neu);

        if (rc != 0) {
            if (created)
                (void)overlay_unlink(canon);
            return -2;
        }
        if (chain_write(neu, 0, data, len) < 0) {
            free_page_chain(neu);
            if (created)
                (void)overlay_unlink(canon);
            return -1;
        }
    }
    free_page_chain(ents[slot].first);
    ents[slot].first = neu;
    if (ov_data >= size)
        ov_data = ov_data - size + len;
    else
        ov_data = len;
    ents[slot].size = len;
    ov_changes++;
    return 0;
}

uint32_t overlay_changes(void)
{
    return ov_changes;
}

int overlay_export(unsigned slot, struct ov_rec *rec)
{
    const struct ov_ent *e = &ents[slot];

    /* An orphan is a deleted file that a program still has open. */
    if (!e->used || e->orphan)
        return 0;
    memset(rec, 0, sizeof *rec);
    rec->size = e->size;
    rec->kind = e->kind;
    (void)copy_str(rec->path, sizeof rec->path, e->path);
    return 1;
}

int overlay_import(const struct ov_rec *rec)
{
    int slot;

    if (rec->path[0] != '/' || rec->path[OV_PATH_MAX - 1u] != 0 ||
        rec->kind < OV_FILE || rec->kind > OV_WHITEOUT ||
        (rec->kind != OV_FILE && rec->size != 0) || find_ent(rec->path) >= 0)
        return -1;
    slot = make_empty_file(rec->path);
    if (slot >= 0)
        ents[slot].kind = rec->kind;
    return slot < 0 ? -1 : slot;
}

char *overlay_binds(void)
{
    _Static_assert(sizeof factory_bind == OV_BINDS_BYTES, "saved format");
    return factory_bind[0];
}

int overlay_id_of(const char *canon)
{
    int slot = find_ent(canon);

    if (slot < 0 || ents[slot].orphan || ents[slot].kind == OV_WHITEOUT)
        return -1;
    return OV_ID_BASE + slot;
}

int overlay_canon_of_id(int id, char *out)
{
    int slot;

    if (id < OV_ID_BASE || id >= OV_ID_BASE + (int)OV_MAX_ENTRIES)
        return -1;
    slot = id - OV_ID_BASE;
    if (!ents[slot].used || ents[slot].orphan || ents[slot].kind == OV_WHITEOUT)
        return -1;
    return copy_str(out, OV_PATH_MAX, ents[slot].path) == 0 ? 0 : -1;
}

int overlay_dir_next_child(const char *parent, int start, char *name_out,
                           int *is_dir_out, uint32_t *size_out)
{
    unsigned i;
    int best = -1;
    int best_id = 0x7fffffff;

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        int id;
        const char *name;
        unsigned nlen;
        unsigned plen;
        unsigned k;

        if (!ents[i].used || ents[i].orphan || ents[i].kind == OV_WHITEOUT)
            continue;
        id = OV_ID_BASE + (int)i;
        if (id < start || id >= best_id)
            continue;
        nlen = slen(parent);
        plen = slen(ents[i].path);
        if (names_eq(parent, "/")) {
            if (ents[i].path[0] != '/' || ents[i].path[1] == 0)
                continue;
            name = ents[i].path + 1;
        } else {
            if (plen <= nlen || memcmp(ents[i].path, parent, nlen) != 0 ||
                ents[i].path[nlen] != '/')
                continue;
            name = ents[i].path + nlen + 1u;
        }
        k = 0;
        while (name[k] && name[k] != '/')
            k++;
        if (name[k] == '/' || name[0] == 0)
            continue;
        /* Packed names stay on the packed dir_next walk, including
         * after copy-up. Listing them here would duplicate the name
         * and, if the packed walk returned this overlay ID, skip
         * later packed entries. */
        if (packed_kind(ents[i].path) == NS_FILE)
            continue;
        {
            unsigned f;
            int factory_bind_dir = 0;

            if (ents[i].kind == OV_DIR) {
                for (f = 0; f < OV_FACTORY_DIRS; f++) {
                    char current[OV_PATH_MAX];

                    if (factory_current_path((int)f, current) == 0 &&
                        names_eq(ents[i].path, current)) {
                        factory_bind_dir = 1;
                        break;
                    }
                }
            }
            if (factory_bind_dir)
                continue;
        }
        best = (int)i;
        best_id = id;
        if (name_out)
            copy_str(name_out, OV_NAME_MAX + 1u, name);
        if (is_dir_out)
            *is_dir_out = ents[i].kind == OV_DIR;
        if (size_out)
            *size_out = ents[i].size;
    }
    return best < 0 ? -1 : best_id;
}
