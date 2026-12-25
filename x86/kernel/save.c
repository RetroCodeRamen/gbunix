#include "cpu.h"
#include "fdc.h"
#include "overlay.h"
#include "power.h"
#include "ramdisk.h"
#include "save.h"
#include "serial.h"
#include "syscall.h"
#include "vga.h"

#include <stddef.h>
#include <stdint.h>

void *memcpy(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);
int memcmp(const void *a, const void *b, size_t n);

/* The save area is cylinders 25-79, after every boot sector. */
#define FLAG_LBA     900u
#define SLOT_LBA(i)  (936u + (i) * SLOT_SECTORS)
#define SLOT_SECTORS 972u
#define SLOT_BYTES   ((SLOT_SECTORS - 1u) * 512u)

#define FLAG_MAGIC 0x46535854u /* 'TXSF' */
#define SAVE_MAGIC 0x56535854u /* 'TXSV' */
#define SAVE_VERSION 1u

/* The ramdisk load window is free once ramdisk_init has copied it. */
#define WBUF_PHYS RAMDISK_LOAD_PHYS
#define RBUF_PHYS (RAMDISK_LOAD_PHYS + 0x4000u)
#define WBUF ((uint8_t *)WBUF_PHYS)
#define RBUF ((uint8_t *)RBUF_PHYS)

/* Results after the FDC_ codes. */
#define SAVE_OTHER   4
#define SAVE_FULL    5
#define SAVE_BLOCKED 6
#define SAVE_DAMAGED 7

static const char *const why[] = {
    [FDC_FAIL] = "the floppy could not be read or written",
    [FDC_WP] = "the floppy is write-protected",
    [FDC_NODISK] = "there is no floppy in the drive",
    [SAVE_OTHER] = "this is not the floppy TanuX started from",
    [SAVE_FULL] = "the floppy is full; delete some files",
    [SAVE_BLOCKED] = "the saved files could not be read at the start",
};

struct save_hdr {
    uint32_t magic;
    uint32_t version;
    uint32_t seq;
    uint32_t entries;
    uint32_t bytes;
    uint32_t crc;
    char binds[OV_BINDS_BYTES];
    uint32_t hdr_crc; /* of everything above */
};

static struct save_hdr hdr[2];
static uint32_t disk_id[3]; /* CRCs of the boot sector and both headers */
static unsigned torn;       /* disk_id bits of headers whose write failed */
static int cur;             /* slot that holds the good copy, or -1 */
static uint32_t saved;      /* overlay_changes() at the last load or save */
static int ready;
static int blocked;
static int unclean; /* the dirty flag is set on the disk */
static int touched;
static volatile int busy;
static uint32_t old_flags;

/* The stream now read or written. */
static uint32_t io_lba;
static uint32_t io_at;
static uint32_t io_have;
static uint32_t io_crc;

static void say(const char *s)
{
    vga_puts(s);
    serial_puts(s);
}

static void say_why(const char *what, int rc)
{
    say(what);
    say(why[rc]);
    say("\n");
}

