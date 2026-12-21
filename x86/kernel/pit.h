#ifndef TANUX_PIT_H
#define TANUX_PIT_H

#include <stdint.h>

#define PIT_HZ 100u

void pit_init(void);
void pit_on_irq(void);
uint32_t pit_ticks(void);
void pit_wait_ticks(uint32_t n);

#endif
