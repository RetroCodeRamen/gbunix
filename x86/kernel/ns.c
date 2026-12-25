#include "ns.h"
#include "overlay.h"
#include "ramdisk.h"
#include "syscall.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);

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

static int is_root_factory(const char *name)
{
    return names_eq(name, "README.TXT") || names_eq(name, "motd.txt") ||
           names_eq(name, "MANUAL.TXT");
}

static int is_etc_conf(const char *name)
{
    return names_eq(name, "input.conf") || names_eq(name, "screen.conf") ||
           names_eq(name, "store.conf");
}

/* Packed name of /boot/version, which the build generates (C-027g). */
#define BOOT_FILE "version"

static int is_factory(const char *name)
{
    return is_root_factory(name) || is_etc_conf(name) ||
           names_eq(name, BOOT_FILE);
}

static int packed_lookup(const char *name, uint32_t *index_out,
                         uint32_t *size_out)
{
    if (!ramdisk_ready() || name == 0 || name[0] == 0)
        return -1;
    return ramdisk_lookup(name, index_out, size_out);
}

static int copy_str(char *dst, unsigned cap, const char *src)
{
    unsigned n = 0;

    if (dst == 0 || cap == 0)
        return SYS_EINVAL;
    if (src == 0)
        src = "/";
    while (src[n]) {
        if (n + 1u >= cap)
            return SYS_ENAMETOOLONG;
        dst[n] = src[n];
        n++;
    }
    dst[n] = 0;
    return 0;
}

static int append_comp(char *path, const char *comp)
{
    unsigned n = slen(path);
    unsigned i = 0;

    if (comp == 0 || comp[0] == 0)
        return SYS_EINVAL;
    if (slen(comp) > NS_NAME_MAX)
        return SYS_ENOENT;
    if (!(n == 1u && path[0] == '/')) {
        if (n + 1u >= NS_PATH_MAX)
            return SYS_ENAMETOOLONG;
        path[n++] = '/';
    }
    while (comp[i]) {
        if (n + 1u >= NS_PATH_MAX)
            return SYS_ENAMETOOLONG;
        path[n++] = comp[i++];
    }
    path[n] = 0;
    return 0;
}

static void pop_comp(char *path)
{
    unsigned n = slen(path);

    if (n <= 1u) {
        path[0] = '/';
        path[1] = 0;
        return;
    }
    while (n > 1u && path[n - 1u] != '/')
        n--;
    if (n > 1u)
        n--;
    if (n == 0)
        n = 1u;
    path[0] = '/';
    path[n] = 0;
}

int ns_canon(const char *cwd, const char *path, char *out)
{
    char work[NS_PATH_MAX];
    unsigned i = 0;
    int rc;

    if (out == 0)
        return SYS_EINVAL;
    out[0] = 0;
    if (path == 0 || path[0] == 0)
        return SYS_EINVAL;
    if (slen(path) >= NS_PATH_MAX)
        return SYS_ENAMETOOLONG;

    if (path[0] == '/') {
        work[0] = '/';
        work[1] = 0;
    } else {
        rc = copy_str(work, sizeof work, (cwd && cwd[0]) ? cwd : "/");
        if (rc != 0)
            return rc;
        if (work[0] != '/') {
            work[0] = '/';
            work[1] = 0;
        }
    }

    while (path[i]) {
        char comp[NS_NAME_MAX + 1u];
        unsigned n = 0;

        while (path[i] == '/')
            i++;
        if (path[i] == 0)
            break;
        while (path[i] && path[i] != '/') {
            if (n >= NS_NAME_MAX)
                return SYS_ENOENT;
            comp[n++] = path[i++];
        }
        comp[n] = 0;
        if (names_eq(comp, "."))
            continue;
        if (names_eq(comp, "..")) {
            pop_comp(work);
            continue;
        }
        rc = append_comp(work, comp);
        if (rc != 0)
            return rc;
    }
    return copy_str(out, NS_PATH_MAX, work);
}

static const char *base_of_canon(const char *canon)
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

