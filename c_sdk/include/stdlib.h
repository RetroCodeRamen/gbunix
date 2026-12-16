#ifndef GB_STDLIB_H
#define GB_STDLIB_H
#define NULL 0
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#define exit(x) kexit(x)
void *malloc(unsigned int n);
unsigned int atoi(const char *s);
#endif
