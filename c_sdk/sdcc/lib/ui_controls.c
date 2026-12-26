#include "ui.h"
#define COLS ((gfx_u8)gfx_area(GFX_AREA_COLS))
#define ROWS ((gfx_u8)gfx_area(GFX_AREA_ROWS))
/* Cells sent per gb_tile_row call. A wider content area (C-051) draws a long
 * label in pieces; on the Game Boy that test is constant and costs no code. */
#ifdef __SDCC
#pragma disable_warning 126
#endif
#define CELLS 20
static gfx_cell cells[CELLS];
int ui_label(gfx_u8 row,gfx_u8 col,gfx_u8 width,const char *s,gfx_u8 pal){
    gfx_u8 i;
    if(row>=ROWS || col>=COLS || !width || width>COLS-col || pal>7)return -1;
    for(i=0;i<width;i++){
        if(COLS>CELLS && i==CELLS){
            if(gb_tile_row(row,col,CELLS,cells))return -1;
            col+=CELLS;width-=CELLS;i=0;
        }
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
