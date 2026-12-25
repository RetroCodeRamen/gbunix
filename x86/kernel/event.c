#include "canvas.h"
#include "cpu.h"
#include "display.h"
#include "event.h"
#include "kbd.h"
#include "mouse.h"
#include "pit.h"
#include "power.h"
#include "sched.h"
#include "syscall.h"
#include "term.h"
#include "user_ctx.h"

#include <stdint.h>

#define MODE_PAD     0u
#define MODE_POINTER 1u

#define SOURCE_PAD   1u
#define SOURCE_MOUSE 3u

/* Logical pointer buttons are the A, B and Start bits. */
#define POINTER_BITS (KBD_GB_A | KBD_GB_B | KBD_GB_START)

/* 100 Hz timer: 50 samples a second, the Game Boy has 60. */
#define FRAME_TICKS 2u

/* gb_input_event, c_sdk/sdcc/input.h. */
struct event {
    uint8_t source, held, pressed, released;
    uint8_t key;
    uint8_t x, y;
    uint8_t buttons, button_down, button_up;
};
_Static_assert(sizeof(struct event) == 10, "gb_input_event is 10 bytes");

static uint8_t last_held;
static uint8_t last_buttons;
static uint32_t last_sample;

void event_reset(void)
{
    int held;
    int pressed;

    term_sample(&held, &pressed);
    last_held = (uint8_t)held;
    last_buttons = (uint8_t)(held & POINTER_BITS);
    mouse_flush();
}

static uint8_t logical(unsigned mouse)
{
    return (uint8_t)((mouse & MOUSE_LEFT ? KBD_GB_A : 0) |
                     (mouse & MOUSE_RIGHT ? KBD_GB_B : 0) |
                     (mouse & MOUSE_MIDDLE ? KBD_GB_START : 0));
}

int event_read(uint32_t mode, uint32_t event)
{
    struct event e;
    uint8_t x;
    uint8_t y;
    int held;
    int pressed;

    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    if (mode > MODE_POINTER)
        return -SYS_EINVAL;
    if (canvas_active() ? !canvas_mine() : mode == MODE_POINTER)
        return -SYS_EPERM;
    /* Check the whole buffer before any input is used up. */
    if (user_ctx_copy_from_user(event, &e, sizeof e) != 0 ||
        user_ctx_copy_to_user(event, &e, sizeof e) != 0)
        return -SYS_EFAULT;
    x = e.x;
    y = e.y;
    if (mode == MODE_POINTER && (x >= DISP_CANVAS_W || y >= DISP_CANVAS_H))
        return -SYS_EINVAL;

    do {
        cpu_sti();
        power_poll();
        (void)kbd_sigint_take();
        sched_cooperate();
    } while (pit_ticks() - last_sample < FRAME_TICKS);
    last_sample = pit_ticks();

    term_sample(&held, &pressed);
    e.source = SOURCE_PAD;
    e.held = (uint8_t)held;
    e.pressed = (uint8_t)pressed;
    e.released = (uint8_t)(last_held & ~held);
    last_held = e.held;
    e.key = 0;
    e.x = 0;
    e.y = 0;
    e.buttons = 0;
    e.button_down = 0;
    e.button_up = 0;
    if (mode == MODE_POINTER) {
        int dx;
        int dy;
        unsigned mouse;

        if (mouse_take(&dx, &dy, &mouse))
            e.source = SOURCE_MOUSE;
        canvas_pointer(&x, &y, dx, dy);
        e.x = x;
        e.y = y;
        e.buttons = (uint8_t)((held & POINTER_BITS) | logical(mouse));
        e.button_down = (uint8_t)((e.buttons & ~last_buttons) |
                                  (pressed & POINTER_BITS));
        e.button_up = (uint8_t)(last_buttons & ~e.buttons);
        last_buttons = e.buttons;
    } else {
        mouse_flush(); /* the mouse never shows in PAD events */
        last_buttons = (uint8_t)(held & POINTER_BITS);
    }
    return user_ctx_copy_to_user(event, &e, sizeof e) != 0 ? -SYS_EFAULT : 0;
}
