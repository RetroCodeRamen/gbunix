/* Desk. The upper panel controls menus, the lower one exposes tasks.
 * The mouse hotspot is the tip of OBJ 0. Only System can end the session. */
#include "gfx.h"
#include "mouse.h"
#include "process.h"
#include "desk_art.h"
#include <unistd.h>
typedef gfx_u8 u8;
/* Content area in cells (C-051). The top panel is row 0, the lower panel the
 * last row, the wallpaper lies between. Constant on the Game Boy, where the
 * branches for a larger area cost no code (hence the pragma). */
#ifdef __SDCC
#pragma disable_warning 126
#endif
#define COLS ((u8)gfx_area(GFX_AREA_COLS))
#define ROWS ((u8)gfx_area(GFX_AREA_ROWS))
#define BOTTOM ((u8)(ROWS-1))
/* Pixel edge of cell c. Hit boxes are written in cells so they follow the
 * drawn layout. */
#define PX(c) ((c)*8)
/* Cells sent per gb_tile_row call; also the width of the wallpaper map and
 * of the three menu titles. Not the screen width: that is COLS. */
#define CELLS 20
static gfx_cell line[CELLS];
#define x gb_mouse_x
#define y gb_mouse_y
static u8 menu;
static const char files[]="/usr/bin/files";
static const char notes[]="/home/notes.txt";
static const char art[]="/home/paint.gfx";
/* Launch table by action: Apps (Paint, Notes, Tasks), Places (Home,
 * Programs, Processes). Paint gets its default path explicitly. Notes is
 * the graphical editor; edit stays the text editor for G-Shell. */
static const char *const paths[]={"/usr/bin/paint","/usr/bin/notes","/usr/bin/gbtop",files,files,files};
static const char *const args[]={art,notes,"","/home","/usr/bin","/proc"};
/* Status after Paint (0) or Notes (1): [action] not saved, [2+action] saved. */
static const char *const outcome[]={"Picture not saved","Notes not saved","Picture saved","Notes saved"};
/* Shared literals: "About Desk"+5 is the " Desk" panel, " Tasks"+1 a label. */
static const char about_desk[]="About Desk";
static const char tasks[]=" Tasks";
static const char *const labels[]={"Paint","Notes",tasks+1,"Home","Programs","Processes","Task Manager",about_desk,"Exit to shell"};
static const char *arg;
/* C-043 palette tokens. Icon accents by app, then the shared attributes. */
static const u8 colors[]={GFX_TILE|GFX_PAL_ACCENT_PAINT,GFX_TILE|GFX_PAL_ACCENT_NOTES,GFX_TILE|GFX_PAL_ACCENT_TASKS};
#define ART (GFX_TILE|GFX_PAL_CREAM)    /* panel edges, leaf logo */
#define SCENE (GFX_TILE|GFX_PAL_MOUNTAIN)  /* wallpaper */
#define CHIP GFX_PAL_MOUNTAIN           /* icon label */
#define PILL GFX_PAL_NAVY               /* focus, Desk button, saved */
#define PLAIN GFX_PAL_CREAM
#define ALERT GFX_PAL_COPPER            /* not saved, launch failed */
/* Focus is drawn as a comparison result (true = PILL, false = PLAIN):
 * cheaper than ?: on SDCC (measured +53 B). The typedef fails to compile
 * if the tokens ever stop being 1 and 0; it costs no bytes. */
typedef char desk_focus_tokens[(PILL==1&&PLAIN==0)?1:-1];
static const u8 left[]={0,0,4,5};
static const char *note;
static u8 tone;

/* Apps > Paint and Notes: Paint exits 0 after a save and after a quit,
 * and notes exits 0 after closing with nothing unsaved (saved or never
 * changed), so Desk confirms a save only if the file's bytes changed: a
 * Fletcher-style pair of 8-bit sums over the content, read a byte at a time
 * through the raw file gates, at most 255 bytes (paint.gfx is 68, notes
 * holds 200 and refuses longer files with status 2).
 * 0 means absent; any existing file sets bit 0. */
static unsigned int fingerprint(const char *path){
    static int fd;
    static u8 a,b,c,n;
    a=b=n=0;
    if((fd=gb_raw_open(path))<0)return 0;
    while(--n&&gb_raw_read(fd,&c,1)==1){a+=c;b+=a;}
    gb_raw_close(fd);
    return (b<<8|a)|1;
}

static void bar(u8 row,u8 col,u8 width,u8 pal,const char *text){
    u8 i;
    for(i=0;i<width;i++){
        if(COLS>CELLS && i==CELLS){
            gb_tile_row(row,col,CELLS,line);
            col+=CELLS;width-=CELLS;i=0;
        }
        line[i].tile=*text?*text++:' ';
        line[i].attr=pal;
    }
    gb_tile_row(row,col,width,line);
}

/* Panel edges on rows 1 and BOTTOM-1, the 20x14 wallpaper map between them.
 * A larger area repeats the map's last column and last row. */
