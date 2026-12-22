#include "ns.h"
#include "ramdisk.h"
#include "syscall.h"

#include <stdint.h>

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

static int is_factory(const char *name)
{
    return names_eq(name, "README.TXT") || names_eq(name, "motd.txt");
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

int ns_kind(const char *canon)
{
    const char *base;
    uint32_t index;
    uint32_t size;

    if (canon == 0 || canon[0] != '/')
        return NS_MISSING;
    if (names_eq(canon, "/") || names_eq(canon, "/home") ||
        names_eq(canon, "/usr") || names_eq(canon, "/usr/bin") ||
        names_eq(canon, "/usr/local") || names_eq(canon, "/usr/local/bin"))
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
    if (is_factory(base)) {
        if (names_eq(canon, "/README.TXT") || names_eq(canon, "/motd.txt"))
            return NS_FILE;
        return NS_MISSING;
    }
    if (canon[1] == 'u' && canon[2] == 's' && canon[3] == 'r' &&
        canon[4] == '/' && canon[5] == 'b' && canon[6] == 'i' &&
        canon[7] == 'n' && canon[8] == '/' && names_eq(canon + 9, base))
        return NS_FILE;
    return NS_MISSING;
}

int ns_file(const char *canon, uint32_t *index_out, uint32_t *size_out)
{
    const char *base;

    if (ns_kind(canon) != NS_FILE)
        return -1;
    base = base_of_canon(canon);
    return packed_lookup(base, index_out, size_out);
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

int ns_spawn(const char *cwd, const char *path, char *name_out)
{
    char canon[NS_PATH_MAX];
    const char *base;
    uint32_t index;
    uint32_t size;
    int rc;

    if (name_out)
        name_out[0] = 0;
    if (path == 0 || path[0] == 0)
        return SYS_EINVAL;
    if (!ramdisk_ready())
        return SYS_ENOENT;

    rc = ns_canon(cwd, path, canon);
    if (rc == 0 && ns_file(canon, &index, &size) == 0 &&
        !is_factory(base_of_canon(canon))) {
        return copy_str(name_out, NS_NAME_MAX + 1u, base_of_canon(canon)) == 0
                   ? 0
                   : SYS_ENAMETOOLONG;
    }

    base = base_of_canon(path);
    if (base == 0 || base[0] == 0)
        return SYS_EINVAL;

    /* Retained packed basename and explicit /NAME launches. */
    if (!has_slash(path) || (path[0] == '/' && !has_slash(path + 1))) {
        if (packed_lookup(base, &index, &size) == 0 && !is_factory(base))
            return copy_str(name_out, NS_NAME_MAX + 1u, base) == 0
                       ? 0
                       : SYS_ENAMETOOLONG;
    }
    return rc != 0 ? rc : SYS_ENOENT;
}

static int list_packed(ns_list_fn fn, void *ctx, int factory_only,
                       int programs_only)
{
    uint32_t i;
    uint32_t n;
    char name[16];
    uint32_t size;

    n = ramdisk_file_count();
    for (i = 0; i < n; i++) {
        if (ramdisk_stat(i, name, sizeof name, &size) != 0)
            continue;
        if (factory_only && !is_factory(name))
            continue;
        if (programs_only && is_factory(name))
            continue;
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
        if (fn) {
            fn("home", 0, 1, ctx);
            fn("usr", 0, 1, ctx);
        }
        /* Factory files live at /. Packed programs are also printed here
         * so retained G-Shell ls at the default CWD still lists chello.
         * Path-accurate open/resolve still require /usr/bin/NAME. */
        return list_packed(fn, ctx, 0, 0);
    }
    if (names_eq(canon, "/usr")) {
        if (fn) {
            fn("bin", 0, 1, ctx);
            fn("local", 0, 1, ctx);
        }
        return 0;
    }
    if (names_eq(canon, "/usr/bin"))
        return list_packed(fn, ctx, 0, 1);
    /* /home, /usr/local, /usr/local/bin are empty directories. */
    return 0;
}

#define NS_ID_HOME       1
#define NS_ID_USR        2
#define NS_ID_USR_BIN    3
#define NS_ID_USR_LOCAL  4
#define NS_ID_LOCAL_BIN  5
#define NS_ID_ROOT       255
#define NS_ID_FILE0      32

static int dir_id_of(const char *canon)
{
    if (names_eq(canon, "/"))
        return NS_ID_ROOT;
    if (names_eq(canon, "/home"))
        return NS_ID_HOME;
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

static const char *canon_of_dir(int id)
{
    if (id == NS_ID_ROOT)
        return "/";
    if (id == NS_ID_HOME)
        return "/home";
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
        } else {
            const char *from = canon_of_dir(start);
            if (from == 0)
                return -2;
            if (copy_str(canon, sizeof canon, from) != 0)
                return -2;
        }
        id = dir_id_of(canon);
        if (id < 0)
            return -2;
        if (id == NS_ID_ROOT)
            return -1;
        base = base_of_canon(canon);
        if (copy_entry(entry, base, 0) != 0)
            return -2;
        if (names_eq(canon, "/home") || names_eq(canon, "/usr"))
            return NS_ID_ROOT;
        if (names_eq(canon, "/usr/bin") || names_eq(canon, "/usr/local"))
            return NS_ID_USR;
        if (names_eq(canon, "/usr/local/bin"))
            return NS_ID_USR_LOCAL;
        return -2;
    }

    if (canon_of_dir(dir) == 0)
        return -2;

    if (dir == NS_ID_ROOT) {
        if (start <= NS_ID_HOME) {
            if (copy_entry(entry, "home", 1) != 0)
                return -2;
            return NS_ID_HOME;
        }
        if (start <= NS_ID_USR) {
            if (copy_entry(entry, "usr", 1) != 0)
                return -2;
            return NS_ID_USR;
        }
        {
            uint32_t i;
            uint32_t n = ramdisk_file_count();
            char fname[16];
            uint32_t size;

            for (i = 0; i < n; i++) {
                if (ramdisk_stat(i, fname, sizeof fname, &size) != 0)
                    continue;
                if (!is_factory(fname))
                    continue;
                packed_id = NS_ID_FILE0 + i;
                if ((int)packed_id >= start) {
                    if (copy_entry(entry, fname, 0) != 0)
                        return -2;
                    return (int)packed_id;
                }
            }
        }
        return -1;
    }

    if (dir == NS_ID_USR) {
        if (start <= NS_ID_USR_BIN) {
            if (copy_entry(entry, "bin", 1) != 0)
                return -2;
            return NS_ID_USR_BIN;
        }
        if (start <= NS_ID_USR_LOCAL) {
            if (copy_entry(entry, "local", 1) != 0)
                return -2;
            return NS_ID_USR_LOCAL;
        }
        return -1;
    }

    if (dir == NS_ID_USR_LOCAL) {
        if (start <= NS_ID_LOCAL_BIN) {
            if (copy_entry(entry, "bin", 1) != 0)
                return -2;
            return NS_ID_LOCAL_BIN;
        }
        return -1;
    }

    if (dir == NS_ID_USR_BIN) {
        uint32_t i;
        uint32_t n = ramdisk_file_count();
        char fname[16];
        uint32_t size;

        for (i = 0; i < n; i++) {
            if (ramdisk_stat(i, fname, sizeof fname, &size) != 0)
                continue;
            if (is_factory(fname))
                continue;
            packed_id = NS_ID_FILE0 + i;
            if ((int)packed_id >= start) {
                if (copy_entry(entry, fname, 0) != 0)
                    return -2;
                return (int)packed_id;
            }
        }
        return -1;
    }

    /* /home and /usr/local/bin are empty. */
    return -1;
}
