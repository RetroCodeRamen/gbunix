#ifndef GBUNIX_X86_GBUI_H
#define GBUNIX_X86_GBUI_H
#include "ui.h"

#define GBUI_VERSION 1
#define GBUI_OK 0
#define GBUI_CANCEL 1
#define GBUI_ERROR (-1)
/* Bytes the Files preview reads and shows (C-056): a plain number from 69
 * to 255, because GBUI_STR puts it into the "Preview: 160 max" label. */
#define GBUI_PREVIEW_MAX 160
#define GBUI_STR_(n) #n
#define GBUI_STR(n) GBUI_STR_(n)

int gbui_window(const char *title);
int gbui_dialog(const char *title, const char *message, const char *accept,
                const char *cancel);
int gbui_prompt(const char *title, char *out, gfx_u8 max);

/* Text area data and editing, as in c_sdk/sdcc/gbui.h (C-022d): buf holds
 * len bytes, capacity max <= 254, cursor at pos. insert returns -1 when
 * full, backspace -1 at pos 0, else 0. gbui_text_draw and gbui_text_key
 * are not on the PC yet: they need gb_tile_row. */
typedef struct {char *buf; gfx_u8 len, max, pos, row, rows, top;} gbui_text;
extern gbui_text gbui_text_area;
int gbui_text_insert(char ch);
int gbui_text_backspace(void);

/* Apply one gb_key_char() result to the text area (C-042b): printable
 * 32..126 inserts, GB_KEY_ENTER inserts LF, GB_KEY_BACKSPACE deletes
 * before pos. 0 after a change, -1 otherwise. No redraw. Built from the
 * unchanged c_sdk/sdcc/lib/gbui_type.c. */
int gbui_text_type(int ch);

#endif
