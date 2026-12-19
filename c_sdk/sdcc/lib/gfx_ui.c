#include "gfx.h"
/* Application-local staging. Never put a row or a bitmap on the shared stack. */
static gfx_cell row[20];

int gfx_load(gfx_u8 first,unsigned count,const gfx_u8 *data){
    gfx_u8 n;
    if(!count || count>256u-first)return -1;
    while(count){
        n=count>8 ? 8 : count;
        if(gb_tiles(first,n,data))return -1;
        first+=n; count-=n; data+=16u*n;
    }
    return 0;
}

int ui_fill(gfx_u8 y,gfx_u8 x,gfx_u8 w,gfx_u8 h,gfx_u8 tile,gfx_u8 attr){
    gfx_u8 i;
    if(!h || !w || x>=20 || w>20-x || y>=18 || h>18-y)return -1;
    for(i=0;i<w;i++){row[i].tile=tile;row[i].attr=attr;}
    while(h--)if(gb_tile_row(y++,x,w,row))return -1;
    return 0;
}

int ui_text(gfx_u8 y,gfx_u8 x,const char *s,gfx_u8 attr){
    gfx_u8 n=0;
    if(y>=18 || x>=20)return -1;
    while(*s && n<20-x){
        row[n].tile=*s++;row[n++].attr=attr;
    }
    if(*s)return -1;
    return n ? gb_tile_row(y,x,n,row) : 0;
}

int ui_icon(gfx_u8 y,gfx_u8 x,const gfx_u8 *ids,gfx_u8 palette){
    gfx_u8 i;
    if(x>18 || y>16 || palette>7)return -1;
    row[0].attr=row[1].attr=GFX_TILE|palette;
    for(i=0;i<4;i+=2){
        row[0].tile=ids[i];row[1].tile=ids[i+1];
        if(gb_tile_row(y++,x,2,row))return -1;
    }
    return 0;
}
