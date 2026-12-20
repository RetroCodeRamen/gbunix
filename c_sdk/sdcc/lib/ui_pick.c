#include "ui.h"
int gbui_pick_core(const char *start,char *out,gfx_u8 tools);
int ui_pick(const char *start,char *out){return gbui_pick_core(start,out,0);}
