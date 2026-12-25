#include "gbui.h"
#include <string.h>
/* Keyboard first (contract C-042b): the console readline is the keyboard
 * path for line prompts. It takes typed characters first and falls back to
 * the on-screen keyboard, so no gb_key()/gb_key_char() loop here: one
 * would take a press before the prompt opens when there is no keyboard. */
static char text[GB_LINE_MAX+1];
int gbui_prompt(const char *title,char *out,gfx_u8 max){
    int n;
    if(!max||max>GB_LINE_MAX)return -1;
    ui_end();
    gb_clear();gb_refresh();
    n=gb_console_readline(text,title,1);
    if(n<0)return 1;
    if(n>max)return -1;
    strcpy(out,text);
    return 0;
}
