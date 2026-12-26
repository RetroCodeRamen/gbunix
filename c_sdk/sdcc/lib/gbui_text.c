#include "gbui.h"
/* One text area per process: static fields are far smaller than pointer
 * access in SDCC. walk() lays out every position 0..len once: line/col
 * of its cell (a wrap after COLS cells, LF ends a line). It records the
 * cursor cell (cl, cc), the last position on line want at a column <=
 * wcol (best), and with paint set draws each visible nonblank cell. */
#define COLS ((gfx_u8)gfx_area(GFX_AREA_COLS))
gbui_text gbui_text_area;
#define T gbui_text_area
static gfx_cell cell;
static gfx_u8 line,col,next,i,cl,cc,want,wcol,best,paint;
static void walk(void){
    gfx_u8 ch;
    line=next=0;best=255;
    for(i=0;;i++){
        if(next>=COLS){line++;next=0;}
        col=next++;
        ch=' ';
        if(i<T.len){
            ch=T.buf[i];
            if(ch=='\n'){next=COLS;ch=' ';}
        }
        if(i==T.pos){cl=line;cc=col;ch|=128;}
        if(line==want&&col<=wcol)best=i;
        if(paint&&ch!=' '&&(gfx_u8)(line-T.top)<T.rows){
            cell.tile=ch;
            gb_tile_row(T.row+line-T.top,col,1,&cell);
        }
        if(i==T.len)return;
    }
}
int gbui_text_draw(void){
    gfx_u8 r;
    walk();
    if(cl<T.top)T.top=cl;
    else if(cl-T.top>=T.rows)T.top=cl-T.rows+1;
    for(r=0;r!=T.rows;r++)if(ui_label(T.row+r,0,COLS,"",UI_NORMAL))return -1;
    paint=1;
    walk();
    paint=0;
    return 0;
}
gfx_u8 gbui_text_key(gfx_u8 key){
    gfx_u8 p=T.pos;
    if(key&GB_LEFT){if(p)p--;}
    else if(key&GB_RIGHT){if(p!=T.len)p++;}
    else{
        walk();
        want=cl+1;
        if(key&GB_UP)want=cl-1;
        else if(!(key&GB_DOWN))return 0;
        wcol=cc;
        walk();
        if(best!=255)p=best;
    }
    if(p==T.pos)return 0;
    T.pos=p;
    return 1;
}
int gbui_text_insert(char ch){
    if(T.len>=T.max)return -1;
    for(i=T.len;i!=T.pos;i--)T.buf[i]=T.buf[i-1];
    T.buf[i]=ch;
    T.pos++;T.len++;
    return 0;
}
int gbui_text_backspace(void){
    if(!T.pos)return -1;
    T.pos--;T.len--;
    for(i=T.pos;i!=T.len;i++)T.buf[i]=T.buf[i+1];
    return 0;
}
