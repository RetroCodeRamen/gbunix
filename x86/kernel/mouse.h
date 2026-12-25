#ifndef TANUX_MOUSE_H
#define TANUX_MOUSE_H

#include <stdint.h>

/*
 * PS/2 mouse (or TrackPoint) on the 8042 auxiliary port, IRQ12, standard
 * three-byte packets. This is the kernel driver; programs use the shared
 * c_sdk/sdcc/mouse.h, which reads it through input_read (event.c).
 */
#define MOUSE_LEFT   1u
#define MOUSE_RIGHT  2u
#define MOUSE_MIDDLE 4u

/* Call once with interrupts off, after kbd_init. Returns 1 if a mouse
 * answered and now reports movement, else 0. */
int mouse_init(void);

/* One auxiliary byte, from the shared 8042 interrupt handler. */
void mouse_on_byte(uint8_t byte);

/* Movement since the last call, in mouse counts, DY down the screen. Stops
 * at a button change, so a click keeps its place and a quick click is not
 * lost; the rest comes with the next call. BUTTONS is always set. Returns
 * 0 when the mouse did nothing. */
int mouse_take(int *dx, int *dy, unsigned *buttons);

/* Forget everything pending. A button held now counts only after it was
 * released and pressed again. */
void mouse_flush(void);

#endif