int ns_ramdisk_kind(const char *canon)
{
    const char *base;
    uint32_t index;
    uint32_t size;

    if (canon == 0 || canon[0] != '/')
        return NS_MISSING;
    if (names_eq(canon, "/") || names_eq(canon, "/home") ||
        names_eq(canon, "/etc") || names_eq(canon, "/boot") ||
        names_eq(canon, "/usr") || names_eq(canon, "/usr/bin") || names_eq(canon, "/usr/local") ||
        names_eq(canon, "/usr/local/bin"))
        return NS_DIR;
    if (canon[1] == 0)
        return NS_DIR;
    base = base_of_canon(canon);
    if (base == 0 || base[0] == 0)
        return NS_MISSING;
    if (packed_lookup(base, &index, &size) != 0)
        return NS_MISSING;
    (void)index;
    (void)size;
    if (is_root_factory(base)) {
        if (names_eq(canon, "/README.TXT") || names_eq(canon, "/motd.txt") ||
            names_eq(canon, "/MANUAL.TXT"))
            return NS_FILE;
        return NS_MISSING;
    }
    if (is_etc_conf(base)) {
        if (names_eq(canon, "/etc/input.conf") ||
            names_eq(canon, "/etc/screen.conf") ||
            names_eq(canon, "/etc/store.conf"))
            return NS_FILE;
        return NS_MISSING;
    }
    if (names_eq(base, BOOT_FILE))
        return names_eq(canon, "/boot/" BOOT_FILE) ? NS_FILE : NS_MISSING;
    if (canon[1] == 'u' && canon[2] == 's' && canon[3] == 'r' &&
        canon[4] == '/' && canon[5] == 'b' && canon[6] == 'i' &&
        canon[7] == 'n' && canon[8] == '/' && names_eq(canon + 9, base))
        return NS_FILE;
    return NS_MISSING;
}

int ns_ramdisk_file(const char *canon, uint32_t *index_out, uint32_t *size_out)
{
    const char *base;

    if (ns_ramdisk_kind(canon) != NS_FILE)
        return -1;
    base = base_of_canon(canon);
    return packed_lookup(base, index_out, size_out);
}

int ns_kind(const char *canon)
{
    int ov;

    if (canon == 0 || canon[0] != '/')
        return NS_MISSING;
    if (overlay_ready()) {
        if (overlay_hidden(canon))
            return NS_MISSING;
        ov = overlay_kind(canon);
        if (ov == OV_DIR)
            return NS_DIR;
        if (ov == OV_FILE)
            return NS_FILE;
        {
            char mapped[NS_PATH_MAX];

            if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
                return NS_MISSING;
            return ns_ramdisk_kind(mapped);
        }
    }
    return ns_ramdisk_kind(canon);
}

int ns_file(const char *canon, uint32_t *index_out, uint32_t *size_out)
{
    uint32_t size;

    if (ns_kind(canon) != NS_FILE)
        return -1;
    if (overlay_ready() && overlay_has_file(canon)) {
        if (overlay_file_size(canon, &size) != 0)
            return -1;
        if (index_out)
            *index_out = 0xFFFFFFFFu;
        if (size_out)
            *size_out = size;
        return 0;
    }
    {
        char mapped[NS_PATH_MAX];
        const char *use = canon;

        if (overlay_ready()) {
            if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
                return -1;
            use = mapped;
        }
        return ns_ramdisk_file(use, index_out, size_out);
    }
}

int ns_open(const char *cwd, const char *path, uint32_t *index_out,
            uint32_t *size_out)
{
    char canon[NS_PATH_MAX];
    int rc;

    if (!ramdisk_ready())
        return SYS_ENOENT;
    rc = ns_canon(cwd, path, canon);
    if (rc != 0)
        return rc;
    if (ns_kind(canon) == NS_DIR)
        return SYS_EISDIR;
    if (ns_file(canon, index_out, size_out) != 0)
        return SYS_ENOENT;
    return 0;
}

static int has_slash(const char *path)
{
    if (path == 0)
        return 0;
    while (*path) {
        if (*path == '/')
            return 1;
        path++;
    }
    return 0;
}

static int spawn_accept(const char *canon, const char *base, char *name_out,
                        char *canon_out)
{
    int rc;

    rc = copy_str(name_out, NS_NAME_MAX + 1u, base);
    if (rc != 0)
        return rc;
    if (canon_out)
        return copy_str(canon_out, NS_PATH_MAX, canon);
    return 0;
}

