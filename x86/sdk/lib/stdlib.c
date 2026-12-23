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

void exit(int status)
{
    _exit(status);
    for (;;)
        ;
}
