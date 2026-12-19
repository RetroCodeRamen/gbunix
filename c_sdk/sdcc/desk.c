/* Desk. The upper panel controls menus, the lower one exposes tasks.
 * The mouse hotspot is the tip of OBJ 0. Only System can end the session. */
#include "gfx.h"
#include "process.h"
#include "streams.h"
#include <unistd.h>
#include "desk_art.h"
typedef gfx_u8 u8;
static gfx_cell line[20];
static u8 x,y,menu,old,held;
static char entry[13];
static const char *const paths[]={"/usr/bin/paint","/usr/bin/edit","/usr/bin/gbtop"};
static const char *const labels[]={"Paint","Notes","Tasks","Home","Programs","Processes","Task Manager","About Desk","Exit to shell"};
static const char *const dirs[]={"/home","/usr/bin","/proc"};
static const u8 colors[]={12,10,13};
static const u8 left[]={0,0,4,5};

static void bar(u8 row,u8 col,u8 width,u8 pal,const char *text){
    u8 i;
    for(i=0;i<width;i++){
        line[i].tile=*text?*text++:' ';
        line[i].attr=pal;
    }
    gb_tile_row(row,col,width,line);
}

static void desktop(void){
    u8 i,j,t;
    const u8 *v=view;
    for(j=1;j<=16;j++){
        for(i=0;i<20;i++){
            t=j==1?0:j==16?1:*v++;
            line[i].tile=t;
            line[i].attr=t<2?8:t<ICON_FIRST?10:colors[(t-ICON_FIRST)>>2];
        }
        gb_tile_row(j,0,20,line);
    }
    if(menu)for(i=0;i<3;i++)bar(5+4*i,1,5,2,labels[i]);
}

static void panels(void){
    u8 i,n='0';
    bar(0,0,6,menu==1," Apps");
    bar(0,6,7,menu==2,"Places");
    bar(0,13,7,menu==3,"System");
    line[0].tile=2;line[0].attr=8;gb_tile_row(0,0,1,line);
    bar(17,0,7,1," Desk");
    bar(17,7,13,0," Tasks    /4");
    for(i=1;i<=4;i++)if(proc_info(i,PROC_STATE)>0)n++;
    line[0].tile=n;line[0].attr=0;gb_tile_row(17,16,1,line);
}

static u8 hit(void){
    if(y<16)return 255;
    if(menu){
        u8 l=left[menu]*8;
        if(x>=l && x<l+120 && y<64)return (y-16)>>4;
    }else if(x>=8 && x<48 && y<112)return (y-16)>>5;
    return 255;
}

static void highlight(void){
    u8 i,h=hit();
    for(i=0;i<3;i++){
        if(menu){
            bar(2+2*i,left[menu],15,h==i,labels[(menu-1)*3+i]);
            bar(3+2*i,left[menu],15,h==i,"");
        }else bar(5+4*i,1,5,h==i?1:2,labels[i]);
    }
}

static u8 move(u8 pos,u8 dir,u8 last){
    u8 step=1;
    if(held>=8)step=2;
    if(held>=20)step=3;
    if(dir==1)return pos+step>last?last:pos+step;
    if(dir==2)return pos<step?0:pos-step;
    return pos;
}

static int mouse(void){
    int raw=gb_pointer(x,y);
    u8 edges;
    if(raw<0)return -1;
    edges=raw&~old;
    if(!(raw&15) || ((raw^old)&15))held=0;
    else if(held<30)held++;
    old=raw;
    /* A acts on the visible hotspot, even during a diagonal drag. */
    if(!(edges&GB_A)){
        x=move(x,old&3,159);
        y=143-move(143-y,(old>>2)&3,143);
    }
    yield();
    return edges;
}

static void window(u8 action){
    int dir,n=0,k;
    u8 i;
    dir=action==7?-1:gb_raw_resolve(dirs[action-3]);
    if(dir<0)n=-1;
    for(;;){
        bar(3,2,16,1,labels[action]);
        bar(3,16,2,5," X");
        entry[0]=0;
        for(i=4;i<13;i++){
            if(n>=0)n=dir_next(dir,n,entry);
            bar(i,2,16,0,n<0?"":entry);
            if(n>=0)n++;
        }
        if(action==7){bar(6,2,16,0," GB/UNIX 0.7.1");bar(9,2,16,0," A Click B Back");}
        else if(!entry[0])bar(5,2,16,0,dir<0?" Unavailable":" (empty)");
        else if(n>=0)n=dir_next(dir,n,entry);
        bar(13,2,16,2,n>=0?" More >   B Back":"          B Back");
        for(;;){
            k=mouse();
            if(k<0 || k&GB_B)return;
            if(k&GB_A){
                if(x>=128 && x<144 && y>=24 && y<32)return;
                if(y>=104 && y<112 && x>=16 && x<144){
                    if(x>=80)return;
                    if(n>=0)break;
                }
            }
        }
    }
}

int main(void){
    int key,child,rc=0;
    u8 h,action;
    x=32;y=34;
    for(;;){
        for(h=0;h<sizeof(patterns)/16;h+=8)
            if(gb_tiles(h,8,patterns+16u*h))return 1;
        if(gb_tiles(255,1,arrow))return 1;
        menu=0;desktop();panels();highlight();
        if(rc)bar(17,0,16,5,"Launch failed");
        if(gb_gfx_show(1))return 1;
        old=255;
        for(;;){
            h=hit();
            key=mouse();
            if(key<0)return 1;
            if(h!=hit())highlight();
            if(key&GB_B){
                if(!menu)continue;
                menu=0;
            }else if(key&GB_START)menu=1;
            else if(key&GB_A){
                if(y<16)menu=x<48?1:x<104?2:3;
                else{
                    h=hit();
                    if(h==255){
                        if(!menu && y>=132 && x>=56 && x<112){action=2;break;}
                        if(!menu)continue;
                    }else{
                        action=menu?(menu-1)*3+h:h;
                        if(action==8){gb_gfx_show(0);return 0;}
                        if(action==6)action=2;
                        if(action<3)break;
                        window(action);
                    }
                    menu=0;
                }
            }else continue;
            desktop();panels();highlight();
        }
        gb_gfx_show(0);
        child=spawn_fg(paths[action],action==1?"/home/notes.txt":"");
        rc=child<0?-1:waitpid(child);
    }
}
