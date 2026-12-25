#include "cpu.h"
#include "io.h"
#include "mouse.h"
#include "pit.h"

#include <stdint.h>

#define PS2_DATA   0x60
#define PS2_STATUS 0x64
#define PS2_CMD    0x64

#define ST_OUT 0x01u /* a byte waits in PS2_DATA */
#define ST_IN  0x02u /* the controller is still busy with our byte */
#define ST_AUX 0x20u /* that byte came from the mouse */

#define CFG_AUX_IRQ 0x02u
#define CFG_AUX_OFF 0x20u

#define ACK        0xFAu
#define POLL_MAX   100000u
#define QUEUE_MAX  8u
#define STALE_TICKS 50u /* half a second */

/* Move by DX, DY and then hold BUTTONS. Plain movement collects in one
 * entry, so the queue grows only with button changes. */
struct move {
    int dx;
    int dy;
    uint8_t buttons;
    uint8_t change;
};

static struct move queue[QUEUE_MAX];
static unsigned q_head;
static unsigned q_count;
static uint8_t live;     /* buttons of the newest packet */
static uint8_t reported; /* buttons at the last mouse_take */
static uint8_t holdoff;
static uint8_t present;
static uint8_t packet[3];
static unsigned have;
static uint32_t last_tick;

static int wait_write(void)
{
    unsigned i;

    for (i = 0; i < POLL_MAX; i++) {
        if ((inb(PS2_STATUS) & ST_IN) == 0)
            return 1;
    }
    return 0;
}

static void command(uint8_t value)
{
    (void)wait_write();
    outb(PS2_CMD, value);
}

static void data(uint8_t value)
{
    (void)wait_write();
    outb(PS2_DATA, value);
}

/* Next byte from the mouse (AUX set) or the controller; -1 if none. */
static int reply(unsigned aux)
{
    unsigned i;

    for (i = 0; i < POLL_MAX; i++) {
        uint8_t status = inb(PS2_STATUS);

        if (status & ST_OUT) {
            uint8_t value = inb(PS2_DATA);

            if ((status & ST_AUX) == aux)
                return value;
        }
    }
    return -1;
}

static int tell_mouse(uint8_t value)
{
    unsigned i;

    command(0xD4);
    data(value);
    /* The BIOS may have left it reporting: skip bytes of a packet. */
    for (i = 0; i < 8u; i++) {
        int got = reply(ST_AUX);

        if (got < 0)
            return 0;
        if (got == (int)ACK)
            return 1;
    }
    return 0;
}

int mouse_init(void)
{
    int config;

    command(0xAD); /* keyboard off while replies are read */
    while (inb(PS2_STATUS) & ST_OUT)
        (void)inb(PS2_DATA);
    command(0x20);
    config = reply(0);
    if (config >= 0) {
        command(0xA8);
        command(0x60);
        data((uint8_t)((config | CFG_AUX_IRQ) & ~CFG_AUX_OFF));
        /* Defaults, 8 counts per mm, then report movement. */
        present = tell_mouse(0xF6) && tell_mouse(0xE8) && tell_mouse(0x03) &&
                  tell_mouse(0xF4);
        if (!present) {
            command(0xA7);
            command(0x60);
            data((uint8_t)config);
        }
    }
    command(0xAE);
    (void)wait_write();
    return present;
}

static void add(int dx, int dy, uint8_t buttons)
{
    struct move *m = &queue[(q_head + q_count + QUEUE_MAX - 1u) % QUEUE_MAX];
    uint8_t change = buttons != live;

    live = buttons;
    if (!change && dx == 0 && dy == 0)
        return;
    if (q_count == QUEUE_MAX || (q_count && !m->change && !change)) {
        m->dx += dx;
        m->dy += dy;
        m->buttons = buttons;
        m->change |= change;
        return;
    }
    m = &queue[(q_head + q_count) % QUEUE_MAX];
    m->dx = dx;
    m->dy = dy;
    m->buttons = buttons;
    m->change = change;
    q_count++;
}

void mouse_on_byte(uint8_t byte)
{
    uint32_t now = pit_ticks();
    int dx;
    int dy;

    if (!present)
        return;
    /* After a lost byte, a pause or a wrong first byte ends the packet. */
    if (now - last_tick > STALE_TICKS)
        have = 0;
    last_tick = now;
    if (have == 0 && (byte & 0x08u) == 0)
        return;
    packet[have++] = byte;
    if (have < 3u)
        return;
    have = 0;
    dx = (int)packet[1] - (packet[0] & 0x10u ? 256 : 0);
    dy = (int)packet[2] - (packet[0] & 0x20u ? 256 : 0);
    if (packet[0] & 0xC0u) /* overflow: the counts mean nothing */
        dx = dy = 0;
    add(dx, -dy, packet[0] & 7u);
}

int mouse_take(int *dx, int *dy, unsigned *buttons)
{
    uint32_t flags = cpu_save_flags();
    int got = 0;
    uint8_t change = 0;

    *dx = 0;
    *dy = 0;
    cpu_cli();
    while (q_count && !change) {
        const struct move *m = &queue[q_head];

        *dx += m->dx;
        *dy += m->dy;
        reported = m->buttons;
        change = m->change;
        q_head = (q_head + 1u) % QUEUE_MAX;
        q_count--;
        got = 1;
    }
    holdoff &= reported;
    *buttons = (unsigned)(reported & ~holdoff);
    cpu_restore_flags(flags);
    return got;
}

void mouse_flush(void)
{
    uint32_t flags = cpu_save_flags();

    cpu_cli();
    q_count = 0;
    reported = live;
    holdoff = live;
    cpu_restore_flags(flags);
}
