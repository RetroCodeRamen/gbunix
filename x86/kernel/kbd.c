#include "cpu.h"
#include "io.h"
#include "kbd.h"

#include <stdint.h>

#define KBD_DATA   0x60
#define KBD_STATUS 0x64
#define KBD_Q      32u

static volatile uint8_t queue[KBD_Q];
static volatile unsigned q_head;
static volatile unsigned q_tail;
static volatile unsigned q_count;
static volatile unsigned drops;
static uint8_t e0_prefix;

/* US QWERTY set-1 make codes. Unmapped and break codes stay 0. */
static const char keymap[128] = {
    0, 0, '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', 0, 0,
    'q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p', '[', ']', '\n', 0,
    'a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l', ';', '\'', '`', 0, '\\',
    'z', 'x', 'c', 'v', 'b', 'n', 'm', ',', '.', '/', 0, '*', 0, ' ',
};

static void kbd_enqueue(uint8_t value)
{
    if (q_count >= KBD_Q) {
        drops++;
        return;
    }
    queue[q_tail] = value;
    q_tail = (q_tail + 1u) % KBD_Q;
    q_count++;
}

static void kbd_flush(void)
{
    unsigned i;

    for (i = 0; i < 32; i++) {
        if ((inb(KBD_STATUS) & 0x01) == 0)
            break;
        (void)inb(KBD_DATA);
    }
}

void kbd_init(void)
{
    q_head = 0;
    q_tail = 0;
    q_count = 0;
    drops = 0;
    e0_prefix = 0;
    kbd_flush();
}

void kbd_on_irq(void)
{
    uint8_t status;
    uint8_t code;
    char ch;

    status = inb(KBD_STATUS);
    if ((status & 0x01) == 0)
        return;

    code = inb(KBD_DATA);
    if (status & 0x20)
        return; /* auxiliary/mouse byte */

    if (code == 0xE0) {
        e0_prefix = 1;
        return;
    }
    if (e0_prefix) {
        e0_prefix = 0;
        return;
    }
    if (code & 0x80)
        return; /* break */

    if (code < 128)
        ch = keymap[code];
    else
        ch = 0;
    if (ch)
        kbd_enqueue((uint8_t)ch);
}

int kbd_getchar(void)
{
    int ch;

    cpu_cli();
    if (q_count == 0) {
        cpu_sti();
        return -1;
    }
    ch = queue[q_head];
    q_head = (q_head + 1u) % KBD_Q;
    q_count--;
    cpu_sti();
    return ch;
}

unsigned kbd_drops(void)
{
    return drops;
}
