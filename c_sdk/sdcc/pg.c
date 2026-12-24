/* pg FILE: page through a text file one screen at a time (C-054).
 * Full screen through the gbunix.h terminal subset (gb_clear, gb_cell,
 * gb_refresh, gb_key). Text fills rows 0 to ROWS-2; the last row is the
 * status in reverse video: "--More--" while text follows, "(END)" at the
 * end. Lines longer than the console width wrap; a line of exactly the
 * width is one screen line. Bytes other than line feed outside 32..126 show
 * as '.', as cat -v does (C-041).
 * Buttons: A or Right next page (at (END) it quits), Down next line, Up
 * previous line, Left previous page, B quits. Keyboard (C-042b): Space or
 * Enter next page, b previous page, q or Backspace quits; other typed keys
 * are ignored (on the Game Boy gb_key_char is the constant -1).
 * Exit 0 after quitting; "pg FILE" or "open failed" and exit 2 before the
 * screen opens. The size comes from gb_console_size (C-021, C-041). Each
 * redraw reads the file again from its start, so pg keeps no copy of the
 * file and pages back through a file of any length. Portable C (C-002,
 * C-005): no multiply helper, no int width assumed. */
#include <unistd.h>
#include "gbunix.h"
#include "shell_args.h"
static unsigned char buf[64];
static unsigned int top,cols,text;
static const char *path;

/* Draw the page whose first screen line is top. 1: text follows. */
static unsigned char draw(void){
    int fd,n,i;unsigned int line=0,col=0;unsigned char c,more=0;const char *s;
    gb_clear();
    if((fd=gb_raw_open(path))>=0){
        while(!more && (n=gb_raw_read(fd,buf,sizeof(buf)))>0)
            for(i=0;i<n;++i){
                c=buf[i];
                if(c!=10 && col==cols){++line;col=0;}
                if(line>=top+text){more=1;break;}
                if(c==10){++line;col=0;continue;}
                if(line>=top)gb_cell(line-top,col,c<32 || c>126?'.':c);
                ++col;
            }
        gb_raw_close(fd);
    }
    for(s=more?"--More--":"(END)",col=0;*s;++col)gb_cell(text,col,(unsigned char)*s++|GB_REVERSE);
    gb_refresh();
    return more;
}

int main(void){
    int k,n;unsigned char more;
    path=shell_args();
    if(!*path){gb_puts("pg FILE\n");return 2;}
    if(gb_raw_resolve(path)==gb_raw_resolve("/dev/zero") || (k=gb_raw_open(path))<0){
        gb_puts("open failed\n");return 2;
    }
    gb_raw_close(k);
    cols=gb_console_size(GB_CONSOLE_COLS);
    text=gb_console_size(GB_CONSOLE_ROWS)-1;
    for(;;){
        more=draw();
        if((k=gb_key())<0)return 2;
        n=gb_key_char();
        if(n==' ' || n==GB_KEY_ENTER)k=GB_A;
        else if(n=='b')k=GB_LEFT;
        else if(n=='q' || n==GB_KEY_BACKSPACE)k=GB_B;
        else if(n>=0)k=0;
        if(k&GB_B)return 0;
        if(k&(GB_A|GB_RIGHT)){if(!more)return 0;top+=text;}
        else if(k&GB_DOWN){if(more)++top;}
        else if(k&GB_UP){if(top)--top;}
        else if(k&GB_LEFT)top=top>text?top-text:0;
    }
}
