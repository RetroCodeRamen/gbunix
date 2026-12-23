#ifndef GB_X86_CTYPE_H
#define GB_X86_CTYPE_H

/* i386 shim of c_sdk/sdcc/ctype.h. Semantics follow c_sdk/sdcc/lib. */

int isspace(int c);
int isdigit(int c);
int isalpha(int c);

#endif
