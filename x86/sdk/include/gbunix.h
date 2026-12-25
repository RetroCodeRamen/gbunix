#ifndef GBUNIX_X86_H
#define GBUNIX_X86_H

/* i386 TanuX C SDK surface compatible with c_sdk/sdcc/gbunix.h names.
 * Calls use int 0x80. Jump-table addresses are not used. */

void gb_puts(const char *s);
void gb_putc(unsigned int c);
int gb_getchar(void);
int gb_getchar_nb(void);
int gb_getchar_raw(void);

void gb_clear(void);
int gb_cell(unsigned int row, unsigned int col, unsigned int tile);
void gb_refresh(void);
int gb_key(void);
int gb_rowcolor(unsigned int row, unsigned int palette);
int gb_cellcolor(unsigned int row, unsigned int col, unsigned int palette);

#define GB_RIGHT 1
#define GB_LEFT 2
#define GB_UP 4
#define GB_DOWN 8
#define GB_A 16
#define GB_B 32
#define GB_SELECT 64
#define GB_START 128
#define GB_REVERSE 128

int gb_startup_arg(unsigned int which, char *buf);
#define GB_START_NAME 0
#define GB_START_ARGS 1
#define GB_START_MAX 37
/* Longest absolute path a shared program accepts (C-056); buffers are
 * GB_PATH_MAX+1. */
#define GB_PATH_MAX GB_START_MAX

int gb_console_pwd(void);
int gb_console_list(const char *path);
int gb_console_reset(void);
int gb_console_readline(char *buf, const char *title, unsigned int flags);
int gb_console_session(unsigned int enable);

/* Live console geometry (Game Boy contract C-041, G-Shell whole-file
 * cat). Same prototype and field numbers as the Game Boy gbunix.h.
 * PC: 80 columns, 25 rows, 400 kept lines; an unknown field returns the
 * kept lines, as on the Game Boy. */
unsigned int gb_console_size(unsigned int what);
#define GB_CONSOLE_COLS 0
#define GB_CONSOLE_ROWS 1
#define GB_CONSOLE_KEPT 2

/* One typed keyboard character, or GB_KEY_NONE when none is queued
 * (Game Boy contract C-042b). Never waits. Only printable 32..126,
 * GB_KEY_ENTER and GB_KEY_BACKSPACE are reported; Tab, Esc, arrows and
 * Ctrl or Alt alone type nothing. */
int gb_key_char(void);
#define GB_KEY_NONE -1
#define GB_KEY_ENTER 13
#define GB_KEY_BACKSPACE 8

int gb_init_switch(unsigned int mode, const char *path);
#define INIT_CAN_RESTART 0
#define INIT_RESTART 1
#define INIT_REPLACE 2
#define INIT_RECOVER 3
#define INIT_REQUESTED_RECOVERY 9
#define INIT_RESTART_LIMIT 10

#endif
