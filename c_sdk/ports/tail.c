/* Original GB/UNIX utility: two forward passes, bounded memory. */
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdlib.h>
int main(int argc,char **argv) {
    char buf[128],last=10; int fd,r,arg=1; unsigned int n=10,lines=0,skip,i;
    if(argc>1 && argv[1][0]=='-') { n=atoi(argv[1]+1); arg++; }
    if(argc!=arg+1) { puts("tail [-N] FILE"); return 2; }
    fd=open(argv[arg],O_RDONLY); if(fd==-1) return 2;
    if(!n) { close(fd); return 0; }
    while(1) {
        r=read(fd,buf,128); if(r==-1) { close(fd); return 2; } if(!r) break;
        i=0; while(i<(unsigned int)r) { last=buf[i++]; if(last==10) lines++; }
    }
    if(last!=10) lines++;
    skip=0; if(lines>n) skip=lines-n;
    if(seek(fd,0)==-1) { close(fd); return 2; }
    while(1) {
        r=read(fd,buf,128); if(r==-1) { close(fd); return 2; } if(!r) break;
        i=0; while(i<(unsigned int)r && skip) { if(buf[i++]==10) skip--; }
        if(write(1,buf+i,r-i)!=(int)(r-i)) { close(fd); return 2; }
    }
    close(fd); return 0;
}
