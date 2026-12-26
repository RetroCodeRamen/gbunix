/* Notes: graphical text editor. A GBUI window (title = file name, * when
 * changed), a scrolling text area and an on-screen character picker.
 * Same file rules, 200-byte limit and durable save (gb_replace_if against
 * the bytes last loaded or saved) as edit, which stays the text editor.
 * The File menu and the "Discard changes?" dialog run in the notesmenu
 * helper (the pointer toolkit does not fit beside the editor in 4 KiB);
 * it returns the chosen action as its exit status.
 * Exit 0: closed with nothing unsaved. 2: refused before editing, or
 * input failed. 3: closed with changes not saved (discarded). */
#include "gbui.h"
#include "process.h"
#include <unistd.h>
#include <string.h>
typedef gfx_u8 u8;
#define MAX GB_TEXT_MAX
#define T gbui_text_area
#define K gbui_keys
/* Layout from the content area (C-051): title row, text, one status row and
 * the three picker rows at the bottom (1-13, 14, 15-17 on the Game Boy). */
#define ROWS ((u8)gfx_area(GFX_AREA_ROWS))
/* title is rebuilt by every draw(), so Save as reads its name into it.
 * path receives the raw launch argument, so it holds GB_START_MAX. */
static char buf[MAX+1],original[MAX],path[GB_START_MAX+1],title[GB_PATH_MAX+1],ask[3];
static unsigned int original_len=GB_ABSENT;
static const char *status;
/* Set by any insert or delete, cleared by a save or a revert. */
static u8 changed;

static void draw(void){
    const char *s=path;
    char *p;
    for(p=path;*p;)if(*p++=='/')s=p;
    p=title;*p++=' ';
    while(*s&&p!=title+12)*p++=*s++;
    ask[1]='0';
    if(changed){*p++='*';ask[1]='1';}
    *p=0;
    gbui_window(title);
    gbui_text_draw();
    s=status;
    if(!s)s=" A Keys B Del Start";
    ui_label(ROWS-4,0,(u8)gfx_area(GFX_AREA_COLS),s,UI_ACTIVE);
    gbui_picker_draw();
}
/* notesmenu exit status: 1 Save, 2 Save as, 3 Revert, 4 Close (both
 * already confirmed when there are changes), anything else nothing. */
static u8 menu(char mode){
    int k;
    ask[0]=mode;
    /* B+Start with nothing to lose closes at once, as does any Close. */
    if(mode=='c'&&ask[1]=='0')return 1;
    k=spawn_fg("/usr/bin/notesmenu",ask);
    if(k<0){status=" Launch failed";return 0;}
    k=waitpid(k);
    if(k==2){
        k=gbui_prompt("Save as",title,GB_PATH_MAX);
        gb_clear();gb_refresh();
        if(k)return 0;
        k=gb_replace_if(title,buf,T.len,0,GB_ABSENT);
        if(!k)strcpy(path,title);
    }else if(k==1)k=gb_replace_if(path,buf,T.len,original,original_len);
    else if(k==3){
        T.len=0;
        if(original_len!=GB_ABSENT)T.len=original_len;
        memcpy(buf,original,T.len);
        T.pos=T.top=changed=0;
        return 0;
    }else return k==4;
    status=" Saved";
    if(k){
        status=" Not saved";
        return 0;
    }
    memcpy(original,buf,T.len);
    original_len=T.len;
    changed=0;
    return 0;
}
int main(void){
    int n,key;
    u8 i,c;
    /* The one launch argument is the path, else Desk's default file. */
    if(gb_startup_arg(GB_START_ARGS,path)<=0)strcpy(path,"/home/notes.txt");
    n=gb_raw_resolve(path);
    if(n>=0){
        /* edit's rules: writable, not a device, text only, 200 bytes. */
        if(gb_raw_canwrite(path)!=1||n==gb_raw_resolve("/dev/null")||n==gb_raw_resolve("/dev/zero"))goto refuse;
        key=gb_raw_open(path);
        if(key<0)goto refuse;
        n=gb_raw_read(key,buf,MAX+1);
        if(gb_raw_close(key)||(unsigned int)n>MAX)goto refuse;
        for(i=0;i!=n;i++){
            c=buf[i];
            if(c!=10&&(c<32||c>126))goto refuse;
        }
        memcpy(original,buf,n);
        original_len=T.len=n;
    }
    T.buf=buf;T.max=MAX;T.row=1;T.rows=ROWS-5;
    K.row=ROWS-3;
    key=-1;
    for(;;){
        draw();
        /* First frame, and after the helper or the prompt (text map). */
        if(gb_gfx_show(GFX_CANVAS))break;
        key=gb_key();
        if(key<0)break;
        c=key;
        status=0;
        /* Keyboard first (C-042): a typed character wins over this press's
         * buttons; the picker is the fallback. Constant -1 on the Game Boy. */
        n=gb_key_char();
        if(n>=0)changed|=!gbui_text_type(n);
        else if((c&(GB_B|GB_START))==(GB_B|GB_START)){if(menu('c'))break;}
        else if(c&GB_START){if(menu('m'))break;}
        else if(c&GB_SELECT)gbui_picker_key(GB_SELECT);
        else if(K.focus){
            if(c&GB_B)K.focus=0;
            else if((i=gbui_picker_key(c)))changed|=!gbui_text_insert(i);
        }else if(c&GB_A)K.focus=1;
        else if(c&GB_B)changed|=!gbui_text_backspace();
        else gbui_text_key(c);
    }
    ui_end();
    if(key<0)return 2;
    return changed?3:0;
refuse:
    gb_puts("Cannot open text\n");
    return 2;
}
