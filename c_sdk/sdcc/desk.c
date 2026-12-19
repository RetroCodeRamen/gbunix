/* Standalone native launcher. Rebuild graphics after every child exit. */
#include "gfx.h"
#include "process.h"
#include "desk_art.h"
static gfx_cell line[20];
static gfx_u8 selected;
static const char *const paths[]={"/usr/bin/paint","/usr/bin/edit","/usr/bin/gbtop"};
static const char *const labels[]={"Paint","Notes","Tasks"};
static const gfx_u8 colors[]={4,2,5};

static void tabs(void){
    gfx_u8 i,x;
    for(i=0;i<3;i++){
        x=2+6*i;
        ui_text(14,x,labels[i],selected==i ? 1 : 0);
        ui_fill(15,x,5,1,' ',selected==i ? 4 : 0);
    }
}

static int draw(int status){
    gfx_u8 x,y,i=0;
    if(gfx_load(0,sizeof(patterns)/16,patterns))return -1;
    ui_fill(0,0,20,2,' ',1);
    ui_text(0,1,"GB/UNIX",1);
    ui_text(0,14,"0.7.0",1);
    ui_fill(1,1,6,1,' ',2);
    ui_fill(1,7,6,1,' ',7);
    ui_fill(1,13,6,1,' ',4);
    for(y=2;y<10;y++){
        for(x=0;x<20;x++){
            line[x].tile=view[i++];
            line[x].attr=GFX_TILE | (y<8?4:2);
        }
        if(gb_tile_row(y,0,20,line))return -1;
    }
    ui_fill(10,0,20,6,' ',0);
    for(i=0;i<3;i++)ui_icon(11,3+i*6,icons+4*i,colors[i]);
    tabs();
    ui_fill(16,0,20,2,' ',1);
    ui_text(16,1,status ? "App failed" : "< > Choose",1);
    ui_text(17,1,"A Open     B Shell",1);
    return gb_gfx_show(GFX_CANVAS);
}

int main(void){
    int key,child,rc=0;
    for(;;){
        if(draw(rc))return 1;
        for(;;){
            key=gb_key();
            if(key<0 || key&GB_B){gb_gfx_show(0);return 0;}
            if(key&(GB_A|GB_START))break;
            if(key&(GB_LEFT|GB_UP))selected=selected?selected-1:2;
            else if(key&(GB_RIGHT|GB_DOWN))selected=selected==2?0:selected+1;
            else continue;
            tabs();
        }
        gb_gfx_show(0);
        child=spawn_fg(paths[selected],selected==1?"/home/notes.txt":"");
        rc=child<0 ? -1 : waitpid(child);
    }
}
