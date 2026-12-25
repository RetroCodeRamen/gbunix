#ifndef TANUX_KBD_H
#define TANUX_KBD_H

void kbd_init(void);
void kbd_on_irq(void);
int kbd_getchar(void);
unsigned kbd_drops(void);

/* GBC button bits matching c_sdk/sdcc/gbunix.h. */
#define KBD_GB_RIGHT  1
#define KBD_GB_LEFT   2
#define KBD_GB_UP     4
#define KBD_GB_DOWN   8
#define KBD_GB_A      16
#define KBD_GB_B      32
#define KBD_GB_SELECT 64
#define KBD_GB_START  128

int kbd_pad_held(void);
int kbd_pad_pressed(void);
int kbd_key_next(int *bits, int *typed);
void kbd_key_mode(int on);
void kbd_drain(void);
int kbd_cad_take(void);
int kbd_sigint_take(void);
int kbd_scroll_take(void);

#endif
