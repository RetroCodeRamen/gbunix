#ifndef GBUNIX_SDCC_H
#define GBUNIX_SDCC_H
/* Experimental SDCC SM83 bridge, --sdcccall 0 is mandatory. */
#define gb_puts ((void (*)(const char *))0xd010u)
#define gb_putc ((void (*)(unsigned int))0xd020u)
#define gb_getchar ((int (*)(void))0xd030u)
#endif
