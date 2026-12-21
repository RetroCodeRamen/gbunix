#ifndef TANUX_IDT_H
#define TANUX_IDT_H

#include <stdint.h>

void idt_init(void);
void idt_arm_breakpoint_test(void);
int idt_breakpoint_seen(void);
void isr_dispatch(uint32_t vector, uint32_t error);

#endif
