#include "cpu.h"
#include "io.h"
#include "kbd.h"
#include "mouse.h"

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
static uint8_t ctrl_alone;
static uint8_t alt_alone;
static volatile uint8_t pad_held;
static volatile uint8_t pad_seen;
static volatile uint8_t cad_pending;
static volatile uint8_t sigint_pending;
static volatile int scroll_pending;
static uint8_t bs_down;
static uint8_t bs_chord;
static uint8_t bs_sent;

/* C-042b: every typed key ends one gb_key() wait, with its own button
 * bits (0 for letters and Space). q_bits holds those bits per queued
 * byte and q_new counts the newest bytes no gb_key() has reported yet.
 * pad_own holds pressed buttons that typed nothing (Esc, arrows, lone
 * Ctrl or Alt), and pad_lead how many unreported bytes came first. */
static uint8_t q_bits[KBD_Q];
static volatile unsigned q_new;
static volatile unsigned pad_lead;
static volatile uint8_t pad_own;
static uint8_t key_mode;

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

static void pad_own_add(uint8_t bits)
{
    if (bits == 0)
        return;
    if (pad_own == 0)
        pad_lead = q_new;
    pad_own |= bits;
}

/* BITS are the buttons this press just set, 0 for none or a repeat. */
static void kbd_enqueue(uint8_t value, uint8_t bits)
{
    if (q_count >= KBD_Q) {
        drops++;
        pad_own_add(bits); /* the button press still counts */
        return;
    }
    queue[q_tail] = value;
    q_bits[q_tail] = bits;
    q_tail = (q_tail + 1u) % KBD_Q;
    q_count++;
    q_new++;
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
    ctrl_alone = 0;
    alt_alone = 0;
    pad_held = 0;
    pad_seen = 0;
    cad_pending = 0;
    sigint_pending = 0;
    scroll_pending = 0;
    bs_down = 0;
    bs_chord = 0;
    bs_sent = 0;
    q_new = 0;
    pad_lead = 0;
    pad_own = 0;
    key_mode = 0;
    kbd_flush();
}

/* If Backspace is held and the delayed delete has not been queued yet,
 * queue it before another key so rollover cannot erase the new letter. */
static void bs_commit_if_pending(void)
{
    if (bs_down && !bs_chord && !bs_sent) {
        kbd_enqueue((uint8_t)'\b', 0);
        bs_sent = 1;
    }
}

static void scroll_add(int delta)
{
    scroll_pending += delta;
}

/* Returns BIT on a new press, 0 on a repeat or release. */
static uint8_t pad_set(uint8_t bit, int down)
{
    uint8_t edge = 0;

    if (down) {
        if ((pad_held & bit) == 0) {
            pad_seen |= bit;
            edge = bit;
        }
        pad_held |= bit;
    } else {
        pad_held = (uint8_t)(pad_held & (uint8_t)~bit);
    }
    return edge;
}

static void pad_pulse(uint8_t bit)
{
    pad_own_add(pad_set(bit, 1));
    (void)pad_set(bit, 0);
}

static void mark_mod_chord(void)
{
    if (ctrl_held())
        ctrl_alone = 0;
    if (alt_held())
        alt_alone = 0;
}

static void ctrl_make(void)
{
    if (!ctrl_held())
        ctrl_alone = 1;
    if (alt_held()) {
        ctrl_alone = 0;
        alt_alone = 0;
    }
}

static void ctrl_break(void)
{
    if (!ctrl_held() && ctrl_alone)
        pad_pulse(KBD_GB_START);
    if (!ctrl_held())
        ctrl_alone = 0;
}

static void alt_make(void)
{
    if (!alt_held())
        alt_alone = 1;
    if (ctrl_held()) {
        ctrl_alone = 0;
        alt_alone = 0;
    }
}

