#include "cpu.h"
#include "io.h"
#include "pit.h"
#include "power.h"

#define PIT_CH0  0x40
#define PIT_CMD  0x43
#define PIT_BASE 1193182u

static volatile uint32_t ticks;

void pit_init(void)
{
    uint32_t divisor = PIT_BASE / PIT_HZ;

    ticks = 0;
    outb(PIT_CMD, 0x36); /* channel 0, lobyte/hibyte, mode 3, binary */
    outb(PIT_CH0, (uint8_t)(divisor & 0xFF));
    outb(PIT_CH0, (uint8_t)((divisor >> 8) & 0xFF));
}

void pit_on_irq(void)
{
    ticks++;
    /* Reboot on Ctrl+Alt+Del while IF is set, including kernel waits. */
    power_poll();
}

uint32_t pit_ticks(void)
{
    return ticks;
}

void pit_wait_ticks(uint32_t n)
{
    uint32_t start = ticks;

    while ((ticks - start) < n) {
        cpu_sti();
        cpu_hlt();
    }
}