int ns_spawn(const char *cwd, const char *path, char *name_out,
             char *canon_out)
{
    char canon[NS_PATH_MAX];
    char prog[NS_PATH_MAX];
    const char *base;
    int rc;

    if (name_out)
        name_out[0] = 0;
    if (canon_out)
        canon_out[0] = 0;
    if (path == 0 || path[0] == 0)
        return SYS_EINVAL;
    if (!ramdisk_ready())
        return SYS_ENOENT;

    rc = ns_canon(cwd, path, canon);
    if (rc == 0 && ns_file(canon, 0, 0) == 0 &&
        !is_factory(base_of_canon(canon))) {
        return spawn_accept(canon, base_of_canon(canon), name_out, canon_out);
    }

    base = base_of_canon(path);
    if (base == 0 || base[0] == 0)
        return SYS_EINVAL;

    /* A bare packed name (spawn("echo")) means /usr/bin/NAME. A path with
     * a slash names exactly that file, so /echo fails (C-006b). */
    if (!has_slash(path)) {
        if (copy_str(prog, sizeof prog, "/usr/bin/") != 0 ||
            copy_str(prog + 9, sizeof prog - 9u, base) != 0)
            return SYS_ENAMETOOLONG;
        if (overlay_ready() && overlay_hidden(prog))
            return SYS_ENOENT;
        if (ns_file(prog, 0, 0) == 0 && !is_factory(base))
            return spawn_accept(prog, base, name_out, canon_out);
    }
    return rc != 0 ? rc : SYS_ENOENT;
}

static int child_canon(char *out, const char *parent, const char *name)
{
    unsigned n;

    if (copy_str(out, NS_PATH_MAX, parent) != 0)
        return -1;
    n = slen(out);
    if (!(n == 1u && out[0] == '/')) {
        if (n + 1u >= NS_PATH_MAX)
            return -1;
        out[n++] = '/';
    }
    return copy_str(out + n, NS_PATH_MAX - n, name);
}

static int list_packed(ns_list_fn fn, void *ctx, int factory_only,
                       int programs_only, int etc_only, const char *parent)
{
    uint32_t i;
    uint32_t n;
    char name[16];
    uint32_t size;

    n = ramdisk_file_count();
    for (i = 0; i < n; i++) {
        if (ramdisk_stat(i, name, sizeof name, &size) != 0)
            continue;
        if (etc_only) {
            if (!is_etc_conf(name))
                continue;
        } else {
            if (factory_only && !is_root_factory(name))
                continue;
            if (programs_only && is_factory(name))
                continue;
            if (!factory_only && !programs_only && is_etc_conf(name))
                continue;
        }
        if (overlay_ready()) {
            char canon[NS_PATH_MAX];

            if (etc_only || factory_only ||
                (!programs_only && is_root_factory(name))) {
                const char *fac_parent = etc_only ?
                    (parent ? parent : "/etc") : "/";

                if (child_canon(canon, fac_parent, name) != 0)
                    continue;
            } else {
                /* Packed programs live only at /usr/bin/NAME (C-006b). */
                if (child_canon(canon, parent ? parent : "/usr/bin",
                                name) != 0)
                    continue;
            }
            if (overlay_hidden(canon))
                continue;
            /* A copied-up file is reprinted from the overlay children
             * with its overlay size. */
            if (overlay_has_file(canon))
                continue;
        }
        if (fn)
            fn(name, size, 0, ctx);
    }
    return 0;
}

