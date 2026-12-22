/* Desk. The upper panel controls menus, the lower one exposes tasks.
 * The mouse hotspot is the tip of OBJ 0. Only System can end the session. */
#include "gfx.h"
#include "mouse.h"
#include "process.h"
#include "desk_art.h"
#include <unistd.h>
typedef gfx_u8 u8;
static gfx_cell line[20];
#define x gb_mouse_x
#define y gb_mouse_y
static u8 menu;
static const char files[]="/usr/bin/files";
static const char notes[]="/home/notes.txt";
/* Launch table by action: Apps (Paint, Notes, Tasks), Places (Home,
 * Programs, Processes). */
static const char *const paths[]={"/usr/bin/paint","/usr/bin/edit","/usr/bin/gbtop",files,files,files};
static const char *const args[]={"",notes,"","/home","/usr/bin","/proc"};
static const char *const labels[]={"Paint","Notes","Tasks","Home","Programs","Processes","Task Manager","About Desk","Exit to shell"};
static const u8 colors[]={12,10,13};
static const u8 left[]={0,0,4,5};
static const char *note;
static u8 tone;

/* Apps > Notes: edit exits 0 both after a save and after B+Start cancel,
 * so Desk confirms a save only if the file's bytes changed: a Fletcher-style
 * pair of 8-bit sums over the content, read a byte at a time through the
 * raw file gates (at most 200 bytes).
 * 0 means absent; any existing file sets bit 0. */
static unsigned int fingerprint(void){
    static int fd;
    static u8 a,b,c;
    a=b=0;
    if((fd=gb_raw_open(notes))<0)return 0;
    while(gb_raw_read(fd,&c,1)==1){a+=c;b+=a;}
    gb_raw_close(fd);
    return (b<<8|a)|1;
}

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
    int i;u8 n='0';
    bar(0,0,6,menu==1," Apps");
    bar(0,6,7,menu==2,"Places");
    bar(0,13,7,menu==3,"System");
    line[0].tile=2;line[0].attr=8;gb_tile_row(0,0,1,line);
    bar(17,0,7,1," Desk");
    bar(17,7,13,0," Tasks");
    /* Live processes of any PID; no fixed task count. proc_next returns
     * -1 at the end, so the cursor must be a signed int. */
    for(i=proc_next(0);i>0;i=proc_next(i))if(proc_info(i,PROC_STATE)>0)n++;
    if(n>'9')n='+';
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

static int mouse(void){
    int result=gb_mouse_frame();
    yield();
    return result;
}

static void about(void){
    int k;
    bar(3,2,16,1,"About Desk");
    bar(3,16,2,5," X");
    bar(4,2,16,0,"");
    bar(5,2,16,0," GB/UNIX 0.7.4");
    bar(6,2,16,0," Native desktop");
    bar(7,2,16,0," A Click B Back");
    bar(8,2,16,0,"");
    bar(9,2,16,2,"        B Back");
    for(;;){
        k=mouse();
        if(k<0||k&GB_POINTER_SECONDARY)return;
        if((k&GB_POINTER_PRIMARY)&&x>=16&&x<144&&((x>=128&&y>=24&&y<32)||(y>=72&&y<80)))return;
    }
}

int main(void){
    int key,child,rc;
    unsigned int stamp;
    u8 h,action;
    x=32;y=34;
    for(;;){
        for(h=0;h<sizeof(patterns)/16;h+=8)
            if(gb_tiles(h,8,patterns+16u*h))return 1;
        if(gb_tiles(255,1,arrow))return 1;
        menu=0;desktop();panels();highlight();
        if(note)bar(17,0,16,tone,note);
        if(gb_gfx_show(1))return 1;
        gb_mouse_old=255;gb_mouse_held=0;
        for(;;){
            h=hit();
            key=mouse();
            if(key<0)return 1;
            if(h!=hit())highlight();
            if(key&GB_POINTER_SECONDARY){
                if(!menu)continue;
                menu=0;
            }else if(key&GB_POINTER_MENU)menu=1;
            else if(key&GB_POINTER_PRIMARY){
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
                        if(action<6)break;
                        about();
                    }
                    menu=0;
                }
            }else continue;
            desktop();panels();highlight();
        }
        gb_gfx_show(0);
        stamp=fingerprint();
        child=spawn_fg(paths[action],args[action]);
        rc=child<0?-1:waitpid(child);
        /* Notes: any nonzero edit status (2 refused the file, 3 edits not
         * saved, or a signal) means nothing was saved. */
        note=0;tone=5;
        if(action==1&&rc>=0){
            if(rc)note="Notes not saved";
            else if(fingerprint()!=stamp){note="Notes saved";tone=1;}
        }else if(rc)note="Launch failed";
    }
}
