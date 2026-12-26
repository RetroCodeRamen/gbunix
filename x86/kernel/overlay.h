#ifndef TANUX_OVERLAY_H
#define TANUX_OVERLAY_H

#include <stdint.h>

/*
 * P4b writable RAM overlay on the read-only TRD1 ramdisk.
 * Follows GBUFS overlay semantics where practical. Writes live in
 * PMM-owned pages; save.c loads them from the boot floppy and writes them
 * back at a clean shutdown. See x86/docs/OVERLAY.md.
 */

#define OV_MAX_ENTRIES 128u
#define OV_MAX_DATA    1048576u
#define OV_NAME_MAX    11u
#define OV_PATH_MAX    38u
/* Packed IDs are 32+index and may reach 32+RAMDISK_MAX_FILES-1.
 * Overlay IDs start after that packed range so dir_next last-ID-plus-one
 * walks still see overlay children. Overlay IDs stay below NS_ID_ROOT 255
 * and inside the 13-byte GBC dir_next entry, which carries the name, not
 * the ID. The ID itself is an int. */
#define OV_ID_BASE     112
#define OV_REPLACE_MAX 224u
#define OV_ABSENT      0xffffu
#define OV_ANY         0xfffeu

#define OV_NONE     0
#define OV_FILE     1
#define OV_DIR      2
#define OV_WHITEOUT 3

void overlay_init(void);
int overlay_ready(void);
uint32_t overlay_entry_count(void);
uint32_t overlay_data_bytes(void);
uint32_t overlay_page_count(void);

int overlay_kind(const char *canon);
int overlay_hidden(const char *canon);
/* True only when a live overlay file occupies CANON. No ramdisk fallback. */
int overlay_has_file(const char *canon);
int overlay_file_size(const char *canon, uint32_t *size_out);
int overlay_pread(const char *canon, uint32_t offset, void *dst, uint32_t n);

typedef void (*ov_list_fn)(const char *name, uint32_t size, int is_dir,
                           void *ctx);
int overlay_list_children(const char *parent, ov_list_fn fn, void *ctx);

int overlay_mkdir(const char *canon);
int overlay_unlink(const char *canon);
int overlay_rmdir(const char *canon);
int overlay_rename(const char *old_canon, const char *new_name);
int overlay_restore(const char *canon);

/* Open helpers return overlay slot >=0, or a SYS_* error. */
int overlay_create(const char *canon);
int overlay_openwrite(const char *canon, int truncate);
int overlay_pwrite_slot(int slot, uint32_t offset, const void *src,
                        uint32_t n, uint32_t *size_out);
int overlay_truncate_slot(int slot, uint32_t *size_out);
int overlay_slot_size(int slot, uint32_t *size_out);
int overlay_pread_slot(int slot, uint32_t offset, void *dst, uint32_t n);
int overlay_canwrite(const char *canon);
int overlay_replace_if(const char *canon, const void *data, uint32_t len,
                       const void *expected, uint32_t expected_len);

/* Drop a retired overlay slot after the last descriptor closes. */
void overlay_note_close(int slot);

int overlay_id_of(const char *canon);
int overlay_canon_of_id(int id, char *out);
int overlay_dir_next_child(const char *parent, int start, char *name_out,
                           int *is_dir_out, uint32_t *size_out);

/*
 * Factory-directory bindings. ORIG is a synthesized factory path such
 * as /usr/bin. MAP writes the packed lookup path for a visible path.
 * CURRENT writes the live name of a factory directory. MAP returns 0
 * on success and -1 when the factory path is hidden or was renamed
 * away from that original name.
 */
int overlay_map_factory(const char *visible, char *mapped, unsigned cap);
int overlay_factory_current(const char *orig, char *out, unsigned cap);
int overlay_factory_visible(const char *orig);

/* ---- floppy save (save.c) ---- */

/* One entry as stored on the floppy; a file's SIZE bytes follow it. */
struct ov_rec {
    uint32_t size;
    uint8_t kind;
    uint8_t zero;
    char path[OV_PATH_MAX];
};

#define OV_BINDS_BYTES 48u

/* Grows with every change that a save would store. */
uint32_t overlay_changes(void);
/* Fill REC from entry SLOT. Returns 0 when there is nothing to save. */
int overlay_export(unsigned slot, struct ov_rec *rec);
/* Add a saved entry; a file starts empty. Returns its slot, or -1. */
int overlay_import(const struct ov_rec *rec);
/* The names of renamed factory directories, OV_BINDS_BYTES long. */
char *overlay_binds(void);

#endif
