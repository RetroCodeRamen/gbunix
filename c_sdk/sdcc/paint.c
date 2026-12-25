/* A native 16x16, four-tone icon editor. Preserve the last committed image
 * for conditional replacement. A malformed or unreadable file is read-only. */
#include "gfx.h"
#include "shell_args.h"
#include <unistd.h>
#include <string.h>
static char path[GB_PATH_MAX+1]="/home/paint.gfx";
#define SIZE 68
#define BITMAP (file+4)
static gfx_u8 file[SIZE],original[SIZE+1],tile[16],x=7,y=7,ink;
static unsigned expected=GB_ABSENT;
static gfx_cell row[16];
static const gfx_u8 preview[]={8,9,10,11};
/* C-043 palette tokens: the canvas uses the navy ramp's four tones. */
#define CANVAS GFX_PAL_NAVY
#define SIDE GFX_PAL_MOUNTAIN
#define FOOT GFX_PAL_NAVY

static int load(void){
    int fd,n;
    if(gb_raw_resolve(path)<0){
        memcpy(file,"GBP1",4);
        memset(BITMAP,255,64);
        return 0;
    }
    fd=gb_raw_open(path);
    if(fd<0)return -1;
    n=gb_raw_read(fd,original,SIZE+1);
    gb_raw_close(fd);
    if(n!=SIZE || original[0]!='G' || original[1]!='B' ||
            original[2]!='P' || original[3]!='1')return -1;
    expected=SIZE;
    memcpy(file,original,SIZE);
    return 0;
}

/* Four solid tiles plus four with a contrasting outline for the cursor. */
static void swatches(void){
    gfx_u8 i,j,mask;
    for(i=0;i<8;i++){
        for(j=0;j<16;j++){
            mask=i<4?0:(j<2||j>=14?255:129);
            tile[j]=((i>>(j&1))&1?255:0)^mask;
        }
        gb_tiles(i,1,tile);
    }
}
static void cell(gfx_u8 cursor){
    ui_fill(y+1,x,1,1,gfx_get(BITMAP,x,y)+cursor,CANVAS|GFX_TILE);
}
static void legend(void){
    gfx_u8 i;
    for(i=0;i<3;i++){
        ui_text(6+i*2,16,ink==i?">":" ",SIDE);
        ui_fill(6+i*2,17,2,1,i,CANVAS|GFX_TILE);
    }
}
static void footer(const char *msg,gfx_u8 pal){
    ui_fill(17,0,20,1,' ',pal);
    ui_text(17,0,msg,pal);
}
static void draw(void){
    gfx_u8 i,j;
    swatches();
    gb_tiles(8,4,BITMAP);
    ui_text(0,0," PAINT     16 x 16  ",GFX_PAL_NAVY);
    for(j=0;j<16;j++){
        for(i=0;i<16;i++){
            row[i].tile=gfx_get(BITMAP,i,j);
            row[i].attr=GFX_TILE|CANVAS;
        }
        gb_tile_row(j+1,0,16,row);
    }
    ui_fill(1,16,4,16,' ',SIDE);
    ui_icon(2,17,preview,CANVAS);
    ui_text(5,16,"INK ",SIDE);
    ui_text(13,16,"SEL ",SIDE);
    ui_text(14,16,"tone",SIDE);
    legend();cell(4);
    footer("A Ink B Rub ST Menu",FOOT);
}
int main(void){
    int key;
    const char *arg=shell_args();
    if(*arg){if(*arg!='/'||strlen(arg)>GB_PATH_MAX)return 2;strcpy(path,arg);}
    if(load()){
        gb_puts("Cannot open art\n");return 2;
    }
    draw();
    if(gb_gfx_show(1))return 1;
    for(;;){
        key=gb_key();
        if(key<0)return 2;
        if(key&GB_START){
            footer("A Save B Quit ST Art",GFX_PAL_ACCENT_PAINT);
            key=gb_key();
            if(key&GB_B)break;
            if(key&GB_A){
                if(gb_replace_if(path,file,SIZE,original,expected)==0)break;
                footer("Save failed! ST Menu",GFX_PAL_COPPER);
                continue;
            }
            footer("A Ink B Rub ST Menu",FOOT);
        }else if(key&GB_SELECT){
            ink=(ink==2)?0:ink+1;legend();
        }else if(key&(GB_A|GB_B)){
            gfx_pixel(BITMAP,x,y,(key&GB_B)?3:ink);
            gb_tiles(8,4,BITMAP);
            cell(4);
        }else{
            cell(0);
            if((key&GB_RIGHT) && x<15)x++;
            if((key&GB_LEFT) && x)x--;
            if((key&GB_UP) && y)y--;
            if((key&GB_DOWN) && y<15)y++;
            cell(4);
        }
    }
    gb_gfx_show(0);
    return 0;
}