int ns_list(const char *canon, ns_list_fn fn, void *ctx)
{
    int kind;

    if (!ramdisk_ready())
        return SYS_ENOENT;
    kind = ns_kind(canon);
    if (kind == NS_MISSING)
        return SYS_ENOENT;
    if (kind == NS_FILE)
        return SYS_ENOENT;
    if (names_eq(canon, "/")) {
        char usr[NS_PATH_MAX];
        const char *usr_name = "usr";

        if (fn) {
            fn("home", 0, 1, ctx);
            fn("etc", 0, 1, ctx);
            if (!overlay_ready() || overlay_factory_visible("/usr")) {
                if (overlay_ready() &&
                    overlay_factory_current("/usr", usr, sizeof usr) == 0)
                    usr_name = base_of_canon(usr);
                fn(usr_name, 0, 1, ctx);
            }
            fn("boot", 0, 1, ctx);
        }
        /* Only the factory text files live at /. Packed programs are
         * listed under /usr/bin, as on the Game Boy (C-006b). */
        list_packed(fn, ctx, 1, 0, 0, "/");
        if (overlay_ready())
            overlay_list_children("/", fn, ctx);
        return 0;
    }
    if (names_eq(canon, "/boot")) { /* read-only, so no overlay children */
        uint32_t index;
        uint32_t size;

        if (fn && packed_lookup(BOOT_FILE, &index, &size) == 0)
            fn(BOOT_FILE, size, 0, ctx);
        return 0;
    }
    {
        char mapped[NS_PATH_MAX];
        const char *view = canon;
        int factory_view = 1;

        if (overlay_ready()) {
            if (overlay_map_factory(canon, mapped, sizeof mapped) == 0)
                view = mapped;
            else
                factory_view = 0;
        }
        if (factory_view && names_eq(view, "/usr")) {
            char child[NS_PATH_MAX];

            if (fn) {
                if (!overlay_ready() || overlay_factory_visible("/usr/bin")) {
                    const char *bin_name = "bin";

                    if (overlay_ready() &&
                        overlay_factory_current("/usr/bin", child,
                                                sizeof child) == 0)
                        bin_name = base_of_canon(child);
                    fn(bin_name, 0, 1, ctx);
                }
                if (!overlay_ready() || overlay_factory_visible("/usr/local")) {
                    const char *loc_name = "local";

                    if (overlay_ready() &&
                        overlay_factory_current("/usr/local", child,
                                                sizeof child) == 0)
                        loc_name = base_of_canon(child);
                    fn(loc_name, 0, 1, ctx);
                }
            }
            if (overlay_ready())
                overlay_list_children(canon, fn, ctx);
            return 0;
        }
        if (factory_view && names_eq(view, "/usr/bin")) {
            list_packed(fn, ctx, 0, 1, 0, canon);
            if (overlay_ready())
                overlay_list_children(canon, fn, ctx);
            return 0;
        }
        if (factory_view && names_eq(view, "/etc")) {
            list_packed(fn, ctx, 0, 0, 1, canon);
            if (overlay_ready())
                overlay_list_children(canon, fn, ctx);
            return 0;
        }
        if (factory_view && names_eq(view, "/usr/local")) {
            char child[NS_PATH_MAX];

            if (fn && (!overlay_ready() ||
                       overlay_factory_visible("/usr/local/bin"))) {
                const char *bin_name = "bin";

                if (overlay_ready() &&
                    overlay_factory_current("/usr/local/bin", child,
                                            sizeof child) == 0)
                    bin_name = base_of_canon(child);
                fn(bin_name, 0, 1, ctx);
            }
            if (overlay_ready())
                overlay_list_children(canon, fn, ctx);
            return 0;
        }
    }
    /* /home and /usr/local/bin start empty. /etc is handled above. */
    if (overlay_ready())
        overlay_list_children(canon, fn, ctx);
    return 0;
}

#define NS_ID_HOME       1
#define NS_ID_USR        2
#define NS_ID_USR_BIN    3
#define NS_ID_USR_LOCAL  4
#define NS_ID_LOCAL_BIN  5
#define NS_ID_ETC        6
#define NS_ID_BOOT       7
#define NS_ID_ROOT       255
#define NS_ID_FILE0      32

#if NS_ID_FILE0 + RAMDISK_MAX_FILES > OV_ID_BASE
#error "packed ramdisk IDs overlap overlay IDs"
#endif
#if OV_ID_BASE + OV_MAX_ENTRIES >= NS_ID_ROOT
#error "overlay IDs collide with NS_ID_ROOT"
#endif

static int dir_id_of_packed(const char *canon)
{
    if (names_eq(canon, "/"))
        return NS_ID_ROOT;
    if (names_eq(canon, "/home"))
        return NS_ID_HOME;
    if (names_eq(canon, "/etc"))
        return NS_ID_ETC;
    if (names_eq(canon, "/boot"))
        return NS_ID_BOOT;
    if (names_eq(canon, "/usr"))
        return NS_ID_USR;
    if (names_eq(canon, "/usr/bin"))
        return NS_ID_USR_BIN;
    if (names_eq(canon, "/usr/local"))
        return NS_ID_USR_LOCAL;
    if (names_eq(canon, "/usr/local/bin"))
        return NS_ID_LOCAL_BIN;
    return -1;
}

