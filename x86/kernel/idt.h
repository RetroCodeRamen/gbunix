#ifndef TANUX_IDT_H
#define TANUX_IDT_H

#include <stdint.h>

void idt_init(void);
void idt_arm_breakpoint_test(void);
int idt_breakpoint_seen(void);
/* Toggle DPL=3 on a gate. Vector 0x30 is armed only for diagnostics.
 * Vector 0x80 is the public syscall gate and is set DPL 3 at idt_init. */
void idt_set_user_gate(unsigned vec, int enabled);
void isr_dispatch(uint32_t vector, uint32_t error);

#endif
