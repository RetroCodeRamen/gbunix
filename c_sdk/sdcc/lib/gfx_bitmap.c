#include "gfx.h"
static gfx_u8 offset(gfx_u8 x,gfx_u8 y){
    return ((y&8)<<2) + ((x&8)<<1) + ((y&7)<<1);
}
gfx_u8 gfx_get(const gfx_u8 *data,gfx_u8 x,gfx_u8 y){
    gfx_u8 mask=128u>>(x&7);
    if(x>=16 || y>=16)return 255;
    data+=offset(x,y);
    return ((*data & mask)?1:0) | ((data[1] & mask)?2:0);
}
void gfx_pixel(gfx_u8 *data,gfx_u8 x,gfx_u8 y,gfx_u8 color){
    gfx_u8 mask=128u>>(x&7);
    if(x>=16 || y>=16 || color>3)return;
    data+=offset(x,y);
    if(color&1)*data|=mask;else *data&=~mask;
    if(color&2)data[1]|=mask;else data[1]&=~mask;
}