static int dir_id_of(const char *canon)
{
    char mapped[NS_PATH_MAX];

    if (overlay_ready()) {
        if (overlay_map_factory(canon, mapped, sizeof mapped) != 0)
            return -1;
        return dir_id_of_packed(mapped);
    }
    return dir_id_of_packed(canon);
}

static const char *packed_canon_of_dir(int id)
{
    if (id == NS_ID_ROOT)
        return "/";
    if (id == NS_ID_HOME)
        return "/home";
    if (id == NS_ID_ETC)
        return "/etc";
    if (id == NS_ID_BOOT)
        return "/boot";
    if (id == NS_ID_USR)
        return "/usr";
    if (id == NS_ID_USR_BIN)
        return "/usr/bin";
    if (id == NS_ID_USR_LOCAL)
        return "/usr/local";
    if (id == NS_ID_LOCAL_BIN)
        return "/usr/local/bin";
    return 0;
}

static int canon_of_dir(int id, char *out)
{
    const char *packed = packed_canon_of_dir(id);

    if (packed == 0 || out == 0)
        return -1;
    if (overlay_ready() && packed[1] == 'u') {
        if (overlay_factory_current(packed, out, NS_PATH_MAX) != 0)
            return -1;
        return 0;
    }
    return copy_str(out, NS_PATH_MAX, packed);
}

int ns_resolve_id(const char *cwd, const char *path)
{
    char canon[NS_PATH_MAX];
    uint32_t index;
    uint32_t size;
    int rc;
    int id;

    if (!ramdisk_ready() || path == 0 || path[0] == 0)
        return -1;
    rc = ns_canon(cwd, path, canon);
    if (rc != 0)
        return -1;
    id = dir_id_of(canon);
    if (id >= 0)
        return id;
    if (overlay_ready()) {
        id = overlay_id_of(canon);
        if (id >= 0)
            return id;
    }
    if (ns_file(canon, &index, &size) != 0)
        return -1;
    (void)size;
    return NS_ID_FILE0 + (int)index;
}

static int copy_entry(char *entry, const char *name, int is_dir)
{
    unsigned n = 0;

    if (entry == 0 || name == 0)
        return -1;
    while (name[n]) {
        if (n >= 12u)
            return -1;
        entry[n] = name[n];
        n++;
    }
    if (is_dir) {
        if (n >= 12u)
            return -1;
        entry[n++] = '/';
    }
    entry[n] = 0;
    return 0;
}

