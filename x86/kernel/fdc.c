#include "cpu.h"
#include "fdc.h"
#include "io.h"
#include "pit.h"

#include <stdint.h>

#define DOR  0x3F2
#define MSR  0x3F4
#define FIFO 0x3F5
#define DIR  0x3F7 /* read: bit 7 disk changed or missing */
#define CCR  0x3F7 /* write: data rate */

#define DOR_RESET 0x18 /* motor A, DMA on, controller held in reset */
#define DOR_ON    0x1C /* motor A, DMA on, drive A */
#define DOR_IDLE  0x0C

#define PIT_CH0    0x40
#define PIT_CMD    0x43
#define PIT_RELOAD (1193182u / PIT_HZ)
#define PIT_MS     2386u /* mode 3 counts down by two */

#define TRIES 3u

struct timer {
    uint32_t left;
    uint32_t last;
};

static uint32_t pit_count(void)
{
    uint32_t flags = cpu_save_flags();
    uint32_t n;

    cpu_cli();
    outb(PIT_CMD, 0x00);
    n = inb(PIT_CH0);
    n |= (uint32_t)inb(PIT_CH0) << 8;
    cpu_restore_flags(flags);
    return n;
}

static void timer_start(struct timer *t, uint32_t ms)
{
    t->left = ms * PIT_MS;
    t->last = pit_count();
}

static int timer_done(struct timer *t)
{
    uint32_t now = pit_count();
    uint32_t gone = t->last >= now ? t->last - now : t->last + PIT_RELOAD - now;

    t->last = now;
    if (gone >= t->left)
        return 1;
    t->left -= gone;
    return 0;
}

void fdc_delay(uint32_t ms)
{
    struct timer t;

    timer_start(&t, ms);
    while (!timer_done(&t))
        ;
}

/* Wait until the controller wants a byte (0x80) or has one (0xC0). */
static int wait_fifo(uint8_t want, uint32_t ms)
{
    struct timer t;

    timer_start(&t, ms);
    while ((inb(MSR) & 0xC0) != want) {
        if (timer_done(&t))
            return -1;
    }
    return 0;
}

static int send(const uint8_t *cmd, unsigned n)
{
    while (n--) {
        if (wait_fifo(0x80, 500) != 0)
            return -1;
        outb(FIFO, *cmd++);
    }
    return 0;
}

static int get(void)
{
    return wait_fifo(0xC0, 500) != 0 ? -1 : inb(FIFO);
}

/* Sense Interrupt: ST0, 0x80 when nothing has happened yet, or -1. */
static int sense(int *cyl)
{
    static const uint8_t cmd = 0x08;
    int st0;

    if (send(&cmd, 1) != 0)
        return -1;
    st0 = get();
    if (st0 >= 0 && st0 != 0x80)
        *cyl = get();
    return st0;
}

/* Seek, or recalibrate to cylinder 0. */
static int move(unsigned cyl, unsigned head, int recal)
{
    uint8_t cmd[3];
    struct timer t;
    int at = -1;

    cmd[0] = recal ? 0x07 : 0x0F;
    cmd[1] = (uint8_t)(head << 2);
    cmd[2] = (uint8_t)cyl;
    if (send(cmd, recal ? 2u : 3u) != 0)
        return -1;
    timer_start(&t, 3000);
    for (;;) {
        int st0;

        fdc_delay(1);
        st0 = sense(&at);
        if (st0 < 0 || timer_done(&t))
            return -1;
        if (st0 & 0x20) {
            if ((st0 & 0xC0) != 0 || at != (int)cyl)
                return -1;
            fdc_delay(15); /* the head settles */
            return 0;
        }
    }
}

static int reset(void)
{
    static const uint8_t setup[] = {
        0x03, 0xDF, 0x02,      /* specify: 3 ms steps, DMA */
        0x13, 0x00, 0x1A, 0x00 /* configure: FIFO on, no drive polling */
    };
    unsigned i;
    int cyl;

    outb(DOR, DOR_RESET);
    fdc_delay(1);
    outb(DOR, DOR_ON);
    outb(CCR, 0); /* 500 kbit/s */
    fdc_delay(1);
    for (i = 0; i < 4u; i++) {
        if (sense(&cyl) < 0)
            return -1;
    }
    if (send(setup, sizeof setup) != 0)
        return -1;
    /* One recalibrate may stop short of track 0. */
    return move(0, 0, 1) == 0 || move(0, 0, 1) == 0 ? 0 : -1;
}

/* The disk-change line clears on a step only when a disk is in. */
static int disk_missing(void)
{
    (void)move(1, 0, 0);
    return (inb(DIR) & 0x80) != 0;
}

int fdc_begin(void)
{
    int rc = reset();

    fdc_delay(500); /* the motor reaches full speed */
    return rc == 0 ? FDC_OK : FDC_FAIL;
}

void fdc_end(void)
{
    outb(DOR, DOR_IDLE);
}

static void dma_setup(uint32_t phys, uint32_t bytes, int write)
{
    bytes--;
    outb(0x0A, 0x06); /* mask channel 2 */
    outb(0x0C, 0);
    outb(0x0B, write ? 0x4A : 0x46);
    outb(0x04, (uint8_t)phys);
    outb(0x04, (uint8_t)(phys >> 8));
    outb(0x81, (uint8_t)(phys >> 16));
    outb(0x05, (uint8_t)bytes);
    outb(0x05, (uint8_t)(bytes >> 8));
    outb(0x0A, 0x02);
}

static int transfer(uint32_t lba, unsigned n, uint32_t phys, int write)
{
    uint8_t cmd[9];
    int st[7];
    unsigned i;
    unsigned cyl = lba / (2u * FDC_TRACK);
    unsigned head = (lba / FDC_TRACK) & 1u;

    if (move(cyl, head, 0) != 0)
        return FDC_FAIL;
    dma_setup(phys, n * 512u, write);
    cmd[0] = write ? 0x45 : 0x46;
    cmd[1] = (uint8_t)(head << 2);
    cmd[2] = (uint8_t)cyl;
    cmd[3] = (uint8_t)head;
    cmd[4] = (uint8_t)(lba % FDC_TRACK + 1u);
    cmd[5] = 2; /* 512-byte sectors */
    cmd[6] = FDC_TRACK;
    cmd[7] = 0x1B;
    cmd[8] = 0xFF;
    if (send(cmd, sizeof cmd) != 0 || wait_fifo(0xC0, 3000) != 0)
        return FDC_FAIL;
    for (i = 0; i < 7u; i++) {
        st[i] = get();
        if (st[i] < 0)
            return FDC_FAIL;
    }
    if (write && (st[1] & 0x02))
        return FDC_WP;
    return (st[0] & 0xC0) == 0 ? FDC_OK : FDC_FAIL;
}

int fdc_rw(uint32_t lba, unsigned n, uint32_t phys, int write)
{
    unsigned i;

    for (i = 0; i < TRIES; i++) {
        int rc = transfer(lba, n, phys, write);

        if (rc != FDC_FAIL)
            return rc;
        if (reset() == 0 && disk_missing())
            return FDC_NODISK;
    }
    return FDC_FAIL;
}