static void alt_break(void)
{
    /* One Alt release must not drop Select while the other Alt is
     * still held. Lone-tap Select is pulsed only after the last Alt. */
    if (alt_held())
        return;
    (void)pad_set(KBD_GB_SELECT, 0);
    if (alt_alone)
        pad_pulse(KBD_GB_SELECT);
    alt_alone = 0;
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
    if (code == 0x1C) { /* Enter = A (C-012, 2026-12-23) */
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
    return 0;
}

void kbd_on_irq(void)
{
    uint8_t status;
    uint8_t code;
    char base;
    char ch;
    int release;
    uint8_t edge = 0;

    status = inb(KBD_STATUS);
    if ((status & 0x01) == 0)
        return;

    code = inb(KBD_DATA);
    /* IRQ1 and IRQ12 share this port; the status tells the device. */
    if (status & 0x20) {
        mouse_on_byte(code);
        return;
    }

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
            if (!release)
                ctrl_make();
            rctrl_down = release ? 0 : 1;
            if (release)
                ctrl_break();
            return;
        }
        if (code == SC_LALT) {
            if (!release)
                alt_make();
            ralt_down = release ? 0 : 1;
            if (release)
                alt_break();
            return;
        }
        if (code == SC_DEL && !release && ctrl_held() && alt_held()) {
            mark_mod_chord();
            cad_pending = 1;
            return;
        }
        /* Shift+arrows / Shift+PageUp/PageDown scroll and set no button bit. */
        if (code == 0x48 || code == 0x50 || code == 0x49 || code == 0x51) {
            if (shift_down && !release) {
                if (code == 0x48)
                    scroll_add(-1);
                else if (code == 0x50)
                    scroll_add(1);
                else if (code == 0x49)
                    scroll_add(-12);
                else
                    scroll_add(12);
                return;
            }
            if (shift_down && release) {
                /* Up may have gone down before Shift. Still clear the pad bit. */
                if (pad_from_code(code, 1, &bit))
                    (void)pad_set(bit, 0);
                return;
            }
        }
        if (!release)
            mark_mod_chord();
        if (!release && alt_held() && (code == 0x48 || code == 0x50 ||
                                      code == 0x4B || code == 0x4D))
            pad_own_add(pad_set(KBD_GB_SELECT, 1));
        if (!release && bs_down && (code == 0x48 || code == 0x50))
            bs_chord = 1;
        if (pad_from_code(code, 1, &bit))
            pad_own_add(pad_set(bit, !release));
        return;
    }

    release = (code & 0x80) != 0;
    code = (uint8_t)(code & 0x7F);
    {
        uint8_t bit = 0;

        if (pad_from_code(code, 0, &bit))
            edge = pad_set(bit, !release);
        /* Enter, Ctrl+D and a tile program's Backspace queue a byte
         * below, which carries the button. Esc has no byte. */
        if (code == 0x01 || (code == 0x0E && !key_mode))
            pad_own_add(edge);
    }

    if (code == SC_LSHIFT || code == SC_RSHIFT) {
        uint8_t bit = (code == SC_LSHIFT) ? 1u : 2u;
        if (!release)
            mark_mod_chord();
        if (release) shift_down &= (uint8_t)~bit;
        else shift_down |= bit;
        return;
    }
    if (code == SC_LCTRL) {
        if (!release)
            ctrl_make();
        lctrl_down = release ? 0 : 1;
        if (release)
            ctrl_break();
        return;
    }
    if (code == SC_LALT) {
        if (!release)
            alt_make();
        lalt_down = release ? 0 : 1;
        if (release)
            alt_break();
        return;
    }
    if (!release)
        mark_mod_chord();
    if (code == SC_C && ctrl_held()) {
        if (!release)
            sigint_pending = 1;
        return;
    }
    if (code == SC_D && (ctrl_held() || ctrl_d_chord)) {
        if (!release) {
            ctrl_d_chord = 1;
            bs_commit_if_pending();
            kbd_enqueue(0x04, edge);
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
    if (code == 0x0E) {
        /* Delay the delete byte until release so Backspace held + arrow
         * can act as GBC B+Up/Down without first erasing a character.
         * A tile program gets the byte with the press, so one Backspace
         * is one gb_key() result and not B and then a second delete. */
        if (!release) {
            if (!bs_down) {
                bs_down = 1;
                bs_chord = 0;
                bs_sent = 0;
                if (key_mode) {
                    kbd_enqueue((uint8_t)'\b', edge);
                    bs_sent = 1;
                }
            } else if (!bs_chord) {
                kbd_enqueue((uint8_t)'\b', 0);
                bs_sent = 1;
            }
        } else {
            if (bs_down && !bs_chord && !bs_sent)
                kbd_enqueue((uint8_t)'\b', 0);
            bs_down = 0;
            bs_chord = 0;
            bs_sent = 0;
        }
        return;
    }

    if (release)
        return;

    /* C-042c: a chord types nothing, also one without a meaning such as
     * Ctrl+S. Enter is then only the A button, which a text program needs
     * for its on-screen picker. */
    if (ctrl_held() || alt_held()) {
        pad_own_add(edge);
        return;
    }

    if (code == 0x0F) { /* Tab is an ordinary key again (C-012). */
        bs_commit_if_pending();
        kbd_enqueue((uint8_t)'\t', 0);
        return;
    }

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

    if (ch) {
        bs_commit_if_pending();
        kbd_enqueue((uint8_t)ch, edge);
    }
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
    if (q_new > q_count) { /* read before gb_key() reported it */
        q_new = q_count;
        if (pad_lead)
            pad_lead--;
    }
    cpu_sti();
    return ch;
}

/* The next key press for gb_key(), in typing order. Returns 0 when
 * nothing is pending, else 1 with the press's button bits in BITS and
 * TYPED set when the press also queued a byte. */
int kbd_key_next(int *bits, int *typed)
{
    int got = 1;
    uint8_t out = 0;

    cpu_cli();
    *typed = 0;
    if (pad_own && (pad_lead == 0 || q_new == 0)) {
        out = pad_own;
        pad_own = 0;
    } else if (q_new) {
        out = q_bits[(q_tail + KBD_Q - q_new) % KBD_Q];
        q_new--;
        if (pad_lead)
            pad_lead--;
        *typed = 1;
    } else {
        got = 0;
    }
    pad_seen = (uint8_t)((pad_seen & (uint8_t)~out) | pad_own);
    cpu_sti();
    *bits = (int)out;
    return got;
}

/* ON while a program owns the tile screen. */
void kbd_key_mode(int on)
{
    key_mode = on ? 1u : 0u;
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
    /* This caller has every press so far; gb_key() must not repeat one. */
    pad_own = 0;
    pad_lead = 0;
    q_new = 0;
    cpu_sti();
    return bits;
}

void kbd_drain(void)
{
    cpu_cli();
    q_head = 0;
    q_tail = 0;
    q_count = 0;
    q_new = 0;
    pad_lead = 0;
    pad_own = 0;
    pad_seen = 0;
    ctrl_d_chord = 0;
    ctrl_alone = 0;
    alt_alone = 0;
    scroll_pending = 0;
    bs_down = 0;
    bs_chord = 0;
    bs_sent = 0;
    cpu_sti();
}

int kbd_scroll_take(void)
{
    int delta;
    uint32_t flags;

    /* Preserve IF. vga_putc drops pending Shift keys on every write,
     * including early boot and cli-protected echo/shutdown prints. */
    flags = cpu_save_flags();
    cpu_cli();
    delta = scroll_pending;
    scroll_pending = 0;
    cpu_restore_flags(flags);
    return delta;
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
