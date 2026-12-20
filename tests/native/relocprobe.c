/* V11 M2a relocation probe: every address form SDCC emits for an image,
 * next to look-alike numeric constants that must NOT move. Built by
 * tests/test_relocation.py and run on the kernel by test_extents. */
#include "gbunix.h"

char bss_buf[24];                       /* zero-filled data (BSS)          */
char *init_ptrs[4] = {bss_buf, bss_buf + 5, bss_buf + 24, 0}; /* incl. one-past-end */
const char msg_a[] = "A";
const char msg_b[] = "B";
static unsigned int counter = 0x1234;   /* initialized scalar              */
const unsigned int looks_like_address = 0xd123;  /* numeric constant, fixed */
volatile unsigned char *const kernel_byte = (unsigned char *)0xc681; /* absolute */

static void say_a(void) { gb_puts(msg_a); }
static void say_b(void) { gb_puts(msg_b); }
void (*const table[2])(void) = {say_a, say_b};   /* function pointer table */
void (*hook)(void) = say_b;                        /* initialized code pointer */

unsigned char addr_hi(void) { return ((unsigned int)bss_buf) >> 8; }    /* #> */
unsigned char addr_lo(void) { return ((unsigned int)bss_buf) & 255; }   /* #< */
unsigned char tail_hi(void) { return ((unsigned int)(bss_buf + 23)) >> 8; }

int dispatch(int x) {                    /* jump table (jp (hl))           */
    switch (x) {
    case 0: return 11; case 1: return 22; case 2: return 33;
    case 3: return 44; case 4: return 55; case 5: return 66;
    case 6: return 77; default: return -1;
    }
}

int main(void) {
    unsigned int base = (unsigned int)&bss_buf[0];
    volatile unsigned int k = 0xd123;    /* immediate equal to an arena address */
    int sum = 0;
    table[k & 1]();
    hook();
    if (init_ptrs[1] != bss_buf + 5 || init_ptrs[2] != bss_buf + 24) return 2;
    if (addr_hi() != (base >> 8) || addr_lo() != (base & 255)) return 3;
    if (tail_hi() != ((base + 23) >> 8)) return 4;
    if (counter != 0x1234 || looks_like_address != 0xd123 || k != 0xd123) return 5;
    for (k = 0; k < 8; ++k) sum += dispatch((int)k);
    if (sum != 307) return 6;
    bss_buf[0] = *kernel_byte;
    gb_putc(0xd123);                    /* LD HL,#0xd123 / PUSH: prints '#' */
    gb_putc('\n');
    return 0;
}
