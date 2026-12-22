#ifndef GBUNIX_X86_H
#define GBUNIX_X86_H

/* i386 TanuX C SDK surface compatible with c_sdk/sdcc/gbunix.h names.
 * Calls use int 0x80. Jump-table addresses are not used. */

void gb_puts(const char *s);
void gb_putc(unsigned int c);
int gb_getchar(void);

int gb_startup_arg(unsigned int which, char *buf);
#define GB_START_NAME 0
#define GB_START_ARGS 1
#define GB_START_MAX 37

#endif
