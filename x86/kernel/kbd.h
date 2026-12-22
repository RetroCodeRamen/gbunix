#ifndef TANUX_KBD_H
#define TANUX_KBD_H

void kbd_init(void);
void kbd_on_irq(void);
int kbd_getchar(void);
unsigned kbd_drops(void);

#endif
