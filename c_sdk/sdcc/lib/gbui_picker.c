#include "gbui.h"
/* Two pages of three rows of 20 keys. Page 0: letters, space, common
 * punctuation and Enter. Page 1: digits and every other printable ASCII
 * symbol, space and Enter; its last 16 keys are spaces. One picker per
 * process, drawn one cell per call. The 20 keys of a row are centred in the
 * content area (C-051). */
#define LEFT ((gfx_u8)((gfx_area(GFX_AREA_COLS)-20)/2))
gbui_picker gbui_keys;
#define K gbui_keys
static const char keys[]=
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ .,?!'-\n"
    "0123456789.,:;!?'\"-_+*/=<>()[]{}#$%&@^~|\\` \n                ";
/* Enter key: a return arrow. */
static const gfx_u8 enter[]={0,0,2,2,2,2,34,34,126,126,32,32,0,0,0,0};
static gfx_cell cell;
int gbui_picker_draw(void){
    const char *k=keys;
    gfx_u8 n=0,c=0,r=K.row,ch;
    if(K.page)k+=60;
    if(gb_tiles(GBUI_ENTER_TILE,1,enter))return -1;
    do{
        ch=k[n];
        cell.attr=UI_PANEL;
        if(ch=='\n'){ch=GBUI_ENTER_TILE;cell.attr=UI_PANEL|GFX_TILE;}
        if(n==K.sel){
            cell.attr^=UI_PANEL^UI_ACTIVE;
            if(K.focus&&ch<128)ch|=128;
        }
        cell.tile=ch;
        if(gb_tile_row(r,LEFT+c,1,&cell))return -1;
        if(++c==20){c=0;r++;}
    }while(++n!=60);
    return 0;
}
char gbui_picker_key(gfx_u8 key){
    gfx_u8 s=K.sel;
    if(key&GB_SELECT)K.page^=1;
    else if(key&GB_A)return keys[K.page?s+60:s];
    else if(key&GB_LEFT){if(s)s--;}
    else if(key&GB_RIGHT){if(s!=59)s++;}
    else if(key&GB_UP){if(s>=20)s-=20;}
    else if(key&GB_DOWN){if(s<40)s+=20;}
    K.sel=s;
    return 0;
}
