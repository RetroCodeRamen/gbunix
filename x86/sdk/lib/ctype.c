#include "ctype.h"

/* Match c_sdk/sdcc/lib/isspace.c, isdigit.c and isalpha.c. */
int isspace(int c)
{
    return c == ' ' || (c >= 9 && c <= 13);
}

int isdigit(int c)
{
    return c >= '0' && c <= '9';
}

int isalpha(int c)
{
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z');
}
