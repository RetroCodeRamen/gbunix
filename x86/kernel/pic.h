#ifndef TANUX_PIC_H
#define TANUX_PIC_H

#include <stdint.h>

#define PIC_MASTER_OFFSET 0x20
#define PIC_SLAVE_OFFSET  0x28

void pic_init(void);
void pic_unmask(uint8_t irq);
void pic_mask(uint8_t irq);
void pic_eoi(uint8_t irq);
int pic_is_spurious(uint8_t irq);

#endif
