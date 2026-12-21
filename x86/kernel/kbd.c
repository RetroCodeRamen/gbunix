#include "cpu.h"
#include "io.h"
#include "kbd.h"

#include <stdint.h>

#define KBD_DATA   0x60
#define KBD_STATUS 0x64
#define KBD_Q      32u

#define SC_LSHIFT 0x2A
#define SC_RSHIFT 0x36
#define SC_CAPS   0x3A

static volatile uint8_t queue[KBD_Q];
static volatile unsigned q_head;
static volatile unsigned q_tail;
static volatile unsigned q_count;
static volatile unsigned drops;
static uint8_t e0_prefix;
static uint8_t shift_down;
static uint8_t caps_on;
static uint8_t caps_down;

/* US QWERTY set-1 make codes. Unmapped codes stay 0. Backspace is 0x0E. */
static const char keymap[128] = {
    0, 0, '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', '\b', 0,
    'q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p', '[', ']', '\n', 0,
    'a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l', ';', '\'', '`', 0, '\\',
    'z', 'x', 'c', 'v', 'b', 'n', 'm', ',', '.', '/', 0, '*', 0, ' ',
};

static const char keymap_shift[128] = {
    0, 0, '!', '@', '#', '$', '%', '^', '&', '*', '(', ')', '_', '+', '\b', 0,
    'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '{', '}', '\n', 0,
    'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ':', '"', '~', 0, '|',
    'Z', 'X', 'C', 'V', 'B', 'N', 'M', '<', '>', '?', 0, '*', 0, ' ',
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
    shift_down = 0;
    caps_on = 0;
    caps_down = 0;
    kbd_flush();
}

void kbd_on_irq(void)
{
    uint8_t status;
    uint8_t code;
    char base;
    char ch;
    int release;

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

    release = (code & 0x80) != 0;
    code = (uint8_t)(code & 0x7F);

    if (code == SC_LSHIFT || code == SC_RSHIFT) {
        uint8_t bit = (code == SC_LSHIFT) ? 1u : 2u;
        if (release) shift_down &= (uint8_t)~bit;
        else shift_down |= bit;
        return;
    }
    if (code == SC_CAPS) {
        if (!release && !caps_down) caps_on ^= 1u;
        caps_down = release ? 0 : 1;
        return;
    }
    if (release)
        return;

    base = keymap[code];
    if (base >= 'a' && base <= 'z') {
        if ((shift_down != 0) ^ caps_on)
            ch = (char)(base - 'a' + 'A');
        else
            ch = base;
    } else if (shift_down) {
        ch = keymap_shift[code];
    } else {
        ch = base;
    }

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
