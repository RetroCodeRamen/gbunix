#include "curses.h"
#include <unistd.h>
#include <stdio.h>

#define MAX GB_TEXT_MAX
static unsigned char buf[MAX+1],original[MAX];
static unsigned int len,pos;
static unsigned char pick='a';
static void draw(void){
    unsigned int i,row=2,col=0;unsigned char ch;
    clear();mvaddstr(0,0,"GB/UNIX EDIT");
    mvaddstr(1,0,"Insert:");mvaddch(1,8,pick|A_REVERSE);
    for(i=0;i<=len;++i){
        ch=i==len?' ':buf[i];if(ch==10)ch='|';
        gb_cell(row,col,ch|(i==pos?GB_REVERSE:0));
        if(++col==20){col=0;++row;}
    }
    mvaddstr(13,0,"L/R cursor U/D char");
    mvaddstr(14,0,"A insert B delete");
    mvaddstr(15,0,"SELECT newline");
    mvaddstr(16,0,"START save+exit");
    mvaddstr(17,0,"B+START cancel");
    refresh();
}
static void insert(unsigned char ch){
    unsigned int i;
    if(len==MAX)return;
    for(i=len;i>pos;--i)buf[i]=buf[i-1];
    buf[pos++]=ch;++len;
}
int main(int argc,char **argv){
    int fd,n,key;unsigned int i,original_len=GB_ABSENT;
    if(argc!=2){puts("edit FILE");return 2;}
    n=gb_raw_resolve(argv[1]);
    if(n>=0 && (gb_raw_canwrite(argv[1])!=1 ||
        n==gb_raw_resolve("/dev/null") || n==gb_raw_resolve("/dev/zero"))){
        puts("Not writable text");return 2;
    }
    if(n>=0){
        fd=open(argv[1],O_RDONLY);if(fd<0)return 2;
        n=read(fd,buf,MAX+1);
        if(close(fd)||n<0){puts("Read failed");return 2;}
        if(n>MAX){puts("File too large");return 2;}
        original_len=len=n;
        for(i=0;i<len;++i){
            original[i]=buf[i];
            if(buf[i]!=10&&(buf[i]<32||buf[i]>126)){puts("Text only");return 2;}
        }
    }
    initscr();
    for(;;){
        draw();key=gb_key();
        if(key<0){endwin();puts("Input failed");return 2;}
        /* Keyboard first (C-042): a typed character replaces this press's
         * buttons; Backspace deletes like B. Constant -1 on the Game Boy. */
        n=gb_key_char();
        if(n==GB_KEY_BACKSPACE)key=GB_B;
        else if(n>=0){insert(n==GB_KEY_ENTER?10:n);continue;}
        if((key&(GB_B|GB_START))==(GB_B|GB_START)){endwin();puts("Cancelled.");return 0;}
        if(key&GB_START)break;
        if(key&GB_LEFT){if(pos)--pos;}
        else if(key&GB_RIGHT){if(pos<len)++pos;}
        else if(key&GB_UP){if(++pick==127)pick=32;}
        else if(key&GB_DOWN){if(pick==32)pick=126;else --pick;}
        else if(key&GB_A)insert(pick);
        else if(key&GB_SELECT)insert(10);
        else if(key&GB_B){if(pos){--pos;--len;for(i=pos;i<len;++i)buf[i]=buf[i+1];}}
    }
    endwin();
    n=gb_replace_if(argv[1],buf,len,original,original_len);
    if(n){
        if(n==-2)puts("No free blocks");
        else if(n==-3)puts("File changed");
        else puts("Save failed");
        return 3; /* 2 = refused before editing; 3 = edits not saved */
    }
    puts("Saved.");return 0;
}
