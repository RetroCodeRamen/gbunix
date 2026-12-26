#ifndef GBUNIX_GBLIMITS_H
#define GBUNIX_GBLIMITS_H
/* C-056 limits that SDCC and host-C programs share on the Game Boy, defined
 * only here. gbunix.h and c_sdk/include/unistd.h include this file; programs
 * include those, not this. Only #define lines: the host-C compiler reads it. */
/* Longest line in grep, uniq and sort; a buffer is +1. */
#define GB_TEXT_LINE_MAX 128
#endif
