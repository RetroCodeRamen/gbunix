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

int gb_console_pwd(void);
int gb_console_list(const char *path);
int gb_console_reset(void);
int gb_console_readline(char *buf, const char *title, unsigned int flags);
int gb_console_session(unsigned int enable);

int gb_init_switch(unsigned int mode, const char *path);
#define INIT_CAN_RESTART 0
#define INIT_RESTART 1
#define INIT_REPLACE 2
#define INIT_RECOVER 3
#define INIT_REQUESTED_RECOVERY 9
#define INIT_RESTART_LIMIT 10

#endif
