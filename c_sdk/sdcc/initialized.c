/* External SDCC smoke test; actual compiler validation requires SDCC. */
#include "gbunix.h"
volatile unsigned char initialized = 'Z';
volatile unsigned char zero;
int main(void) {
    gb_putc(initialized);
    gb_putc('\n');
    return zero;
}
