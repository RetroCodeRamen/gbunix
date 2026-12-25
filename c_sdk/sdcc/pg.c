/* pg [FILE ...]: page through text one screen at a time (C-054b).
 * With no FILE it reads standard input to its end first (a pipe, a < file,
 * or typed lines up to end of input), then pages it. Input longer than
 * PG_STDIN_MAX prints "Out of memory" and exits 1 without opening the
 * screen. An edition may set its own limit with -DPG_STDIN_MAX=n.
 * Full screen through the gbunix.h terminal subset (gb_clear, gb_cell,
 * gb_refresh, gb_key). Text fills rows 0 to ROWS-2; the last row is the
 * status in reverse video: "--More--" while text follows, "(END)" at the
 * end, "(END) more files" when another FILE follows. Lines longer than the
 * console width wrap; a line of exactly the width is one screen line. A tab
 * shows as one space; other bytes than line feed outside 32..126 show as
 * '.', as cat -v does (C-041).
 * Buttons: A or Right next page (at the end: next FILE, or quit), Down next
 * line, Up previous line, Left previous page, B quits, skipping later FILEs.
 * Keyboard (C-042b): Space next page, Enter next line (at the end both act
 * as A), b previous page, q or Backspace quits; other typed keys are ignored
 * (on the Game Boy gb_key_char is the constant -1).
 * A FILE that cannot be opened prints "Unable to open"; the others are still
 * shown and the exit status is 2, otherwise 0. The size comes from
 * gb_console_size (C-021, C-041). Each redraw reads a FILE again from its
 * start, so pg pages back through a file of any length. Portable C (C-002,
 * C-005): no multiply helper, no int width assumed. */
#include <unistd.h>
#include "gbunix.h"
#include "shell_args.h"
#ifndef PG_STDIN_MAX
#define PG_STDIN_MAX 2048
#endif
#define CHUNK 64
/* Standard input, or the read buffer (first CHUNK bytes) for a FILE. */
static unsigned char data[PG_STDIN_MAX];
static int len;
static unsigned int top,cols,text;
static char *path,*rest;

/* Draw the page whose first screen line is top. 1: text follows. */
static unsigned char draw(void){
    int fd=-1,n=len,i;unsigned int line=0,col=0;unsigned char c,more=0;const char *s;
    gb_clear();
    if(*path)fd=gb_raw_open(path);
    do{
        if(fd>=0)n=gb_raw_read(fd,data,CHUNK);
        for(i=0;i<n;++i){
            c=data[i];
            if(c!=10 && col==cols){++line;col=0;}
            if(line>=top+text){more=1;break;}
            if(c==10){++line;col=0;continue;}
            if(line>=top)gb_cell(line-top,col,c==9?' ':c<32 || c>126?'.':c);
            ++col;
        }
    }while(fd>=0 && !more && n>0);
    if(fd>=0)gb_raw_close(fd);
    for(s=more?"--More--":*rest?"(END) more files":"(END)",col=0;*s;++col)
        gb_cell(text,col,(unsigned char)*s++|GB_REVERSE);
    gb_refresh();
    return more;
}

/* Page one source. 0: go on to the next FILE, 1: quit, -1: no terminal. */
static int page(void){
    int k,n;unsigned char more;
    top=0;
    for(;;){
        more=draw();
        if((k=gb_key())<0)return -1;
        n=gb_key_char();
        if(n==' ')k=GB_A;
        else if(n==GB_KEY_ENTER)k=more?GB_DOWN:GB_A;
        else if(n=='b' || n=='B')k=GB_LEFT;
        else if(n=='q' || n=='Q' || n==GB_KEY_BACKSPACE)k=GB_B;
        else if(n>=0)k=0;
        if(k&GB_B)return 1;
        if(k&(GB_A|GB_RIGHT)){if(!more)return 0;top+=text;}
        else if(k&GB_DOWN){if(more)++top;}
        else if(k&GB_UP){if(top)--top;}
        else if(k&GB_LEFT)top=top>text?top-text:0;
    }
}

int main(void){
    int k,status=0;
    cols=gb_console_size(GB_CONSOLE_COLS);
    text=gb_console_size(GB_CONSOLE_ROWS)-1;
    path=rest=(char *)shell_args();
    if(!*path){
        while((k=gb_getchar())>=0){
            if(len==PG_STDIN_MAX){gb_puts("Out of memory\n");return 1;}
            data[len++]=k;
        }
        return page()<0?2:0;
    }
    while(*rest){
        path=rest;
        while(*rest && *rest!=' ')++rest;
        while(*rest==' ')*rest++=0;
        if(gb_raw_resolve(path)==gb_raw_resolve("/dev/zero") || (k=gb_raw_open(path))<0){
            gb_puts("Unable to open\n");status=2;continue;
        }
        gb_raw_close(k);
        if((k=page())<0)return 2;
        if(k)break;
    }
    return status;
}
