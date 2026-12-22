#ifndef TANUX_NS_H
#define TANUX_NS_H

#include <stdint.h>

/*
 * P3h read-only logical namespace over the packed TRD1 ramdisk.
 * There is no new on-disk format. See x86/docs/NS.md.
 */

#define NS_PATH_MAX 38u
#define NS_NAME_MAX 15u

#define NS_MISSING 0
#define NS_DIR     1
#define NS_FILE    2

/* Canonicalize PATH against CWD into OUT. Returns 0 or a SYS_* error. */
int ns_canon(const char *cwd, const char *path, char *out);

int ns_kind(const char *canon);

/* Packed ramdisk index for a canonical file path. Returns 0 on success. */
int ns_file(const char *canon, uint32_t *index_out, uint32_t *size_out);

/*
 * Resolve PATH against CWD to a packed file. Directories and missing
 * names fail.
 */
int ns_open(const char *cwd, const char *path, uint32_t *index_out,
            uint32_t *size_out);

/*
 * Resolve a spawn path to a packed ramdisk basename. Accepts
 * /usr/bin/NAME, a CWD-relative packed name, a packed basename, and
 * an explicit /NAME for retained /echo launches.
 */
int ns_spawn(const char *cwd, const char *path, char *name_out);

typedef void (*ns_list_fn)(const char *name, uint32_t size, int is_dir,
                           void *ctx);

/* List a canonical directory. Returns 0 or a SYS_* error. */
int ns_list(const char *canon, ns_list_fn fn, void *ctx);

#endif
