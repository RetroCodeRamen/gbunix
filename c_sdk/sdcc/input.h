#ifndef GBUNIX_INPUT_H
#define GBUNIX_INPUT_H
#include "gbunix.h"
/* One foreground event per frame. No IRQ callbacks, no wait for a press.
 * Only the foreground terminal owner may consume it. Separate consumers
 * must not sample the same input frame independently. */
#define GB_INPUT_PAD 0
#define GB_INPUT_POINTER 1
#define GB_INPUT_TEXT 2
#define GB_INPUT_SOURCE_PAD 1
#define GB_INPUT_SOURCE_KEYBOARD 2 /* reserved external producer */
#define GB_INPUT_SOURCE_MOUSE 3    /* reserved external producer */
#define GB_POINTER_PRIMARY 16
#define GB_POINTER_SECONDARY 32
#define GB_POINTER_MENU 128
/* GB_KEY_ENTER (13) and GB_KEY_BACKSPACE (8) live in gbunix.h (C-042). */
#define GB_KEY_CANCEL 27
#define GB_KEY_SCROLL_UP 128
#define GB_KEY_SCROLL_DOWN 129
#define GB_KEY_HISTORY_UP 130
#define GB_KEY_HISTORY_DOWN 131
typedef struct {
    unsigned char source, held, pressed, released;
    unsigned char key;             /* logical ASCII/control or 0 */
    unsigned char x,y;             /* visible hotspot in pointer mode */
    unsigned char buttons, button_down, button_up;
} gb_input_event;
/* x/y requested position before POINTER call; returned visible coordinates.
 * PAD/TEXT clear pointer fields. TEXT moves virtual keyboard selection
 * and produces logical keys; draw its grid with gb_keyboard_show().
 * event must be writable 10 bytes wholly within current bank D000-DFFF.
 * Invalid requests do not consume input or modify event. Returns 0/-1. */
#define gb_input_read ((int (*)(unsigned,gb_input_event *))0x3129u)
/* Draw keyboard layout in terminal rows 11..15; refresh text. */
#define gb_keyboard_show ((int (*)(void))0x312cu)
#endif
