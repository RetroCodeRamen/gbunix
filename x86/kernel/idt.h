#ifndef TANUX_IDT_H
#define TANUX_IDT_H

#include <stdint.h>

void idt_init(void);
void idt_arm_breakpoint_test(void);
int idt_breakpoint_seen(void);
/* P2b: DPL=3 interrupt gate so ring-3 code may invoke a bounded probe vector. */
void idt_set_user_gate(unsigned vec, int enabled);
void isr_dispatch(uint32_t vector, uint32_t error);

#endif
