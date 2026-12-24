#ifndef TANUX_NS_H
#define TANUX_NS_H

#include <stdint.h>

/*
 * P3h logical namespace over the packed TRD1 ramdisk, plus the P4b
 * RAM overlay. There is no new on-disk format. See x86/docs/NS.md.
 */

#define NS_PATH_MAX 38u
#define NS_NAME_MAX 15u

#define NS_MISSING 0
#define NS_DIR     1
#define NS_FILE    2

/* Canonicalize PATH against CWD into OUT. Returns 0 or a SYS_* error. */
int ns_canon(const char *cwd, const char *path, char *out);

int ns_kind(const char *canon);

/* Ramdisk/synthesized view that ignores overlay shadows and whiteouts. */
int ns_ramdisk_kind(const char *canon);
int ns_ramdisk_file(const char *canon, uint32_t *index_out, uint32_t *size_out);

/* Packed ramdisk index for a canonical file path. Returns 0 on success. */
int ns_file(const char *canon, uint32_t *index_out, uint32_t *size_out);

/*
 * Resolve PATH against CWD to a packed file. Directories and missing
 * names fail.
 */
int ns_open(const char *cwd, const char *path, uint32_t *index_out,
            uint32_t *size_out);

/*
 * Resolve a spawn path to a launch basename and, when CANON_OUT is
 * non-NULL, the effective canonical path. Accepts /usr/bin/NAME, a
 * CWD-relative name, and a bare packed name. A path with a slash names
 * exactly that file: /echo is not /usr/bin/echo. Overlay files at the
 * resolved path are the image that runs. A whiteout hides the packed
 * program.
 */
int ns_spawn(const char *cwd, const char *path, char *name_out,
             char *canon_out);

typedef void (*ns_list_fn)(const char *name, uint32_t size, int is_dir,
                           void *ctx);

/* List a canonical directory. Returns 0 or a SYS_* error. */
int ns_list(const char *canon, ns_list_fn fn, void *ctx);

/* GBC-style resolve: directory IDs 1–6 and 255, file IDs 32+index. */
int ns_resolve_id(const char *cwd, const char *path);

/*
 * dir_next: copy one visible name into ENTRY (13 bytes). Directories
 * append '/'. Returns the entry ID, -1 at end, or -2 for a bad directory.
 * Packed names keep 32+index after copy-up. dir -1 walks parents;
 * start 255 means the live CWD.
 */
int ns_dir_next(const char *cwd, int dir, int start, char *entry);

#endif
