/* GB/UNIX adaptation of the two-buffer algorithm in FUZIX uniq.c.
 * Original: John Woods, 02/08/86, public domain. See PORTS.md.
 * Supports -c, -d, -u, one input file, lines up to GB_TEXT_LINE_MAX bytes. */
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <fcntl.h>
int line(int fd,char *out) {
    char ch; int r; unsigned int n=0;
    while(1) {
        r=read(fd,&ch,1);
        if(r==-1) return -1;
        if(!r) { out[n]=0; if(n) return 1; return 0; }
        if(ch=='\n') { out[n]=0; return 1; }
        if(!ch || n==GB_TEXT_LINE_MAX) return -1;
        out[n++]=ch;
    }
}
void emitline(char *s,unsigned int count,int mode) {
    if(mode==2 && count==1) return;
    if(mode==3 && count!=1) return;
    if(mode==1) { print_uint(count); putchar(' '); }
    puts(s);
}
#ifdef __SDCC
static char a[GB_TEXT_LINE_MAX+1],b[GB_TEXT_LINE_MAX+1];
#endif
int main(int argc,char **argv) {
#ifndef __SDCC
    char a[GB_TEXT_LINE_MAX+1],b[GB_TEXT_LINE_MAX+1];
#endif
    char *prev=a,*now=b,*tmp;
    int fd,r,mode=0,arg=1; unsigned int count=1;
    if(argc==3) {
        arg=2;
        if(!strcmp(argv[1],"-c")) mode=1;
        else if(!strcmp(argv[1],"-d")) mode=2;
        else if(!strcmp(argv[1],"-u")) mode=3;
        else return 2;
    }
    if(argc>3)return 2;
    if(argc==arg) fd=0; else fd=open(argv[arg],O_RDONLY); if(fd==-1) return 2;
    r=line(fd,prev); if(r==-1) { close(fd); return 2; }
    if(!r) { close(fd); return 0; }
    while(1) {
        r=line(fd,now);
        if(r==-1) { close(fd); return 2; }
        if(!r) break;
        if(strcmp(prev,now)) {
            emitline(prev,count,mode); count=1;
            tmp=prev; prev=now; now=tmp;
        } else count++;
    }
    emitline(prev,count,mode); close(fd); return 0;
}
