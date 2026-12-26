/* Native GB/UNIX literal grep subset, not a FUZIX source port. */
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
int match(const char *s,const char *p) {
    const char *a,*b;
    if(!*p) return 1;
    while(*s) {
        a=s; b=p;
        while(*a && *b && *a==*b) { a++; b++; }
        if(!*b) return 1;
        s++;
    }
    return 0;
}
int main(int argc,char **argv) {
    char line[GB_TEXT_LINE_MAX+1]; char ch; int fd,got; unsigned int len=0; int found=0;
    if(argc!=2 && argc!=3) { puts("grep TEXT FILE"); return 2; }
    if(argc==2) fd=0; else fd=open(argv[2],O_RDONLY); if(fd==-1) return 2;
    while(1) {
        got=read(fd,&ch,1);
        if(got==-1) { close(fd); return 2; }
        if(!got || ch=='\n') {
            line[len]=0;
            if((len || got) && match(line,argv[1])) { puts(line); found=1; }
            len=0;
            if(!got) break;
        } else {
            if(len==GB_TEXT_LINE_MAX || !ch) { puts("Nontext/long line"); close(fd); return 2; }
            line[len++]=ch;
        }
    }
    close(fd);
    if(found) return 0;
    return 1;
}
