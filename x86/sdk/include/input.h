#ifndef GBUNIX_X86_INPUT_H
#define GBUNIX_X86_INPUT_H
#include "gbunix.h"

/*
 * PC counterpart of c_sdk/sdcc/input.h: same names, values and meaning
 * (docs/INPUT.md). make -C x86 abi-test compares the constants. The shared
 * mouse.h builds on it unchanged. TEXT mode and gb_keyboard_show are not
 * there yet: TEXT returns -1, and gb_keyboard_show is not declared.
 */
#define GB_INPUT_PAD 0
#define GB_INPUT_POINTER 1
#define GB_INPUT_TEXT 2
#define GB_INPUT_SOURCE_PAD 1
#define GB_INPUT_SOURCE_KEYBOARD 2
#define GB_INPUT_SOURCE_MOUSE 3
#define GB_POINTER_PRIMARY 16   /* A or the left mouse button */
#define GB_POINTER_SECONDARY 32 /* B or the right mouse button */
#define GB_POINTER_MENU 128     /* Start or the middle mouse button */
/* GB_KEY_ENTER (13) and GB_KEY_BACKSPACE (8) live in gbunix.h (C-042). */
#define GB_KEY_CANCEL 27
#define GB_KEY_SCROLL_UP 128
#define GB_KEY_SCROLL_DOWN 129
#define GB_KEY_HISTORY_UP 130
#define GB_KEY_HISTORY_DOWN 131

typedef struct {
    unsigned char source, held, pressed, released;
    unsigned char key;
    unsigned char x, y;
    unsigned char buttons, button_down, button_up;
} gb_input_event;

/* Waits for the next frame (50 a second), then returns 0 with one event,
 * or -1 without using up any input. POINTER needs the caller's canvas and
 * x, y on it; it shows graphics tile 255 there. When the mouse moved or
 * its buttons changed, source is GB_INPUT_SOURCE_MOUSE and x, y is where
 * the mouse took the pointer. held, pressed and released are keys only. */
int gb_input_read(unsigned int mode, gb_input_event *event);
#endif