static uint32_t crc_add(uint32_t crc, const uint8_t *p, uint32_t n)
{
    unsigned bit;

    while (n--) {
        crc ^= *p++;
        for (bit = 0; bit < 8u; bit++)
            crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return crc;
}

static int hdr_ok(const struct save_hdr *h)
{
    return h->magic == SAVE_MAGIC && h->version == SAVE_VERSION &&
           h->entries <= OV_MAX_ENTRIES && h->bytes <= SLOT_BYTES &&
           h->hdr_crc == crc_add(0, (const uint8_t *)h,
                                 offsetof(struct save_hdr, hdr_crc));
}

/* ---- disk sessions ---- */

/* The last three sectors read here also fill hdr[]. */
static int read_id(uint32_t *id)
{
    static const uint16_t lba[3] = { 0, SLOT_LBA(0), SLOT_LBA(1) };
    unsigned i;

    for (i = 0; i < 3u; i++) {
        int rc = fdc_rw(lba[i], 1, RBUF_PHYS, 0);

        /* A power cut can leave a header unreadable. That is a damaged
         * copy, not a reason to give up the other one. */
        if (rc == FDC_FAIL && i > 0)
            memset(RBUF, 0xFF, 512);
        else if (rc != FDC_OK)
            return rc;
        /* Without hdr_crc: a CRC over data and its own CRC is always 0,
         * so every good header would look like a blank sector. */
        id[i] = crc_add(0, RBUF, i > 0 ? offsetof(struct save_hdr, hdr_crc) : 512u);
        if (i > 0)
            memcpy(&hdr[i - 1u], RBUF, sizeof hdr[0]);
    }
    return FDC_OK;
}

static int disk_start(void)
{
    busy = 1;
    old_flags = cpu_save_flags();
    cpu_sti(); /* keys typed meanwhile are kept */
    return fdc_begin();
}

static void disk_stop(void)
{
    fdc_end();
    cpu_restore_flags(old_flags);
    busy = 0;
}

/* Never write to a disk that is not the one the files came from. */
static int disk_start_same(void)
{
    uint32_t id[3];
    unsigned i;
    int rc = disk_start();

    if (rc == FDC_OK)
        rc = read_id(id);
    for (i = 0; rc == FDC_OK && i < 3u; i++) {
        if (id[i] != disk_id[i] && !(torn & (1u << i)))
            rc = SAVE_OTHER;
    }
    return rc;
}

/* Write N sectors from WBUF and read them back. */
static int write_checked(uint32_t lba, unsigned n)
{
    unsigned i;

    for (i = 0; i < 2u; i++) {
        int rc = fdc_rw(lba, n, WBUF_PHYS, 1);

        if (rc == FDC_OK)
            rc = fdc_rw(lba, n, RBUF_PHYS, 0);
        if (rc != FDC_OK)
            return rc;
        if (memcmp(WBUF, RBUF, n * 512u) == 0)
            return FDC_OK;
    }
    return FDC_FAIL;
}

static int write_flag(uint32_t dirty)
{
    int rc;

    memset(WBUF, 0, 512);
    ((uint32_t *)WBUF)[0] = FLAG_MAGIC;
    ((uint32_t *)WBUF)[1] = dirty;
    rc = write_checked(FLAG_LBA, 1);
    if (rc == FDC_OK)
        unclean = (int)dirty;
    return rc;
}

/* ---- saving ---- */

static int flush(void)
{
    unsigned n = (io_at + 511u) / 512u;
    int rc;

    if (n == 0)
        return FDC_OK;
    memset(WBUF + io_at, 0, n * 512u - io_at);
    rc = write_checked(io_lba, n);
    io_lba += n;
    io_at = 0;
    return rc;
}

/* Append N bytes: from SRC, or from overlay file SLOT when SRC is 0. */
static int put(const void *src, int slot, uint32_t n)
{
    uint32_t done = 0;

    while (done < n) {
        uint32_t room = (FDC_TRACK - io_lba % FDC_TRACK) * 512u - io_at;
        uint32_t chunk = n - done < room ? n - done : room;

        if (src)
            memcpy(WBUF + io_at, (const uint8_t *)src + done, chunk);
        else if (overlay_pread_slot(slot, done, WBUF + io_at, chunk) !=
                 (int)chunk)
            return FDC_FAIL;
        io_crc = crc_add(io_crc, WBUF + io_at, chunk);
        io_at += chunk;
        done += chunk;
        if (chunk == room) {
            int rc = flush();

            if (rc != FDC_OK)
                return rc;
        }
    }
    return FDC_OK;
}

static int save_all(void)
{
    struct save_hdr *h = (struct save_hdr *)WBUF;
    struct ov_rec rec;
    int slot;
    uint32_t seq = 1;
    uint32_t entries = 0;
    uint32_t bytes = 0;
    unsigned i;
    int rc;

    for (i = 0; i < OV_MAX_ENTRIES; i++) {
        if (overlay_export(i, &rec)) {
            entries++;
            bytes += sizeof rec + rec.size;
        }
    }
    if (bytes > SLOT_BYTES)
        return SAVE_FULL;
    rc = disk_start_same();
    /* Never the good copy; without one, rather the blank slot. */
    slot = cur == 0 || (cur < 0 && hdr[0].magic != 0);
    for (i = 0; i < 2u; i++) {
        if (hdr_ok(&hdr[i]) && hdr[i].seq >= seq)
            seq = hdr[i].seq + 1u;
    }
    io_lba = SLOT_LBA((unsigned)slot) + 1u;
    io_at = 0;
    io_crc = 0;
    for (i = 0; rc == FDC_OK && i < OV_MAX_ENTRIES; i++) {
        if (!overlay_export(i, &rec))
            continue;
        rc = put(&rec, 0, sizeof rec);
        if (rc == FDC_OK)
            rc = put(0, (int)i, rec.size);
    }
    if (rc == FDC_OK)
        rc = flush();
    if (rc != FDC_OK)
        return rc;
    /* The header goes last: until it is whole, the old copy counts. */
    memset(WBUF, 0, 512);
    h->magic = SAVE_MAGIC;
    h->version = SAVE_VERSION;
    h->seq = seq;
    h->entries = entries;
    h->bytes = bytes;
    h->crc = io_crc;
    memcpy(h->binds, overlay_binds(), sizeof h->binds);
    h->hdr_crc = crc_add(0, WBUF, offsetof(struct save_hdr, hdr_crc));
    torn |= 2u << slot; /* if this fails, the header may be old or new */
    rc = write_checked(SLOT_LBA((unsigned)slot), 1);
    if (rc != FDC_OK)
        return rc;
    torn &= ~(2u << slot);
    memcpy(&hdr[slot], WBUF, sizeof hdr[0]);
    disk_id[slot + 1] = h->hdr_crc;
    cur = slot;
    saved = overlay_changes();
    if (write_flag(0) != FDC_OK)
        say("store: the next start may warn about an unclean stop\n");
    return FDC_OK;
}

/* Shutdown hook. A failure stops the shutdown, so nothing is lost yet. */
static int save_hook(void)
{
    int rc;

    if (!save_changed()) {
        /* Clears an old warning. There is nothing to lose if it fails. */
        if (unclean && !blocked) {
            if (disk_start_same() == FDC_OK)
                (void)write_flag(0);
            disk_stop();
        }
        return 0;
    }
    say("store: saving files to the floppy\n");
    rc = SAVE_BLOCKED;
    if (!blocked) {
        rc = save_all();
        if (rc != SAVE_FULL)
            disk_stop();
    }
    if (rc == FDC_OK) {
        say("store: files saved\n");
        return 0;
    }
    say_why("store: not saved: ", rc);
    say("store: the last saved copy is kept\n");
    return rc == SAVE_FULL ? SYS_ENOSPC : rc == FDC_WP ? SYS_EROFS : SYS_EIO;
}

/* ---- loading ---- */

/* Read N bytes: to DST, to overlay file SLOT, or only into the CRC. */
static int take(void *dst, int slot, uint32_t n)
{
    uint32_t done = 0;

    while (done < n) {
        uint32_t chunk;

        if (io_at == io_have) {
            unsigned count = FDC_TRACK - io_lba % FDC_TRACK;
            int rc = fdc_rw(io_lba, count, RBUF_PHYS, 0);

            if (rc != FDC_OK)
                return rc;
            io_lba += count;
            io_at = 0;
            io_have = count * 512u;
        }
        chunk = io_have - io_at;
        if (chunk > n - done)
            chunk = n - done;
        if (dst)
            memcpy((uint8_t *)dst + done, RBUF + io_at, chunk);
        else if (slot >= 0) {
            if (overlay_pwrite_slot(slot, done, RBUF + io_at, chunk, 0) != 0)
                return FDC_FAIL;
        } else
            io_crc = crc_add(io_crc, RBUF + io_at, chunk);
        io_at += chunk;
        done += chunk;
    }
    return FDC_OK;
}

static void rewind_slot(unsigned i)
{
    io_lba = SLOT_LBA(i) + 1u;
    io_at = 0;
    io_have = 0;
    io_crc = 0;
}

/* Check the whole copy first; only then touch the overlay. */
static int load_slot(unsigned i)
{
    const struct save_hdr *h = &hdr[i];
    struct ov_rec rec;
    uint32_t n;
    int rc;

    rewind_slot(i);
    rc = take(0, -1, h->bytes);
    if (rc != FDC_OK)
        return rc;
    if (io_crc != h->crc)
        return SAVE_DAMAGED;
    rewind_slot(i);
    for (n = 0; n < h->entries; n++) {
        int slot;

        rc = take(&rec, -1, sizeof rec);
        if (rc != FDC_OK)
            return rc;
        slot = overlay_import(&rec);
        if (slot < 0)
            return FDC_FAIL;
        rc = take(0, slot, rec.size);
        if (rc != FDC_OK)
            return rc;
    }
    memcpy(overlay_binds(), h->binds, sizeof h->binds);
    return FDC_OK;
}

static int load(void)
{
    int damaged = 0;
    int unread = FDC_OK;
    unsigned tries;
    unsigned i;
    int rc = disk_start();

    if (rc == FDC_OK)
        rc = read_id(disk_id);
    if (rc != FDC_OK)
        return rc;
    rc = fdc_rw(FLAG_LBA, 1, RBUF_PHYS, 0);
    if (rc != FDC_OK && rc != FDC_FAIL)
        return rc;
    /* An unreadable flag was being written when the power went. */
    unclean = rc == FDC_FAIL || (((uint32_t *)RBUF)[0] == FLAG_MAGIC &&
                                 ((uint32_t *)RBUF)[1] == 1u);
    for (i = 0; i < 2u; i++) {
        if (hdr[i].magic != 0 && !hdr_ok(&hdr[i])) {
            damaged = 1;
            hdr[i].magic = 0;
        }
    }
    for (tries = 0; tries < 2u; tries++) {
        i = hdr[1].magic == SAVE_MAGIC &&
            (hdr[0].magic != SAVE_MAGIC || hdr[1].seq > hdr[0].seq);
        if (hdr[i].magic != SAVE_MAGIC)
            break;
        rc = load_slot(i);
        if (rc == FDC_OK) {
            cur = (int)i;
            say(damaged ? "store: a saved copy is damaged; the other one was loaded\n"
                        : "store: saved files loaded\n");
            return FDC_OK;
        }
        if (rc == FDC_FAIL) {
            unread = rc;
            overlay_init(); /* drop what was loaded so far */
        } else if (rc != SAVE_DAMAGED)
            return rc;
        damaged = 1;
        hdr[i].magic = 0;
    }
    if (unread != FDC_OK)
        return unread; /* it may be readable next time: do not replace it */
    if (damaged)
        say("store: the saved files are damaged and were not loaded\n");
    else
        serial_puts("store: no saved files\n");
    return FDC_OK;
}

void save_init(void)
{
    int rc;

    cur = -1;
    if (!overlay_ready())
        return;
    rc = load();
    disk_stop();
    if (rc != FDC_OK) {
        overlay_init();
        blocked = 1;
        say_why("store: saved files not loaded: ", rc);
        say("store: changes will not be saved; restart to try again\n");
    }
    if (unclean)
        say("store: TanuX was not shut down; unsaved changes are lost\n");
    saved = overlay_changes();
    ready = power_hook_add(save_hook) == 0;
}

/* ---- changes ---- */

int save_changed(void)
{
    return ready && overlay_changes() != saved;
}

int save_busy(void)
{
    return busy;
}

void save_touch(void)
{
    int rc;

    if (touched || !save_changed())
        return;
    touched = 1;
    if (blocked || unclean)
        return;
    rc = disk_start_same();
    if (rc == FDC_OK)
        rc = write_flag(1);
    disk_stop();
    if (rc != FDC_OK)
        say_why("store: changes stay in RAM: ", rc);
}
