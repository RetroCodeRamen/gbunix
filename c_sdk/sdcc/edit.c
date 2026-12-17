#include "curses.h"
#include <unistd.h>
#include <stdio.h>
#define MAX 200
static unsigned char buf[MAX+1];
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
    int fd,n,key;unsigned int i;
    if(argc!=2){puts("edit FILE");return 2;}
    n=gb_raw_resolve(argv[1]);if(n>=48){puts("Read-only ROM");return 2;}
    if(n>=0){
        fd=open(argv[1],O_RDONLY);if(fd<0)return 2;
        n=read(fd,buf,MAX+1);close(fd);
        if(n<0||n>MAX){puts("File too large");return 2;}
        len=n;
        for(i=0;i<len;++i)if(buf[i]!=10&&(buf[i]<32||buf[i]>126)){puts("Text only");return 2;}
    }
    initscr();
    for(;;){
        draw();key=gb_key();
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
    endwin();fd=open(argv[1],O_WRONLY|O_CREAT|O_TRUNC);
    if(fd<0){puts("Save failed");return 2;}
    n=write(fd,buf,len);if(close(fd)||n!=(int)len){puts("Short write");return 2;}
    puts("Saved.");return 0;
}
