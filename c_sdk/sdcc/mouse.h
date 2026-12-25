#ifndef GBUNIX_MOUSE_H
#define GBUNIX_MOUSE_H
#include "input.h"
#include "gfx.h"
/* The pointer stays inside the content area (C-051, C-033c): 0..W-1 x
 * 0..H-1, i.e. 159 x 143 on the GBC. Constant on the GBC; no bytes. */
#define GB_MOUSE_XMAX ((unsigned char)(gfx_area(GFX_AREA_W)-1u))
#define GB_MOUSE_YMAX ((unsigned char)(gfx_area(GFX_AREA_H)-1u))
/* Single foreground cursor per native program. Keep the tiny SM83 client
 * state static to avoid repeated structure-pointer arithmetic. */
static gb_input_event gb_mouse_event;
static unsigned char gb_mouse_x,gb_mouse_y,gb_mouse_old,gb_mouse_held;
static unsigned char gb_mouse_move(unsigned char pos,unsigned char dir,unsigned char last){
    unsigned char step=1;
    if(gb_mouse_held>=8)step=2;
    if(gb_mouse_held>=20)step=3;
    if(dir==1)return pos+step>last?last:pos+step;
    if(dir==2)return pos<step?0:pos-step;
    return pos;
}
/* Draw/snapshot visible hotspot before updating next position.
 * Primary click never moves hit target underneath the caller. */
static int gb_mouse_frame(void){
    unsigned char raw;
    gb_mouse_event.x=gb_mouse_x;gb_mouse_event.y=gb_mouse_y;
    if(gb_input_read(GB_INPUT_POINTER,&gb_mouse_event)<0)return -1;
    if(gb_mouse_event.source==GB_INPUT_SOURCE_MOUSE){
        gb_mouse_x=gb_mouse_event.x;gb_mouse_y=gb_mouse_event.y;
    }else{
        raw=gb_mouse_event.held;
        if(!(raw&15)||((raw^gb_mouse_old)&15))gb_mouse_held=0;
        else if(gb_mouse_held<30)gb_mouse_held++;
        gb_mouse_old=raw;
        if(!(gb_mouse_event.button_down&GB_POINTER_PRIMARY)){
            gb_mouse_x=gb_mouse_move(gb_mouse_x,raw&3,GB_MOUSE_XMAX);
            gb_mouse_y=GB_MOUSE_YMAX-gb_mouse_move(GB_MOUSE_YMAX-gb_mouse_y,(raw>>2)&3,GB_MOUSE_YMAX);
        }
    }
    return gb_mouse_event.button_down;
}
#endif
