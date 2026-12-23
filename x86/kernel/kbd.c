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
#define SC_LCTRL  0x1D
#define SC_LALT   0x38
#define SC_D      0x20
#define SC_C      0x2E
#define SC_DEL    0x53

static volatile uint8_t queue[KBD_Q];
static volatile unsigned q_head;
static volatile unsigned q_tail;
static volatile unsigned q_count;
static volatile unsigned drops;
static uint8_t e0_prefix;
static uint8_t shift_down;
static uint8_t caps_on;
static uint8_t caps_down;
static uint8_t lctrl_down;
static uint8_t rctrl_down;
static uint8_t lalt_down;
static uint8_t ralt_down;
static uint8_t ctrl_d_chord;
static volatile uint8_t pad_held;
static volatile uint8_t pad_seen;
static volatile uint8_t cad_pending;
static volatile uint8_t sigint_pending;

static int ctrl_held(void)
{
    return lctrl_down || rctrl_down;
}

static int alt_held(void)
{
    return lalt_down || ralt_down;
}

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
    lctrl_down = 0;
    rctrl_down = 0;
    lalt_down = 0;
    ralt_down = 0;
    ctrl_d_chord = 0;
    pad_held = 0;
    pad_seen = 0;
    cad_pending = 0;
    sigint_pending = 0;
    kbd_flush();
}

static void pad_set(uint8_t bit, int down)
{
    if (down) {
        if ((pad_held & bit) == 0)
            pad_seen |= bit;
        pad_held |= bit;
    } else {
        pad_held = (uint8_t)(pad_held & (uint8_t)~bit);
    }
}

static int pad_from_code(uint8_t code, int e0, uint8_t *bit_out)
{
    if (e0) {
        if (code == 0x48) {
            *bit_out = KBD_GB_UP;
            return 1;
        }
        if (code == 0x50) {
            *bit_out = KBD_GB_DOWN;
            return 1;
        }
        if (code == 0x4B) {
            *bit_out = KBD_GB_LEFT;
            return 1;
        }
        if (code == 0x4D) {
            *bit_out = KBD_GB_RIGHT;
            return 1;
        }
        return 0;
    }
    if (code == 0x1C) { /* Enter = Start only (C-012) */
        *bit_out = KBD_GB_START;
        return 1;
    }
    if (code == 0x39) { /* Space = A for button input; still types space */
        *bit_out = KBD_GB_A;
        return 1;
    }
    if (code == SC_D && (ctrl_held() || ctrl_d_chord)) { /* Ctrl+D = B+Start */
        *bit_out = (uint8_t)(KBD_GB_B | KBD_GB_START);
        return 1;
    }
    if (code == 0x01 || code == 0x0E) { /* Esc / Backspace = B */
        *bit_out = KBD_GB_B;
        return 1;
    }
    if (code == 0x0F) { /* Tab = Select */
        *bit_out = KBD_GB_SELECT;
        return 1;
    }
    return 0;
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
        uint8_t bit = 0;

        e0_prefix = 0;
        release = (code & 0x80) != 0;
        code = (uint8_t)(code & 0x7F);
        if (code == SC_LCTRL) {
            rctrl_down = release ? 0 : 1;
            return;
        }
        if (code == SC_LALT) {
            ralt_down = release ? 0 : 1;
            return;
        }
        if (code == SC_DEL && !release && ctrl_held() && alt_held()) {
            cad_pending = 1;
            return;
        }
        /* Shift+PageUp/PageDown and other E0 keys set no button bit. */
        if (pad_from_code(code, 1, &bit))
            pad_set(bit, !release);
        return;
    }

    release = (code & 0x80) != 0;
    code = (uint8_t)(code & 0x7F);
    {
        uint8_t bit = 0;

        if (pad_from_code(code, 0, &bit))
            pad_set(bit, !release);
    }

    if (code == SC_LSHIFT || code == SC_RSHIFT) {
        uint8_t bit = (code == SC_LSHIFT) ? 1u : 2u;
        if (release) shift_down &= (uint8_t)~bit;
        else shift_down |= bit;
        return;
    }
    if (code == SC_LCTRL) {
        lctrl_down = release ? 0 : 1;
        return;
    }
    if (code == SC_LALT) {
        lalt_down = release ? 0 : 1;
        return;
    }
    if (code == SC_C && ctrl_held()) {
        if (!release)
            sigint_pending = 1;
        return;
    }
    if (code == SC_D && (ctrl_held() || ctrl_d_chord)) {
        if (!release) {
            ctrl_d_chord = 1;
            kbd_enqueue(0x04);
        } else {
            ctrl_d_chord = 0;
        }
        return;
    }
    if (code == SC_DEL && !release && ctrl_held() && alt_held()) {
        /* Keypad Delete without the E0 prefix, same Ctrl+Alt+Del reboot. */
        cad_pending = 1;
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

int kbd_pad_held(void)
{
    return (int)pad_held;
}

int kbd_pad_pressed(void)
{
    int bits;

    cpu_cli();
    bits = (int)pad_seen;
    pad_seen = 0;
    cpu_sti();
    return bits;
}

void kbd_drain(void)
{
    cpu_cli();
    q_head = 0;
    q_tail = 0;
    q_count = 0;
    pad_seen = 0;
    ctrl_d_chord = 0;
    cpu_sti();
}

int kbd_cad_take(void)
{
    int pending;

    cpu_cli();
    pending = cad_pending ? 1 : 0;
    cad_pending = 0;
    cpu_sti();
    return pending;
}

int kbd_sigint_take(void)
{
    int pending;

    cpu_cli();
    pending = sigint_pending ? 1 : 0;
    sigint_pending = 0;
    cpu_sti();
    return pending;
}
