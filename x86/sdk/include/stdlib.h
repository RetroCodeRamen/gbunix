#ifndef GB_X86_STDLIB_H
#define GB_X86_STDLIB_H

/* i386 shim of c_sdk/include/stdlib.h for unchanged ports such as
 * head.c, tail.c, true.c and false.c. atoi matches c_sdk/runtime.c:
 * no leading-space skip; stop at the first non-digit. */

#define NULL 0
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1

unsigned int atoi(const char *s);
/* Game Boy kalloc rules: zeroed memory in 16-byte steps from one small
 * heap; NULL for 0 bytes or when the rest is too small. No free: all of
 * it returns at exit. */
void *malloc(unsigned int n);
/* Game Boy exit is kexit / proc_exit: it does not return. */
void exit(int status) __attribute__((noreturn));

#endif
