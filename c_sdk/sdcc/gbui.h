#ifndef GBUNIX_GBUI_H
#define GBUNIX_GBUI_H
#include "ui.h"
/* GBUI alpha 1: one window that fills the content area (gfx_area, C-051, at
 * least 20x18 cells), one foreground canvas. Rows and columns given below
 * are for 20x18; the library computes them from gfx_area.
 * App owns its content and redraws after modal/child operations.
 * No allocation, callback stack, compositing, or new syscalls. */
#define GBUI_VERSION 1
#define GBUI_OK 0
#define GBUI_CANCEL 1
#define GBUI_ERROR (-1)
#define GBUI_MANAGE 2
/* C-044, C-056: bytes of a file the Files preview reads and shows. An
 * edition may choose 69..255 (fileview.c checks it at compile time). Keep it
 * a plain number: GBUI_STR puts it into the "Preview: 160 max" label. */
#define GBUI_PREVIEW_MAX 160
#define GBUI_STR_(n) #n
#define GBUI_STR(n) GBUI_STR_(n)
/* Standard row-0 title and Close hotspot. ui_start/end hold display
 * ownership; window draws chrome only, never starts another session.
 * Apps use these two calls and never draw or test row 0 themselves: an
 * edition with window frames replaces them (C-022). Content starts on row 1. */
int gbui_window(const char *title);
gfx_u8 gbui_close(int event);
/* Caller-defined bounded menu rectangles. IDs 1..255, 0 is no action.
 * The ordered table draws and resolves hits; disabled items never fire. */
typedef struct {gfx_u8 row,col,width,id,enabled; const char *text;} gbui_item;
int gbui_menu(const gbui_item *items,gfx_u8 count);
gfx_u8 gbui_action(const gbui_item *items,gfx_u8 count,int event);
/* Small centred modal in current canvas: title/message clipped to 18 tiles.
 * NULL cancel label = acknowledgement only. 0 accept, 1 cancel, -1 error.
 * B cancels (acknowledges a notice); outside click cannot reach caller.
 * Caller redraws covered cells after return. */
int gbui_dialog(const char *title,const char *message,const char *accept,const char *cancel);
/* Text entry uses the unified OS keyboard on the text screen.
 * out capacity >= max+1; max 1..GB_LINE_MAX. Cancellation/error leaves out intact.
 * Caller restarts and redraws canvas after this modal. */
int gbui_prompt(const char *title,char *out,gfx_u8 max);
/* Files browser mode includes Tools and returns GBUI_MANAGE for the
 * current resolved selected item, or the displayed directory.
 * Pass an absolute start on first call; NULL resumes the last displayed
 * directory in this process. Ordinary ui_pick has a separate call contract. */
int gbui_browse(const char *start,char *out);
/* Optional one-shot status line (last row but one, normal palette, 18-tile text
 * after a leading space by convention) for the next browser or picker
 * listing; the listing clears it. Files sets " Saved" after an edit
 * whose save changed the file. Not a modal: no acknowledgement. */
extern const char *gbui_status;
/* Multi-line text area (lib/gbui_text.c), one per process like the
 * pointer: fill gbui_text_area before drawing. It edits the caller's
 * buffer buf (len bytes of printable ASCII and LF, capacity max <= 254)
 * on screen rows row..row+rows-1 (rows >= 1, all inside the area), as wide
 * as the area, normal palette. A line wraps there; LF ends a line and takes a
 * cell, shown blank. The cursor is the cell at pos (0..len), drawn in
 * reverse video. top is the first visible screen line; draw scrolls it so
 * the cursor line is visible, blanks the rows and writes the nonblank
 * cells (-1 on a graphics error). gbui_text_key applies one D-pad press
 * (Left/Right one character, Up/Down one screen line, nearest column) and
 * returns 1 if pos moved. insert returns -1 when len==max; backspace
 * removes the character before pos and returns -1 at pos 0; both return
 * 0 after a change. None of the three redraws. */
typedef struct {char *buf; gfx_u8 len,max,pos,row,rows,top;} gbui_text;
extern gbui_text gbui_text_area;
int gbui_text_draw(void);
gfx_u8 gbui_text_key(gfx_u8 key);
int gbui_text_insert(char ch);
int gbui_text_backspace(void);
/* Keyboard first (C-042, lib/gbui_type.c): apply one gb_key_char() result
 * to the text area. Printable 32..126 is inserted, GB_KEY_ENTER inserts LF,
 * GB_KEY_BACKSPACE deletes before pos; 0 after a change, -1 otherwise
 * (full, pos 0, any other value). No redraw. Call it before the picker. */
int gbui_text_type(int ch);
/* On-screen character picker (lib/gbui_picker.c), one per process: one
 * key per cell on rows row..row+2, 20 centred columns, panel palette.
 * Page 0 letters and common punctuation, page 1 digits and the other
 * symbols; both hold space and Enter (LF, drawn with graphics tile
 * GBUI_ENTER_TILE, which draw uploads; unused page 1 keys are spaces).
 * Every printable ASCII character is on a page. sel (0..59) is the
 * selected key, drawn in the active palette, and with focus set its glyph
 * is also reversed. gbui_picker_key: Select changes page, the D-pad moves
 * sel (no wrap), A returns the selected character; everything else
 * returns 0. Draw returns -1 on a graphics error. */
#define GBUI_ENTER_TILE 252
typedef struct {gfx_u8 row,page,sel,focus;} gbui_picker;
extern gbui_picker gbui_keys;
int gbui_picker_draw(void);
char gbui_picker_key(gfx_u8 key);
#endif
