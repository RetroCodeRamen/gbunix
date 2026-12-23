#ifndef GB_X86_STDLIB_H
#define GB_X86_STDLIB_H

/* i386 shim of c_sdk/include/stdlib.h for unchanged ports such as
 * head.c, tail.c, true.c and false.c. atoi matches c_sdk/runtime.c:
 * no leading-space skip; stop at the first non-digit. malloc is not
 * provided yet. */

#define NULL 0
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1

unsigned int atoi(const char *s);
/* Game Boy exit is kexit / proc_exit: it does not return. */
void exit(int status) __attribute__((noreturn));

#endif