static void desktop(void){
    u8 i,j,t;
    const u8 *v=view;
    for(j=1;j<BOTTOM;j++){
        for(i=0;i<CELLS;i++){
            t=j==1?0:j==BOTTOM-1?1:*v++;
            line[i].tile=t;
            line[i].attr=t<2?ART:t<ICON_FIRST?SCENE:colors[(t-ICON_FIRST)>>2];
        }
        gb_tile_row(j,0,CELLS,line);
        if(COLS>CELLS){
            /* t is still the last cell's tile. No struct copy: that calls
             * memcpy, which application builds do not link. */
            for(i=0;i<CELLS-1;i++){line[i].tile=t;line[i].attr=line[CELLS-1].attr;}
            for(i=CELLS;i<COLS;i+=t){
                t=COLS-i;
                if(t>CELLS)t=CELLS;
                gb_tile_row(j,i,t,line);
            }
        }
        if(ROWS>18 && j>=15)v-=CELLS;
    }
    if(menu)for(i=0;i<3;i++)bar(5+4*i,1,5,CHIP,labels[i]);
}

/* Menu titles at columns 0, 6 and 13, seven wide; each overwrites the
 * previous title's last column. Then the logo tile at column 0. */
static const char *const heads[]={" Apps","Places","System"};
static const u8 edge[]={0,6,13};
/* Page counter, page/pages (GUI guide section 2), at the right end of the
 * lower panel. Desk has one page: an app replaces it on the whole screen, and
 * there are no workspaces. It does not count processes; Tasks shows those. */
static const char page[]="1/1";
#define PAGE_W 3
static void panels(void){
    u8 n;
    for(n=0;n<3;n++)bar(0,edge[n],7,menu==n+1,heads[n]);   /* PILL if open */
    if(COLS>CELLS)bar(0,CELLS,COLS-CELLS,PLAIN,page+PAGE_W);
    bar(0,0,1,ART,"\x02");
    bar(BOTTOM,0,7,PILL,about_desk+5);
    bar(BOTTOM,7,COLS-7,PLAIN,tasks);
    bar(BOTTOM,COLS-PAGE_W,PAGE_W,PLAIN,page);
}

/* Menu items: two rows each from row 2, 15 wide. Icons: four rows each from
 * row 2, columns 1-5. */
static u8 hit(void){
    if(y<PX(2))return 255;
    if(menu){
        u8 l=PX(left[menu]);
        if(x>=l && x<l+PX(15) && y<PX(8))return (y-PX(2))>>4;
    }else if(x>=PX(1) && x<PX(6) && y<PX(14))return (y-PX(2))>>5;
    return 255;
}

static void highlight(void){
    u8 i,h=hit();
    for(i=0;i<3;i++){
        if(menu){
            bar(2+2*i,left[menu],15,h==i,labels[(menu-1)*3+i]);  /* PILL if hit */
            bar(3+2*i,left[menu],15,h==i,"");
        }else bar(5+4*i,1,5,h==i?PILL:CHIP,labels[i]);
    }
}

static int mouse(void){
    int result=gb_mouse_frame();
    yield();
    return result;
}

/* About Desk, 16x7 cells, centred across and a little above the middle (Game
 * Boy: rows 3-9, columns 2-17), then the X on the title row. */
#define CARD_ROW ((u8)(ROWS/2-6))
#define CARD_COL ((u8)((COLS-16)/2))
static const char *const card[]={about_desk,""," TanuX"," Native desktop"," A Click B Back","","        B Back"};
static const u8 shade[]={PILL,PLAIN,PLAIN,PLAIN,PLAIN,PLAIN,CHIP};
static void about(void){
    int k;
    u8 i;
    for(i=0;i<7;i++)bar(CARD_ROW+i,CARD_COL,16,shade[i],card[i]);
    bar(CARD_ROW,CARD_COL+14,2,ALERT," X");
    for(;;){
        k=mouse();
        if(k<0||k&GB_POINTER_SECONDARY)return;
        /* Close: the X (last two columns, title row) or the B Back row. */
        if((k&GB_POINTER_PRIMARY)&&x>=PX(CARD_COL)&&x<PX(CARD_COL+16)&&((x>=PX(CARD_COL+14)&&y>=PX(CARD_ROW)&&y<PX(CARD_ROW+1))||(y>=PX(CARD_ROW+6)&&y<PX(CARD_ROW+7))))return;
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
        if(note)bar(BOTTOM,0,COLS-PAGE_W,tone,note);   /* the counter stays */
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
                if(y<PX(2)){
                    if(COLS>CELLS && x>=PX(CELLS))continue;   /* right of the titles */
                    menu=x<PX(6)?1:x<PX(13)?2:3;
                }else{
                    h=hit();
                    if(h==255){
                        /* Tasks shortcut: lower panel columns 7-13, with
                         * half a row of slack above it. */
                        if(!menu && y>=PX(BOTTOM)-4&& x>=PX(7) && x<PX(14)){action=2;break;}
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
        arg=args[action];
        stamp=fingerprint(arg);
        child=spawn_fg(paths[action],arg);
        rc=child<0?-1:waitpid(child);
        /* Paint and Notes: any nonzero status (Paint 2 or notes 2 refused the
         * file, notes 3 closed with changes not saved, or a signal) means
         * the last changes were not saved. */
        note=0;tone=ALERT;
        if(action<2&&rc>=0){
            if(!rc){
                if(fingerprint(arg)==stamp)continue;   /* quit, cancel or same bytes */
                action+=2;tone=PILL;
            }
            note=outcome[action];
        }else if(rc)note="Launch failed";
    }
}
