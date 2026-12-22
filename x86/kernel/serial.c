#include "io.h"
#include "serial.h"

#define COM1 0x3F8
#define SERIAL_SPIN 100000u

static int serial_ready;

static int wait_lsr(uint8_t mask)
{
    unsigned i;
    for (i = 0; i < SERIAL_SPIN; i++) {
        if (inb(COM1 + 5) & mask)
            return 1;
    }
    return 0;
}

int serial_init(void)
{
    serial_ready = 0;

    outb(COM1 + 1, 0x00); /* disable UART interrupts */
    outb(COM1 + 3, 0x80); /* DLAB */
    outb(COM1 + 0, 0x01); /* 115200 baud divisor low */
    outb(COM1 + 1, 0x00);
    outb(COM1 + 3, 0x03); /* 8N1 */
    outb(COM1 + 2, 0xC7); /* FIFO enable, clear, 14-byte threshold */
    outb(COM1 + 4, 0x0B); /* DTR, RTS, OUT2 */
    io_wait();

    /* Loopback self-test so a missing UART does not hang the smoke log. */
    outb(COM1 + 4, 0x1E);
    outb(COM1 + 0, 0xAE);
    if (inb(COM1 + 0) != 0xAE) {
        outb(COM1 + 4, 0x0B);
        return -1;
    }
    outb(COM1 + 4, 0x0B);

    if (!wait_lsr(0x20))
        return -1;

    serial_ready = 1;
    return 0;
}

void serial_putc(char c)
{
    if (!serial_ready)
        return;
    if (c == '\n')
        serial_putc('\r');
    if (!wait_lsr(0x20))
        return;
    outb(COM1, (uint8_t)c);
}

void serial_puts(const char *s)
{
    while (*s)
        serial_putc(*s++);
}

void serial_puthex32(uint32_t value)
{
    static const char hex[] = "0123456789ABCDEF";
    int shift;
    serial_puts("0x");
    for (shift = 28; shift >= 0; shift -= 4)
        serial_putc(hex[(value >> shift) & 0xF]);
}
