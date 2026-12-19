#include "ui.h"
static gfx_cell cells[20];
int ui_label(gfx_u8 row,gfx_u8 col,gfx_u8 width,const char *s,gfx_u8 pal){
    gfx_u8 i;
    if(row>=18 || col>=20 || !width || width>20-col || pal>7)return -1;
    for(i=0;i<width;i++){
        cells[i].tile=*s?*s++:' ';
        cells[i].attr=pal;
    }
    return gb_tile_row(row,col,width,cells);
}
int ui_button(gfx_u8 row,gfx_u8 col,gfx_u8 width,const char *s,gfx_u8 enabled){
    return ui_label(row,col,width,s,enabled?UI_PANEL:UI_DISABLED);
}

int ui_draw(const ui_control *c,gfx_u8 count){
    while(count--){
        if(ui_label(c->row,c->col,c->width,c->text,c->palette))return -1;
        c++;
    }
    return 0;
}
