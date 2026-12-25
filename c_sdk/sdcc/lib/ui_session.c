#include "ui.h"
#include "mouse.h"
#include "process.h"
gfx_u8 ui_x,ui_y;
static const gfx_u8 cursor[]={128,0,192,0,160,64,144,96,136,112,188,64,200,16,152,0};
int ui_start(void){
    /* Start the pointer at the centre of the content area (C-051). */
    gb_mouse_x=gfx_area(GFX_AREA_W)/2;gb_mouse_y=gfx_area(GFX_AREA_H)/2;gb_mouse_old=255;gb_mouse_held=0;
    if(gb_tiles(255,1,cursor))return -1;
    return gb_gfx_show(GFX_CANVAS);
}
int ui_poll(void){
    int k=gb_mouse_frame();
    ui_x=gb_mouse_event.x>>3;ui_y=gb_mouse_event.y>>3;
    yield();
    return k;
}
gfx_u8 ui_hit(gfx_u8 row,gfx_u8 col,gfx_u8 width,gfx_u8 height){
    return (gfx_u8)(ui_x-col)<width && (gfx_u8)(ui_y-row)<height;
}
void ui_end(void){gb_gfx_show(GFX_TEXT);}