int ns_dir_next(const char *cwd, int dir, int start, char *entry)
{
    char canon[NS_PATH_MAX];
    const char *base;
    int id;
    uint32_t packed_id;

    if (entry == 0)
        return -2;
    {
        unsigned z;

        for (z = 0; z < 13u; z++)
            entry[z] = 0;
    }
    if (!ramdisk_ready())
        return -2;

    if (dir < 0) {
        if (start == NS_ID_ROOT || start == 255) {
            if (ns_canon(cwd, ".", canon) != 0)
                return -2;
        } else if (canon_of_dir(start, canon) != 0) {
            if (overlay_canon_of_id(start, canon) != 0)
                return -2;
        }
        id = dir_id_of(canon);
        if (id < 0)
            id = overlay_id_of(canon);
        if (id < 0)
            return -2;
        if (id == NS_ID_ROOT)
            return -1;
        base = base_of_canon(canon);
        if (copy_entry(entry, base, 0) != 0)
            return -2;
        {
            char mapped[NS_PATH_MAX];
            const char *view = canon;
            int factory_view = 1;

            if (overlay_ready()) {
                if (overlay_map_factory(canon, mapped, sizeof mapped) == 0)
                    view = mapped;
                else
                    factory_view = 0;
            }
            if (factory_view &&
                (names_eq(view, "/home") || names_eq(view, "/etc") ||
                 names_eq(view, "/boot") || names_eq(view, "/usr")))
                return NS_ID_ROOT;
            if (factory_view &&
                (names_eq(view, "/usr/bin") || names_eq(view, "/usr/local")))
                return NS_ID_USR;
            if (factory_view && names_eq(view, "/usr/local/bin"))
                return NS_ID_USR_LOCAL;
        }
        {
            char parent[NS_PATH_MAX];
            unsigned n = slen(canon);
            int pid;

            while (n > 1u && canon[n - 1u] != '/')
                n--;
            if (n > 1u)
                n--;
            memcpy(parent, canon, n);
            parent[n] = 0;
            pid = dir_id_of(parent);
            if (pid < 0)
                pid = overlay_id_of(parent);
            return pid < 0 ? NS_ID_ROOT : pid;
        }
    }

    if (packed_canon_of_dir(dir) == 0) {
        char ovpath[NS_PATH_MAX];

        if (overlay_canon_of_id(dir, ovpath) != 0 ||
            overlay_kind(ovpath) != OV_DIR)
            return -2;
        {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            int nid = overlay_dir_next_child(ovpath, start, name, &is_dir,
                                             &size);

            (void)size;
            if (nid < 0)
                return -1;
            if (copy_entry(entry, name, is_dir) != 0)
                return -2;
            return nid;
        }
    }

    if (dir == NS_ID_ROOT) {
        if (start <= NS_ID_HOME) {
            if (copy_entry(entry, "home", 1) != 0)
                return -2;
            return NS_ID_HOME;
        }
        if (start <= NS_ID_USR) {
            char usr[NS_PATH_MAX];
            const char *usr_name = "usr";

            if (overlay_ready() && !overlay_factory_visible("/usr")) {
                /* Hidden factory /usr is omitted from the packed walk. */
            } else {
                if (overlay_ready() &&
                    overlay_factory_current("/usr", usr, sizeof usr) == 0)
                    usr_name = base_of_canon(usr);
                if (copy_entry(entry, usr_name, 1) != 0)
                    return -2;
                return NS_ID_USR;
            }
        }
        if (start <= NS_ID_ETC) {
            if (copy_entry(entry, "etc", 1) != 0)
                return -2;
            return NS_ID_ETC;
        }
        if (start <= NS_ID_BOOT) {
            if (copy_entry(entry, "boot", 1) != 0)
                return -2;
            return NS_ID_BOOT;
        }
        {
            uint32_t i;
            uint32_t n = ramdisk_file_count();
            char fname[16];
            uint32_t size;

            for (i = 0; i < n; i++) {
                if (ramdisk_stat(i, fname, sizeof fname, &size) != 0)
                    continue;
                if (!is_root_factory(fname))
                    continue;
                packed_id = NS_ID_FILE0 + i;
                if ((int)packed_id >= start) {
                    char fcanon[NS_PATH_MAX];

                    fcanon[0] = '/';
                    copy_str(fcanon + 1, sizeof fcanon - 1u, fname);
                    if (overlay_ready() && overlay_hidden(fcanon))
                        continue;
                    /* Keep the packed ID after copy-up. ls.c and
                     * file_picker.c advance with last-ID-plus-one, so
                     * an overlay ID here would skip later packed names
                     * and overlay children with a lower ID. */
                    if (copy_entry(entry, fname, 0) != 0)
                        return -2;
                    return (int)packed_id;
                }
            }
        }
        if (overlay_ready() && start < OV_ID_BASE)
            start = OV_ID_BASE;
        if (overlay_ready()) {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            int nid = overlay_dir_next_child("/", start, name, &is_dir, &size);

            (void)size;
            if (nid >= 0) {
                if (copy_entry(entry, name, is_dir) != 0)
                    return -2;
                return nid;
            }
        }
        return -1;
    }

    if (dir == NS_ID_BOOT) {
        uint32_t index;
        uint32_t size;

        if (packed_lookup(BOOT_FILE, &index, &size) != 0 ||
            start > NS_ID_FILE0 + (int)index)
            return -1;
        if (copy_entry(entry, BOOT_FILE, 0) != 0)
            return -2;
        return NS_ID_FILE0 + (int)index;
    }

    if (dir == NS_ID_USR) {
        char parent[NS_PATH_MAX];

        if (canon_of_dir(dir, parent) != 0)
            return -2;
        if (start <= NS_ID_USR_BIN &&
            (!overlay_ready() || overlay_factory_visible("/usr/bin"))) {
            char child[NS_PATH_MAX];
            const char *bin_name = "bin";

            if (overlay_ready() &&
                overlay_factory_current("/usr/bin", child, sizeof child) == 0)
                bin_name = base_of_canon(child);
            if (copy_entry(entry, bin_name, 1) != 0)
                return -2;
            return NS_ID_USR_BIN;
        }
        if (start <= NS_ID_USR_LOCAL &&
            (!overlay_ready() || overlay_factory_visible("/usr/local"))) {
            char child[NS_PATH_MAX];
            const char *loc_name = "local";

            if (overlay_ready() &&
                overlay_factory_current("/usr/local", child, sizeof child) == 0)
                loc_name = base_of_canon(child);
            if (copy_entry(entry, loc_name, 1) != 0)
                return -2;
            return NS_ID_USR_LOCAL;
        }
        if (overlay_ready()) {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            int nid;

            if (start < OV_ID_BASE)
                start = OV_ID_BASE;
            nid = overlay_dir_next_child(parent, start, name, &is_dir, &size);
            (void)size;
            if (nid >= 0) {
                if (copy_entry(entry, name, is_dir) != 0)
                    return -2;
                return nid;
            }
        }
        return -1;
    }

    if (dir == NS_ID_USR_LOCAL) {
        char parent[NS_PATH_MAX];

        if (canon_of_dir(dir, parent) != 0)
            return -2;
        if (start <= NS_ID_LOCAL_BIN &&
            (!overlay_ready() || overlay_factory_visible("/usr/local/bin"))) {
            char child[NS_PATH_MAX];
            const char *bin_name = "bin";

            if (overlay_ready() &&
                overlay_factory_current("/usr/local/bin", child,
                                        sizeof child) == 0)
                bin_name = base_of_canon(child);
            if (copy_entry(entry, bin_name, 1) != 0)
                return -2;
            return NS_ID_LOCAL_BIN;
        }
        if (overlay_ready()) {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            int nid;

            if (start < OV_ID_BASE)
                start = OV_ID_BASE;
            nid = overlay_dir_next_child(parent, start, name, &is_dir, &size);
            (void)size;
            if (nid >= 0) {
                if (copy_entry(entry, name, is_dir) != 0)
                    return -2;
                return nid;
            }
        }
        return -1;
    }

    if (dir == NS_ID_USR_BIN || dir == NS_ID_ETC) {
        uint32_t i;
        uint32_t n = ramdisk_file_count();
        char fname[16];
        uint32_t size;
        char parent[NS_PATH_MAX];

        if (canon_of_dir(dir, parent) != 0)
            return -2;
        for (i = 0; i < n; i++) {
            if (ramdisk_stat(i, fname, sizeof fname, &size) != 0)
                continue;
            if (dir == NS_ID_ETC) {
                if (!is_etc_conf(fname))
                    continue;
            } else if (is_factory(fname))
                continue;
            packed_id = NS_ID_FILE0 + i;
            if ((int)packed_id >= start) {
                char fcanon[NS_PATH_MAX];

                if (child_canon(fcanon, parent, fname) != 0)
                    continue;
                if (overlay_ready() && overlay_hidden(fcanon))
                    continue;
                /* Same packed-ID rule as the factory walk at /. */
                if (copy_entry(entry, fname, 0) != 0)
                    return -2;
                return (int)packed_id;
            }
        }
        if (overlay_ready()) {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            int nid;

            if (start < OV_ID_BASE)
                start = OV_ID_BASE;
            nid = overlay_dir_next_child(parent, start, name, &is_dir, &size);
            (void)size;
            if (nid >= 0) {
                if (copy_entry(entry, name, is_dir) != 0)
                    return -2;
                return nid;
            }
        }
        return -1;
    }

    if (dir == NS_ID_HOME || dir == NS_ID_LOCAL_BIN) {
        if (overlay_ready()) {
            char name[16];
            int is_dir = 0;
            uint32_t size = 0;
            char parent[NS_PATH_MAX];
            int nid;

            if (canon_of_dir(dir, parent) != 0)
                return -2;
            if (start < OV_ID_BASE)
                start = OV_ID_BASE;
            nid = overlay_dir_next_child(parent, start, name, &is_dir, &size);
            (void)size;
            if (nid >= 0) {
                if (copy_entry(entry, name, is_dir) != 0)
                    return -2;
                return nid;
            }
        }
        return -1;
    }

    return -1;
}
