/* GB/UNIX native implementation of Unix head; not a FUZIX source port. */
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc,char **argv) {
    char buf[128]; int fd,got; unsigned int n=10,i,lines=0; int arg=1;
    if(argc>1 && argv[1][0]=='-') { n=atoi(argv[1]+1); arg++; }
    if(argc!=arg && argc!=arg+1) { puts("head [-N] FILE"); return 2; }
    if(argc==arg) fd=0; else fd=open(argv[arg],O_RDONLY); if(fd==-1) { puts("Cannot open file"); return 2; }
    while(lines<n) {
        got=read(fd,buf,128); if(got==-1) { close(fd); return 2; } if(!got) break;
        i=0;
        while(i<(unsigned int)got && lines<n) { if(buf[i]=='\n') lines++; i++; }
        if(write(1,buf,i)!=(int)i) { close(fd); return 2; }
    }
    close(fd); return 0;
}
