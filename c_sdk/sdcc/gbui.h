#ifndef GBUNIX_GBUI_H
#define GBUNIX_GBUI_H
#include "ui.h"
/* GBUI alpha 1: full-screen 20x18 tile windows, one foreground canvas.
 * App owns its content and redraws after modal/child operations.
 * No allocation, callback stack, compositing, or new syscalls. */
#define GBUI_VERSION 1
#define GBUI_OK 0
#define GBUI_CANCEL 1
#define GBUI_ERROR (-1)
#define GBUI_MANAGE 2
/* Standard row-0 title and Close hotspot. ui_start/end hold display
 * ownership; window draws chrome only, never starts another session. */
int gbui_window(const char *title);
gfx_u8 gbui_close(int event);
/* Caller-defined bounded menu rectangles. IDs 1..255, 0 is no action.
 * The ordered table draws and resolves hits; disabled items never fire. */
typedef struct {gfx_u8 row,col,width,id,enabled; const char *text;} gbui_item;
int gbui_menu(const gbui_item *items,gfx_u8 count);
gfx_u8 gbui_action(const gbui_item *items,gfx_u8 count,int event);
/* Small modal in current canvas: title/message clipped to 18 tiles.
 * NULL cancel label = acknowledgement only. 0 accept, 1 cancel, -1 error.
 * B cancels (acknowledges a notice); outside click cannot reach caller.
 * Caller redraws covered cells after return. */
int gbui_dialog(const char *title,const char *message,const char *accept,const char *cancel);
/* Text entry uses the unified OS keyboard on the text screen.
 * out capacity >= max+1; max 1..37. Cancellation/error leaves out intact.
 * Caller restarts and redraws canvas after this modal. */
int gbui_prompt(const char *title,char *out,gfx_u8 max);
/* Files browser mode includes Tools and returns GBUI_MANAGE for the
 * current resolved selected item, or the displayed directory.
 * Pass an absolute start on first call; NULL resumes the last displayed
 * directory in this process. Ordinary ui_pick has a separate call contract. */
int gbui_browse(const char *start,char *out);
/* Optional one-shot status line (row 16, normal palette, 18-tile text
 * after a leading space by convention) for the next browser or picker
 * listing; the listing clears it. Files sets " Saved" after an edit
 * whose save changed the file. Not a modal: no acknowledgement. */
extern const char *gbui_status;
#endif
