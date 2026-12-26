#ifndef GBUNIX_X86_GBUI_H
#define GBUNIX_X86_GBUI_H
#include "ui.h"

/*
 * PC counterpart of c_sdk/sdcc/gbui.h: same names, values and meaning
 * (docs/GBUI.md, C-022). The functions are the unchanged c_sdk/sdcc/lib
 * sources.
 */
#define GBUI_VERSION 1
#define GBUI_OK 0
#define GBUI_CANCEL 1
#define GBUI_ERROR (-1)
#define GBUI_MANAGE 2
/* Bytes the Files preview reads and shows (C-056): a plain number from 69
 * to 255, because GBUI_STR puts it into the "Preview: 160 max" label. */
#define GBUI_PREVIEW_MAX 160
#define GBUI_STR_(n) #n
#define GBUI_STR(n) GBUI_STR_(n)

/* Title and Close on row 0. The caller owns the canvas (ui_start). */
int gbui_window(const char *title);
gfx_u8 gbui_close(int event);

/* Menu table: draws the items and resolves clicks. id is 1..255; a
 * disabled item never fires, and gbui_action returns 0 for no action. */
typedef struct { gfx_u8 row, col, width, id, enabled; const char *text; } gbui_item;
int gbui_menu(const gbui_item *items, gfx_u8 count);
gfx_u8 gbui_action(const gbui_item *items, gfx_u8 count, int event);

/* Dialog over rows 5..11, columns 1..18: 0 accept, 1 cancel, -1 error.
 * Without a cancel label it is a notice. The caller redraws afterwards. */
int gbui_dialog(const char *title, const char *message, const char *accept,
                const char *cancel);

/* One typed line on the text screen: 0 accept, 1 cancel, -1 error. max is
 * 1..37 and out holds max+1 bytes, left alone on cancel or error. The
 * caller calls ui_start and redraws afterwards. */
int gbui_prompt(const char *title, char *out, gfx_u8 max);

/* ui_pick with a Tools button, for Files: also returns GBUI_MANAGE for the
 * selected item or, with none, the shown folder. START 0 goes back to the
 * folder shown last in this process. */
int gbui_browse(const char *start, char *out);
/* Status line (row 16) of the next picker listing, which clears it. */
extern const char *gbui_status;

/* Text area, one per process: buf holds len bytes, capacity max <= 254,
 * cursor at pos, shown on rows row..row+rows-1. draw returns -1 on error;
 * key (a D-pad press) returns 1 when pos moved; insert returns -1 when
 * full and backspace -1 at pos 0, else 0. Only draw changes the screen. */
typedef struct { char *buf; gfx_u8 len, max, pos, row, rows, top; } gbui_text;
extern gbui_text gbui_text_area;
int gbui_text_draw(void);
gfx_u8 gbui_text_key(gfx_u8 key);
int gbui_text_insert(char ch);
int gbui_text_backspace(void);

/* Apply one gb_key_char() result to the text area (C-042b): printable
 * 32..126 inserts, GB_KEY_ENTER inserts LF, GB_KEY_BACKSPACE deletes
 * before pos. 0 after a change, -1 otherwise. No redraw. */
int gbui_text_type(int ch);

/* Character picker on rows row..row+2, one per process. key returns the
 * chosen character on A, else 0. */
#define GBUI_ENTER_TILE 252
typedef struct { gfx_u8 row, page, sel, focus; } gbui_picker;
extern gbui_picker gbui_keys;
int gbui_picker_draw(void);
char gbui_picker_key(gfx_u8 key);

#endif
