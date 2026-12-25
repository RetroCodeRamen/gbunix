#include "stdlib.h"
#include "unistd.h"

unsigned int atoi(const char *s)
{
    unsigned int n = 0;

    while (*s >= '0' && *s <= '9') {
        n = n * 10u + (unsigned int)(*s - '0');
        s++;
    }
    return n;
}

/* Bump heap with the rules of the Game Boy sys_alloc for a child
 * (kernel/extents.py, extent_heap_alloc): 16-byte granules, at most 255
 * of them, each block straight after the last one. The loader clears
 * BSS and nothing is ever freed, so every block is still zero. Programs
 * that never call malloc drop the heap at link time (--gc-sections). */
#define HEAP_STEP 16u
#define HEAP_BYTES (255u * HEAP_STEP)

static unsigned char heap[HEAP_BYTES] __attribute__((aligned(16)));
static unsigned int heap_used;

void *malloc(unsigned int n)
{
    unsigned char *p = heap + heap_used;

    /* The space left is a multiple of HEAP_STEP, so a request that fits
     * still fits after rounding up. */
    if (n == 0 || n > HEAP_BYTES - heap_used)
        return NULL;
    heap_used += (n + HEAP_STEP - 1u) & ~(HEAP_STEP - 1u);
    return p;
}

void exit(int status)
{
    _exit(status);
    for (;;)
        ;
}
