#include "gbui.h"
#include <string.h>
static char text[38];
int gbui_prompt(const char *title,char *out,gfx_u8 max){
    int n;
    if(!max||max>37)return -1;
    ui_end();
    gb_clear();gb_refresh();
    n=gb_console_readline(text,title,1);
    if(n<0)return 1;
    if(n>max)return -1;
    strcpy(out,text);
    return 0;
}
