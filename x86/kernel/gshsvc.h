#ifndef TANUX_GSHSVC_H
#define TANUX_GSHSVC_H

#include <stdint.h>

/*
 * P3f console and read-only filesystem helpers used by the public
 * int 0x80 gate while G-Shell (or another loaded program) is running.
 */

#define CONSOLE_LINE_MAX 37u
/* C-052: G-Shell builds a title of at most 37 cells ("G-Shell  " plus up
 * to 28 characters of the current directory). */
#define CONSOLE_TITLE_MAX 37u

int gsh_console_session(uint32_t enable);
int gsh_console_reset(void);
int gsh_console_pwd(void);
int gsh_console_list(const char *path);
int gsh_console_readline(uint32_t buf, uint32_t title, uint32_t flags);
int gsh_fs_rofs(const char *op);
int gsh_chdir(const char *path);
const char *gsh_cwd(void);

#endif
