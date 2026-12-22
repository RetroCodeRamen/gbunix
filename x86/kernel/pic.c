#include "io.h"
#include "pic.h"

#define PIC1_CMD  0x20
#define PIC1_DATA 0x21
#define PIC2_CMD  0xA0
#define PIC2_DATA 0xA1
#define PIC_EOI   0x20
#define PIC_READ_IRR 0x0A
#define PIC_READ_ISR 0x0B

static uint8_t master_mask = 0xFF;
static uint8_t slave_mask = 0xFF;

static void pic_write_masks(void)
{
    outb(PIC1_DATA, master_mask);
    outb(PIC2_DATA, slave_mask);
}

void pic_init(void)
{
    master_mask = 0xFF;
    slave_mask = 0xFF;
    outb(PIC1_DATA, 0xFF);
    outb(PIC2_DATA, 0xFF);

    outb(PIC1_CMD, 0x11);
    io_wait();
    outb(PIC2_CMD, 0x11);
    io_wait();

    outb(PIC1_DATA, PIC_MASTER_OFFSET);
    io_wait();
    outb(PIC2_DATA, PIC_SLAVE_OFFSET);
    io_wait();

    outb(PIC1_DATA, 0x04); /* slave on IRQ2 */
    io_wait();
    outb(PIC2_DATA, 0x02);
    io_wait();

    outb(PIC1_DATA, 0x01); /* 8086 mode */
    io_wait();
    outb(PIC2_DATA, 0x01);
    io_wait();

    pic_write_masks();
}

void pic_unmask(uint8_t irq)
{
    if (irq >= 16)
        return;
    if (irq >= 8) {
        slave_mask = (uint8_t)(slave_mask & (uint8_t)~(1u << (irq - 8)));
        master_mask = (uint8_t)(master_mask & (uint8_t)~(1u << 2));
    } else {
        master_mask = (uint8_t)(master_mask & (uint8_t)~(1u << irq));
    }
    pic_write_masks();
}

void pic_mask(uint8_t irq)
{
    if (irq >= 16)
        return;
    if (irq >= 8)
        slave_mask = (uint8_t)(slave_mask | (uint8_t)(1u << (irq - 8)));
    else
        master_mask = (uint8_t)(master_mask | (uint8_t)(1u << irq));
    pic_write_masks();
}

int pic_is_spurious(uint8_t irq)
{
    uint8_t isr;

    if (irq == 7) {
        outb(PIC1_CMD, PIC_READ_ISR);
        isr = inb(PIC1_CMD);
        outb(PIC1_CMD, PIC_READ_IRR);
        return (isr & 0x80) == 0;
    }
    if (irq == 15) {
        outb(PIC2_CMD, PIC_READ_ISR);
        isr = inb(PIC2_CMD);
        outb(PIC2_CMD, PIC_READ_IRR);
        return (isr & 0x80) == 0;
    }
    return 0;
}

void pic_eoi(uint8_t irq)
{
    if (irq >= 8)
        outb(PIC2_CMD, PIC_EOI);
    outb(PIC1_CMD, PIC_EOI);
}
